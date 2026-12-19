from app.ai.ollama_client import OllamaClient


class FakeResponse:
    status_code = 200

    def __init__(self, models):
        self.models = models

    def json(self):
        return {"models": self.models}


class FakeHttpClient:
    def __init__(self, models):
        self.models = models

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def get(self, _url):
        return FakeResponse(self.models)


def test_available_requires_the_configured_model(monkeypatch):
    monkeypatch.setattr(
        "app.ai.ollama_client.httpx.Client",
        lambda **_kwargs: FakeHttpClient([{"name": "qwen3:8b"}]),
    )
    assert not OllamaClient(model="qwen3:4b", base_url="http://ollama").available()


def test_available_when_the_configured_model_is_installed(monkeypatch):
    monkeypatch.setattr(
        "app.ai.ollama_client.httpx.Client",
        lambda **_kwargs: FakeHttpClient([{"name": "qwen3:4b"}]),
    )
    assert OllamaClient(model="qwen3:4b", base_url="http://ollama").available()


def test_generate_json_uses_bounded_non_thinking_request(monkeypatch):
    from pydantic import BaseModel

    class Connectivity(BaseModel):
        connected: bool

    request = {}

    class GenerateResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"response": '{"connected": true}'}

    class CapturingClient(FakeHttpClient):
        def post(self, _url, json):
            request.update(json)
            return GenerateResponse()

    monkeypatch.setattr(
        "app.ai.ollama_client.httpx.Client",
        lambda **_kwargs: CapturingClient([]),
    )
    result = OllamaClient(model="qwen3:4b", base_url="http://ollama").generate_json(
        "probe", Connectivity
    )
    assert result.connected is True
    assert request["think"] is False
    assert request["format"] == Connectivity.model_json_schema()
    assert request["options"]["num_predict"] == 1024
