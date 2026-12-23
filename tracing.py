"""Optional Sentry Agent Tracing for NEXUS.

Nothing happens unless SENTRY_DSN is set (environment variable, or a top-level
Streamlit secret, which Streamlit exposes as one). With it set, every
investigation becomes one trace:

    invoke_agent NEXUS
      execute_tool coingecko_token_data, jupiter_exit_quotes, solana_mint_info, ...
      invoke_agent Research / Liquidity / Security / Holders / Exit / Skeptic / Auditor
      invoke_agent Memo
        chat <model>            (recorded by Sentry's Google GenAI integration)
        execute_tool verify_memo (grounding score, rejected points and why)

Keys stay in the environment; nothing here writes them anywhere.
"""
import json
import os
from contextlib import contextmanager

_enabled = False

OP_AGENT = "gen_ai.invoke_agent"
OP_TOOL = "gen_ai.execute_tool"


def enabled():
    return _enabled


def init(component="app"):
    """Start Sentry once, if SENTRY_DSN is set. Returns whether tracing is on."""
    global _enabled
    if _enabled:
        return True
    # Values pasted with quotes (as in secrets.toml) still work.
    dsn = os.getenv("SENTRY_DSN", "").strip().strip('"').strip("'").strip()
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        return False

    import logging
    from sentry_sdk.integrations.logging import LoggingIntegration

    # Warnings and errors only: the app logs little, and nothing private.
    integrations = [LoggingIntegration(level=logging.WARNING)]
    try:
        from sentry_sdk.integrations.google_genai import GoogleGenAIIntegration
        integrations.append(GoogleGenAIIntegration())
    except Exception:  # integration missing in this SDK version: agent spans still work
        pass

    if not dsn.startswith(("https://", "http://")):
        print("SENTRY_DSN does not look like a Sentry DSN (it should start with https://); tracing is off.")
        return False
    try:
        _start(sentry_sdk, dsn, integrations, component)
    except Exception as error:  # a bad DSN must never stop the app or the scout
        print(f"Sentry could not start ({type(error).__name__}); tracing is off.")
        return False
    _enabled = True
    return True


def _start(sentry_sdk, dsn, integrations, component):
    sentry_sdk.init(
        dsn=dsn,
        # Every run is traced: the app and the scout make a few dozen runs a day.
        traces_sample_rate=1.0,
        # Prompts and memo text hold only public on-chain and CoinGecko data.
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        integrations=integrations,
        environment=component,
        _experiments={"agent_setup_complete": True},
    )
    sentry_sdk.set_tag("component", component)


class _NoSpan:
    def set_attribute(self, key, value):
        pass

    def set_attributes(self, attributes):
        pass


def _clean(value):
    """Attribute values Sentry accepts: str, bool, int, float (lists become JSON)."""
    if isinstance(value, (str, bool, int, float)):
        return value
    return json.dumps(value, default=str)[:4000]


@contextmanager
def _span(op, name, attributes):
    if not _enabled:
        yield _NoSpan()
        return
    import sentry_sdk

    attrs = {"sentry.op": op, "sentry.origin": "manual.nexus"}
    attrs.update({k: _clean(v) for k, v in attributes.items() if v is not None})
    with sentry_sdk.start_span(name=name, attributes=attrs) as span:
        yield span


def agent_span(agent_name, **attributes):
    """An agent step: gen_ai.invoke_agent with gen_ai.agent.name."""
    return _span(OP_AGENT, f"invoke_agent {agent_name}", {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": agent_name,
        **attributes,
    })


def tool_span(tool_name, agent_name="NEXUS", description=None, arguments=None):
    """A data fetch or check: gen_ai.execute_tool with gen_ai.tool.name."""
    return _span(OP_TOOL, f"execute_tool {tool_name}", {
        "gen_ai.operation.name": "execute_tool",
        "gen_ai.tool.name": tool_name,
        "gen_ai.agent.name": agent_name,
        "gen_ai.tool.description": description,
        "gen_ai.tool.call.arguments": arguments,
    })


def call_tool(tool_name, fn, *args, description=None, summary=None, **kwargs):
    """Run fn inside a tool span and record a short summary of what it returned."""
    arguments = {"args": [a for a in args if isinstance(a, (str, int, float, tuple))]}
    with tool_span(tool_name, description=description, arguments=arguments) as span:
        result = fn(*args, **kwargs)
        if summary is not None:
            try:
                span.set_attribute("gen_ai.tool.call.result", _clean(summary(result)))
            except Exception:
                pass
        if isinstance(result, dict) and result.get("ok") is False:
            span.set_attribute("nexus.tool.error", _clean(result.get("error", "failed")))
        return result
