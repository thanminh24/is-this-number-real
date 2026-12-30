"""The kinds of final answer, and the checks before one is accepted."""

from app.core.run import Run, TaskRun
from app.core.tools import Tool, ToolError

VERDICTS = ("business", "data", "normal", "not_enough_evidence")
CAUSES = (
    "customer_stopped",
    "price_change",
    "out_of_stock",
    "promotion_ended",
    "local_event",
    "delivery_problem",
    "incomplete_load",
    "repeated_load",
    "late_load",
    "missing_group",
    "wrong_currency",
    "returns_error",
    "none",
    "unknown",
)
CAUSE_WITHOUT_ALARM = {"normal": "none", "not_enough_evidence": "unknown"}
TEXT = {"type": "string"}
NO_CHART = "none"
REPLY_STYLE = (
    "The answer first, in two to five short sentences. Lines that start with"
    " '- ' make a list. No SQL, no table names, no evidence numbers"
)
CHART_CHOICE = (
    "The evidence number of the one result that shows the answer best as bars:"
    " a date or a name in the first column, then a number. Otherwise none"
)
CLAIMS = {
    "type": "array",
    "description": "Each fact behind the answer, with its evidence numbers",
    "items": {
        "type": "object",
        "properties": {
            "text": TEXT,
            "evidence": {
                "type": "array",
                "items": TEXT | {"description": "Such as E7"},
            },
        },
        "required": ["text", "evidence"],
    },
}


def check_claims(claims: object, run: Run | TaskRun) -> None:
    """Every claim must name evidence that a real call produced."""
    if not isinstance(claims, list) or not claims:
        raise ToolError("Give at least one claim, as a list.")
    for claim in claims:
        if not isinstance(claim, dict) or not claim.get("text"):
            raise ToolError("Each claim needs text and evidence.")
        numbers = claim.get("evidence")
        if not isinstance(numbers, list) or not numbers:
            raise ToolError(f"No evidence for: {claim['text']}")
        unknown = [str(item) for item in numbers if item not in run.evidence]
        if unknown:
            raise ToolError(
                f"No such evidence: {', '.join(unknown)}. Use a tool first,"
                " and name the number of its result."
            )


def check_verdict(verdict: str, cause: str) -> None:
    if verdict not in VERDICTS:
        raise ToolError(f"verdict must be one of: {', '.join(VERDICTS)}")
    if cause not in CAUSES:
        raise ToolError(f"cause must be one of: {', '.join(CAUSES)}")
    fixed_cause = CAUSE_WITHOUT_ALARM.get(verdict)
    if fixed_cause and cause != fixed_cause:
        raise ToolError(f"With {verdict}, the cause must be {fixed_cause}.")
    if not fixed_cause and cause in CAUSE_WITHOUT_ALARM.values():
        raise ToolError(f"With {verdict}, name a real cause.")


def explanation_tool(run: Run) -> Tool:
    def submit(arguments: dict) -> str:
        check_claims(arguments["claims"], run)
        check_verdict(arguments["verdict"], arguments["cause"])
        return "Accepted"

    properties = {
        "claims": CLAIMS,
        "verdict": {"type": "string", "enum": list(VERDICTS)},
        "cause": {"type": "string", "enum": list(CAUSES)},
        "summary": TEXT | {"description": "Two sentences for a manager"},
        "next_step": TEXT | {"description": "What someone should do now"},
    }
    return Tool(
        "submit_report",
        "Give the report.",
        properties,
        submit,
        optional=("next_step",),
    )


def answer_tool(run: Run) -> Tool:
    def submit(arguments: dict) -> str:
        if not str(arguments["answer"]).strip():
            raise ToolError("The answer is empty.")
        check_claims(arguments["claims"], run)
        return "Accepted"

    properties = {
        "answer": TEXT | {"description": "Only the value asked for"},
        "claims": CLAIMS,
    }
    return Tool("submit_answer", "Give the answer.", properties, submit)


def check_chart(chart: str, run: Run) -> None:
    if chart != NO_CHART and chart not in run.evidence:
        raise ToolError(f"chart must be {NO_CHART} or an evidence number.")


def reply_tool(run: Run) -> Tool:
    def submit(arguments: dict) -> str:
        if not str(arguments["text"]).strip():
            raise ToolError("The text is empty.")
        check_claims(arguments["claims"], run)
        check_chart(arguments["chart"], run)
        return "Accepted"

    properties = {
        "text": TEXT | {"description": REPLY_STYLE},
        "claims": CLAIMS,
        "chart": TEXT | {"description": CHART_CHOICE},
    }
    return Tool("submit_reply", "Send the reply.", properties, submit)


def findings_tool(run: TaskRun) -> Tool:
    def submit(arguments: dict) -> str:
        if arguments["findings"] != []:
            check_claims(arguments["findings"], run)
        elif not str(arguments["not_found"]).strip():
            raise ToolError("Say what you could not find out.")
        return "Accepted"

    properties = {
        "findings": CLAIMS,
        "not_found": TEXT | {"description": "What you could not find out"},
    }
    return Tool("report_findings", "Report back.", properties, submit)
