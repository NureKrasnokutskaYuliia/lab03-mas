"""Мультиагентна система «Планування спринту» на графі ADK 2.x."""

import os

from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import gate, intake, limits, plan_check, publish, reject

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def build_model() -> Gemini:
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=5))


def build_workflow(model: BaseLlm | str) -> Workflow:
    a = build_agents(model)
    analysis = JoinNode(name="analysis")
    return Workflow(
        name="sprint_team",
        max_concurrency=2,
        edges=[
            ("START", intake),
            (
                intake,
                {"ok": (a["estimator"], a["capacity"], a["risk"]), "reject": reject},
            ),
            (a["estimator"], analysis),
            (a["capacity"], analysis),
            (a["risk"], analysis),
            (analysis, limits, a["scrum"], plan_check),
            (plan_check, {"ok": a["reviewer"], "fix": a["scrum"]}),
            (a["reviewer"], gate),
            (gate, {"revise": a["scrum"], "publish": publish}),
        ],
    )


root_agent = build_workflow(build_model())

app = App(root_agent=root_agent, name="app")
