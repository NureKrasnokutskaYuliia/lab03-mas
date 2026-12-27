"""Контракти даних між агентами: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field


class Estimate(BaseModel):
    id: str = Field(description="Backlog item id exactly as given, e.g. B1")
    points: int = Field(description="Story points, one of 1, 2, 3, 5, 8, 13")
    depends_on: list[str] = Field(
        description="Ids of backlog items that must be finished first; empty if none"
    )
    rationale: str = Field(description="One short sentence explaining the estimate")


class Estimates(BaseModel):
    items: list[Estimate] = Field(description="Exactly one entry per backlog item")


class Member(BaseModel):
    name: str = Field(description="Team member name exactly as in the request")
    available_days: float = Field(
        ge=0, description="Working days in the sprint after vacations and part-time"
    )
    focus_factor: float = Field(
        ge=0.3,
        le=0.9,
        description="Share of the day spent on sprint tasks (meetings, support excluded)",
    )
    reason: str = Field(description="Facts from the request behind these numbers")


class Capacity(BaseModel):
    members: list[Member] = Field(description="One entry per team member")


class Risk(BaseModel):
    item_id: str = Field(description="Backlog item id the risk belongs to")
    level: Literal["low", "medium", "high"]
    description: str = Field(description="What can go wrong with this item")
    mitigation: str = Field(description="Concrete action that reduces the risk")


class Risks(BaseModel):
    risks: list[Risk] = Field(description="2-6 most important risks")


class SprintPlan(BaseModel):
    sprint_goal: str = Field(description="One sentence: the value the sprint delivers")
    selected: list[str] = Field(
        description="Ids of items taken into the sprint, most important first"
    )
    risk_actions: list[str] = Field(
        description="Actions for high risks of selected items, each starts with the item id"
    )
    rationale: str = Field(
        description="Why these items were chosen and others deferred"
    )


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(
        description="Specific changes the scrum master must make"
    )
