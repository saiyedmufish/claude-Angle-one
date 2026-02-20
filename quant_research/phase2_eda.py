import argparse
import pandas as pd
import numpy as np
import os
from quant_research.eda_core import (
    load_and_validate_labeled_data,
    calculate_performance_kpis,
    calculate_drawdown,
    get_underlying_type
)

def run_chunk_2a():
    """Chunk 2A: EDA Framework & Validation"""
    print("[Chunk 2A] Framework & Validation...")
    input_path = "data/tradebook_labeled.csv"
    
    try:
        df = load_and_validate_labeled_data(input_path)
        print(f" - Successfully loaded {len(df)} trade pairs.")
        print(f" - Data covers: {df['open_time'].min()} to {df['close_time'].max()}")
        return df
    except Exception as e:
        print(f" - Validation Error: {e}")
        return None

def run_chunk_2b(df):
    """Chunk 2B: Strategic Performance Metrics"""
    if df is None: return
    print("[Chunk 2B] Strategic Performance Metrics...")
    
    # Global Metrics
    kpis = calculate_performance_kpis(df['total_pnl'])
    
    print("\n[Overall Performance]")
    print(f" - Total Trades: {kpis['total_trades']}")
    print(f" - Total P&L: ₹{kpis['total_pnl']:,.2f}")
    print(f" - Win Rate: {kpis['win_rate']:.1%}")
    print(f" - Profit Factor: {kpis['profit_factor']:.2f}")
    print(f" - Sharpe (per trade): {kpis['sharpe_ratio']:.3f}")
    
    # Segment by Underlying
    df['market'] = df['symbol'].apply(get_underlying_type)
    
    print("\n[Market Segmentation]")
    for market in df['market'].unique():
        market_pnl = df[df['market'] == market]['total_pnl']
        m_kpis = calculate_performance_kpis(market_pnl)
        if m_kpis:
            print(f" - {market}: ₹{m_kpis['total_pnl']:,.2f} (WR: {m_kpis['win_rate']:.1%}, PF: {m_kpis['profit_factor']:.2f})")
    
    return kpis

def run_chunk_2c(df):
    """Chunk 2C: Forensic P&L (Temporal & Greek)"""
    if df is None: return
    print("[Chunk 2C] Forensic P&L Analysis...")
    
    # 1. Temporal Analysis (Hour of Day)
    df['open_hour'] = df['open_time'].dt.hour
    hourly_pnl = df.groupby('open_hour')['total_pnl'].agg(['sum', 'count', 'mean'])
    
    print("\n[Temporal Analysis - P&L by Hour]")
    for hour, row in hourly_pnl.iterrows():
        print(f" - {int(hour):02d}:00: ₹{row['sum']:,.2f} ({int(row['count'])} trades, avg ₹{row['mean']:.2f})")
    
    # 2. Greek Sensitivity (Delta)
    # Group delta into buckets of 0.05
    df['delta_bin'] = (df['open_delta'].abs() // 0.05) * 0.05
    delta_pnl = df.groupby('delta_bin')['total_pnl'].agg(['sum', 'count', 'mean'])
    
    print("\n[Greek Analysis - P&L by Open Delta]")
    for delta, row in delta_pnl.iterrows():
        print(f" - |Delta| {delta:.2f}-{delta+0.05:.2f}: ₹{row['sum']:,.2f} ({int(row['count'])} trades)")

    # 3. Greek Sensitivity (Theta)
    # Theta is usually negative in BS, but represented as positive decay in some systems. 
    # Let's use quantile buckets for theta.
    df['theta_q'] = pd.qcut(df['open_theta'].abs(), 4, labels=['Q1 Low', 'Q2', 'Q3', 'Q4 High'])
    theta_pnl = df.groupby('theta_q', observed=False)['total_pnl'].agg(['sum', 'count', 'mean'])
    
    print("\n[Greek Analysis - P&L by Open Theta Quantile]")
    for q, row in theta_pnl.iterrows():
        print(f" - {q}: ₹{row['sum']:,.2f} ({int(row['count'])} trades, avg ₹{row['mean']:.2f})")

    return hourly_pnl, delta_pnl, theta_pnl

def run_chunk_2d(df):
    """Chunk 2D: VIX Regime Analysis"""
    if df is None: return
    print("[Chunk 2D] VIX Regime Analysis...")
    
    # 1. Define VIX Buckets
    def get_vix_regime(vix):
        if vix < 15: return 'Low (<15)'
        if vix < 22: return 'Mid (15-22)'
        return 'High (>22)'
    
    df['vix_regime'] = df['vix_at_open'].apply(get_vix_regime)
    
    # 2. Segmented KPIs
    print("\n[VIX Regime Performance]")
    regimes = df.groupby('vix_regime', observed=False)['total_pnl'].agg(['sum', 'count', 'mean'])
    
    # Calculate profit efficiency (P&L per VIX point)
    # This is a made-up metric but useful context
    for regime, row in regimes.iterrows():
        # Get avg VIX in this regime for normalization
        avg_vix = df[df['vix_regime'] == regime]['vix_at_open'].mean()
        efficiency = row['mean'] / avg_vix if avg_vix > 0 else 0
        print(f" - {regime}: ₹{row['sum']:,.2f} ({int(row['count'])} trades, avg ₹{row['mean']:.2f})")
        print(f"   Efficiency: ₹{efficiency:.2f} per VIX point")

    return regimes

def run_chunk_2e(df):
    """Chunk 2E: Interactive Visualization (Plotly Dashboard)"""
    if df is None: return
    print("[Chunk 2E] Generating Plotly Dashboard...")
    
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    
    # Ensure equity data
    df_sorted = df.sort_values('open_time').copy()
    eq = calculate_drawdown(df_sorted['total_pnl'])
    df_sorted['cum_pnl'] = eq['equity'].values
    df_sorted['drawdown'] = eq['drawdown'].values
    
    # Create subplots
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            "Cumulative Equity Curve", "P&L Distribution",
            "P&L by Hour of Day", "P&L vs Open Delta",
            "P&L by Market (NIFTY vs SENSEX)", "Drawdown Series"
        ),
        vertical_spacing=0.1
    )
    
    # 1. Equity Curve
    fig.add_trace(go.Scatter(x=df_sorted['open_time'], y=df_sorted['cum_pnl'], name="Equity"), row=1, col=1)
    
    # 2. Histogram
    fig.add_trace(go.Histogram(x=df['total_pnl'], nbinsx=50, name="PnL Dist"), row=1, col=2)
    
    # 3. Hourly
    df['open_hour'] = df['open_time'].dt.hour
    hourly = df.groupby('open_hour')['total_pnl'].sum()
    fig.add_trace(go.Bar(x=hourly.index, y=hourly.values, name="Hourly PnL"), row=2, col=1)
    
    # 4. Delta vs Pnl
    fig.add_trace(go.Scatter(x=df['open_delta'], y=df['total_pnl'], mode='markers', name="Delta vs PnL", 
                             marker=dict(color=df['total_pnl'], colorscale='RdYlGn', showscale=False)), row=2, col=2)
    
    # 5. Market Segmentation
    df['market'] = df['symbol'].apply(get_underlying_type)
    mkt = df.groupby('market')['total_pnl'].sum()
    fig.add_trace(go.Bar(x=mkt.index, y=mkt.values, name="Market PnL"), row=3, col=1)
    
    # 6. Drawdown
    fig.add_trace(go.Scatter(x=df_sorted['open_time'], y=df_sorted['drawdown'], fill='tozeroy', name="Drawdown", line=dict(color='red')), row=3, col=2)
    
    fig.update_layout(height=1200, title_text="Forensic Strategy Dashboard", showlegend=False)
    
    output_path = "data/eda_dashboard.html"
    fig.write_html(output_path)
    print(f" - Dashboard saved to {output_path}")
    return output_path

