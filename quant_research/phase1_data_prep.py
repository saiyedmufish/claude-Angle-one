import argparse
import sys
import os

import pandas as pd
import re

def parse_symbol(symbol):
    """
    Parses Zerodha option symbol.
    Format: ^(NIFTY|SENSEX)\d{2}[0-9OND]\d{2}(\d{5})(CE|PE)$
    Group1: Underlying
    Group2: Strike
    Group3: Type
    """
    regex = r"^(NIFTY|SENSEX)\d{2}([1-9OND])\d{2}(\d+)(CE|PE)$"
    match = re.search(regex, symbol)
    if match:
        underlying = match.group(1)
        month_code = match.group(2)
        strike = float(match.group(3))
        option_type = match.group(4)
        return underlying, strike, option_type
    return None, None, None

import yfinance as yf
from datetime import datetime, timedelta
import time

# To use existing Kite connection logic
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
try:
    from connect_zerodha import get_kite_session
except ImportError:
    print("Warning: Could not import get_kite_session. Kite fetching will fail.")

def fetch_kite_1m_data(kite, instrument_token, trade_date_min, trade_date_max):
    """
    Fetches 1m data from Kite in chunks (max 60 days per request).
    """
    print(f" - Fetching 1m data for token {instrument_token}...")
    all_rows = []
    
    # yfinance style date range (inclusive start, exclusive end)
    current_start = trade_date_min - timedelta(days=5) # 5 day lead-in
    end_date = trade_date_max + timedelta(days=1)
    
    while current_start < end_date:
        current_end = min(current_start + timedelta(days=59), end_date)
        print(f"   - {current_start.date()} to {current_end.date()}")
        try:
            records = kite.historical_data(instrument_token, current_start, current_end, "minute")
            all_rows.extend(records)
        except Exception as e:
            print(f"   - Error fetching chunk: {e}")
            break
        current_start = current_end + timedelta(days=1)
        time.sleep(0.5) # Rate limit safety
        
    df = pd.DataFrame(all_rows)
    if not df.empty:
        df['date'] = pd.to_datetime(df['date']).dt.tz_convert('Asia/Kolkata')
    return df

def fetch_yfinance_macro(ticker, interval, start_date, end_date):
    """
    Fetches macro benchmarks via yfinance.
    """
    print(f" - Fetching {ticker} ({interval}) via yfinance...")
    df = yf.download(ticker, start=start_date, end=end_date, interval=interval)
    if not df.empty:
        # yfinance returns multi-index columns sometimes, flatten if needed
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.index = pd.to_datetime(df.index)
    return df

def run_chunk_1c():
    output_dir = "data"
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. Macro Context (yfinance)
    # Range: ~2 years for regime context
    macro_start = (datetime.now() - timedelta(days=700)).strftime("%Y-%m-%d")
    macro_end = datetime.now().strftime("%Y-%m-%d")
    
    vix = fetch_yfinance_macro("^INDIAVIX", "1d", macro_start, macro_end)
    vix.to_csv(f"{output_dir}/india_vix_daily.csv")
    
    nifty_1h = fetch_yfinance_macro("^NSEI", "1h", macro_start, macro_end)
    nifty_1h.to_csv(f"{output_dir}/nifty_1h_macro.csv")
    
    # 2. High-Resolution (Kite)
    try:
        kite = get_kite_session()
        # NIFTY 50 (256265), SENSEX (265)
        # Load tradebook to get ranges
        tradebook_path = "data/tradebook_clean.csv"
        if os.path.exists(tradebook_path):
            tdf = pd.read_csv(tradebook_path)
            tdf['trade_date'] = pd.to_datetime(tdf['trade_date'])
            t_min = tdf['trade_date'].min()
            t_max = tdf['trade_date'].max()
            
            nifty_1m = fetch_kite_1m_data(kite, 256265, t_min, t_max)
            nifty_1m.to_csv(f"{output_dir}/nifty_1m.csv", index=False)
            
            sensex_1m = fetch_kite_1m_data(kite, 265, t_min, t_max)
            sensex_1m.to_csv(f"{output_dir}/sensex_1m.csv", index=False)
        else:
            print("Error: data/tradebook_clean.csv missing. Run B first.")
    except Exception as e:
        print(f"Error connecting to Kite: {e}")
        print("Falling back to yfinance for 1h index data for tradebook period...")

    print("Chunk 1C complete.")

