# Project Context: Financial Agent for Indian Markets (Zerodha Migration)

This document provides a summary of the codebase and the work completed during the migration from AngelOne SmartAPI to Zerodha Kite Connect.

---

## 1. Project Overview
An AI-powered financial analysis agent for Indian equities. It uses **Zerodha Kite Connect** for market data/execution and **Anthropic's Claude Sonnet** (via the Anthropic SDK) for generating technical and options-based analysis reports.

---

## 2. Current Architecture (Post-Migration)

### Core Modules:
- **`config.py`**: Loads environment variables from `.env`. Validates presence of `ZERODHA_API_KEY`, `ZERODHA_API_SECRET`, `ZERODHA_ACCESS_TOKEN`, and `ANTHROPIC_API_KEY`.
- **`connect_zerodha.py`**:
    - Replaces the old AngelOne connection logic.
    - Provides `get_kite_session()` for authenticated access.
    - Includes a CLI helper to handle the daily manual `request_token` to `access_token` exchange.
    - **Note**: Access tokens expire daily — run `python connect_zerodha.py` each day to refresh.
- **`fetch_data.py`**:
    - Fetches daily OHLCV historical candle data using `kite.historical_data()`.
    - Maps Zerodha's dictionary-based response to a standard list-of-lists format for the agents.

### AI Agents:
- **`agent.py`**:
    - Main entry point for technical analysis.
    - Sends 30 days of OHLCV data to Claude with a system prompt requiring structured JSON output.
    - Reports on Trend, Support/Resistance, Volume, and a natural language summary.
    - **Bug fixed**: Added missing `import config` (was referencing `config.ANTHROPIC_API_KEY` without importing).
- **`agent_with_options.py`**:
    - Enhanced agent that fetches the current option chain (nearest expiry) for a symbol.
    - Since Zerodha doesn't provide Greeks directly in basic quotes, it focuses on **Open Interest (OI)** distribution and price action.
    - Claude cross-references price trends with OI buildup to gauge sentiment and Max Pain.
    - **Bug fixed**: Added missing `import config` (same issue as agent.py).

### Trading:
- **`place_order.py`**:
    - Scaffolding for `place_order` calls (Market, Limit, Stop-Loss).
    - Hardcoded `DRY_RUN = True` for safety.
    - Uses Kite's standard order parameters (`variety='regular'`, `product='CNC'`, etc.).

---

## 3. Work Completed (Pre-Session 2)
1. **Refactored Authentication**: Removed AngelOne TOTP-based login; implemented Zerodha's request-token-based manual 2FA flow.
2. **Updated Data Schemas**: Refactored the data-fetching layer to handle Zerodha instrument tokens and response formats.
3. **Prompt Engineering**: Optimized system prompts for Claude to handle Zerodha-specific data (OI-focused analysis).
4. **Environment Setup**: Replaced all `.env` and `requirements.txt` dependencies with Kite Connect equivalents.
5. **Verification**: Successfully verified connection and credential loading.

---

## 4. Work Completed (Session 2 — Claude Code Setup)

### Bug Fixes
- Added `import config` to both `agent.py` and `agent_with_options.py` (both referenced `config.ANTHROPIC_API_KEY` without importing the module).

### Claude Code Environment Setup
The following was set up globally (`~/.claude/`) to be reusable across all projects:

#### Skills Installed (Global — `~/.agents/skills/` symlinked to Claude Code)
1. **`skill-creator`** — Custom skill built to scaffold and validate new Claude skills.
   - `scripts/init_skill.py` — Scaffolds a new skill folder
   - `scripts/quick_validate.py` — Validates skill structure and frontmatter
   - `references/SPEC.md` — Full naming rules and writing guidelines
   - **Note**: The official Anthropic `skill-creator` skill was also installed and overwrote/enhanced this.

2. **43 skills** from `affaan-m/everything-claude-code`:
   - Includes: `python-patterns`, `python-testing`, `tdd-workflow`, `security-review`, `backend-patterns`, `cost-aware-llm-pipeline`, `verification-loop`, `api-design`, `docker-patterns`, `postgres-patterns`, and more.

