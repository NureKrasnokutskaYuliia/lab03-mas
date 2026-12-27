"""Просунутий крок: координатор проти графа, 3 запити по 3 повтори.

uv run python -m eval.compare_coordinator  ->  eval/coordinator.json
"""

import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from run_cli import run_once

HERE = Path(__file__).parent
EXPERTS = ("estimation_expert", "capacity_expert", "risk_expert")
REPEATS = 3


def questions() -> list[dict]:
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    r1, r2 = requests[0]["request"], requests[1]["request"]
    return [
        {"id": "C1", "kind": "повний план", "request": "Сплануй спринт.\n" + r1},
        {
            "id": "C2",
            "kind": "лише місткість",
            "request": "Порахуй лише місткість команди.\n" + r2,
        },
        {
            "id": "C3",
            "kind": "лише ризики",
            "request": "Які ризики має цей беклог?\n" + r2,
        },
    ]


async def compare(agent, items: list[dict], pause: float = 2.0) -> list[dict]:
    rows = []
    for item in items:
        for repeat in range(1, REPEATS + 1):
            result = await run_once(agent, item["request"])
            called = [c for step in result["trace"] for c in step["calls"]]
            row = {
                "id": item["id"],
                "kind": item["kind"],
                "repeat": repeat,
                "experts": [e for e in EXPERTS if e in called],
                "llm_calls": sum(result["llm_calls"].values()),
                "tokens": sum(result["tokens"].values()),
                "seconds": result["seconds"],
                "answer": result["trace"][-1]["text"],
            }
            print({k: v for k, v in row.items() if k != "answer"}, flush=True)
            rows.append(row)
            await asyncio.sleep(pause)
    return rows


def main() -> None:
    load_dotenv()
    from app.agent import build_model
    from app.coordinator import build_coordinator

    rows = asyncio.run(compare(build_coordinator(build_model()), questions()))
    (HERE / "coordinator.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
