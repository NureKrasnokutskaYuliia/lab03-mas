"""Модульні тести детермінованих функцій."""

from app.nodes import (
    capacity_points,
    normalize_estimates,
    parse_request,
    plan_issues,
    render_report,
    trim_plan,
)
from tests.fixtures import CAPACITY, ESTIMATES, OVERLOADED, PLAN, REQUEST, RISKS


def test_parse_request_numbers_backlog():
    data, errors = parse_request(REQUEST)
    assert errors == []
    assert data["sprint_days"] == 10 and len(data["team"]) == 2
    assert data["backlog"]["B2"] == "Форма запису"


def test_parse_request_lists_all_errors():
    _, errors = parse_request("Команда:\n- Оля\nБеклог:\n- одна задача")
    assert len(errors) == 2


def test_capacity_is_limited_by_sprint_and_rounded_down():
    members = [
        {"available_days": 30, "focus_factor": 0.7},
        {"available_days": 5, "focus_factor": 0.5},
    ]
    assert capacity_points({"members": members}, 10) == 9
    assert capacity_points(CAPACITY, 10) == 14


def test_normalize_estimates():
    raw = {
        "items": [
            {"id": "B1", "points": 4, "depends_on": ["B9", "B1", "B2"]},
            {"id": "B7", "points": 3, "depends_on": []},
        ]
    }
    result, warnings = normalize_estimates(raw, {"B1": "a", "B2": "b"})
    assert result["items"] == [{"id": "B1", "points": 5, "depends_on": ["B2"]}]
    assert len(warnings) == 3


def test_plan_issues():
    assert plan_issues(PLAN, ESTIMATES, 14) == []
    assert "перевищує місткість" in plan_issues(OVERLOADED, ESTIMATES, 14)[0]
    assert "залежить від B1" in plan_issues({"selected": ["B2"]}, ESTIMATES, 14)[0]
    assert "Невідомі" in plan_issues({"selected": ["B1", "B9"]}, ESTIMATES, 14)[0]
    assert "повторюються" in plan_issues({"selected": ["B1", "B1"]}, ESTIMATES, 14)[0]
    assert "порожній" in plan_issues({"selected": []}, ESTIMATES, 14)[0]


def test_trim_plan_removes_dependents_and_keeps_limit():
    plan, removed = trim_plan({"selected": ["B2", "B3", "B1"]}, ESTIMATES, 14)
    assert plan["selected"] == ["B3"] and removed == ["B2", "B1"]
    assert plan_issues(plan, ESTIMATES, 14) == []


def test_render_report_hides_decision_for_blind_review():
    data, _ = parse_request(REQUEST)
    state = {
        "plan": PLAN,
        "backlog": data["backlog"],
        "estimates": ESTIMATES,
        "capacity": CAPACITY,
        "risks": RISKS,
        "capacity_points": 14,
        "drafts": 1,
        "verdict": {"decision": "APPROVE"},
    }
    assert "## Рішення" in render_report(state)
    blind = render_report(state, with_decision=False)
    assert "## Рішення" not in blind and "| B3 | Сповіщення на пошту | 5 | — |" in blind
