"""Альтернативна архітектура: координатор сам вирішує, кого з експертів залучити."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm

from .agents import LANGUAGE


def build_coordinator(model: BaseLlm | str) -> Agent:
    def expert(name: str, description: str, focus: str) -> Agent:
        return Agent(
            name=name,
            model=model,
            description=description,
            mode="single_turn",
            instruction=f"You are a {focus}. Answer the delegated request briefly "
            f"and concretely, max 8 bullet points. {LANGUAGE}",
        )

    experts = [
        expert(
            "estimation_expert",
            "Estimates backlog items in story points, finds dependencies.",
            "senior developer who estimates tasks (1, 2, 3, 5, 8, 13 points)",
        ),
        expert(
            "capacity_expert",
            "Calculates team capacity from availability and focus factor.",
            "capacity planner (days * focus factor, 0.7 by default)",
        ),
        expert(
            "risk_expert",
            "Finds delivery risks of backlog items and mitigations.",
            "delivery risk analyst",
        ),
    ]
    return Agent(
        name="coordinator",
        model=model,
        instruction=f"""
You coordinate sprint planning experts: estimation_expert, capacity_expert, risk_expert.
For the user's request call only the experts whose competence is needed, pass each
of them a focused request with all facts they need, then merge their answers into one
consistent reply. If a sprint plan is requested, the sum of points must not exceed the
capacity. Do not answer expert questions yourself. Call each expert at most once.
{LANGUAGE}
""",
        sub_agents=experts,
    )
