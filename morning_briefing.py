"""
Morning Sentiment Briefing Agent for Indian Markets.

Combines news sentiment + corporate filings into a structured pre-market
briefing via Claude. Output integrates with agent.py's technical analysis.

BETA: This module is inactive by default. Set ENABLED = True to activate.

Usage:
    python morning_briefing.py
    python morning_briefing.py --symbols RELIANCE,TCS,INFY
"""

import argparse
import json
import sys
from datetime import datetime

import anthropic

import config
import sentiment

# --- Beta gate ---
ENABLED = False

# --- Watchlist (default stocks to brief on) ---
DEFAULT_WATCHLIST = [
    {"symbol": "RELIANCE", "token": "738561"},
    {"symbol": "TCS", "token": "2953217"},
    {"symbol": "INFY", "token": "408065"},
    {"symbol": "HDFCBANK", "token": "341249"},
    {"symbol": "SBIN", "token": "779521"},
]

# --- Claude prompt (designed with prompt-engineering-patterns) ---

BRIEFING_SYSTEM_PROMPT = """You are a pre-market intelligence analyst for Indian equities (NSE/BSE).

Your job: synthesize news sentiment data into a crisp morning briefing that a trader reads
in under 60 seconds before market open (9:15 AM IST).

Rules:
- Be direct. No disclaimers, no "it's important to note" padding.
- Flag only what matters: large sentiment swings, material filings, unusual mood shifts.
- If sentiment is neutral and nothing notable happened, say so in one line.
- Scores range from -1.0 (very bearish news) to +1.0 (very bullish news).
- A mood_score above +0.3 is bullish signal. Below -0.3 is bearish signal. Between is neutral.

You MUST respond with ONLY valid JSON. No markdown, no code fences. Schema:

{
    "date": "YYYY-MM-DD",
    "market_mood": "bullish" | "bearish" | "neutral",
    "mood_confidence": "high" | "medium" | "low",
    "stocks": [
        {
            "symbol": "RELIANCE",
            "mood_score": 0.25,
            "sentiment": "bullish" | "bearish" | "neutral",
            "flag": null | "strong_bullish" | "strong_bearish" | "reversal" | "event_driven",
            "key_headline": "Most impactful headline in one line",
            "note": "1-sentence trader note or null"
        }
    ],
    "market_summary": "2-3 sentences on overall market mood and what to watch today",
    "actionable_flags": ["RELIANCE: strong bullish sentiment on Q3 results"]
}"""


def _check_enabled():
    if not ENABLED:
        raise RuntimeError(
            "Morning briefing is in beta and currently DISABLED. "
            "Set morning_briefing.ENABLED = True to activate."
        )


def gather_sentiment(symbols: list[str]) -> list[dict]:
    """Fetch sentiment data for all watchlist symbols."""
    results = []
    for sym in symbols:
        print(f"  Scanning news for {sym}...")
        data = sentiment.fetch_sentiment(sym)
        results.append(data)
    return results


def build_briefing_prompt(sentiment_data: list[dict]) -> str:
    """Build the user prompt from gathered sentiment data."""
    sections = []
    for stock in sentiment_data:
        sym = stock["symbol"]
        mood = stock["mood_score"]
        count = stock["headline_count"]

        section = f"## {sym} (Mood: {mood:+.3f}, Headlines: {count})"

        if stock["headlines"]:
            top_headlines = stock["headlines"][:5]  # send top 5 to save tokens
            for h in top_headlines:
                section += f"\n  [{h['score']:+.2f}] {h['title']} ({h['source']})"
        else:
            section += "\n  No recent headlines found."

        sections.append(section)

    today = datetime.now().strftime("%Y-%m-%d %A")

    return (
        f"Date: {today}\n"
        f"Pre-market sentiment scan for {len(sentiment_data)} stocks:\n\n"
        + "\n\n".join(sections)
        + "\n\nGenerate the morning briefing."
    )


def generate_briefing(sentiment_data: list[dict]) -> dict:
    """Send sentiment data to Claude and get structured briefing."""
    _check_enabled()

    if not config.ANTHROPIC_API_KEY:
        print("ANTHROPIC_API_KEY is not set in .env")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    user_message = build_briefing_prompt(sentiment_data)

    print("Generating morning briefing with Claude...")

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            system=BRIEFING_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
    except anthropic.AuthenticationError:
        print("Anthropic API key is invalid. Check ANTHROPIC_API_KEY in .env")
        sys.exit(1)
    except anthropic.RateLimitError:
        print("Rate limit hit. Wait and retry.")
        sys.exit(1)
    except Exception as e:
        print(f"Claude API call failed: {e}")
        sys.exit(1)

    raw_text = response.content[0].text.strip()

    # Strip code fences if Claude wraps them despite instructions
    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1]
        raw_text = raw_text.rsplit("```", 1)[0].strip()

    try:
        briefing = json.loads(raw_text)
    except json.JSONDecodeError:
        print("Claude returned invalid JSON:")
        print(raw_text[:500])
        sys.exit(1)

    return briefing


def print_briefing(briefing: dict) -> None:
    """Print a formatted morning briefing to terminal."""
    border = "═" * 56

    print(f"\n{border}")
    print(f"  MORNING SENTIMENT BRIEFING — {briefing['date']}")
    print(f"  Market Mood: {briefing['market_mood'].upper()} "
          f"(Confidence: {briefing['mood_confidence']})")
    print(border)

    for stock in briefing.get("stocks", []):
        flag = f" [{stock['flag'].upper()}]" if stock.get("flag") else ""
        print(f"\n  {stock['symbol']}: {stock['sentiment'].upper()}{flag} "
              f"(mood: {stock['mood_score']:+.2f})")
        if stock.get("key_headline"):
            print(f"    > {stock['key_headline']}")
        if stock.get("note"):
            print(f"    Note: {stock['note']}")

    print(f"\n{'─' * 56}")
    print(f"  {briefing.get('market_summary', 'No summary.')}")

    flags = briefing.get("actionable_flags", [])
    if flags:
        print(f"\n  ACTION FLAGS:")
        for f in flags:
            print(f"    * {f}")

    print(f"\n{border}\n")


def main():
    parser = argparse.ArgumentParser(description="Morning sentiment briefing for Indian markets")
    parser.add_argument(
        "--symbols",
        default=None,
        help="Comma-separated symbols (default: watchlist)",
    )
    parser.add_argument(
        "--enable",
        action="store_true",
        help="Enable beta module for this run",
    )
    args = parser.parse_args()

    if args.enable:
        global ENABLED
        ENABLED = True
        sentiment.ENABLED = True
    else:
        print("Morning briefing is in BETA and disabled by default.")
        print("Run with --enable to activate, or set ENABLED = True in code.")
        print("Example: python morning_briefing.py --enable --symbols RELIANCE,TCS")
        sys.exit(0)

    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(",")]
    else:
        symbols = [s["symbol"] for s in DEFAULT_WATCHLIST]

    print(f"Running morning briefing for: {', '.join(symbols)}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M IST')}\n")

    sentiment_data = gather_sentiment(symbols)
    briefing = generate_briefing(sentiment_data)
    print_briefing(briefing)

    # Save to file for downstream consumption
    outfile = f"briefing_{datetime.now().strftime('%Y%m%d')}.json"
    with open(outfile, "w") as f:
        json.dump(briefing, f, indent=2)
    print(f"Briefing saved to {outfile}")


if __name__ == "__main__":
    main()
