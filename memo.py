"""Memo Agent: turns the agents' reports into a short due-diligence memo.

With ANTHROPIC_API_KEY set, Claude writes the memo; with GEMINI_API_KEY set
(and no Claude key), Gemini writes it; with neither, a rule-based writer
produces the same structure. Either way every point must cite evidence
ids (E#) or findings (F#), and verify_memo() then checks each number in each
point against what it cites. Points that do not check out are removed and
shown as rejected, so no unverified figure reaches the reader.
"""
import json
import os
import random
import re
import threading
import time

import tracing
from evidence import format_value
from risk import OTHER_WARNING_POINTS, WARNING_POINTS

MODEL = "claude-opus-5-5"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
# The scout writes memos in parallel threads; bursts hit the free tier's
# per-minute limit (429) and "high demand" (503). At most this many Gemini
# calls run at once, and 429/503 are retried after the delay the API asks for.
GEMINI_CONCURRENCY = int(os.getenv("GEMINI_CONCURRENCY", "2"))
GEMINI_RETRIES = 4          # attempts after the first
GEMINI_MAX_WAIT = 90.0      # seconds of waiting per memo, at most
_gemini_slots = threading.BoundedSemaphore(max(1, GEMINI_CONCURRENCY))
_sleep = time.sleep

VERDICTS = ["LOW_RISK_SIGNALS", "REVIEW_REQUIRED", "HIGH_RISK", "INSUFFICIENT_DATA"]

MEMO_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": VERDICTS},
        "headline": {"type": "string"},
        "points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "citations": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["text", "citations"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["verdict", "headline", "points"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You are the Memo Agent in NEXUS, a due-diligence tool for Solana tokens.
Other agents have collected evidence from the CoinGecko API and Solana RPC and \
recorded every figure in an evidence ledger (ids E1, E2, ...). A Skeptic agent \
has listed warnings, evidence gaps, cross-checks and notes (ids F1, F2, ...).

Write a short memo for a trader deciding whether to look closer at this token:
- verdict: LOW_RISK_SIGNALS only if there are no warnings; HIGH_RISK if there \
are serious warnings (no sell route or an exit trap in the Jupiter sell test, \
honeypot, active mint authority on a non-issuer token, extreme concentration, \
thin liquidity on a new pool); INSUFFICIENT_DATA if key \
evidence is missing; otherwise REVIEW_REQUIRED.
- headline: one sentence, no numbers.
- points: 3 to 6 points, most important first. Each point is one or two \
sentences and lists the ids it relies on in citations.