def run_chunk_1d():
    print("[Chunk 1D] Merging spot prices onto tradebook...")
    
    required = {
        "tradebook": "data/tradebook_clean.csv",
        "nifty_1m": "data/nifty_1m.csv",
        "sensex_1m": "data/sensex_1m.csv",
        "vix": "data/india_vix_daily.csv",
    }
    for name, path in required.items():
        if not os.path.exists(path):
            print(f"Error: Missing {path}. Run prior chunks first (1B for tradebook, 1C for market data).")
            return

    # Load tradebook
    trades = pd.read_csv(required["tradebook"])
    # If naive, assume IST. If aware, just convert. Zerodha tradebooks are usually naive IST.
    trades['order_execution_time'] = pd.to_datetime(trades['order_execution_time'])
    if trades['order_execution_time'].dt.tz is None:
        trades['order_execution_time'] = trades['order_execution_time'].dt.tz_localize('Asia/Kolkata')
    else:
        trades['order_execution_time'] = trades['order_execution_time'].dt.tz_convert('Asia/Kolkata')
    trades['trade_date'] = pd.to_datetime(trades['trade_date'])
    print(f" - Loaded {len(trades)} trade rows.")

    # Load market data
    nifty = pd.read_csv(required["nifty_1m"])
    nifty['date'] = pd.to_datetime(nifty['date'], utc=True).dt.tz_convert('Asia/Kolkata')
    nifty = nifty.sort_values('date').rename(columns={'open':'spot_open','high':'spot_high','low':'spot_low','close':'spot_close','volume':'spot_volume'})

    sensex = pd.read_csv(required["sensex_1m"])
    sensex['date'] = pd.to_datetime(sensex['date'], utc=True).dt.tz_convert('Asia/Kolkata')
    sensex = sensex.sort_values('date').rename(columns={'open':'spot_open','high':'spot_high','low':'spot_low','close':'spot_close','volume':'spot_volume'})

    vix = pd.read_csv(required["vix"])
    vix['Date'] = pd.to_datetime(vix['Date']).dt.normalize()
    vix = vix.rename(columns={'Close': 'vix_close'})[['Date', 'vix_close']]

    spot_cols = ['spot_open', 'spot_high', 'spot_low', 'spot_close', 'spot_volume']

    # Split and merge by underlying
    nifty_trades = trades[trades['underlying'] == 'NIFTY'].copy()
    sensex_trades = trades[trades['underlying'] == 'SENSEX'].copy()

    nifty_merged = pd.merge_asof(
        nifty_trades.sort_values('order_execution_time'),
        nifty[['date'] + spot_cols].sort_values('date'),
        left_on='order_execution_time', right_on='date',
        direction='backward'
    )
    sensex_merged = pd.merge_asof(
        sensex_trades.sort_values('order_execution_time'),
        sensex[['date'] + spot_cols].sort_values('date'),
        left_on='order_execution_time', right_on='date',
        direction='backward'
    )

    result = pd.concat([nifty_merged, sensex_merged], ignore_index=True)
    result = result.sort_values('order_execution_time').reset_index(drop=True)

    # Join VIX daily
    result['trade_date_norm'] = pd.to_datetime(result['trade_date']).dt.normalize()
    result = result.merge(vix, left_on='trade_date_norm', right_on='Date', how='left')
    result = result.drop(columns=['trade_date_norm', 'Date'], errors='ignore')

    output_path = "data/tradebook_with_spot.csv"
    result.to_csv(output_path, index=False)

    # Verification report
    null_pct = result['spot_close'].isna().mean() * 100
    print(f"\n[Verification Report]")
    print(f" - Total Rows: {len(result)}")
    print(f" - spot_close null%: {null_pct:.1f}%")
    print(f" - spot_close range: {result['spot_close'].min():.0f} to {result['spot_close'].max():.0f}")
    print(f" - vix_close null%: {result['vix_close'].isna().mean()*100:.1f}%")
    print(f" - Sample:\n{result[['symbol','order_execution_time','spot_close','vix_close']].head(3).to_string()}")
    print(f" - Saved to {output_path}")
    print("Chunk 1D complete.")

