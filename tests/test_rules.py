from types import SimpleNamespace
from datetime import datetime, timezone
import pytest
from pydantic import ValidationError
from backend.app.schemas import Creative, Metadata, Review, Screenplay, Timeline, StyleReading, Research
from backend.app.agents.qa import passed, fingerprint
from backend.app.agents.analyst import evaluate
from backend.app.harness.workflow import allowed
from backend.app.harness.policy import transition
from backend.app.scheduler import slots


@pytest.mark.parametrize("schema", [Creative, Metadata, Review, Screenplay, Timeline, StyleReading, Research])
def test_empty_agent_output_never_valid(schema):
    with pytest.raises(ValidationError):
        schema.model_validate({})


@pytest.mark.parametrize(
    "stage,tool",
    [
        ("SCRIPTING", "media_publish"),
        ("RESEARCH", "database"),
        ("ASSET_GENERATION", "shell"),
        ("QA", "approve"),
    ],
)
def test_tools_deny_unregistered(stage, tool):
    with pytest.raises(PermissionError):
        allowed(stage, tool)


def test_caption_validation():
    data = dict(
        caption="The observed story.",
        hashtags=["#space", "#SPACE"],
        keywords=["space"],
        opening_text="Look up",
        cta="Observe",
        pinned_comment=None,
    )
    with pytest.raises(ValidationError):
        Metadata(**data)
    data["hashtags"] = ["#unrelated tag"]
    with pytest.raises(ValidationError):
        Metadata(**data)


def test_mandatory_qa():
    checks = [dict(stage=i, status="PASS", evidence="actual measurements") for i in range(1, 11)]
    assert passed(checks)
    assert not passed(checks[:-1])
    assert not passed(checks[:-1] + [checks[0]])
    checks[2]["status"] = "WARNING"
    assert not passed(checks)
    assert fingerprint({"sha256": "v"}, {"caption": "a"}) != fingerprint({"sha256": "v"}, {"caption": "b"})


def test_forbidden_publish_jump():
    j = SimpleNamespace(state="RESEARCH")
    with pytest.raises(ValueError):
        transition(j, "PUBLISHING")
    transition(j, "STRATEGY")
    assert j.state == "STRATEGY"


def test_slot_alignment():
    at = datetime(2026, 1, 1, 18, 30, tzinfo=timezone.utc)  # midnight in Kolkata
    times = slots(at, 4, 3, "Asia/Kolkata")
    assert times[0].hour == 22 and times[0].minute == 30
    assert len(set(times)) == 3 and all(t > at for t in times)


def test_minimum_evidence_and_reach_normalization():
    rows = [
        {"arm": a, "metrics": {"saved": v, "reach": 100}} for a, v in [("A", 1), ("B", 3)] for _ in range(12)
    ]
    assert not evaluate(rows[:-1], "saved")
    r = evaluate(rows, "saved")
    assert r["difference"] == pytest.approx(0.02) and "Retest" in r["recommendation"]
    assert not evaluate([{"arm": "A", "metrics": {"reach": 0}}], "shares")
