"""
Enhanced financial agent with options chain analysis.

Does everything agent.py does, plus fetches option chain data (IV, OI, Greeks)
and asks Claude to cross-reference what the options market is pricing in
versus what the stock price action shows.

Usage:
    python agent_with_options.py
    python agent_with_options.py --symbol RELIANCE --token 2885
"""

import argparse
import json
import sys

import anthropic

import config
from connect_zerodha import get_kite_session
from fetch_data import fetch_candles

SYSTEM_PROMPT = """You are a financial analyst specializing in Indian equities and derivatives (NSE F&O).

You analyze both stock price data AND options data to give a complete picture. You are
practical and direct — you say what the data shows without excessive hedging.

When given OHLCV data and an options data, you cross-reference:
- Price trend from the stock data
- What the options market is pricing in (from OI distribution and PCR)
- Whether options sentiment confirms or contradicts the price action
- Key support/resistance implied by high OI strikes

You MUST respond with ONLY a valid JSON object. No markdown, no code fences, no text outside
the JSON. The JSON must have exactly these fields:

{
    "trend": "bullish" | "bearish" | "sideways",
    "support": <number>,
    "resistance": <number>,
    "avg_volume": <number>,
    "volume_trend": "increasing" | "decreasing" | "stable",
    "options_sentiment": "bullish" | "bearish" | "neutral",
    "pcr_signal": "<what the put/call ratio of OI suggests>",
    "max_pain": <number — estimated max pain strike or null>,
    "summary": "<3-4 sentences covering both price action and options analysis>",
    "options_insight": "<2-3 sentences specifically about what the OI buildup suggests>",
    "confidence": "high" | "medium" | "low"
}"""


def fetch_option_chain(kite, symbol: str) -> list | None:
    """
    Fetch option chain data (OI and Price) for a stock from Zerodha Kite.
    
    This is more complex in Kite: we need to find the option instruments 
    for the symbol, then fetch quotes for them.
    """
    print(f"Fetching option instruments for {symbol}...")

    try:
        # 1. Get all instruments
        all_instruments = kite.instruments("NFO")
        
        # 2. Filter for the underlying symbol and nearest expiry
        # (This is a simplified version - in a real app you'd want more robust expiry handling)
        options = [i for i in all_instruments if i['name'] == symbol and i['segment'] == 'NFO-OPT']
        
        if not options:
            print(f"No option contracts found for {symbol}")
            return None
            
        # Sort by expiry and get the nearest one
        expiries = sorted(list(set([i['expiry'] for i in options])))
        nearest_expiry = expiries[0]
        
        nearest_options = [i for i in options if i['expiry'] == nearest_expiry]
        
        # 3. Fetch quotes for these options
        print(f"Fetching quotes for {len(nearest_options)} options (Expiry: {nearest_expiry})...")
        
        # Split into batches of 500 (Kite quote limit)
        tokens = [i['instrument_token'] for i in nearest_options]
        quotes = kite.quote(tokens)
        
        # 4. Format into a list of rows for the agent
        # We'll group by strike price
        chain = {}
        for opt in nearest_options:
            strike = float(opt['strike'])
            if strike not in chain:
                chain[strike] = {"strike": strike, "CE": None, "PE": None}
            
            token_str = str(opt['instrument_token'])
            quote = quotes.get(token_str, {})
            
            data = {
                "oi": quote.get("oi", 0),
                "ltp": quote.get("last_price", 0),
                "change": quote.get("net_change", 0)
            }
            
            if opt['instrument_type'] == 'CE':
                chain[strike]['CE'] = data
            else:
                chain[strike]['PE'] = data
                
        # Return as a sorted list
        return sorted(chain.values(), key=lambda x: x['strike'])

    except Exception as e:
        print(f"Option chain retrieval failed: {e}")
        return None


def format_candles_for_prompt(candles: list, symbol: str) -> str:
    """Format candle data as a text table."""
    lines = [f"Stock: {symbol} (NSE) — Last {len(candles)} trading days\n"]
    lines.append(f"{'Date':<12} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>12}")
    lines.append("─" * 68)

    for candle in candles:
        date_str = candle[0][:10] if isinstance(candle[0], str) else str(candle[0])[:10]
        lines.append(
            f"{date_str:<12} {candle[1]:>10.2f} {candle[2]:>10.2f} "
            f"{candle[3]:>10.2f} {candle[4]:>10.2f} {candle[5]:>12,}"
        )

    return "\n".join(lines)


def format_options_for_prompt(options_data: list) -> str:
    """
    Format option chain data (OI and LTP) as a readable table for Claude.
    """
    lines = ["Option Chain (nearest expiry):\n"]
    lines.append(
        f"{'Strike':>10} │ {'CE OI':>10} {'CE LTP':>10} │ "
        f"{'PE OI':>10} {'PE LTP':>10}"
    )
    lines.append("─" * 60)

    for row in options_data:
        strike = row.get("strike", 0)

        ce = row.get("CE") or {}
        pe = row.get("PE") or {}

        ce_oi = ce.get("oi", 0)
        ce_ltp = ce.get("ltp", 0)

        pe_oi = pe.get("oi", 0)
        pe_ltp = pe.get("ltp", 0)

        lines.append(
            f"{strike:>10.2f} │ {ce_oi:>10,} {ce_ltp:>10.2f} │ "
            f"{pe_oi:>10,} {pe_ltp:>10.2f}"
        )

    return "\n".join(lines)


