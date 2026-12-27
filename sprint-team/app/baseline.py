"""Базова лінія: один агент виконує роботу всієї команди за один виклик."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm
from pydantic import BaseModel

from .agents import LANGUAGE
from .nodes import capacity_points, normalize_estimates, parse_request
from .schemas import Capacity, Estimates, Risks, SprintPlan


class SoloResult(BaseModel):
    estimates: Estimates
    capacity: Capacity
    risks: Risks
    plan: SprintPlan


def build_solo_agent(model: BaseLlm | str) -> Agent:
    return Agent(
        name="solo",
        model=model,
        instruction=f"""
You are a whole scrum team in one person. Backlog items are numbered B1, B2, ...
in the order they are listed. For the planning request:
1) estimate EVERY item with 1, 2, 3, 5, 8 or 13 story points (1 point is about one
   focused person-day) and list dependencies between items;
2) for EVERY team member give available_days (minus vacations, adjusted for
   part-time) and focus_factor: 0.7 by default, 0.3-0.6 only for support duty,
   onboarding or many meetings;
3) list 2-6 risks tied to item ids, with a level and a concrete mitigation;
4) build a sprint plan: the capacity is the sum of available_days * focus_factor
   rounded down, the sum of points of selected items must not exceed it, an item is
   selected only with all its dependencies, use at least 70% of the capacity, add
   a risk action for every selected item with a high risk.
{LANGUAGE}
""",
        output_schema=SoloResult,
        output_key="solo",
    )


def solo_state(solo: dict, request: str) -> dict:
    """Зводить відповідь одного агента до того самого стану, що й у команди."""
    data, _ = parse_request(request)
    estimates, warnings = normalize_estimates(
        solo.get("estimates") or {}, data["backlog"]
    )
    return {
        **solo,
        "estimates": estimates,
        "estimate_warnings": warnings,
        "backlog": data["backlog"],
        "capacity_points": capacity_points(
            solo.get("capacity") or {}, data["sprint_days"]
        ),
        "drafts": 1,
        "stop_reason": "single call",
    }