Rules, which a verifier enforces after you answer:
- Use only figures from the ledger or findings, and cite the id of every \
figure you use. Any number in a point that does not match what that point \
cites gets the point removed.
- Write numbers the way the ledger's display value shows them (for example \
$1.31M, 40.78%). Do not compute new figures such as ratios or sums.
- Do not give investment advice or price predictions.
"""


def build_context(reports):
    """Ledger items and Skeptic findings, each with an id the memo can cite."""
    evidence = [
        {
            "id": item["id"],
            "label": item["label"],
            "display": format_value(item),
            "source": item["source"],
            **({"note": item["note"]} if item.get("note") else {}),
        }
        for item in reports.get("evidence", [])
    ]
    skeptic = reports.get("skeptic", {})
    findings = []
    for kind in ("warnings", "evidence_gaps", "cross_checks", "notes"):
        for text in skeptic.get(kind, []):
            findings.append({"id": f"F{len(findings) + 1}", "kind": kind, "text": text})
    return {"evidence": evidence, "findings": findings}


LANGUAGE_NOTE = {
    "tr": (
        "\n\nWrite the headline and the points in Turkish. Keep every number "
        "exactly as the ledger's display value writes it (for example $1.31M, "
        "40.78%, with a dot as the decimal separator), so the verifier can match it."
    ),
}


def _memo_prompt(reports, context):
    token = reports.get("research", {}).get("findings", {})
    return (
        f"Token: {token.get('name')} ({token.get('symbol')}), Solana mint {token.get('address')}\n"
        f"Skeptic status: {reports.get('skeptic', {}).get('status')}\n"
        f"Security assessment: {reports.get('security', {}).get('assessment')}\n\n"
        f"Evidence ledger and findings (JSON):\n{json.dumps(context, indent=1)}"
    )


def write_memo_with_claude(reports, context, language="en"):
    """Ask Claude for the memo. Returns (memo dict, error message or None)."""
    import anthropic

    client = anthropic.Anthropic()
    prompt = _memo_prompt(reports, context)
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={
                "effort": "medium",
                "format": {"type": "json_schema", "schema": MEMO_SCHEMA},
            },
            system=SYSTEM_PROMPT + LANGUAGE_NOTE.get(language, ""),
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AuthenticationError:
        return None, "Claude API key was rejected."
    except anthropic.RateLimitError:
        return None, "Claude API rate limit reached; try again shortly."
    except anthropic.APIStatusError as error:
        return None, f"Claude API error {error.status_code}."
    except anthropic.APIConnectionError:
        return None, "Could not reach the Claude API."

    if response.stop_reason == "refusal":
        return None, "Claude declined to write this memo."
    if response.stop_reason == "max_tokens":
        return None, "Claude's memo was cut off."
    text = next((block.text for block in response.content if block.type == "text"), "")
    try:
        memo = json.loads(text)
    except json.JSONDecodeError:
        return None, "Claude returned a memo that is not valid JSON."
    memo["author"] = f"Claude ({response.model})"
    memo["language"] = language
    return memo, None


def write_memo_with_rules(reports, context):
    """Deterministic memo with the same shape, used when no Claude key is set."""
    skeptic = reports.get("skeptic", {})
    by_label = {item["label"]: item for item in context["evidence"]}
    findings = context["findings"]

    def cite(*labels):
        return [by_label[label]["id"] for label in labels if label in by_label]

    def show(label):
        return by_label[label]["display"] if label in by_label else None

    points = []
    # Most serious first, by the same weights as the risk score.
    warnings = sorted(
        (f for f in findings if f["kind"] == "warnings"),
        key=lambda f: -next((points for key, _, points in WARNING_POINTS if key in f["text"]), OTHER_WARNING_POINTS),
    )
    gaps = [f for f in findings if f["kind"] == "evidence_gaps"]
    for finding in warnings[:3]:
        points.append({"text": finding["text"], "citations": [finding["id"]]})

    exit_label = "Sell $1,000: USD received"
    if show(exit_label) and not any("Jupiter" in f["text"] for f in warnings):
        lost = show("Sell $1,000: value lost") or ""
        outcome = f"{lost.lstrip('-')} above the CoinGecko price" if lost.startswith("-") else f"{lost} lost"
        points.append({
            "text": f"Selling $1,000 on Jupiter returns {show(exit_label)} ({outcome}).",
            "citations": cite(exit_label, "Sell $1,000: value lost"),
        })
    if show("Price (USD)") and show("24h token volume (USD)"):
        points.append({
            "text": f"Trades at {show('Price (USD)')} with {show('24h token volume (USD)')} of 24h volume.",
            "citations": cite("Price (USD)", "24h token volume (USD)"),
        })
    if show("Reported reserves, verified pools (USD)") and show("Verified pools (top 10 by 24h volume)"):
        points.append({
            "text": (
                f"{show('Verified pools (top 10 by 24h volume)')} verified "
                f"{'pool reports' if show('Verified pools (top 10 by 24h volume)') == '1' else 'pools report'} "
                f"{show('Reported reserves, verified pools (USD)')} in reserves."
            ),
            "citations": cite("Verified pools (top 10 by 24h volume)", "Reported reserves, verified pools (USD)"),
        })
    if show("7-day price change") or show("30-day price change"):
        moves = [
            f"{show(label)} over {span}" for label, span in
            (("7-day price change", "7 days"), ("30-day price change", "30 days")) if show(label)
        ]
        text = "Price moved " + " and ".join(moves) + "."
        if show("Drop from the 30-day high"):
            text += f" Change from the 30-day high: {show('Drop from the 30-day high')}."
        points.append({
            "text": text,
            "citations": cite("7-day price change", "30-day price change", "Drop from the 30-day high"),
        })
    if show("Top 10 holders' share of supply"):
        points.append({
            "text": "The top 10 holders own " + show("Top 10 holders' share of supply") + " of supply.",
            "citations": cite("Top 10 holders' share of supply"),
        })
    checks = [f for f in findings if f["kind"] == "cross_checks"]
    if checks:
        points.append({
            "text": "Cross-checks between CoinGecko and the Solana chain: " + "; ".join(
                f["text"].rstrip(".") for f in checks[:4]) + ".",
            "citations": [f["id"] for f in checks[:4]],
        })
    for finding in gaps[:1]:
        points.append({"text": finding["text"], "citations": [finding["id"]]})

    status = skeptic.get("status")
    serious = any(
        key in f["text"] for f in warnings
        for key in ("honeypot", "Mint authority is active", "Thin liquidity", "No sell route", "Exit trap risk")
    )
    verdict = (
        "HIGH_RISK" if serious
        else "REVIEW_REQUIRED" if status == "REVIEW REQUIRED"
        else "INSUFFICIENT_DATA" if status == "INCOMPLETE EVIDENCE"
        else "LOW_RISK_SIGNALS"
    )
    headline = {
        "HIGH_RISK": "Serious risk signals found; review the warnings before trading.",
        "REVIEW_REQUIRED": "Some risk signals need a closer look.",
        "INSUFFICIENT_DATA": "Not enough evidence yet to judge this token.",
        "LOW_RISK_SIGNALS": "No risk signals found in the checked indicators.",
    }[verdict]
    return {
        "verdict": verdict, "headline": headline, "points": points[:6],
        "author": "Deterministic writer (no LLM)", "language": "en",
    }


# --- Grounding check -------------------------------------------------------

def _short(message):
    """First line of an API error message, trimmed (it never contains the key)."""
    return (str(message or "").splitlines() or [""])[0][:200]


def write_memo_with_gemini(reports, context, language="en"):
    """Ask Gemini for the memo. Returns (memo dict, error message or None)."""
    from google import genai
    from google.genai import errors, types

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT + LANGUAGE_NOTE.get(language, ""),
        response_mime_type="application/json",
        response_json_schema=MEMO_SCHEMA,
    )
    prompt = _memo_prompt(reports, context)
    waited = 0.0
    attempt = 0
    while True:
        attempt += 1
        try:
            with _gemini_slots:
                response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=config)
            break
        except errors.APIError as error:
            delay = _retry_delay(error, attempt)
            if error.code in (429, 503) and attempt <= GEMINI_RETRIES and waited + delay <= GEMINI_MAX_WAIT:
                _note_retry(error.code, delay)
                _sleep(delay)
                waited += delay
                continue
            if error.code == 429:
                return None, "Gemini API rate limit reached; try again shortly."
            if error.code in (401, 403):
                return None, "Gemini API key was rejected."
            return None, f"Gemini API error {error.code}: {_short(error.message)}"
        except Exception as error:
            return None, f"Could not reach the Gemini API ({type(error).__name__})."

    text = response.text or ""
    try:
        memo = json.loads(text)
    except json.JSONDecodeError:
        return None, "Gemini returned a memo that is not valid JSON."
    if not isinstance(memo, dict):
        return None, "Gemini returned a memo in an unexpected shape."
    memo["author"] = f"Gemini ({response.model_version or GEMINI_MODEL})"
    memo["language"] = language
    memo["model_attempts"] = attempt
    memo["model_wait_seconds"] = round(waited, 1)
    return memo, None


def _retry_delay(error, attempt):
    """Seconds to wait before retrying: the API's RetryInfo delay if it gave one,
    else exponential backoff (2, 4, 8, 16 s) with jitter."""
    try:
        for detail in (error.details or {}).get("error", {}).get("details", []):
            if str(detail.get("@type", "")).endswith("RetryInfo"):
                return min(float(str(detail["retryDelay"]).rstrip("s")) + 0.5, 60.0)
    except Exception:
        pass
    return 2 ** attempt + random.uniform(0, 1)


def _note_retry(code, delay):
    """Show each retry in the trace."""
    if tracing.enabled():
        import sentry_sdk
        sentry_sdk.add_breadcrumb(category="gemini", message=f"retry after {code}", data={"delay_s": round(delay, 1)})


_NUMBER = re.compile(r"(?<![A-Za-z0-9])(\$?)(\d[\d,]*(?:\.\d+)?)\s*([KMBT](?![a-z]))?\s*(%|x\b)?")
_SCALE = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def numbers_in(text):
    """Numbers written in text, with K/M/B/T suffixes applied."""
    found = []
    for match in _NUMBER.finditer(text):
        raw = match.group(2).replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        value *= _SCALE.get(match.group(3) or "", 1)
        found.append((match.group(0).strip(), value))
    return found


def _close(a, b):
    if a == b:
        return True
    return abs(a - b) <= max(abs(b) * 0.015, 0.006)


def _allowed_values(citations, context):
    """Numbers a point may use: cited ledger values and numbers in cited text."""
    by_id = {item["id"]: item for item in context["evidence"]}
    by_id.update({f["id"]: f for f in context["findings"]})
    values, unknown = [], []
    for cid in citations:
        item = by_id.get(cid)
        if item is None:
            unknown.append(cid)
            continue
        if "display" in item:
            values.extend(v for _, v in numbers_in(item["display"]))
            values.extend(v for _, v in numbers_in(item["label"]))
        else:
            values.extend(v for _, v in numbers_in(item["text"]))
    return values, unknown


def verify_memo(memo, context):
    """Keep only points whose every number matches something they cite."""
    verified, rejected = [], []
    for point in memo.get("points", []):
        citations = [c for c in point.get("citations", []) if isinstance(c, str)]
        allowed, unknown = _allowed_values(citations, context)
        problems = []
        if not citations:
            problems.append("cites no evidence")
        if unknown:
            problems.append(f"cites unknown ids {', '.join(unknown)}")
        for shown, value in numbers_in(point.get("text", "")):
            if not any(_close(value, ok) for ok in allowed):
                problems.append(f"'{shown}' does not match the cited evidence")
        (rejected if problems else verified).append({**point, "problems": problems})

    total = len(verified) + len(rejected)
    return {
        **memo,
        "points": verified,
        "rejected_points": rejected,
        "grounding_score": (len(verified) / total * 100) if total else None,
    }


def write_memo(reports, language="en"):
    """Write and verify the memo.

    Claude writes it when ANTHROPIC_API_KEY is set, otherwise Gemini when
    GEMINI_API_KEY is set, otherwise the rule-based writer.
    language: "en" or "tr". The models write in that language; the rule-based
    writer always writes English, which the app translates for display. The
    memo's "language" field says which one it is.
    """
    context = build_context(reports)
    with tracing.agent_span("Memo", **{"nexus.memo.language": language}) as span:
        error = None
        memo = None
        if os.getenv("ANTHROPIC_API_KEY", "").strip():
            memo, error = write_memo_with_claude(reports, context, language)
        elif os.getenv("GEMINI_API_KEY", "").strip():
            memo, error = write_memo_with_gemini(reports, context, language)
        if memo is None:
            memo = write_memo_with_rules(reports, context)
            if error:
                memo["fallback_reason"] = error
                span.set_attribute("nexus.memo.fallback_reason", error)
        span.set_attribute("nexus.memo.author", memo.get("author"))
        if "model_attempts" in memo:
            span.set_attribute("nexus.memo.model_attempts", memo["model_attempts"])
            span.set_attribute("nexus.memo.model_wait_seconds", memo["model_wait_seconds"])

        with tracing.tool_span("verify_memo", agent_name="Memo",
                               description="Check every number in every memo point against the evidence it cites",
                               arguments={"points": len(memo.get("points", []))}) as check:
            checked = verify_memo(memo, context)
            rejected = checked["rejected_points"]
            check.set_attribute("nexus.memo.grounding_score", checked["grounding_score"]
                                if checked["grounding_score"] is not None else -1)
            check.set_attribute("nexus.memo.points_kept", len(checked["points"]))
            check.set_attribute("nexus.memo.points_rejected", len(rejected))
            if rejected:
                check.set_attribute("nexus.memo.rejected", [
                    {"text": p.get("text"), "citations": p.get("citations"), "problems": p["problems"]}
                    for p in rejected
                ])
            check.set_attribute("gen_ai.tool.call.result",
                                f"{len(checked['points'])} kept, {len(rejected)} rejected")
        span.set_attribute("nexus.memo.grounding_score", checked["grounding_score"]
                           if checked["grounding_score"] is not None else -1)
    checked["context"] = context
    return checked
