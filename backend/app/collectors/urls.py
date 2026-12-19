from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "sref",
}


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS
    ]
    query = urlencode(query_pairs, doseq=True)
    return urlunsplit((scheme, netloc, path, query, ""))


def fingerprint(canonical_url: str, headline: str, excerpt: str | None = None) -> str:
    if canonical_url:
        return hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
    blob = re.sub(r"\s+", " ", f"{headline} {excerpt or ''}".lower()).strip()
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def extract_social_url(text: str) -> tuple[str | None, str | None]:
    if not text:
        return None, None
    patterns = [
        (r"https?://(?:www\.)?(?:x|twitter)\.com/[^\s)]+", "x"),
        (r"https?://(?:www\.)?linkedin\.com/[^\s)]+", "linkedin"),
        (r"https?://(?:www\.)?youtube\.com/[^\s)]+", "youtube"),
        (r"https?://(?:www\.)?github\.com/[^\s)]+", "github"),
    ]
    for pattern, platform in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(0).rstrip(".,;"), platform
    return None, None
