from __future__ import annotations

import json
import logging
import re

import httpx
from pydantic import BaseModel, ValidationError

from app.config.settings import settings

logger = logging.getLogger("signal.ai")


class OllamaError(RuntimeError):
    pass


def extract_json(text: str) -> dict | list:
    text = text.strip()
    text = re.sub(r"<think>[\s\S]*?</think>", "", text).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}|\[[\s\S]*\]", text)
        if not match:
            raise
        return json.loads(match.group(0))


class OllamaClient:
    def __init__(self, model: str | None = None, base_url: str | None = None) -> None:
        self.model = model or settings.ollama_model
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")

    def available(self) -> bool:
        try:
            with httpx.Client(timeout=3) as client:
                response = client.get(f"{self.base_url}/api/tags")
                if response.status_code != 200:
                    return False
                models = response.json().get("models", [])
                return any(
                    item.get("name") == self.model or item.get("model") == self.model
                    for item in models
                )
        except (httpx.HTTPError, ValueError):
            return False

    def generate_json(self, prompt: str, schema: type[BaseModel], temperature: float = 0.1) -> BaseModel:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": schema.model_json_schema(),
            "think": False,
            "options": {
                "temperature": temperature,
                "num_predict": max(64, settings.ollama_num_predict),
            },
        }
        try:
            with httpx.Client(timeout=settings.ollama_timeout_seconds) as client:
                response = client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                body = response.json()
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc
        raw = body.get("response") or ""
        try:
            data = extract_json(raw)
        except json.JSONDecodeError as exc:
            logger.warning("Invalid JSON from Ollama: %s", raw[:400])
            raise OllamaError("Model did not return JSON") from exc
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            raise OllamaError(f"JSON failed schema validation: {exc}") from exc
