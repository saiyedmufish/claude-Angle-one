"""
News sentiment engine for Indian equities.

Scrapes headlines from Google News (India) and scores them using TextBlob.
Designed to feed into the morning briefing agent.

BETA: This module is inactive by default. Set ENABLED = True to activate.

Usage:
    from sentiment import fetch_sentiment
    results = fetch_sentiment("RELIANCE")
"""

import re
from datetime import datetime
from typing import Optional
from urllib.parse import quote_plus

# --- Beta gate ---
ENABLED = False


def _check_enabled():
    if not ENABLED:
        raise RuntimeError(
            "Sentiment module is in beta and currently DISABLED. "
            "Set sentiment.ENABLED = True to activate."
        )


def fetch_headlines(symbol: str, max_headlines: int = 15) -> list[dict]:
    """
    Fetch recent news headlines for an Indian stock from Google News.

    Returns list of {"title": str, "source": str, "timestamp": str}.
    """
    _check_enabled()

    import requests
    from bs4 import BeautifulSoup

    query = quote_plus(f"{symbol} stock NSE India")
    url = f"https://news.google.com/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[sentiment] Failed to fetch news for {symbol}: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    headlines = []

    for article in soup.select("article")[:max_headlines]:
        title_el = article.select_one("a.JtKRv") or article.select_one("h3 a") or article.select_one("a")
        source_el = article.select_one("div.vr1PYe") or article.select_one("time")

        if title_el and title_el.get_text(strip=True):
            headlines.append({
                "title": title_el.get_text(strip=True),
                "source": source_el.get_text(strip=True) if source_el else "Unknown",
                "timestamp": datetime.now().strftime("%Y-%m-%d"),
            })

    return headlines


def score_headline(headline: str) -> float:
    """
    Score a single headline for sentiment using TextBlob.

    Returns float between -1.0 (very negative) and +1.0 (very positive).
    """
    from textblob import TextBlob

    # Clean headline of ticker-specific noise
    cleaned = re.sub(r"[₹$%]", "", headline)
    blob = TextBlob(cleaned)
    return round(blob.sentiment.polarity, 3)


def fetch_sentiment(symbol: str, max_headlines: int = 15) -> dict:
    """
    Full pipeline: fetch headlines and score them.

    Returns:
        {
            "symbol": str,
            "date": str,
            "headlines": [{"title": str, "source": str, "score": float}],
            "mood_score": float,  # weighted average
            "headline_count": int
        }
    """
    _check_enabled()

    headlines = fetch_headlines(symbol, max_headlines)

    if not headlines:
        return {
            "symbol": symbol,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "headlines": [],
            "mood_score": 0.0,
            "headline_count": 0,
        }

    scored = []
    for h in headlines:
        score = score_headline(h["title"])
        scored.append({
            "title": h["title"],
            "source": h["source"],
            "score": score,
        })

    # Weighted average: recent headlines weighted more (simple linear decay)
    total_weight = 0
    weighted_sum = 0
    for i, h in enumerate(scored):
        weight = max_headlines - i  # first headline = highest weight
        weighted_sum += h["score"] * weight
        total_weight += weight

    mood_score = round(weighted_sum / total_weight, 3) if total_weight else 0.0

    return {
        "symbol": symbol,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "headlines": scored,
        "mood_score": mood_score,
        "headline_count": len(scored),
    }


if __name__ == "__main__":
    import json
    import sys

    ENABLED = True  # allow CLI testing
    symbol = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
    result = fetch_sentiment(symbol)
    print(json.dumps(result, indent=2))
