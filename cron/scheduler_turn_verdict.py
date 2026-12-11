"""Turn-level failure evidence shared by cron execution and receipt recovery."""
import logging
from typing import Optional

CRON_FAILURE_MARKER = "[CRON_FAILURE]"


def _cron_failure_marker_error(text: str) -> Optional[str]:
    """Only the exact, standalone first line declares failure; keep the rest as evidence."""
    lines = (text or "").splitlines()
    if not lines or lines[0].rstrip() != CRON_FAILURE_MARKER:
        return None
    evidence = "\n".join(lines[1:]).strip()
    return evidence or "Cron agent reported failure."


def refused_turn_error(result: dict, final_response: str) -> Optional[str]:
    """Only positive refusals of every attempt declare a failed turn."""
    if _cron_failure_marker_error(final_response) is not None:
        return None
    attempted, refused = result.get("tool_calls_attempted"), result.get("tool_calls_refused")
    if attempted is None or attempted <= 0 or refused != attempted:
        return None
    logging.getLogger(__name__).info("Cron turn refused tools: %s", result.get("tool_calls_refused_names") or [])
    return ("Every tool call in this run was refused before it ran "
            "(by a plugin, guardrail, scope, terminal guard or approval policy); no work was done.")


ZERO_TOOL_RUN_ERROR = (
    "Cron agent run executed zero tool calls and the job does not opt out "
    "via allow_zero_tools — booking failed/unverified (zero-tool-ok rule, t_8aae088b)")


def zero_tool_run_error(result: dict, job: Optional[dict]) -> Optional[str]:
    """Fail an agent run that executed zero tool calls (never ``ok``).

    ``tool_calls_attempted`` is exported onto the result dict ONLY when non-zero
    (``agent/turn_tool_tally.py``), so a falsy value positively means no tool ran.
    Opt-outs: a job with ``allow_zero_tools`` (+ reviewed ``allow_zero_tools_reason``),
    or a ``no_agent`` script job (belt-and-suspenders: those return before the verdict).
    ``job`` may be None (unknown job) — that is a plain job with no opt-out, so it fails.
    """
    if result.get("tool_calls_attempted"):
        return None
    job = job or {}
    if job.get("allow_zero_tools") or job.get("no_agent"):
        return None
    return ZERO_TOOL_RUN_ERROR
