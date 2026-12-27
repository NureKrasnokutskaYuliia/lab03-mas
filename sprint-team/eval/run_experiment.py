"""Експеримент: команда агентів проти одного агента на тих самих запитах.

uv run python -m eval.run_experiment  ->  eval/results.json, eval/results.csv, eval/outputs/
"""

import asyncio
import csv
import json
from pathlib import Path

from dotenv import load_dotenv

from app.baseline import solo_state
from app.nodes import plan_issues, plan_points, render_report
from run_cli import format_trace, run_once

HERE = Path(__file__).parent


def metrics(state: dict, result: dict) -> dict:
    """Детерміновані ознаки якості плану і вартість запуску."""
    plan, estimates = state.get("plan") or {}, state.get("estimates") or {}
    capacity = state.get("capacity_points", 0)
    selected = plan.get("selected") or []
    risks = (state.get("risks") or {}).get("risks", [])
    actions = " ".join(plan.get("risk_actions") or [])
    high = {r["item_id"] for r in risks if r["level"] == "high"} & set(selected)
    planned = plan_points(plan, estimates)
    return {
        "capacity": capacity,
        "planned": planned,
        "load": round(planned / capacity, 2) if capacity else None,
        "plan_issues": len(plan_issues(plan, estimates, capacity)),
        "estimated_items": len(estimates.get("items", [])),
        "risks": len(risks),
        "high_risks_uncovered": sum(key not in actions for key in high),
        "drafts": state.get("drafts", 1),
        "stop_reason": state.get("stop_reason"),
        "llm_calls": sum(result["llm_calls"].values()),
        "tokens": sum(result["tokens"].values()),
        "seconds": result["seconds"],
    }


async def experiment(
    team, solo, requests: list[dict], pause: float = 2.0
) -> list[dict]:
    runs = []
    for item in requests:
        for system, agent in (("team", team), ("solo", solo)):
            result = await run_once(agent, item["request"])
            state = result["state"]
            if system == "solo":
                state = solo_state(state.get("solo") or {}, item["request"])
            row = {"id": item["id"], "system": system, **metrics(state, result)}
            print(row, flush=True)
            runs.append({"metrics": row, "state": state, "result": result})
            await asyncio.sleep(pause)
    return runs


def main() -> None:
    load_dotenv()
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent

    model = build_model()
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    runs = asyncio.run(
        experiment(build_workflow(model), build_solo_agent(model), requests)
    )
    out = HERE / "outputs"
    out.mkdir(exist_ok=True)
    for run in runs:
        name = f"{run['metrics']['id']}_{run['metrics']['system']}"
        report = render_report(
            run["state"], with_decision=run["metrics"]["system"] == "team"
        )
        (out / f"{name}.md").write_text(report, encoding="utf-8")
        (out / f"{name}_trace.txt").write_text(
            format_trace(run["result"]), encoding="utf-8"
        )
        (out / f"{name}.json").write_text(
            json.dumps(run, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
    rows = [run["metrics"] for run in runs]
    (HERE / "results.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