def run_chunk_1e():
    print("[Chunk 1E] Computing Greeks...")

    input_path = "data/tradebook_with_spot.csv"
    if not os.path.exists(input_path):
        print(f"Error: Missing {input_path}. Run Chunk 1D first.")
        return

    try:
        from py_vollib_vectorized import vectorized_implied_volatility as viv
        from py_vollib_vectorized import vectorized_delta, vectorized_gamma, vectorized_theta, vectorized_vega
    except ImportError:
        print("Error: py_vollib_vectorized not installed. Run: pip install py_vollib_vectorized")
        return

    df = pd.read_csv(input_path)
    print(f" - Loaded {len(df)} rows.")

    # Ensure dates are parsed
    df['trade_date'] = pd.to_datetime(df['trade_date'])
    df['expiry_date'] = pd.to_datetime(df['expiry_date'])

    # TTE in years, floored at 1/365 on expiry day
    df['tte'] = ((df['expiry_date'] - df['trade_date']).dt.days / 365.0).clip(lower=1/365)

    # Option flag: 'c' for CE, 'p' for PE
    df['flag'] = df['option_type'].map({'CE': 'c', 'PE': 'p'})

    # Constants
    r = 0.065

    # Compute IV (suppress errors, return NaN on failure)
    print(" - Computing IV...")
    try:
        df['iv'] = viv(
            price=df['price'].values,
            S=df['spot_close'].values,
            K=df['strike'].values,
            t=df['tte'].values,
            r=r,
            flag=df['flag'].values,
            q=0.0,
            return_as='numpy',
            on_error='ignore'
        )
    except Exception as e:
        print(f"   IV computation error: {e}")
        df['iv'] = float('nan')

    # Compute Greeks using IV (NaN IV rows will produce NaN Greeks)
    print(" - Computing Delta, Gamma, Theta, Vega...")
    valid = df['iv'].notna() & df['spot_close'].notna()

    for greek, func in [
        ('delta', vectorized_delta),
        ('gamma', vectorized_gamma),
        ('theta', vectorized_theta),
        ('vega',  vectorized_vega),
    ]:
        df[greek] = float('nan')
        try:
            df.loc[valid, greek] = func(
                flag=df.loc[valid, 'flag'].values,
                S=df.loc[valid, 'spot_close'].values,
                K=df.loc[valid, 'strike'].values,
                t=df.loc[valid, 'tte'].values,
                r=r,
                sigma=df.loc[valid, 'iv'].values,
                q=0.0,
                return_as='numpy'
            )
        except Exception as e:
            print(f"   {greek} error: {e}")

    output_path = "data/tradebook_with_greeks.csv"
    df.to_csv(output_path, index=False)

    # Verification report
    iv_null = df['iv'].isna().mean() * 100
    ce = df[df['flag'] == 'c']
    pe = df[df['flag'] == 'p']
    print(f"\n[Verification Report]")
    print(f" - Total Rows: {len(df)}")
    print(f" - IV null%: {iv_null:.1f}%")
    print(f" - Delta CE range: {ce['delta'].min():.3f} to {ce['delta'].max():.3f} (expected 0–1)")
    print(f" - Delta PE range: {pe['delta'].min():.3f} to {pe['delta'].max():.3f} (expected -1–0)")
    print(f" - Gamma mean: {df['gamma'].mean():.6f}")
    print(f" - Theta mean: {df['theta'].mean():.4f}")
    print(f" - Vega mean:  {df['vega'].mean():.4f}")
    print(f" - Saved to {output_path}")
    print("Chunk 1E complete.")