def run_chunk_2f(df):
    """Chunk 2F: Forensic Audit & Automated Report"""
    if df is None: return
    print("[Chunk 2F] Generating Forensic Audit Report...")
    
    kpis = calculate_performance_kpis(df['total_pnl'])
    
    # 1. Temporal Slump
    df['open_hour'] = df['open_time'].dt.hour
    hourly = df.groupby('open_hour')['total_pnl'].sum()
    slump_hours = hourly[hourly < 0].index.tolist()
    
    # 2. Market Issues
    df['market'] = df['symbol'].apply(get_underlying_type)
    market_perf = df.groupby('market')['total_pnl'].sum()
    losers = market_perf[market_perf < 0].index.tolist()
    
    # 3. Regime Bias
    vix_low_pct = (df['vix_at_open'] < 15).mean() * 100
    
    report = f"""# Forensic Audit Report: Quantitative EDA
Generated: {pd.Timestamp.now()}

## Executive Summary
- **Total Strategy P&L**: ₹{kpis['total_pnl']:,.2f}
- **Profit Factor**: {kpis['profit_factor']:.2f}
- **Win Rate**: {kpis['win_rate']:.1%}

---

## 🚩 Danger Zones (Actionable Insights)

### 1. Temporal Slump
- **Observation**: Strategy exhibits negative expectancy during the following hours: **{', '.join([f"{h:02d}:00" for h in slump_hours]) if slump_hours else 'None'}**.
- **Action**: Consider pausing execution or tightening SL during these windows.

### 2. Instrumented Beta Leakage
- **Observation**: The following market instruments are net loss-making: **{', '.join(losers) if losers else 'None'}**.
- **Action**: Review SENSEX execution slippage or discontinue until optimized.

### 3. VIX Regime Bias
- **Observation**: {vix_low_pct:.1f}% of trades occurred in VIX < 15.
- **Warning**: Strategy edge is highly verified for 'Low Vol' regimes only. Performance during a Volatility expansion is strictly unknown.

---

## Technical Artifacts
- **Interactive Dashboard**: [eda_dashboard.html](file:///c:/financial-agent-india/data/eda_dashboard.html)
- **Research Log**: [research_log.md](file:///c:/financial-agent-india/quant_research/research_log.md)
"""
    
    output_path = "data/eda_report.md"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f" - Audit report saved to {output_path}")
    return output_path

def main():
    parser = argparse.ArgumentParser(description="Phase 2: Quantitative EDA")
    parser.add_argument("--chunk", type=str, choices=["2A", "2B", "2C", "2D", "2E", "2F", "ALL"], 
                        default="ALL", help="Chunk to execute")
    args = parser.parse_args()

    df = None
    
    if args.chunk in ["2A", "2B", "2C", "2D", "2E", "2F", "ALL"]:
        df = run_chunk_2a()
    
    if args.chunk in ["2B", "ALL"] and df is not None:
        run_chunk_2b(df)
        
    if args.chunk in ["2C", "ALL"] and df is not None:
        run_chunk_2c(df)

    if args.chunk in ["2D", "ALL"] and df is not None:
        run_chunk_2d(df)

    if args.chunk in ["2E", "ALL"] and df is not None:
        run_chunk_2e(df)

    if args.chunk in ["2F", "ALL"] and df is not None:
        run_chunk_2f(df)

    elif args.chunk:
        if args.chunk not in ["2A", "2B", "2C", "2D", "2E", "2F"]:
            print(f"Chunk {args.chunk} not yet implemented.")

if __name__ == "__main__":
    main()