3. **146 skills** from `wshobson/agents`:
   - Includes: `ml-pipeline-workflow`, `prompt-engineering-patterns`, `rag-implementation`, `llm-evaluation`, `embedding-strategies`, `fastapi-templates`, `langchain-architecture`, `secrets-management`, and more.

4. **642 skills** from `davila7/claude-code-templates`:
   - Includes: `langchain`, `llamaindex`, `crewai`, `pytorch-lightning`, `peft-fine-tuning`, `knowledge-distillation`, `autonomous-agents`, `agent-memory-systems`, `claude-code-guide`, `context-window-management`, and many more.

**Total: ~835 skills available globally.**

#### Slash Commands (Global — `~/.claude/commands/`)
- **`/refine-prompt <your rough prompt>`** — Invokes the `prompt-engineering-patterns` skill to diagnose and refine any prompt. Asks clarifying questions if intent is unclear, then outputs: Original → What Was Wrong → Refined Prompt → What Changed & Why.

#### claude-flow Installed
- **Package**: `claude-flow v3.1.0-alpha.41` installed globally via npm.
- **What it is**: Multi-agent orchestration platform — coordinates up to 60+ specialized agents in swarms.
- **Project files created** in `C:\Users\rishi`:
  - `.claude/skills/` — 28 project-level skills
  - `.claude/commands/` — 10 slash commands
  - `.claude/agents/` — 99 pre-built agent definitions
  - `.claude-flow/` — runtime config, data, logs, sessions
  - `CLAUDE.md` — swarm guidance
- **MCP registration pending**: Must run the following in a fresh terminal (outside Claude Code):
  ```bash
  claude mcp add claude-flow -- claude-flow mcp start
  ```
- **Optional next steps**:
  ```bash
  claude-flow daemon start
  claude-flow memory init
  claude-flow swarm init
  ```

---

## 5. Key References for Claude Code
- **Model**: `claude-sonnet-4-20250514` (updated in agent scripts — previously `claude-3-5-sonnet-20240620`).
- **Exchange**: Primarily focused on `NSE`.
- **Instrument Tokens**: Uses Zerodha numeric tokens (e.g., RELIANCE: `738561`, SBIN: `7795`).
- **To look up a token**: Use `kite.instruments('NSE')` and filter by `tradingsymbol`.

---

## 5b. Work Completed (Session 3 — Sentiment Integration)

### Skills Installed
- **india-market-sentinel** (3 skills from `Sreeram5678/india-market-sentinel`):
  - `sentiment_auditor` — News headline scraping + NLP sentiment scoring
  - `corporate_spy` — BSE/NSE corporate filing discovery, PDF extraction, OCR
  - `correlation_dashboard` — Streamlit visualization of price + sentiment + filings

### New Modules (BETA — inactive by default)
- **`sentiment.py`**: News sentiment engine
  - Scrapes Google News India for stock-specific headlines
  - Scores each headline via TextBlob (-1.0 to +1.0)
  - Computes weighted mood_score (recency-weighted average)
  - Gated by `ENABLED = False` — must explicitly enable
- **`morning_briefing.py`**: Pre-market intelligence agent
  - Gathers sentiment for a watchlist (default: RELIANCE, TCS, INFY, HDFCBANK, SBIN)
  - Sends scored headlines to Claude with a structured briefing prompt
  - Outputs JSON briefing: market_mood, per-stock sentiment flags, actionable alerts
  - Saves daily briefing to `briefing_YYYYMMDD.json`
  - Run with `--enable` flag: `python morning_briefing.py --enable`
  - Designed to integrate with `agent.py` output (same JSON-first approach)

### Dependencies Added
- `beautifulsoup4`, `requests`, `textblob` in requirements.txt

---

## 6. Pending / Next Goals

### Immediate
- [x] Run `claude mcp add claude-flow -- claude-flow mcp start` — MCP registered successfully.
- [x] Phase 1 Data Pipeline: Greeks, Spot Merger, and FIFO Pairing [Complete]
- [x] Phase 2 Quantitative EDA: Forensic analysis and Dashboarding [Complete]
- [x] Phase 3 Strategy Optimization: Virtual Backtesting [Complete]
- [/] Phase 4 Machine Learning: Regime Detector (The Auditor) [Planning]