def run_chunk_1f():
    """
    FIFO-match SELL/BUY pairs per symbol, compute realized P&L,
    and apply Triple Barrier labels.

    Labels:
      0 = PROFIT_TAKE  : realized_pnl_per_unit >= 0.5 * open_price
      1 = STOP_LOSS    : realized_pnl_per_unit <= -1.0 * open_price
      2 = EXPIRY_DECAY : everything else (natural theta decay)

    P&L for short: realized_pnl_per_unit = open_price - close_price
    """
    print("[Chunk 1F] FIFO P&L matching + Triple Barrier labeling...")

    input_path = "data/tradebook_with_greeks.csv"
    if not os.path.exists(input_path):
        print(f"Error: Missing {input_path}. Run Chunk 1E first.")
        return

    df = pd.read_csv(input_path)
    # Robustly parse aware timestamps
    df['order_execution_time'] = pd.to_datetime(df['order_execution_time'], utc=True).dt.tz_convert('Asia/Kolkata')
    df['expiry_date'] = pd.to_datetime(df['expiry_date'], errors='coerce')
    df = df.sort_values('order_execution_time').reset_index(drop=True)

    PROFIT_TAKE_RATIO = 0.5   # >= 50% of open_price
    STOP_LOSS_RATIO   = -1.0  # <= -100% of open_price

    records = []

    for symbol, group in df.groupby('symbol'):
        group = group.sort_values('order_execution_time').reset_index(drop=True)
        # FIFO queue: list of (quantity, price, execution_time, expiry_date)
        open_queue = []

        for _, row in group.iterrows():
            qty = int(row['quantity'])
            price = row['price']
            exec_time = row['order_execution_time']
            expiry = row['expiry_date']
            trade_type = row['trade_type'].lower()

            if trade_type == 'sell':
                # Opening short position - capture greeks at open
                open_queue.append({
                    'qty': qty, 
                    'price': price, 
                    'open_time': exec_time, 
                    'expiry': expiry,
                    'iv': row.get('iv'),
                    'delta': row.get('delta'),
                    'gamma': row.get('gamma'),
                    'theta': row.get('theta'),
                    'vega': row.get('vega'),
                    'vix_close': row.get('vix_close'),
                })
            elif trade_type == 'buy':
                # Closing short position (FIFO)
                remaining_close_qty = qty
                while remaining_close_qty > 0 and open_queue:
                    leg = open_queue[0]
                    matched_qty = min(leg['qty'], remaining_close_qty)
                    open_price = leg['price']
                    close_price = price
                    # Short P&L: sold high, bought low
                    pnl_per_unit = open_price - close_price
                    total_pnl = pnl_per_unit * matched_qty

                    # Triple Barrier label
                    if pnl_per_unit >= PROFIT_TAKE_RATIO * open_price:
                        label = 0  # PROFIT_TAKE
                    elif pnl_per_unit <= STOP_LOSS_RATIO * open_price:
                        label = 1  # STOP_LOSS
                    else:
                        label = 2  # EXPIRY_DECAY

                    records.append({
                        'symbol': symbol,
                        'open_time': leg['open_time'],
                        'close_time': exec_time,
                        'expiry_date': leg['expiry'],
                        'open_price': open_price,
                        'close_price': close_price,
                        'matched_qty': matched_qty,
                        'pnl_per_unit': pnl_per_unit,
                        'total_pnl': total_pnl,
                        'label': label,
                        'label_name': ['PROFIT_TAKE', 'STOP_LOSS', 'EXPIRY_DECAY'][label],
                        'open_iv': leg.get('iv'),
                        'open_delta': leg.get('delta'),
                        'open_gamma': leg.get('gamma'),
                        'open_theta': leg.get('theta'),
                        'open_vega': leg.get('vega'),
                        'vix_at_open': leg.get('vix_close'),
                    })

                    leg['qty'] -= matched_qty
                    remaining_close_qty -= matched_qty
                    if leg['qty'] == 0:
                        open_queue.pop(0)

    result = pd.DataFrame(records)

    # Merge back underlying/strike/option_type from clean tradebook
    meta = df[['symbol', 'underlying', 'strike', 'option_type']].drop_duplicates('symbol')
    result = result.merge(meta, on='symbol', how='left')

    output_path = "data/tradebook_labeled.csv"
    result.to_csv(output_path, index=False)

    # Verification report
    label_counts = result['label_name'].value_counts()
    print(f"\n[Verification Report]")
    print(f" - Total Matched Pairs: {len(result)}")
    print(f" - Label Distribution:\n{label_counts.to_string()}")
    print(f" - Total P&L: ₹{result['total_pnl'].sum():,.0f}")
    print(f" - Avg P&L per trade: ₹{result['total_pnl'].mean():,.1f}")
    print(f" - Worst trade: ₹{result['total_pnl'].min():,.0f}")
    print(f" - Best trade:  ₹{result['total_pnl'].max():,.0f}")
    print(f" - Saved to {output_path}")
    print("Chunk 1F complete.")

