"""Координатор: делегування, яке обирає модель (тут — сценарій)."""

import asyncio
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app.coordinator import build_coordinator
from run_cli import run_once


class CallingLlm(BaseLlm):
    """Координатор викликає capacity_expert, отримує відповідь і підсумовує."""

    turn: int = 0

    async def generate_content_async(
        self, llm_request, stream=False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction or "")
        if "You are a capacity planner" in instruction:
            part = types.Part(text="- 7 SP")
        elif self.turn == 0:
            self.turn += 1
            part = types.Part(
                function_call=types.FunctionCall(
                    name="capacity_expert", args={"request": "10 днів, Оля"}
                )
            )
        else:
            part = types.Part(text="Підсумок: місткість 7 SP.")
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def test_coordinator_delegates_to_one_expert():
    agent = build_coordinator(CallingLlm(model="scripted"))
    result = asyncio.run(run_once(agent, "Яка місткість команди?"))
    authors = {s["author"] for s in result["trace"]}
    assert "capacity_expert" in authors
    assert not {"estimation_expert", "risk_expert"} & authors
    assert result["trace"][-1]["text"].startswith("Підсумок")