### Discussed & Planned
- [ ] **ML Enhancement (Phase 1)**: Train a simple support/resistance detector (XGBoost on 2-3 years of historical data) and feed its output as additional context to the Claude agent. The hybrid approach: ML finds patterns, Claude interprets them.
- [ ] **ML Enhancement (Phase 2)**: Add pattern recognition (head & shoulders, divergences, OI momentum).
- [ ] **ML Enhancement (Phase 3)**: LSTM/Transformer for sequence prediction (only if Phase 1-2 prove useful).

### Future Goals (Original)
- Integration of real-time WebSocket streaming for intraday signals.
- News sentiment tool integration.
- Moving from manual token exchange to persistent session management.

---

## 7. Work Completed (Session 4 — Quant Research Pipeline Scoping)

### New Project Direction: Quantitative Research & ML Optimization
The project has expanded from a general-purpose financial agent into a full **Regime-Aware Strategy Optimizer** for a professional short-volatility options trading strategy.

### Tradebook Analysis Complete
A manual forensic analysis of `tradebook-VV4151-FO.csv` was completed and saved to `tradebook_analysis.md`.

**Key findings:**
- **File**: `C:\Users\rishi\Downloads\tradebook-VV4151-FO.csv` (1,166 execution rows)
- **Period**: Nov 6, 2025 – Feb 17, 2026 (~70 trading days)
- **Columns**: `symbol, isin, trade_date, exchange, segment, series, trade_type, auction, quantity, price, trade_id, order_id, order_execution_time, expiry_date`
- **Underlyings**: NIFTY (NSE, lot 75→65) and SENSEX (BSE, lot 20–100)
- **Strategy confirmed**: Short straddle/strangle, weekly expiry, active delta-neutral rolling
- **Symbol format**: `NIFTY2621725500PE` = `NIFTY` + `YY(26)` + `M(2=Feb)` + `DD(17)` + `Strike(25500)` + `PE`
  - Month encoding: 1–9 = Jan–Sep, O=Oct, N=Nov, D=Dec
- **expiry_date column** already present — no need to derive from symbol
- **No data corruption or citation artifacts** found in the CSV
- **Quantity**: stored as float (e.g., `75.000000`); Price: 6 decimal places
- **Classic short-gamma P&L profile**: many small wins, catastrophic drawdowns on Nov 19 & Dec 3

### Quant Pipeline: Master Prompt (5 Phases)
The user provided a comprehensive research pipeline specification. Execution is **phase-by-phase** on user command.

#### Phase 1 — Data Fusion & Greeks Engine
- Clean CSV, parse strike/option-type from symbol, merge with 1-min OHLC
- Calculate Delta, Gamma, Theta, Vega (using `mibian` or `scipy`)
- Triple Barrier Method labels: Profit Take / Stop Loss / Expiry Time

#### Phase 2 — Quantitative EDA (Forensic P&L)
- Roll efficiency alpha: premium recovered on roll vs lost on close
- P&L velocity: map P&L by time-of-day (Golden Hours vs Danger Zones)
- Slippage analysis: cost of 1-second delay in rolls

#### Phase 3 — Feature Synthesis (Alpha Factors)
- Relative Premium (premium / TTE), Delta Imbalance
- India VIX Rate of Change, Put-Call IV Skew

#### Phase 4 — Neural Network (Regime Detector)
- Architecture: LSTM or GRU + Attention Mechanism (TensorFlow/Keras)
- Input: temporal sequence of rolls
- Output: Probability of Gamma Spike (3-sigma move) in next 15–30 min
- **Recall prioritized** — false alarm better than unhedged blowout

#### Phase 5 — Evaluation & Backtesting
- Metrics: Max Drawdown, Profit Factor, Sharpe, Sortino
- Costs: STT (0.05% sell-side), brokerage (₹20/order flat), slippage
- Monte Carlo: jitter entry times ±5 min, 1,000 simulations

### Decisions Locked (Session 4)

#### 1. Market Data — `yfinance` (free, no auth required)

