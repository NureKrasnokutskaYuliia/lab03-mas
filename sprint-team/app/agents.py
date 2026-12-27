"""LLM-агенти команди. Модель передається параметром: у тестах її підміняють."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm

from .schemas import Capacity, Estimates, Risks, SprintPlan, Verdict

LANGUAGE = "Write all text values in Ukrainian; keep item ids and names unchanged."


def build_agents(model: BaseLlm | str) -> dict[str, Agent]:
    estimator = Agent(
        name="estimator",
        model=model,
        description="Estimates backlog items in story points and finds dependencies.",
        instruction=f"""
You are a senior developer who estimates a sprint backlog.
The request with numbered backlog items is given as input.
Estimate EVERY item with one value from 1, 2, 3, 5, 8, 13.
1 story point is about one focused person-day.
List dependencies only between items of this backlog.
Do not choose items for the sprint and do not discuss team capacity.
{LANGUAGE}
""",
        output_schema=Estimates,
        output_key="estimates",
    )
    capacity_planner = Agent(
        name="capacity_planner",
        model=model,
        description="Extracts availability of every team member.",
        instruction=f"""
You are a capacity planner. The planning request is given as input.
For EVERY team member return available_days (sprint days minus vacations,
adjusted for part-time) and focus_factor: 0.7 by default, lower (0.3-0.6) only
if the request mentions support duty, onboarding or many meetings.
Do not calculate the total: the program does it. Do not estimate backlog items.
{LANGUAGE}
""",
        output_schema=Capacity,
        output_key="capacity",
    )
    risk_analyst = Agent(
        name="risk_analyst",
        model=model,
        description="Finds delivery risks of backlog items.",
        instruction=f"""
You are a risk analyst of a software project. The planning request is given as input.
List 2-6 risks that follow from this request, each tied to one backlog item id,
with a level and a concrete mitigation. Use level "high" only if the item can
fail the whole sprint. No generic advice, do not estimate or plan the items.
{LANGUAGE}
""",
        output_schema=Risks,
        output_key="risks",
    )
    scrum_master = Agent(
        name="scrum_master",
        model=model,
        description="Builds the sprint plan from estimates, capacity and risks.",
        instruction=f"""
You are a scrum master. Build ONE sprint plan.
Request: {{request}}
Estimates: {{estimates}}
Team capacity in story points (hard limit): {{capacity_points}}
Risks: {{risks}}
Rules: the sum of points of selected items must not exceed the capacity;
an item may be selected only together with all its dependencies;
use only existing ids; aim to use at least 70% of the capacity;
add a risk action for every selected item with a high risk;
do not write sums of points in the text: the program calculates them.
Feedback on the previous plan (empty on the first draft): {{feedback?}}
{LANGUAGE}
""",
        output_schema=SprintPlan,
        output_key="plan",
    )
    plan_reviewer = Agent(
        name="plan_reviewer",
        model=model,
        description="Accepts the plan or sends it back with comments.",
        instruction=f"""
You are a product owner who reviews the sprint plan.
Request: {{request}}
Estimates: {{estimates}}
Capacity in story points: {{capacity_points}}
Risks: {{risks}}
Plan: {{plan}}
The arithmetic and dependencies are already checked by the program, do not repeat it.
Return APPROVE only if the sprint goal matches the goal from the request, the
selected items really deliver this goal, no more important item was left out for
a less important one, and every high risk of a selected item has a concrete action.
Otherwise return REVISE with at most 4 specific comments that can be fulfilled
within the capacity. Do not write the plan yourself.
{LANGUAGE}
""",
        output_schema=Verdict,
        output_key="verdict",
    )
    return {
        "estimator": estimator,
        "capacity": capacity_planner,
        "risk": risk_analyst,
        "scrum": scrum_master,
        "reviewer": plan_reviewer,
    }
