from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.config.settings import settings

WEIGHTS = {
    "real_world_significance": 0.25,
    "economic_business_impact": 0.20,
    "long_term_consequences": 0.20,
    "editorial_relevance": 0.15,
    "source_credibility_and_corroboration": 0.15,
    "novelty_and_timeliness": 0.05,
}

def recency_signal(published_at: datetime | None, now: datetime | None = None) -> float:
    import math

    if not published_at:
        return 35.0
    now = now or datetime.now(timezone.utc)
    published = published_at.replace(tzinfo=timezone.utc) if published_at.tzinfo is None else published_at.astimezone(timezone.utc)
    age_hours = max(0.0, (now - published).total_seconds() / 3600)
    return max(0.0, min(100.0, 100.0 * math.exp(-age_hours / 36.0)))


def score_components(*, significance: float, economic_impact: float, long_term_consequences: float, relevance: float, novelty: float, source_credibility: float, independent_publishers: int, published_at: datetime | None, now: datetime | None = None) -> dict:
    clamp = lambda value: max(0.0, min(100.0, float(value)))
    timeliness = recency_signal(published_at, now)
    corroboration = min(100.0, 30.0 + max(0, independent_publishers - 1) * 25.0)
    source_corroboration = 0.70 * clamp(source_credibility) + 0.30 * corroboration
    novelty_timeliness = 0.70 * clamp(novelty) + 0.30 * timeliness
    components = {
        "real_world_significance": clamp(significance),
        "economic_business_impact": clamp(economic_impact),
        "long_term_consequences": clamp(long_term_consequences),
        "editorial_relevance": clamp(relevance),
        "source_credibility_and_corroboration": clamp(source_corroboration),
        "novelty_and_timeliness": clamp(novelty_timeliness),
    }
    contributions = {key: round(value * WEIGHTS[key], 2) for key, value in components.items()}
    return {
        "components": components,
        "weights": WEIGHTS.copy(),
        "contributions": contributions,
        "source_credibility": clamp(source_credibility),
        "independent_publishers": max(1, int(independent_publishers)),
        "corroboration_signal": corroboration,
        "novelty": clamp(novelty),
        "timeliness": round(timeliness, 1),
        "score": max(0, min(100, round(sum(contributions.values())))),
    }


NOISE = re.compile(
    r"\b(celebrity|baby name|wedding murder|murder|crime blotter|horoscope|\bipl\b|\bmatch report\b|cricket score|reality show|box office|recipe|viral video|relationship advice|personal finance advice)\b",
    re.I,
)
INTEREST = re.compile(
    r"\b(business|finance|economy|economic|stock|market|bank|inflation|interest rate|\bipo\b|venture|startup|founder|funding|acquisition|merger|revenue|semiconductor|chip|\bAI\b|artificial intelligence|cloud|technology|geopolit|sanction|trade|government|policy|research|scientific|discovery|clinical trial|energy)\b",
    re.I,
)


def classify_editorial(text: str, source_category: str | None = None) -> tuple[str, list[str]]:
    value = text.lower()
    subcategories: list[str] = []
    if re.search(r"\b(startup|venture capital|series [a-f]|seed round|founder|funding|fundraise|business model|acquisition|acquires|merger|ipo)\b", value):
        category = "entrepreneurship"
        if re.search(r"\b(ai|artificial intelligence|llm|model|enterprise AI)\b", value) and re.search(r"\b(revenue|business model|pricing|subscription|monetiz|enterprise|customer)\b", value):
            subcategories.append("AI Business Models")
        for pattern, label in (
            (r"\b(funding|fundraise|series [a-f]|seed round|venture capital)\b", "Startup Funding"),
            (r"\b(acquisition|acquires|merger|buyout)\b", "Acquisitions"),
            (r"\b(founder|co-founder|entrepreneur)\b", "Founder Stories"),
            (r"\b(business model|pricing|subscription|monetiz)\b", "Business Models"),
        ):
            if re.search(pattern, value) and label not in subcategories:
                subcategories.append(label)
    elif re.search(r"\b(ai|artificial intelligence|llm|semiconductor|chip|gpu|cloud|cyber|software|technology|tech company)\b", value):
        category = "technology"
        for pattern, label in (
            (r"\b(ai|artificial intelligence|llm|model)\b", "AI Models"),
            (r"\b(research|study|discovery|paper)\b", "AI Research"),
            (r"\b(chip|gpu|semiconductor|hardware)\b", "Hardware"),
            (r"\b(launch|release|feature|product)\b", "Product Launches"),
        ):
            if re.search(pattern, value):
                subcategories.append(label)
    elif re.search(r"\b(central bank|interest rate|inflation|stock|shares|market|earnings|revenue|bank|bond|currency|finance|economy|gdp|bse|nse|sensex|nifty)\b", value):
        category = "finance"
    elif re.search(r"\b(war|invasion|sanction|geopolit|diplom|election|foreign policy|trade dispute|ceasefire|military)\b", value):
        category = "global_affairs"
    elif re.search(r"\b(research|study|scientific|discovery|clinical trial|space telescope)\b", value):
        category = "research"
    elif re.search(r"\b(india|indian|government|minister|parliament|policy|regulation)\b", value):
        category = "india"
    else:
        category = source_category or "general"
    return category, subcategories