| Data | Ticker | Interval | Coverage |
|------|--------|----------|----------|
| NIFTY 50 spot | `^NSEI` | `1h` | 730 days back — covers full Nov 2025–Feb 2026 ✓ |
| SENSEX spot | `^BSESN` | `1h` | 730 days back ✓ |
| India VIX | `^INDIAVIX` | `1d` | Years of daily data ✓ |
| Supplemental fine-grain | `^NSEI`/`^BSESN` | `5m` | Last 60 days only (Dec 19 2025→) |

**Why 1-hour?** yfinance 1-min/5-min limited to 60 days. The 1h interval covers 730 days — spans the full tradebook period. Spot price at trade time interpolated to nearest hourly bar. Firecrawl available as fallback for any gaps.

#### 2. Greeks Library — `py_vollib`
- Full BS Greeks: Delta, Gamma, Theta, Vega, Rho
- Fast IV solving via `py_lets_be_rational`
- Vectorizable over Pandas DataFrames

#### 3. ML Framework — PyTorch (maximum performance)
- `torch.compile()` for graph-level optimization
- Mixed precision: FP16 on GPU, BF16/FP32 on CPU via `torch.cuda.amp`
- CUDA auto-detection — GPU if available, optimized CPU path otherwise
- Architecture: `torch.nn.LSTM` + Attention, `batch_first=True`
- No TensorFlow dependency

### Proposed Directory Structure (To Be Built)
```
C:\financial-agent-india\
├── quant_research/
│   ├── __init__.py
│   ├── phase1_data_prep.py      # Data fusion, Greeks, Triple Barrier labels
│   ├── phase2_eda.py            # Forensic P&L, roll efficiency, P&L velocity
│   ├── phase3_features.py       # Alpha factor synthesis
│   ├── phase4_neural.py         # LSTM/GRU + Attention regime detector (PyTorch)
│   └── phase5_backtest.py       # Backtesting, Monte Carlo
├── data/
│   ├── tradebook_clean.csv      # Cleaned/parsed tradebook (output of Phase 1)
│   ├── nifty_1h.csv             # 1-hour OHLC for NIFTY index (via yfinance)
│   ├── sensex_1h.csv            # 1-hour OHLC for SENSEX index (via yfinance)
│   └── india_vix_daily.csv      # India VIX daily (via yfinance)
└── requirements_quant.txt       # py_vollib, yfinance, torch, plotly, scipy

---

## 8. Pending / Next Goals (Updated)

### Phase 1 — Chunked Execution Plan

Phase 1 is broken into 6 independent, re-runnable chunks. Each produces a verifiable output file.

| Chunk | What | Output file |
|-------|------|-------------|
| **1A** | Scaffold dirs + `requirements_quant.txt` | `quant_research/`, `data/` |
| **1B** | Parse & clean tradebook CSV, extract symbol metadata | `data/tradebook_clean.csv` |
| **1C** | Download NIFTY/SENSEX 1h + India VIX daily via yfinance | `data/nifty_1h.csv`, `data/sensex_1h.csv`, `data/india_vix_daily.csv` |
| **1D** | Merge hourly spot prices onto every trade row (`merge_asof`) | `data/tradebook_with_spot.csv` |
| **1E** | Compute IV + Delta/Gamma/Theta/Vega via `py_vollib` | `data/tradebook_with_greeks.csv` |
| **1F** | FIFO-match SELL/BUY pairs, compute P&L, apply Triple Barrier labels | `data/tradebook_labeled.csv` |

**All chunks run via:** `python -m quant_research.phase1_data_prep --chunk 1x` [STATUS: COMPLETE]

---

## 9. Work Completed (Session 5 — Phase 2: Forensic EDA)

### Key Achievements:
1.  **Timezone Bug Resolution**: Identified and fixed a 5.5-hour shift where naive IST timestamps were localized as UTC. All forensic analysis now aligns with NSE/BSE market hours (09:15–15:30).
2.  **Forensic P&L Mapping**: Discovered "Danger Zones" at 10:00, 13:00, and 14:00 where the strategy shows negative expectancy.
3.  **Market Divergence**: Quantified that NIFTY is the primary alpha source, while SENSEX currently acts as a drag on portfolio performance (PF < 1.0).
4.  **VIX Regime Guardrails**: Verified that 99.7% of strategy performance data is within "Low Vol" (VIX < 15) states.
5.  **Interactive Dashboard**: Built `data/eda_dashboard.html` using Plotly for visual forensic auditing.

---

## 10. Work Completed (Session 6 — Phase 3: Strategy Optimization)

### Key Achievements:
1.  **Forensic Filters Proved**: Removing SENSEX and Time Blackouts (10:00, 13:00, 14:00) unlocked +72.8% Total P&L improvement while reducing Max Drawdown by 37.7%.
2.  **Behavioral DNA**: Identified the "30-60 min" hold time as the highest-conviction sweet spot (72% Win Rate).
3.  **Optimal Delta Floor**: Sensitivity sweeping mathematically proved `0.14` as the optimal delta floor to maximize Profit Factor (from 1.12 to 1.62).
4.  **Feature Matrix Exported**: `data/feature_matrix.csv` successfully generated with 586 rows and 21 engineered ML features, pairing 47% of legs into unified straddles.

---

## 11. Phase 4 — Machine Learning Engine (Current Focus)

### Objective: The AI Auditor
Build a PyTorch-based Regime Detector ("The Auditor") targeting Max Recall on predicting catastrophic `STOP_LOSS` (label=1) trades.

| Chunk | What | Status |
|-------|------|--------|
| **4A** | **Data Prep & Baseline (Imbalance Handling)** | Planned |
| **4B** | **PyTorch Network Architecture (LSTM/Deep FFN)** | Planned |
| **4C** | **Training & Validation Loop** | Planned |
| **4D** | **Model Export & Serving Wrapper** | Planned |

**Next Step**: Train baseline models to establish precision/recall targets.
Each chunk prints verification checks to terminal (row counts, value ranges, null %) before saving.

#### Key implementation details

**Chunk 1B — Symbol parsing regex:**
```
^(NIFTY|SENSEX)\d{2}[0-9OND]\d{2}(\d{5})(CE|PE)$
 Group1=underlying          Group2=strike  Group3=type
