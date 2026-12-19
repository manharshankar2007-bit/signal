"""HTTP-check feed URLs from config/sources.yaml. Does not invent endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import yaml  # noqa: E402
import feedparser  # noqa: E402
import httpx  # noqa: E402
import time  # noqa: E402


def main() -> int:
    path = ROOT / "config" / "sources.yaml"
    data = yaml.safe_load(path.read_text())
    failures = 0
    with httpx.Client(
        timeout=12,
        follow_redirects=True,
        headers={"User-Agent": "SIGNAL-validator/0.1 (public feed validation)"},
    ) as client:
        for source in data.get("sources", []):
            url = source.get("feed_url")
            if not url:
                print(f"[SKIP] {source['slug']}: no feed_url ({source.get('notes', '')[:80]})")
                continue
            try:
                response = client.get(url)
                if response.status_code >= 400 or len(response.content) <= 40:
                    failures += 1
                    print(f"[FAIL {response.status_code}] {source['slug']} {url}")
                elif source.get("source_type") == "hackernews":
                    payload = response.json()
                    if not isinstance(payload, list) or not payload:
                        failures += 1
                        print(f"[INVALID JSON API] {source['slug']} {url}")
                    else:
                        print(f"[OK public API] {source['slug']} {url}")
                else:
                    parsed = feedparser.parse(response.content)
                    if not parsed.entries:
                        failures += 1
                        print(f"[INVALID FEED] {source['slug']} {url}")
                    else:
                        print(f"[OK {len(parsed.entries)} entries] {source['slug']} {url}")
            except Exception as exc:  # noqa: BLE001
                failures += 1
                print(f"[ERROR] {source['slug']} {url} ({exc})")
            time.sleep(0.5)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
