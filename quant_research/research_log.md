# Quant Research Log: Phase 2 (Forensic P&L)

This document serves as a "Lab Notebook" to record forensic observations and hypotheses during the Quantitative EDA phase.

---

## Observation 2: Timezone Forensic (Chunk 2C)
**Date**: 2026-02-20
**Finding**: Discovered a 5.5-hour shift in the labeled dataset due to naive IST timestamps being misinterpreted as UTC during re-parsing. 
**Impact**: Hourly analysis was showing trades in the evening (H17-H20).
**Fix**: Implemented `utc=True` -> `tz_convert('Asia/Kolkata')` robust parsing. Verified alignment with NSE market hours (09:15-15:30).

---

## Observation 3: Temporal "Micro-Regimes" (Chunk 2C)
**Finding**: P&L is highly concentrated in specific execution windows.

| Hour (IST) | Total P&L | Trade Count | Avg P&L |
|------------|-----------|-------------|---------|
| **09:00**  | **₹24,942**| 309 | ₹80.7 |
| **14:00**  | **₹21,061**| 16  | ₹1,316 |
| 11:00      | ₹-1,515 | 48  | ₹-31.5 |

**Analysis**: 
- **Morning Momentum**: High volume (309 trades) and steady gains at open.
- **European Session (14:15)**: Extremely high efficiency (₹1,316/trade). This correlates with increased volatility/theta decay as European markets open.
- **Mid-day Slump**: Negative expectancy between 11:00 AM and 12:00 PM.

---

## Observation 4: Greek Sensitivity (Chunk 2C)
**Finding**: Market-neutral execution (|Delta| < 0.05) is surprisingly loss-making (Total ₹-17,072).
**Hypothesis**: "Too neutral" straddles might be getting crushed by Gamma during chop, whereas trades with a slight directional bias (0.05-0.15 Delta) are capturing trend/theta better.

---

## Observation 5: VIX Regime Concentration (Chunk 2D)
**Date**: 2026-02-20
**Finding**: Strategy sample is 99+% concentrated in a Low VIX environment.

| VIX Regime | Total P&L | Trade Count | Avg P&L |
|------------|-----------|-------------|---------|
| **Low (<15)**| **₹66,307** | 584 | ₹113.5 |
| Mid (15-22) | ₹2,590 | 2 | ₹1,295 |
| High (>22) | ₹0 | 0 | - |

**Analysis**:
- **Regime Homogeneity**: The 70-day window was extremely calm. The "91% win rate" observed in Chunk 2B may be a function of the regime, not the strategy's inherent edge across all market states.
- **Risk Warning**: We lack data on how the strategy handles "VIX spikes" or sustained High VIX environments. Future backtesting should explicitly target 2020 or 2022 high-VIX periods.
**Date**: 2026-02-20
**Finding**: Large performance gap between NIFTY and SENSEX.

| Metric | NIFTY | SENSEX |
|--------|-------|--------|
| Win Rate | 92.6% | 57.6% |
| Profit Factor | 1.30 | 0.96 |

**Hypothesis**: The SENSEX instrument likely has higher slippage or wider bid-ask spreads in the tradebook period, or the volatility regime of SENSEX during these 70 days was less favorable for short-vol straddles compared to NIFTY.
**Action**: Investigate SENSEX execution times vs VIX in Chunk 2D.

---

## Hypotheses for Chunk 2C (Temporal & Greeks)
1. **The "Lunch Dip"**: Hypothesis that rolls between 12:00 PM and 1:30 PM exhibit higher decay efficiency due to lower market noise.
2. **Delta Sensitivity**: Hypothesis that losses are concentrated in trades whose `open_delta` was > 0.15 (directional bias).
3. **Theta/IV Ratio**: Hypothesis that trades with high `open_theta` but low `open_iv` (relative to VIX) have poor risk-adjusted returns.
