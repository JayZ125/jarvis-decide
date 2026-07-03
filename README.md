# jarvis-decide

A reusable [Claude Code](https://claude.com/claude-code) skill for AI-powered single-stock BUY/SELL/HOLD decisions with multi-agent debate.

## What it does

Tell your Claude Code assistant `/jarvis decide NVDA` (or any ticker, company name, or code). The assistant:

1. Resolves the input to a canonical ticker
2. Fetches live data (price, valuation, growth, ratios) via the bundled `fetch_data.py` helper
3. Optionally does a couple of `WebSearch` lookups for catalysts
4. Runs a **4-segment debate** (Bull / Bear / Manager / Risk) — or 3-segment if you say "light"
5. Persists the decision to a local JSON log via the bundled `append_decision.py`

You get a clear verdict (BUY / HOLD / SELL) with position size, confidence, and trigger prices — and a full reasoning trail.

## Quick start

### 1. Get a free Finnhub API key

Sign up at https://finnhub.io/dashboard (60 calls/min free tier). Set the env var:

```bash
export FINNHUB_KEY=<your-key>
# Add to ~/.zshrc or ~/.bashrc to make it persistent
```

### 2. Install

Drop the files into your Claude Code skills directory:

```bash
mkdir -p ~/.claude/skills/jarvis-decide
cp SKILL.md fetch_data.py append_decision.py ~/.claude/skills/jarvis-decide/
```

### 3. Use

In any Claude Code chat:

```
/jarvis decide NVDA
/jarvis decide 苹果
/jarvis decide 600519.SS
/jarvis decide Tencent --light   # 3-segment, no risk agent
```

The decision gets saved to `decisions.json` in your current working directory. To save elsewhere, use `--out` on the `append_decision.py` call (the skill will pick up your path from there).

## Supported inputs

The skill accepts many input formats and resolves them to a canonical ticker:

| Input | Resolves to |
|---|---|
| `AAPL`, `aapl`, `BRK.B` | Letter ticker (case-insensitive) |
| `苹果`, `Apple`, `apple` | Common name → AAPL (via built-in dict) |
| `Tencent`, `tencent` | Common name → 0700.HK |
| `600519`, `300750` | 6-digit A-share code (adds `.SS` / `.SZ`) |
| `0700`, `00700` | 5-digit HK code (adds `.HK`) |
| `600519.SS`, `0700.HK` | Already has market suffix |

The skill uses your own world knowledge for the trickier cases ("Maotai" → `600519.SS`, "Apple" → `AAPL`, etc.).

## Output schema

Each decision is a JSON object with at minimum:

```json
{
  "ticker": "NVDA",
  "verdict": "BUY",
  "date": "2026-07-03T20:35:12",
  "id": "NVDA_20260703T203512"
}
```

For richer history, the skill adds: `name`, `industry`, `price`, `summary`, `bullCase`, `bearCase`, `managerView`, `riskView`, `sizeMin`, `sizeMax`, `confidence`, `entryPrice`, `stopPrice`, `targetPrice`, `watchPoints`.

All decisions live in one JSON array (e.g. `decisions.json`). Render it however you like — most users wire it up to a simple HTML page or just `cat` it.

## Files

| File | Purpose |
|---|---|
| `SKILL.md` | The Claude Code skill definition (slash command + workflow) |
| `fetch_data.py` | Ticker → real-time data JSON (Finnhub + Tencent) |
| `append_decision.py` | Decision JSON → local log (atomic write, dedup by `id`) |
| `LICENSE` | MIT |
| `.gitignore` | Stops you from accidentally committing your decision logs |

## Requirements

- **Python 3.7+** (standard library only — no `pip install` needed)
- **`FINNHUB_KEY`** env var (only required for US tickers; HK/A-share use Tencent Finance directly)
- **Internet access** to `finnhub.io` and `qt.gtimg.cn`

## Disclaimer

This is a research tool, **not investment advice**. AI-generated verdicts are based on public data + the assistant's reasoning. Always do your own due diligence and consider your personal risk tolerance before making any investment.

## License

MIT — see [LICENSE](LICENSE).
