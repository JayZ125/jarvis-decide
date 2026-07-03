---
name: jarvis-decide
description: AI-powered single-stock BUY/SELL/HOLD decision with multi-agent debate. When the user says "/jarvis decide TICKER" (e.g. /jarvis decide NVDA, /jarvis decide Tencent, /jarvis decide 600519.SS), the assistant fetches live data and runs a 4-segment debate (default) or 3-segment (light) — Bull / Bear / Manager / Risk — and gives a clear verdict with position size, confidence, and trigger prices. Use "/jarvis decide" (no ticker) for a full portfolio review. Triggers on phrases like "分析", "决策", "买不买", "BUY/SELL", "看多看空" plus a stock name.
---

# jarvis-decide — AI single-stock decision (4-segment debate)

A reusable Claude Code skill for BUY/SELL/HOLD decisions on individual stocks. The assistant fetches real-time data, runs a multi-agent debate, and persists the result to a local JSON log.

## What it does

You tell the assistant a ticker (or company name). It:
1. Resolves the input to a canonical ticker (supports `AAPL`, `NVDA`, `600519.SS`, `Tencent`, `苹果`, etc.)
2. Fetches live data (price, valuation, growth, ratios) via the bundled `fetch_data.py` helper
3. Optionally runs a few `WebSearch` calls for fresh catalysts (earnings dates, news)
4. Runs the **4-segment debate** (default) or **3-segment** (light) below
5. Persists the decision to a local JSON log via the bundled `append_decision.py` helper

The user can keep all decisions in one file (`decisions.json`) and review history in any JSON viewer or a custom HTML page.

## Commands

### `/jarvis decide TICKER` (e.g. `/jarvis decide NVDA`)

**Default = 4-segment debate (with risk agent)**. To use 3-segment (lighter / no risk), say "用 3 段" or "light".

#### 1. Resolve ticker
- Already canonical (`AAPL` / `0700.HK` / `600519.SS`) → use as-is
- Chinese / English company name → use world knowledge (e.g. Tencent = `0700.HK`, Maotai = `600519.SS`)
- Numeric code: 5 digits → HK (pad to 5 with leading zero), 6 digits → A-share (6/9 prefix → SH, 0/2/3 → SZ)
- Ambiguous → ask the user to confirm

#### 2. Fetch live data

Run:
```bash
python3 fetch_data.py TICKER
```

Output JSON (example for NVDA):
```json
{
  "source": "Finnhub",
  "ticker": "NVDA",
  "name": "NVIDIA Corp",
  "industry": "Semiconductors",
  "country": "US",
  "currency": "USD",
  "price": 218.02,
  "change": 3.27,
  "changePct": 1.52,
  ...
  "peFwd": 45.2, "pb": 28.1, "roe": 111.0,
  "revGrowth": 70.0, "epsGrowth": 110.0
}
```

#### 3. (Optional) WebSearch for catalysts
1-2 short searches for: next earnings date, recent material news, industry data. Skip if the data is already complete and the ticker is well-known.

#### 4. 4-segment debate

For each segment, write 2-5 bullet points with concrete numbers from the fetched data. The segments:

**📈 Bull (看多)** — Reasons to BUY
**📉 Bear (看空)** — Reasons to SELL
**🎯 Manager (基金经理)** — Synthesize, weigh bull vs bear, give final verdict
**🛡️ Risk (风控)** — Position sizing, stop loss, key risks, specific triggers

For 3-segment (light), drop the Risk segment.

#### 5. Persist

Pipe the final decision JSON to `append_decision.py`:
```bash
echo '<json>' | python3 append_decision.py --out decisions.json
```

Schema (minimum required fields):
- `ticker` (string, required)
- `verdict` (BUY | HOLD | SELL, required)
- `date` (ISO 8601, auto-filled if missing)

Recommended fields for richer history:
- `name`, `industry`, `price`, `summary`
- `bullCase`, `bearCase` (arrays of strings)
- `managerView`, `riskView` (single strings)
- `sizeMin`, `sizeMax`, `confidence` (e.g. "中" / "高" / "低")
- `entryPrice`, `stopPrice`, `targetPrice`
- `watchPoints` (array of upcoming events)

### `/jarvis decide` (no ticker)

**Portfolio-level review** (5-segment):
1. Read the user's portfolio file (path provided by user — typically `portfolio.json`)
2. Fetch data for each holding
3. Output a markdown table with: ticker / name / shares / cost / current price / market value / P&L / day change
4. For each holding: SELL / HOLD / ADD recommendation
5. Overall portfolio review: industry concentration, weight, cash ratio
6. Suggested rebalancing table + new-portfolio preview

## Setup

### 1. Get a Finnhub API key (free)
- Sign up at https://finnhub.io/dashboard
- Free tier: 60 calls/minute, plenty for personal use
- Set the environment variable:
  ```bash
  export FINNHUB_KEY=<your-key>
  ```
  Or add it to your shell profile (`~/.zshrc`, `~/.bashrc`).

### 2. Drop into your Claude Code skills directory

```bash
# Either copy the portable/ contents:
cp -r portable/* ~/.claude/skills/jarvis-decide/

# Or symlink:
ln -s "$(pwd)/portable/SKILL.md" ~/.claude/skills/jarvis-decide/SKILL.md
ln -s "$(pwd)/portable/fetch_data.py" ~/.claude/skills/jarvis-decide/fetch_data.py
ln -s "$(pwd)/portable/append_decision.py" ~/.claude/skills/jarvis-decide/append_decision.py
```

### 3. Try it

In a Claude Code chat:
```
/jarvis decide NVDA
```

You should see a 4-segment debate within 1-3 minutes, then the decision gets appended to `decisions.json` in your current working directory (or wherever you pointed `--out`).

## Requirements

- **Python 3.7+** (standard library only — no `pip install` needed)
- **`FINNHUB_KEY`** env var (only required for US tickers; HK/A-share use Tencent Finance directly)
- **Internet access** to `finnhub.io` and `qt.gtimg.cn`

## Files

```
portable/
├── SKILL.md              ← this file (slash command + workflow)
├── fetch_data.py         ← ticker → real-time data JSON
├── append_decision.py    ← decision JSON → local log
├── README.md             ← same as this section, for GitHub
├── LICENSE               ← MIT
└── .gitignore            ← prevents accidentally committing decision logs
```

## Edge cases

| Situation | Handling |
|---|---|
| Ticker data fetch fails (both Finnhub and Tencent) | Ask user to confirm the ticker; suggest manual data input |
| User inputs "苹果" but you're not 100% sure → AAPL | Confirm explicitly: "I read this as AAPL (Apple Inc) — confirm?" |
| Same ticker analyzed multiple times in one session | The decision is appended; the JSON log de-dupes by stable `id` |
| User wants to add to existing position (d1 + d2) | Mention existing position size, suggest d2 portfolio review |
| 4-segment verdict collides with user's risk view | Manager arbitrates; if can't resolve, default to HOLD with smaller size |
| HK or A-share ticker | Uses Tencent Finance (no Finnhub key needed for these) |

## Companion skills (optional)

This skill plays well with:
- **`/jarvis-portfolio`** — for managing your holdings (`portfolio.json`)
- A custom HTML page that reads `decisions.json` and renders the history

## License

MIT
