# Forensic Audit Report: Quantitative EDA
Generated: 2026-02-20 20:29:13.480511

## Executive Summary
- **Total Strategy P&L**: ₹68,897.50
- **Profit Factor**: 1.13
- **Win Rate**: 62.6%

---

## 🚩 Danger Zones (Actionable Insights)

### 1. Temporal Slump
- **Observation**: Strategy exhibits negative expectancy during the following hours: **10:00, 13:00, 14:00**.
- **Action**: Consider pausing execution or tightening SL during these windows.

### 2. Instrumented Beta Leakage
- **Observation**: The following market instruments are net loss-making: **SENSEX**.
- **Action**: Review SENSEX execution slippage or discontinue until optimized.

### 3. VIX Regime Bias
- **Observation**: 99.7% of trades occurred in VIX < 15.
- **Warning**: Strategy edge is highly verified for 'Low Vol' regimes only. Performance during a Volatility expansion is strictly unknown.

---

## Technical Artifacts

### Phase 2 — Forensic EDA
- **Interactive Dashboard**: [eda_dashboard.html](file:///c:/financial-agent-india/data/eda_dashboard.html)
- **Research Log**: [research_log.md](file:///c:/financial-agent-india/quant_research/research_log.md)

### Phase 3 — Strategy Optimization
- **3C: Strategy Optimization Dashboard** (Equity curves + Delta sensitivity sweep): [phase3c_dashboard.html](file:///c:/financial-agent-india/data/phase3c_dashboard.html)
- **3E: Optimization Thesis Dashboard** (6-panel final comparison): [phase3e_dashboard.html](file:///c:/financial-agent-india/data/phase3e_dashboard.html)
- **3E: Optimization Thesis Report** (full written findings): [optimized_report.md](file:///c:/financial-agent-india/data/optimized_report.md)