```
Month encoding: 1–9 = Jan–Sep, O=Oct, N=Nov, D=Dec

**Chunk 1C — yfinance tickers:**
- NIFTY: `^NSEI`, interval `1h` (730-day lookback covers full period)
- SENSEX: `^BSESN`, interval `1h`
- India VIX: `^INDIAVIX`, interval `1d`
- Date range: `2025-10-27` to `2026-02-19`
- Timezone: convert UTC → IST (Asia/Kolkata), keep 09:15–15:30 only

**Chunk 1D — Merge approach:**
- `pd.merge_asof(..., direction="backward")` — finds bar ≤ trade time
- Split by underlying (NIFTY vs SENSEX), merge separately, recombine
- VIX joined daily on `trade_date`

**Chunk 1E — Greeks constants:**
- Risk-free rate `r = 0.065` (India repo rate ~6.5%)
- Flag: `"c"` for CE, `"p"` for PE
- TTE = 0 on expiry day → set to `1/365` to avoid div-by-zero
- IV failures (deep ITM/OTM, near-expiry) → set to NaN, not crash

**Chunk 1F — Triple Barrier thresholds:**
```
PROFIT_TAKE  (label=0): realized_pnl_per_unit >= 0.5 * open_price
STOP_LOSS    (label=1): realized_pnl_per_unit <= -1.0 * open_price
EXPIRY_DECAY (label=2): everything else (natural theta decay)
```
P&L for short: `realized_pnl_per_unit = open_price - close_price`

#### Phase 1 Trigger (Waiting for User Command)
- [ ] User says "begin 1A" → create scaffold + `requirements_quant.txt`
- [ ] User says "begin 1B" → build tradebook parser
- [ ] User says "begin 1C" → build market data fetcher
- [ ] User says "begin 1D" → build spot merger
- [ ] User says "begin 1E" → build Greeks engine
- [ ] User says "begin 1F" → build trade pairing + labeler

### Carry-forward from Session 3
- [ ] Install sentiment dependencies: `pip install beautifulsoup4 textblob`
- [ ] Test: `python sentiment.py RELIANCE`
- [ ] Test: `python morning_briefing.py --enable --symbols RELIANCE`
