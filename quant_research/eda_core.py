import pandas as pd
import numpy as np
import os
from typing import Dict, Any

def load_and_validate_labeled_data(path: str) -> pd.DataFrame:
    """
    Loads data/tradebook_labeled.csv and performs strict schema validation.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing input file: {path}")
    
    df = pd.read_csv(path)
    
    # Required columns for Phase 2
    required_cols = [
        'symbol', 'open_time', 'close_time', 'total_pnl', 'label_name',
        'open_iv', 'open_delta', 'open_theta', 'vix_at_open'
    ]
    
    # Check for missing columns
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        # Fallback check for slight naming variations
        remap = {
            'open_delta': 'delta',
            'open_theta': 'theta',
            'open_iv': 'iv',
            'vix_at_open': 'vix_close'
        }
        for target, alt in remap.items():
            if target in missing and alt in df.columns:
                df[target] = df[alt]
                missing.remove(target)
                
    if missing:
        raise ValueError(f"Labeled tradebook missing critical columns: {missing}")
    
    # Type conversion (Robustly handle aware strings)
    df['open_time'] = pd.to_datetime(df['open_time'], utc=True).dt.tz_convert('Asia/Kolkata')
    df['close_time'] = pd.to_datetime(df['close_time'], utc=True).dt.tz_convert('Asia/Kolkata')
    
    # Drop rows with NaN PnL (though Phase 1 shouldn't produce any)
    initial_len = len(df)
    df = df.dropna(subset=['total_pnl'])
    if len(df) < initial_len:
        print(f"Warning: Dropped {initial_len - len(df)} rows with null PnL.")

    return df

def calculate_performance_kpis(pnl_series: pd.Series) -> Dict[str, Any]:
    """
    Calculates core strategy KPIs from a series of trade PnLs.
    """
    if pnl_series.empty:
        return {}

    wins = pnl_series[pnl_series > 0]
    losses = pnl_series[pnl_series < 0]
    
    total_pnl = pnl_series.sum()
    win_rate = len(wins) / len(pnl_series) if len(pnl_series) > 0 else 0
    
    avg_win = wins.mean() if not wins.empty else 0
    avg_loss = losses.mean() if not losses.empty else 0
    
    # Profit Factor: Gross Profit / Gross Loss (absolute)
    gross_profit = wins.sum()
    gross_loss = abs(losses.sum())
    profit_factor = gross_profit / gross_loss if gross_loss != 0 else float('inf')
    
    # Sharpe (Trade-level approximation: Mean / StdDev)
    # Note: This is per-trade Sharpe, not annualized.
    std_pnl = pnl_series.std()
    sharpe = (pnl_series.mean() / std_pnl) if std_pnl != 0 else 0
    
    return {
        'total_trades': len(pnl_series),
        'total_pnl': total_pnl,
        'win_rate': win_rate,
        'avg_win': avg_win,
        'avg_loss': avg_loss,
        'profit_factor': profit_factor,
        'sharpe_ratio': sharpe,
        'max_win': pnl_series.max(),
        'max_loss': pnl_series.min(),
    }

def calculate_drawdown(pnl_series: pd.Series) -> pd.DataFrame:
    """
    Calculates cumulative equity and drawdown series.
    """
    equity = pnl_series.cumsum()
    peak = equity.cummax()
    drawdown = equity - peak
    
    return pd.DataFrame({
        'equity': equity,
        'peak': peak,
        'drawdown': drawdown
    })

def get_underlying_type(symbol: str) -> str:
    """Helper to extract market source from symbol."""
    if 'NIFTY' in symbol.upper():
        return 'NIFTY'
    if 'SENSEX' in symbol.upper():
        return 'SENSEX'
    return 'OTHER'
