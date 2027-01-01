"""Check the loop, the tools and the proof rules without a model server."""

import json
from pathlib import Path

import pytest
from conftest import BikeCompany, connect_as_owner
from scripted_model import ScriptedModel, reply_with

from app.core.documents import DocumentFolder
from app.core.engine import run_agent
from app.core.loop import CUT_SHORT, MOST_FAILED_STEPS, Agent, AgentError
from app.core.reports import check_claims, check_verdict, explanation_tool
from app.core.run import Run
from app.core.tools import (
    MOST_CUT_IN_A_ROW,
    Tool,
    ToolError,
    document_tools,
    sql_tool,
)
from app.company.database import Database

ECHO = Tool("echo", "Repeat.", {"word": {}}, lambda given: given["word"], True)
REPORT = {
    "verdict": "business",
    "cause": "price_change",
    "summary": "One store closed.",
    "claims": [{"text": "It closed.", "evidence": ["E1"]}],
    "next_step": "Call the store.",
}
UNPROVEN = REPORT | {"claims": [{"text": "Trust me.", "evidence": ["E9"]}]}


def work(model: ScriptedModel, token_limit: int = 10_000) -> tuple[dict, Run]:
    run = Run(model, token_limit)
    agent = Agent("tester", "Work.", (ECHO,), explanation_tool(run))
    return run_agent(agent, "Why?", run), run


@pytest.mark.usefixtures("engine")
def test_returns_the_report_and_keeps_the_evidence() -> None:
    model = ScriptedModel(
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", REPORT)),
    )
    report, run = work(model)
    assert report == REPORT
    assert run.evidence["E1"].result == "closed"
    last_message = model.requests[1][0][-1]
    assert last_message["content"] == "Evidence E1\nclosed"
    assert run.share_used == pytest.approx(0.02)


@pytest.mark.usefixtures("engine")
def test_a_claim_with_invented_evidence_goes_back_to_the_agent() -> None:
    model = ScriptedModel(
        reply_with(("submit_report", UNPROVEN)),
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", REPORT)),
    )
    report, _ = work(model)
    assert report == REPORT
    assert "No such evidence: E9" in model.requests[1][0][-1]["content"]


@pytest.mark.usefixtures("engine")
def test_bad_calls_become_messages_not_crashes() -> None:
    model = ScriptedModel(
        reply_with(("no_such_tool", {}), ("echo", {})),
        reply_with(text="Let me think."),
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", REPORT)),
    )
    report, run = work(model)
    assert report == REPORT
    texts = [event["text"] for event in run.events if event["kind"] == "failed"]
    assert sorted(texts) == [
        "Error: Missing: word.",
        "Error: There is no tool no_such_tool now.",
    ]


@pytest.mark.usefixtures("engine")
def test_a_list_sent_as_text_is_unpacked() -> None:
    as_text = REPORT | {"claims": json.dumps(REPORT["claims"])}
    model = ScriptedModel(
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", as_text)),
    )
    report, _ = work(model)
    assert report == REPORT


@pytest.mark.usefixtures("engine")
@pytest.mark.parametrize("last", ["}", "", "]", "}]"])
def test_a_report_packed_inside_its_own_list_is_unpacked(last: str) -> None:
    """Models often close the packed text with the wrong bracket."""
    rest = {name: REPORT[name] for name in REPORT if name != "claims"}
    inside = f"{json.dumps(REPORT['claims'])}, {json.dumps(rest)[1:-1]}{last}"
    model = ScriptedModel(
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", {"claims": inside})),
    )
    report, _ = work(model)
    assert report == REPORT


def test_an_argument_in_its_own_place_wins_over_a_packed_one() -> None:
    inside = json.dumps(REPORT["claims"]) + ', "verdict": "data"}'
    tool = explanation_tool(Run(ScriptedModel()))
    given = tool.read(REPORT | {"claims": inside})
    assert given["verdict"] == REPORT["verdict"]


@pytest.mark.usefixtures("engine")
def test_near_the_limit_only_the_finish_tool_is_left() -> None:
    model = ScriptedModel(
        reply_with(("echo", {"word": "closed"})),
        reply_with(("submit_report", REPORT)),
    )
    work(model, token_limit=110)
    assert model.requests[1][1] == ["submit_report"]


@pytest.mark.usefixtures("engine")
def test_the_same_failure_again_and_again_ends_the_work() -> None:
    bad = reply_with(("echo", {}))
    model = ScriptedModel(
        reply_with(("echo", {"word": "closed"})),
        *[bad] * MOST_FAILED_STEPS,
        reply_with(("submit_report", REPORT)),
    )
    report, _ = work(model)
    assert report == REPORT
    assert model.requests[-1][1] == ["submit_report"]


@pytest.mark.usefixtures("engine")
def test_the_same_call_again_and_again_cuts_the_work_short() -> None:
    same = reply_with(("echo", {"word": "closed"}))
    done = reply_with(("submit_report", REPORT))
    model = ScriptedModel(same, same, same, done)
    run = Run(model, 10_000)
    agent = Agent(
        "tester", "Work.", (ECHO,), explanation_tool(run), most_repeats=3
    )
    report = run_agent(agent, "Why?", run)
    assert report == REPORT | {CUT_SHORT: True}
    assert model.requests[3][1] == ["submit_report"]