def _high_impact_profile(text: str) -> str | None:
    value = text.lower()
    number_values = [int(item.replace(",", "")) for item in re.findall(r"\b\d{1,3}(?:,\d{3})+\b", text)]
    large_scale = any(number >= 5_000 for number in number_values)
    major_money = bool(re.search(r"(?:\$|usd\s*)\s?\d[\d,.]*\s*(?:billion|bn|trillion|tn)\b|(?:₹|rs\.?\s*)\s?\d[\d,.]*\s*(?:billion|bn|crore|lakh crore|thousand crore)\b", value))
    if re.search(r"\b(war|invasion|sanction|national security|export control|bans? chinese|government passes|legislation|regulation|central bank|interest rate|rate hike|rate cut|election|ceasefire|trade agreement)\b", value):
        return "systemic_policy"
    if large_scale and re.search(r"\b(layoff|laid off|job cuts|employees|workforce)\b", value) and re.search(r"\b(ai|artificial intelligence|technology|tech|automation)\b", value):
        return "large_ai_workforce_shift"
    if re.search(r"\b(merger|acquisition|acquires|takeover|ipo|funding|fundraise|series [a-f])\b", value) and major_money:
        return "major_corporate_transaction"
    if re.search(r"\b(semiconductor|chip|gpu|data cent(?:er|re)|hyperscaler)\b", value) and major_money:
        return "major_technology_investment"
    if re.search(r"\b(fda approves|clinical trial|scientific discovery|peer-reviewed|researchers found|breakthrough)\b", value):
        return "major_research_or_health"
    return None


def _scores(text: str, *, source_credibility: float, independent_publishers: int, published_at: datetime | None) -> dict:
    value = text.lower()
    category, _ = classify_editorial(text)
    impact = _high_impact_profile(text)
    relevant = bool(INTEREST.search(text)) and not bool(NOISE.search(text))
    if impact == "systemic_policy":
        significance, economic, long_term, relevance, novelty = 92, 88, 88, 96, 82
    elif impact == "large_ai_workforce_shift":
        significance, economic, long_term, relevance, novelty = 90, 88, 85, 98, 78
    elif impact == "major_corporate_transaction":
        significance, economic, long_term, relevance, novelty = 78, 88, 72, 94, 78
    elif impact == "major_technology_investment":
        significance, economic, long_term, relevance, novelty = 78, 86, 78, 96, 78
    elif impact == "major_research_or_health":
        significance, economic, long_term, relevance, novelty = 82, 65, 90, 90, 82
    else:
        significance = 55 if re.search(r"\b(policy|regulation|earnings|market|funding|ai|semiconductor|research|layoffs?|acquisition|launch|investment)\b", value) else 35
        economic = 65 if re.search(r"\b(economy|market|revenue|earnings|funding|investment|layoffs?|trade|rates?|company|business)\b", value) else 30
        long_term = 65 if re.search(r"\b(policy|regulation|ai|semiconductor|research|climate|energy|rates?|trade|acquisition)\b", value) else 25
        relevance = 92 if relevant else 15
        novelty = 62 if re.search(r"\b(announced|announces|approves|approved|launches|launched|raises|raised|acquires|acquired|finds|found|passes|passed|orders|order)\b", value) else 45
    if not relevant:
        significance = min(significance, 35)
        economic = min(economic, 25)
        long_term = min(long_term, 20)
        relevance = 10
    return score_components(
        significance=significance,
        economic_impact=economic,
        long_term_consequences=long_term,
        relevance=relevance,
        novelty=novelty,
        source_credibility=source_credibility,
        independent_publishers=independent_publishers,
        published_at=published_at,
    )


def score_article(article, *, independent_publishers: int = 1) -> dict:
    source = article.source
    source_credibility = float(source.credibility if source else article.source_credibility or 70)
    text = " ".join([article.headline or "", article.raw_text or "", article.excerpt or ""])
    category, subcategories = classify_editorial(text, article.primary_category)
    scored = _scores(
        text,
        source_credibility=source_credibility,
        independent_publishers=independent_publishers,
        published_at=article.published_at or article.collected_at,
    )
    return {"category": category, "subcategories": subcategories, **scored}


def score_feed_item(headline: str, excerpt: str | None, source_credibility: float, published_at: datetime | None, independent_publishers: int = 1) -> dict:
    text = " ".join([headline or "", excerpt or ""])
    category, subcategories = classify_editorial(text)
    scored = _scores(text, source_credibility=source_credibility, independent_publishers=independent_publishers, published_at=published_at)
    return {"category": category, "subcategories": subcategories, **scored}


def ist_day_bounds(day=None) -> tuple[datetime, datetime]:
    from datetime import timedelta

    zone = ZoneInfo(settings.scheduler_timezone)
    today = day or datetime.now(zone).date()
    start = datetime.combine(today, datetime.min.time(), tzinfo=zone).astimezone(timezone.utc)
    end = start + timedelta(days=1)
    return start.replace(tzinfo=None), end.replace(tzinfo=None)


def article_local_date(article) -> object:
    zone = ZoneInfo(settings.scheduler_timezone)
    value = article.published_at or article.collected_at
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(zone).date()
