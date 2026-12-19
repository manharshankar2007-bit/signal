from pathlib import Path

import feedparser

from app.collectors.rss import _parse_date, _strip_html


FIXTURE = """<?xml version="1.0"?>
<rss version="2.0">
  <channel>
    <title>Fixture</title>
    <item>
      <title>Alpha funding round</title>
      <link>https://example.com/alpha</link>
      <pubDate>Wed, 17 Dec 2026 08:00:00 GMT</pubDate>
      <description>&lt;p&gt;Startup Alpha raised $10m.&lt;/p&gt;</description>
    </item>
  </channel>
</rss>
"""


def test_parse_fixture_feed():
    parsed = feedparser.parse(FIXTURE)
    assert len(parsed.entries) == 1
    entry = parsed.entries[0]
    assert entry.title == "Alpha funding round"
    assert _parse_date(entry) is not None
    assert "Startup Alpha" in (_strip_html(entry.summary) or "")
