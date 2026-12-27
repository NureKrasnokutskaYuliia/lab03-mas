"""Тести оркестрації графа на підмінній моделі."""

import asyncio

from app.agent import build_workflow
from app.nodes import MAX_DRAFTS, plan_points
from run_cli import run_once
from tests.fixtures import (
    APPROVE,
    CAPACITY,
    ESTIMATES,
    OVERLOADED,
    PLAN,
    REQUEST,
    REVISE,
    RISKS,
)
from tests.scripted import ScriptedLlm

ANALYSTS = ["capacity planner", "risk analyst", "senior developer"]


def run(plans, verdicts, request=REQUEST):
    model = ScriptedLlm(
        model="scripted",
        script={
            "senior developer": [ESTIMATES],
            "capacity planner": [CAPACITY],
            "risk analyst": [RISKS],
            "a scrum master": list(plans),
            "product owner": list(verdicts),
        },
    )
    return asyncio.run(run_once(build_workflow(model), request)), model


def routes(result, node):
    return [
        s["route"]
        for s in result["trace"]
        if s["node"].startswith(node + "@") and s["route"]
    ]


def test_approved_on_first_round():
    result, model = run([PLAN], [APPROVE])
    state = result["state"]
    assert state["stop_reason"] == "approved" and state["drafts"] == 1
    assert state["capacity_points"] == 14
    assert "13 SP з 14 SP" in state["report"]
    assert sorted(model.calls[:3]) == ANALYSTS
    assert model.calls[3:] == ["a scrum master", "product owner"]


def test_revise_loop_passes_feedback_to_scrum_master():
    result, model = run([PLAN], [REVISE, APPROVE])
    assert result["state"]["drafts"] == 2
    assert result["state"]["stop_reason"] == "approved"
    prompts = [p for p in model.prompts if "a scrum master" in p]
    assert REVISE["comments"][0] not in prompts[0]
    assert REVISE["comments"][0] in prompts[1]


def test_loop_is_bounded():
    result, model = run([PLAN], [REVISE])
    assert result["state"]["stop_reason"] == "max_drafts"
    assert model.calls.count("product owner") == MAX_DRAFTS
    assert routes(result, "gate") == ["revise"] * (MAX_DRAFTS - 1) + ["publish"]


def test_overloaded_plan_returns_to_author_without_reviewer():
    result, model = run([OVERLOADED, PLAN], [APPROVE])
    assert model.calls[3:] == ["a scrum master", "a scrum master", "product owner"]
    assert routes(result, "plan_check") == ["fix", "ok"]
    assert "Сума 21 SP перевищує місткість 14 SP" in model.prompts[4]


def test_always_overloaded_plan_is_trimmed_by_program():
    result, model = run([OVERLOADED], [APPROVE])
    state = result["state"]
    assert model.calls.count("a scrum master") == MAX_DRAFTS
    assert state["trimmed"] == ["B3", "B4"]
    assert plan_points(state["plan"], state["estimates"]) <= state["capacity_points"]


def test_bad_request_is_rejected_without_llm():
    result, model = run([PLAN], [APPROVE], request="сплануй спринт")
    assert model.calls == []
    assert any("Запит відхилено" in s["text"] for s in result["trace"])
    assert "report" not in result["state"]