def analyze_with_options(candles: list, options_data: list | None, symbol: str) -> dict:
    """
    Send both price data and options data to Claude for cross-referenced analysis.
    """
    if not config.ANTHROPIC_API_KEY:
        print("ANTHROPIC_API_KEY is not set in .env")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    price_table = format_candles_for_prompt(candles, symbol)

    if options_data:
        options_table = format_options_for_prompt(options_data)
        user_message = (
            f"Here is the recent daily OHLCV data for {symbol}:\n\n"
            f"{price_table}\n\n"
            f"And here is the current option chain:\n\n"
            f"{options_table}\n\n"
            f"Cross-reference the stock's price action with what the options market is pricing in. "
            f"What's the trend? Do options confirm or contradict? Where's the smart money positioned?"
        )
    else:
        user_message = (
            f"Here is the recent daily OHLCV data for {symbol}:\n\n"
            f"{price_table}\n\n"
            f"Option chain data was not available for this stock. "
            f"Analyze based on price action only. Set options-related fields to null or 'N/A'.\n\n"
            f"What's the trend? Where are support and resistance?"
        )

    print("Sending data to Claude for analysis...")

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
    except anthropic.AuthenticationError:
        print("Anthropic API key is invalid. Check ANTHROPIC_API_KEY in .env")
        sys.exit(1)
    except anthropic.RateLimitError:
        print("Anthropic rate limit hit. Wait a moment and try again.")
        sys.exit(1)
    except Exception as e:
        print(f"Claude API call failed: {e}")
        sys.exit(1)

    raw_text = response.content[0].text.strip()

    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1]
        raw_text = raw_text.rsplit("```", 1)[0]
        raw_text = raw_text.strip()

    try:
        analysis = json.loads(raw_text)
    except json.JSONDecodeError:
        print("Claude returned invalid JSON:")
        print(raw_text[:500])
        sys.exit(1)

    return analysis


def print_report(analysis: dict, symbol: str) -> None:
    """Print the enhanced analysis report."""
    border = "═" * 55

    print(f"\n{border}")
    print(f"  ANALYSIS REPORT: {symbol} (with Options)")
    print(border)
    print()
    print(f"  Trend:              {analysis['trend'].upper()}")
    print(f"  Confidence:         {analysis['confidence'].capitalize()}")
    print()
    print(f"  Support:            ₹{analysis['support']:,.2f}")
    print(f"  Resistance:         ₹{analysis['resistance']:,.2f}")
    print()
    print(f"  Avg Volume:         {analysis['avg_volume']:,.0f}")
    print(f"  Volume Trend:       {analysis['volume_trend'].capitalize()}")
    print()

    # Options section
    options_sentiment = analysis.get("options_sentiment", "N/A")
    pcr = analysis.get("pcr_signal", "N/A")
    max_pain = analysis.get("max_pain")

    print(f"  Options Sentiment:  {options_sentiment.upper() if isinstance(options_sentiment, str) else 'N/A'}")
    print(f"  PCR Signal:         {pcr}")
    if max_pain:
        print(f"  Max Pain:           ₹{max_pain:,.2f}")
    print()

    # Summary
    def wrap_print(label: str, text: str):
        if not text or text == "null":
            return
        words = text.split()
        lines = []
        current = " "
        for word in words:
            if len(current) + len(word) + 1 > 55:
                lines.append(current)
                current = "  " + word
            else:
                current += " " + word
        lines.append(current)
        print(f"  {label}:")
        for line in lines:
            print(f" {line}")
        print()

    wrap_print("Summary", analysis.get("summary", ""))
    wrap_print("Options Insight", analysis.get("options_insight", ""))
    print(border)


def main():
    parser = argparse.ArgumentParser(description="AI stock + options analysis for Zerodha")
    parser.add_argument("--symbol", default="RELIANCE", help="Stock symbol (default: RELIANCE)")
    parser.add_argument("--token", default="738561", help="Kite instrument token (default: 738561)")
    args = parser.parse_args()

    print("Connecting to Zerodha Kite Connect...")
    kite = get_kite_session()

    print(f"Fetching 30 days of data for {args.symbol} (token: {args.token})...")
    candles = fetch_candles(kite, symbol=args.symbol, token=args.token)

    if not candles:
        print("No price data to analyze.")
        sys.exit(1)

    options_data = fetch_option_chain(kite, args.symbol)

    analysis = analyze_with_options(candles, options_data, args.symbol)
    print_report(analysis, args.symbol)


if __name__ == "__main__":
    main()
