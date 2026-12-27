"""Запуск системи з термінала зі збереженням звіту і трасування.

uv run python run_cli.py "запит" | @файл.txt [--mode team|solo|coordinator]
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

APP_NAME = "sprint_team"


async def run_once(agent, request: str) -> dict:
    """Виконує агента або граф один раз і повертає стан, трасування і метрики."""
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id="student"
    )
    trace, calls, tokens = [], defaultdict(int), defaultdict(int)
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=request)])
    async for event in runner.run_async(
        user_id="student", session_id=session.id, new_message=message
    ):
        parts = (event.content.parts or []) if event.content else []
        text = "".join(p.text or "" for p in parts)
        called = [p.function_call.name for p in parts if p.function_call]
        route = event.actions.route if event.actions else None
        from_graph = isinstance(agent, Workflow) and event.author == agent.name
        if event.usage_metadata or (
            (text or called) and event.author != "user" and not from_graph
        ):
            calls[event.author] += 1
        if event.usage_metadata:
            tokens[event.author] += event.usage_metadata.total_token_count or 0
        node = (event.node_info.path or "") if event.node_info else ""
        trace.append(
            {
                "t": round(time.perf_counter() - started, 2),
                "author": event.author,
                "node": node.split("/")[-1],
                "route": route,
                "calls": called,
                "text": text,
            }
        )
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="student", session_id=session.id
    )
    return {
        "state": dict(session.state),
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": dict(tokens),
        "seconds": round(time.perf_counter() - started, 2),
    }


def format_trace(result: dict) -> str:
    lines = [f"{'t, s':>6}  {'author':<18} {'node':<20} route"]
    for step in result["trace"]:
        route = step["route"] or (
            "call: " + ", ".join(step["calls"]) if step["calls"] else "-"
        )
        lines.append(f"{step['t']:>6}  {step['author']:<18} {step['node']:<20} {route}")
    lines.append(
        f"llm_calls: {result['llm_calls']}, tokens: {sum(result['tokens'].values())}, "
        f"time: {result['seconds']} s"
    )
    return "\n".join(lines)


def main() -> None:
    load_dotenv()
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent, solo_state
    from app.coordinator import build_coordinator
    from app.nodes import render_report

    parser = argparse.ArgumentParser()
    parser.add_argument("request", help="текст запиту або @шлях до файла")
    parser.add_argument(
        "--mode", choices=["team", "solo", "coordinator"], default="team"
    )
    args = parser.parse_args()
    request = args.request
    if request.startswith("@"):
        request = Path(request[1:]).read_text(encoding="utf-8")
    build = {
        "team": build_workflow,
        "solo": build_solo_agent,
        "coordinator": build_coordinator,
    }[args.mode]
    result = asyncio.run(run_once(build(build_model()), request))
    state = result["state"]
    if args.mode == "solo" and "solo" in state:
        report = render_report(solo_state(state["solo"], request), with_decision=False)
    else:
        report = state.get("report") or result["trace"][-1]["text"]
    print(report)
    print("\n" + format_trace(result))
    out = Path("runs") / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.mode}_report.md").write_text(report, encoding="utf-8")
    (out / f"{args.mode}_trace.txt").write_text(format_trace(result), encoding="utf-8")
    (out / f"{args.mode}_trace.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(f"saved: {out}")


if __name__ == "__main__":
    main()
