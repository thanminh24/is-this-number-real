"""The kinds of final answer, and the checks before one is accepted."""

from app.core.causes import fits_direction
from app.core.change_tool import find_measured_change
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
NO_CAUSE = "the verdict is not_enough_evidence with the cause unknown."
CAUSE_WITHOUT_ALARM = {"normal": "none", "not_enough_evidence": "unknown"}
TEXT = {"type": "string"}
MOST_CHARTS = 4
CHART_KINDS = (
    "time",
    "ranking",
    "in_order",
    "share",
    "mix",
    "spread",
    "heatmap",
    "scatter",
)
REPLY_STYLE = (
    "The answer first, in two to five short sentences. Lines that start with"
    " '- ' make a list. A list that was asked for is complete, however long."
    " No SQL, no table names, no evidence numbers"
)
CHARTS = {
    "type": "array",
    "description": "The results that show the answer best as graphs. One is"
    " enough for a simple question, up to four for an overview, none when a"
    " graph adds nothing. time: a date, then a number. ranking: a name, then a"
    " number, largest first. in_order: steps or weekdays, then a number,"
    " in the order of the result. share: a pie, for at most six parts that"
    " make up one whole. mix: stacked bars, for a date and then one number"
    " column for each part. spread: a violin, for the result of"
    " weekday_spread. heatmap: a date or a name, then several number columns."
    " scatter: two numbers for each row",
    "items": {
        "type": "object",
        "properties": {
            "evidence": TEXT | {"description": "Such as E7"},
            "kind": {"type": "string", "enum": list(CHART_KINDS)},
        },
        "required": ["evidence", "kind"],
    },
}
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

REPLY_CLAIMS = CLAIMS | {
    "description": "Each fact behind the answer, with its evidence numbers."
    " For a long list, say how many items it has; never write it out again"
}


def check_claims(claims: object, run: Run | TaskRun) -> None:
    """Check that every claim names evidence that a real call produced.

    Args:
        claims: What the model sent, which can be of any type.
        run: The run, or the part of it, whose evidence counts.

    Raises:
        ToolError: There are no claims, or one names no real evidence.
    """
    if not isinstance(claims, list) or not claims:
        raise ToolError("Give at least one claim, as a list.")
    for claim in claims:
        if not isinstance(claim, dict) or not claim.get("text"):
            raise ToolError("Each claim needs text and evidence.")
        numbers = claim.get("evidence")
        if not isinstance(numbers, list) or not numbers:
            raise ToolError(f"No evidence for: {claim['text']}")
        named = [str(item) for item in numbers]
        unknown = [name for name in named if name not in run.evidence]
        if unknown:
            raise ToolError(
                f"No such evidence: {', '.join(unknown)}. Use a tool first,"
                " and name the number of its result."
            )


def check_verdict(verdict: str, cause: str) -> None:
    """Check that the verdict and the cause exist and belong together.

    Raises:
        ToolError: One is unknown, or they do not go together.
    """
    if verdict not in VERDICTS:
        raise ToolError(f"verdict must be one of: {', '.join(VERDICTS)}")
    if cause not in CAUSES:
        raise ToolError(f"cause must be one of: {', '.join(CAUSES)}")
    fixed_cause = CAUSE_WITHOUT_ALARM.get(verdict)
    if fixed_cause and cause != fixed_cause:
        raise ToolError(f"With {verdict}, the cause must be {fixed_cause}.")
    if not fixed_cause and cause in CAUSE_WITHOUT_ALARM.values():
        raise ToolError(
            f"With {verdict}, name the cause that the proof shows. When"
            f" nothing shows a cause, {NO_CAUSE}"
        )


def check_direction(cause: str, change: float | None) -> None:
    """Refuse a cause that can only lower a number when the number rose.

    Raises:
        ToolError: The cause and the change contradict each other.
    """
    if change is None or fits_direction(cause, change):
        return
    raise ToolError(
        f"The number rose by {change:.1%}, but {cause} can only lower it."
        " Name another cause only if the proof shows it. When nothing shows a"
        f" cause, {NO_CAUSE}"
    )


def explanation_tool(run: Run) -> Tool:
    """Build the tool that ends a why question with a verdict."""

    def submit(arguments: dict) -> str:
        check_claims(arguments["claims"], run)
        check_verdict(arguments["verdict"], arguments["cause"])
        check_direction(arguments["cause"], find_measured_change(run))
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
    """Build the tool that ends a question with one exact value."""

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


def check_charts(charts: object, run: Run) -> None:
    """Check that each graph is one of the results, drawn in a known way.

    Raises:
        ToolError: There are too many graphs, or one cannot be drawn.
    """
    if not isinstance(charts, list) or len(charts) > MOST_CHARTS:
        raise ToolError(f"charts must be a list of at most {MOST_CHARTS}.")
    for chart in charts:
        if not isinstance(chart, dict) or chart.get("kind") not in CHART_KINDS:
            raise ToolError(
                "Each chart needs evidence and a kind:"
                f" {', '.join(CHART_KINDS)}."
            )
        if chart.get("evidence") not in run.evidence:
            raise ToolError("Each chart must name an evidence number.")


def reply_tool(run: Run) -> Tool:
    """Build the tool that ends a question from the chat."""

    def submit(arguments: dict) -> str:
        if not str(arguments["text"]).strip():
            raise ToolError("The text is empty.")
        check_claims(arguments["claims"], run)
        check_charts(arguments["charts"], run)
        return "Accepted"

    properties = {
        "text": TEXT | {"description": REPLY_STYLE},
        "claims": REPLY_CLAIMS,
        "charts": CHARTS,
    }
    return Tool("submit_reply", "Send the reply.", properties, submit)


def findings_tool(run: TaskRun) -> Tool:
    """Build the tool with which a specialist reports to the lead."""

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
