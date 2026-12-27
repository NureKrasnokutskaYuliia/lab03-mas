"""Експеримент: метрики обох систем рахуються однаково, без звернень до API."""

import asyncio

from app.agent import build_workflow
from app.baseline import build_solo_agent
from eval.run_experiment import experiment
from tests.fixtures import (
    APPROVE,
    CAPACITY,
    ESTIMATES,
    OVERLOADED,
    PLAN,
    REQUEST,
    RISKS,
)
from tests.scripted import ScriptedLlm


def test_experiment_compares_team_and_solo():
    model = ScriptedLlm(
        model="scripted",
        script={
            "whole scrum team": [
                {
                    "estimates": ESTIMATES,
                    "capacity": CAPACITY,
                    "risks": RISKS,
                    "plan": OVERLOADED,
                }
            ],
            "senior developer": [ESTIMATES],
            "capacity planner": [CAPACITY],
            "risk analyst": [RISKS],
            "a scrum master": [PLAN],
            "product owner": [APPROVE],
        },
    )
    requests = [{"id": "R1", "request": REQUEST}]
    runs = asyncio.run(
        experiment(build_workflow(model), build_solo_agent(model), requests, pause=0)
    )
    team, solo = (r["metrics"] for r in runs)
    assert team["llm_calls"] == 5 and solo["llm_calls"] == 1
    assert team["plan_issues"] == 0 and solo["plan_issues"] == 1
    assert team["planned"] == 13 and solo["planned"] == 21
    assert team["high_risks_uncovered"] == 0
