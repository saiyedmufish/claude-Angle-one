"""
Fetches historical OHLCV candle data from AngelOne SmartAPI.

Usage:
    # Default (RELIANCE, 30 days daily)
    python fetch_data.py

    # Specify a stock
    python fetch_data.py --symbol INFY --token 1594
"""

import argparse
import sys
from datetime import datetime, timedelta
from typing import Optional

from connect_zerodha import get_kite_session


def fetch_candles(
    kite,
    symbol: str = "RELIANCE",
    token: str = "738561",  # Zerodha token for RELIANCE
    exchange: str = "NSE",
    interval: str = "day",
    days: int = 30,
) -> Optional[list]:
    """
    Fetch historical candle data for a stock from Zerodha Kite.

    Args:
        kite: Authenticated KiteConnect session
        symbol: Stock symbol (e.g., "RELIANCE")
        token: Kite instrument token (e.g., "738561")
        exchange: Exchange — "NSE" or "BSE"
        interval: Candle interval — "minute", "day", "3minute", "5minute", etc.
        days: Number of days of history to fetch

    Returns:
        List of candle data [timestamp, open, high, low, close, volume]
        or None if the request failed.
    """
    to_date = datetime.now()
    from_date = to_date - timedelta(days=days)

    print(f"Fetching {days} days of {interval} data for {symbol}...")

    try:
        # Kite returns a list of dictionaries
        data = kite.historical_data(
            instrument_token=int(token),
            from_date=from_date,
            to_date=to_date,
            interval=interval,
        )
    except Exception as e:
        print(f"Kite API call failed: {e}")
        return None

    if not data:
        print("No candle data returned. The instrument token might be wrong,")
        print("or the market might be closed for the requested period.")
        return None

    # Map Zerodha dict format back to list format for compatibility
    # Zerodha format: {'date': datetime, 'open': ..., 'high': ..., 'low': ..., 'close': ..., 'volume': ...}
    # Expected format: [timestamp_str, open, high, low, close, volume]
    formatted_candles = []
    for candle in data:
        formatted_candles.append([
            candle['date'].strftime("%Y-%m-%d %H:%M:%S"),
            candle['open'],
            candle['high'],
            candle['low'],
            candle['close'],
            candle['volume']
        ])

    return formatted_candles


def print_candles(candles: list, symbol: str) -> None:
    """Print candle data as a clean table."""
    header = f"{'Date':<12} {'Open':>10} {'High':>10} {'Low':>10} {'Close':>10} {'Volume':>12}"
    separator = "─" * len(header)

    print(f"\n{symbol} — Daily OHLCV ({len(candles)} candles)\n")
    print(header)
    print(separator)

    for candle in candles:
        # candle format: [timestamp, open, high, low, close, volume]
        ts = candle[0]
        # Parse the timestamp — SmartAPI returns "2025-01-15T00:00:00+05:30" format
        date_str = ts[:10] if isinstance(ts, str) else str(ts)[:10]
        open_p = candle[1]
        high_p = candle[2]
        low_p = candle[3]
        close_p = candle[4]
        volume = candle[5]

        print(
            f"{date_str:<12} {open_p:>10.2f} {high_p:>10.2f} "
            f"{low_p:>10.2f} {close_p:>10.2f} {volume:>12,}"
        )


def main():
    parser = argparse.ArgumentParser(description="Fetch stock candle data from Zerodha Kite")
    parser.add_argument("--symbol", default="RELIANCE", help="Stock symbol (default: RELIANCE)")
    parser.add_argument("--token", default="738561", help="Kite instrument token (default: 738561)")
    parser.add_argument("--days", type=int, default=30, help="Days of history (default: 30)")
    args = parser.parse_args()

    kite = get_kite_session()
    candles = fetch_candles(kite, symbol=args.symbol, token=args.token, days=args.days)

    if candles:
        print_candles(candles, args.symbol)
        print(f"\nFetched {len(candles)} candles.")
    else:
        print("Failed to fetch data.")
        sys.exit(1)


if __name__ == "__main__":
    main()
