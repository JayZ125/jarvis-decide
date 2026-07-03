#!/usr/bin/env python3
"""append_decision.py — Atomically append a decision to a local decision log.

Usage:
  # from stdin (recommended — chat/LLM emits a JSON object)
  echo '{"ticker":"NVDA","verdict":"BUY","name":"NVIDIA Corp","price":218.66}' \\
    | python3 append_decision.py --out decisions.json

  # CLI mode (mostly for testing)
  python3 append_decision.py --out decisions.json \\
    --ticker NVDA --verdict BUY --name "NVIDIA Corp" --price 218.66

Required: --out PATH to specify the output file (no default — must be explicit
so users don't accidentally write to system paths).

Schema is array of decision objects; each has at minimum ticker + verdict + date.
"""
import argparse
import json
import os
import sys
from datetime import datetime

VALID_VERDICTS = ("BUY", "HOLD", "SELL")


def load_existing(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, IOError):
        return []


def atomic_write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def normalize(data):
    """Fill in defaults + validate. Returns the data dict (mutated)."""
    if not isinstance(data, dict):
        raise ValueError("decision must be a JSON object")

    ticker = (data.get("ticker") or "").strip()
    if not ticker:
        raise ValueError("missing 'ticker'")
    data["ticker"] = ticker

    verdict = (data.get("verdict") or "").upper().strip()
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"verdict must be one of {VALID_VERDICTS}, got {verdict!r}")
    data["verdict"] = verdict

    if not data.get("date"):
        data["date"] = datetime.now().isoformat(timespec="seconds")

    if not data.get("id"):
        ts = data["date"].replace(":", "").replace("-", "")[:15]  # YYYYMMDDTHHMMSS
        data["id"] = f"{ticker.replace('.', '_')}_{ts}"

    for key in ("bullCase", "bearCase", "watchPoints"):
        v = data.get(key)
        if v is None:
            continue
        if isinstance(v, str):
            data[key] = [v] if v.strip() else []
        elif not isinstance(v, list):
            data[key] = [str(v)]

    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="Output JSON file path (required)")
    args, _unknown = ap.parse_known_args()

    if not sys.stdin.isatty():
        try:
            raw = sys.stdin.read()
            data = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError as e:
            print(f"ERROR: invalid JSON on stdin: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        # CLI mode — parse remaining args
        ap2 = argparse.ArgumentParser()
        ap2.add_argument("--ticker", required=True)
        ap2.add_argument("--verdict", required=True, choices=list(VALID_VERDICTS))
        ap2.add_argument("--name", default="")
        ap2.add_argument("--price", type=float, default=None)
        ap2.add_argument("--summary", default="")
        ap2.add_argument("--json", help="Full decision as JSON string (overrides individual flags)")
        cli_args = ap2.parse_args(_unknown)
        if cli_args.json:
            data = json.loads(cli_args.json)
        else:
            data = {
                "ticker": cli_args.ticker,
                "verdict": cli_args.verdict,
                "name": cli_args.name,
                "price": cli_args.price,
                "summary": cli_args.summary,
            }

    try:
        data = normalize(data)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    out_path = os.path.abspath(args.out)
    decisions = load_existing(out_path)

    if any(d.get("id") == data["id"] for d in decisions):
        print(f"SKIP: {data['id']} already in log")
        return

    decisions.append(data)
    atomic_write(out_path, decisions)
    print(f"OK: saved {data['id']} (total: {len(decisions)} decisions) → {out_path}")


if __name__ == "__main__":
    main()