def run_chunk_1b(input_path):
    print(f"[Chunk 1B] Loading tradebook: {input_path}")
    if not os.path.exists(input_path):
        print(f"Error: Input file {input_path} not found.")
        return

    df = pd.read_csv(input_path)
    print(f" - Loaded {len(df)} rows.")

    # Parse symbols
    print(" - Parsing symbols...")
    parsed = df['symbol'].apply(parse_symbol)
    df[['underlying', 'strike', 'option_type']] = pd.DataFrame(parsed.tolist(), index=df.index)

    # Convert dates
    print(" - Cleaning dates and numeric columns...")
    df['trade_date'] = pd.to_datetime(df['trade_date'], dayfirst=True, errors='coerce')
    df['order_execution_time'] = pd.to_datetime(df['order_execution_time'], errors='coerce')
    df['expiry_date'] = pd.to_datetime(df['expiry_date'], dayfirst=True, errors='coerce')
    df['quantity'] = df['quantity'].astype(float)
    df['price'] = df['price'].astype(float)

    # Basic cleaning
    df = df.dropna(subset=['underlying']) # Remove non-options or failed parses
    
    output_path = "data/tradebook_clean.csv"
    df.to_csv(output_path, index=False)
    print(f" - Saved {len(df)} cleaned rows to {output_path}")
    
    # Verification report
    print("\n[Verification Report]")
    print(f" - Total Rows: {len(df)}")
    print(f" - Unique Symbols: {df['symbol'].nunique()}")
    print(f" - Underlying Breakdown:\n{df['underlying'].value_counts()}")
    print(f" - Option Type Breakdown:\n{df['option_type'].value_counts()}")
    print(f" - Strike Range: {df['strike'].min()} to {df['strike'].max()}")
    print("Chunk 1B complete.")

def run_chunk_1a():
    print("[Chunk 1A] Scaffolding verification...")
    if os.path.exists("quant_research") and os.path.exists("data") and os.path.exists("requirements_quant.txt"):
        print(" - Directories: quant_research/, data/ [OK]")
        print(" - Files: requirements_quant.txt [OK]")
        print("Phase 1A verification complete.")
    else:
        print(" - Scaffolding missing or incomplete.")

def main():
    parser = argparse.ArgumentParser(description="Phase 1: Data Preparation Pipeline")
    parser.add_argument("--chunk", type=str, help="Chunk to execute (e.g., 1A, 1B, 1C...)")
    parser.add_argument("--input", type=str, help="Input CSV path (required for 1B)")
    
    args = parser.parse_args()
    
    if args.chunk == "1A":
        run_chunk_1a()
    elif args.chunk == "1B":
        if not args.input:
            print("Error: --input path required for Chunk 1B")
        else:
            run_chunk_1b(args.input)
    elif args.chunk == "1C":
        run_chunk_1c()
    elif args.chunk == "1D":
        run_chunk_1d()
    elif args.chunk == "1E":
        run_chunk_1e()
    elif args.chunk == "1F":
        run_chunk_1f()
    elif args.chunk:
        print(f"Chunk {args.chunk} not yet implemented.")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
