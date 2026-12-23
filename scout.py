"""Scout: NEXUS working on its own, without anyone pasting an address.

It pulls the newest Solana pools from CoinGecko, runs the full investigation
on each new token (the same pipeline the app uses), and writes a brief that
ranks them by risk, with the memo's cited reasons for each.

    python scout.py                 # 10 newest pools, brief written to briefs/
    python scout.py --limit 20
    python scout.py --source trending
    python scout.py --watch 30      # repeat every 30 minutes

With TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID set, a short summary is also sent
to Telegram.
"""
import argparse
from collections import Counter
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

from nexus_engine import fetch_new_pools
from pipeline import investigate

# Quote tokens that show up as the base token of some pools; not worth scouting.
SKIP_TOKENS = {
    "So11111111111111111111111111111111111111112",   # wrapped SOL
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
}
VERDICT_ORDER = {"HIGH_RISK": 0, "REVIEW_REQUIRED": 1, "INSUFFICIENT_DATA": 2, "LOW_RISK_SIGNALS": 3}
VERDICT_ICON = {"HIGH_RISK": "🔴", "REVIEW_REQUIRED": "🟠", "INSUFFICIENT_DATA": "⚪", "LOW_RISK_SIGNALS": "🟢"}


def scout(limit=10, source="new", workers=4):
    """Investigate the base tokens of the newest (or trending) pools.

    Tokens are investigated in parallel (workers threads); results are
    ranked from highest to lowest risk.
    """
    seen, candidates = set(), []
    kind = "trending_pools" if source == "trending" else "new_pools"
    for pool in fetch_new_pools(limit=limit * 2, kind=kind):
        token = pool["token"]
        if token in seen or token in SKIP_TOKENS:
            continue
        seen.add(token)
        candidates.append(pool)
        if len(candidates) >= limit:
            break

    def run(pool):
        # The public RPC rate-limits the largest-accounts call; the scout skips it.
        return {"pool": pool, "source": source, **investigate(pool["token"], with_rpc_holders=False, exit_sizes=(1_000,))}

    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        results = list(executor.map(run, candidates))
    results.sort(key=lambda r: VERDICT_ORDER.get((r.get("memo") or {}).get("verdict"), 9))
    return results


def _token_line(result):
    findings = result["reports"].get("research", {}).get("findings", {})
    return f"{findings.get('name') or result['pool']['name']} ({findings.get('symbol') or '?'})"


def write_brief(results, started_at, source="new"):
    lines = [
        f"# NEXUS scout brief, {started_at:%Y-%m-%d %H:%M} UTC",
        "",
        f"{'Trending' if source == 'trending' else 'Newest'} Solana pools from CoinGecko; "
        f"{len(results)} tokens investigated. "
        "Every reason below cites the evidence (E#) or Skeptic finding (F#) it rests on; "
        "points that failed the grounding check are left out.",
        "",
        "| | Token | Verdict | Grounding | Mint |",
        "|---|---|---|---|---|",
    ]
    for result in results:
        if not result.get("ok"):
            lines.append(f"| ⚠️ | {result['pool']['name']} | not investigated | | `{result['pool']['token']}` |")
            continue
        memo = result["memo"]
        score = memo.get("grounding_score")
        lines.append(
            f"| {VERDICT_ICON.get(memo['verdict'], '')} | {_token_line(result)} | {memo['verdict']} | "
            f"{'' if score is None else f'{score:.0f}%'} | `{result['pool']['token']}` |"
        )
    for result in results:
        lines += ["", f"## {_token_line(result) if result.get('ok') else result['pool']['name']}", ""]
        if not result.get("ok"):
            lines.append(f"Could not investigate: {result.get('error')}")
            continue
        memo = result["memo"]
        lines.append(f"**{memo['verdict']}**: {memo['headline']}  ")
        lines.append(f"Pool `{result['pool']['pool_address']}`, created {result['pool']['created_at']}")
        lines.append("")
        for point in memo["points"]:
            lines.append(f"- {point['text']} [{', '.join(point['citations'])}]")
        if memo.get("rejected_points"):
            lines.append(f"- _{len(memo['rejected_points'])} point(s) removed by the grounding check_")
        lines.append(f"\n_Memo by {memo.get('author')}_")
        if memo.get("fallback_reason"):
            lines.append(f"_Model memo unavailable: {memo['fallback_reason']}_")
    lines += ["", "---", "Data provided by CoinGecko (https://www.coingecko.com/en/api). Not investment advice."]
    return "\n".join(lines) + "\n"


def send_telegram(results):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    rows = [
        f"{VERDICT_ICON.get(r['memo']['verdict'], '')} {_token_line(r)}: {r['memo']['points'][0]['text']}"
        for r in results if r.get("ok") and r["memo"]["points"]
    ]
    text = "NEXUS scout: Solana tokens\n\n" + "\n\n".join(rows[:8])
    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True},
        timeout=20,
    )
    return response.ok


def run_once(limit, out_dir, source="new", snapshot=False):
    started_at = datetime.now(timezone.utc)
    results = scout(limit, source)
    brief = write_brief(results, started_at, source)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{started_at:%Y-%m-%d_%H%M}_{source}.md"
    path.write_text(brief, encoding="utf-8")
    counts = {}
    for result in results:
        verdict = (result.get("memo") or {}).get("verdict", "NOT_INVESTIGATED")
        counts[verdict] = counts.get(verdict, 0) + 1
    print(f"{len(results)} tokens investigated: {counts}. Brief: {path}")
    memos = [r["memo"] for r in results if r.get("memo")]
    print("Memo writers:", dict(Counter(m.get("author") for m in memos)))
    retried = [m for m in memos if m.get("model_attempts", 1) > 1]
    if retried:
        print(f"Model memos that needed retries: {len(retried)}, "
              f"waiting {sum(m['model_wait_seconds'] for m in retried):.0f} s in all")
    reasons = Counter(m["fallback_reason"] for m in memos if m.get("fallback_reason"))
    if reasons:
        print("Memo fallbacks:", dict(reasons))
    if snapshot:
        from track import save_snapshot
        print(f"Snapshot for the track record: {save_snapshot(results, started_at, source)}")
    if send_telegram(results):
        print("Summary sent to Telegram.")
    return path


def main():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    import tracing
    if tracing.init("scout"):
        print("Sentry tracing is on.")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=10, help="tokens to investigate (default 10)")
    parser.add_argument("--out", default="briefs", help="folder for the briefs (default briefs/)")
    parser.add_argument("--source", choices=["new", "trending"], default="new",
                        help="newest pools (default) or trending pools")
    parser.add_argument("--snapshot", action="store_true",
                        help="also save a snapshot to docs/track/ for the track record")
    parser.add_argument("--watch", type=int, metavar="MINUTES", help="repeat every N minutes")
    args = parser.parse_args()
    while True:
        run_once(args.limit, Path(args.out), args.source, args.snapshot)
        if not args.watch:
            break
        time.sleep(args.watch * 60)


if __name__ == "__main__":
    main()