@pytest.mark.usefixtures("engine")
def test_different_calls_are_never_cut_short() -> None:
    words = ("a", "b", "c", "d")
    calls = [reply_with(("echo", {"word": word})) for word in words]
    model = ScriptedModel(*calls, reply_with(("submit_report", REPORT)))
    run = Run(model, 10_000)
    agent = Agent(
        "tester", "Work.", (ECHO,), explanation_tool(run), most_repeats=3
    )
    assert run_agent(agent, "Why?", run) == REPORT


@pytest.mark.usefixtures("engine")
def test_gives_up_when_no_report_is_acceptable() -> None:
    model = ScriptedModel(
        *[reply_with(("submit_report", UNPROVEN)) for _ in range(4)]
    )
    with pytest.raises(AgentError):
        work(model, token_limit=100)


@pytest.mark.parametrize(
    ("verdict", "cause"),
    [
        ("maybe", "none"),
        ("normal", "price_change"),
        ("data", "unknown"),
        ("business", "bad_luck"),
    ],
)
def test_refuses_answers_that_do_not_fit(verdict: str, cause: str) -> None:
    with pytest.raises(ToolError):
        check_verdict(verdict, cause)


def test_documents_outside_the_folder_stay_closed(tmp_path: Path) -> None:
    (tmp_path / "secret.md").write_text("answers")
    folder = tmp_path / "documents"
    folder.mkdir()
    (folder / "strike.md").write_text("# Drivers strike\n\nNo deliveries.")
    (folder / "truth.json").write_text("strike")
    search, read = document_tools(DocumentFolder(folder))
    found = search.run({"words": "strike deliveries"})
    assert found.startswith("1 of 1 documents match.\n\n[strike.md]")
    assert "No deliveries" in read.run({"name": "strike.md"})
    for name in ("../secret.md", "truth.json"):
        with pytest.raises(ToolError, match="No such document"):
            read.run({"name": name})


def test_sql_tool_explains_mistakes(bike_company: BikeCompany) -> None:
    database = Database(bike_company.reader_address, bike_company.schema)
    tool = sql_tool("query_data", "Query.", database)
    text = tool.run({"query": 'SELECT count(*) AS rides FROM "Rides"'})
    assert text == "rides\n120"
    with pytest.raises(ToolError, match="does not exist"):
        tool.run({"query": "SELECT nothing_here FROM rides"})


def test_a_query_must_say_what_happens_to_empty_values(
    bike_company: BikeCompany,
) -> None:
    with connect_as_owner() as owner:
        owner.execute(
            f"CREATE TABLE {bike_company.schema}.ticket_rules AS SELECT * FROM"
            " (VALUES (1, 'A'), (2, NULL)) AS fare (price, zone)"
        )
    database = Database(bike_company.owner_address, bike_company.schema)
    tool = sql_tool("query_data", "Query.", database)
    in_zone = "SELECT price FROM ticket_rules WHERE zone = 'A'"
    with pytest.raises(ToolError, match="no value in zone"):
        tool.run({"query": in_zone})
    on_purpose = f"{in_zone} AND zone IS NOT NULL"
    assert tool.run({"query": on_purpose}) == "price\n1"
    assert tool.run({"query": f"{in_zone} OR zone IS NULL"}) == "price\n1\n2"


def test_a_long_table_cannot_be_read_page_by_page(
    bike_company: BikeCompany,
) -> None:
    """A result that fits starts the count again."""
    database = Database(bike_company.reader_address, bike_company.schema)
    tool = sql_tool("query_data", "Query.", database)
    page = {"query": 'SELECT ride_id FROM "Rides"'}
    total = {"query": 'SELECT count(*) AS rides FROM "Rides"'}
    for _ in range(MOST_CUT_IN_A_ROW):
        assert "only the first 50 rows" in tool.run(page)
    with pytest.raises(ToolError, match="piece by piece"):
        tool.run(page)
    assert tool.run(total) == "rides\n120"
    assert "only the first 50 rows" in tool.run(page)


def test_every_part_of_a_long_document_can_be_read(tmp_path: Path) -> None:
    lines = [f"Rule {number} says nothing new." for number in range(2000)]
    (tmp_path / "manual.md").write_text("\n".join([*lines, "Discount: 7%"]))
    folder = DocumentFolder(tmp_path)
    assert folder.names[-1] == "manual.md (part 2 of 2)"
    assert "[manual.md (part 2 of 2)]" in folder.search("discount")
    assert folder.read(folder.names[-1]).endswith("Discount: 7%")
    whole = "".join(folder.read(name) for name in folder.names)
    assert whole == (tmp_path / "manual.md").read_text()


def test_evidence_of_the_wrong_type_goes_back_to_the_agent() -> None:
    claims = [{"text": "Sales fell.", "evidence": [["E1"]]}]
    with pytest.raises(ToolError, match="No such evidence"):
        check_claims(claims, Run(ScriptedModel()))
