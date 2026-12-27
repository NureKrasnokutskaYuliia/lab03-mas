"""Сліпа оцінка: перемішує плани обох систем і зводить бали.

uv run python -m eval.blind prepare  ->  eval/blind/review.md, scores.csv, key.json
uv run python -m eval.blind score    ->  eval/quality.json (після заповнення scores.csv)
"""

import csv
import json
import random
import sys
from pathlib import Path

from app.nodes import render_report

HERE = Path(__file__).parent
BLIND = HERE / "blind"
RUBRIC = """# Сліпа оцінка планів

Для кожного плану поставте бал 0, 1 або 2 у `scores.csv`:

- 2: задачі ведуть до цілі, оцінки й місткість реалістичні, немає вигаданих фактів, ризики корисні;
- 1: план придатний після правок (зайва або пропущена задача, загальні ризики, неточний факт);
- 0: план не досягає цілі або суперечить запиту.

Файл `key.json` не відкривайте до завершення оцінювання.
"""


def prepare() -> None:
    BLIND.mkdir(exist_ok=True)
    if (BLIND / "scores.csv").exists():
        sys.exit("scores.csv уже існує: видаліть його, якщо треба почати спочатку")
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    text, key, rows = [RUBRIC], {}, []
    for item in requests:
        systems = ["team", "solo"]
        random.SystemRandom().shuffle(systems)
        text.append(f"\n---\n\n# Запит {item['id']}\n\n```\n{item['request']}\n```\n")
        for label, system in zip("AB", systems, strict=True):
            run = json.loads(
                (HERE / "outputs" / f"{item['id']}_{system}.json").read_text(
                    encoding="utf-8"
                )
            )
            report = render_report(run["state"], with_decision=False)
            report = report.replace("\n## ", "\n#### ")
            report = report.replace(
                "# План спринту", f"## {item['id']}, план {label}", 1
            )
            text.append("\n" + report + "\n")
            key[f"{item['id']}{label}"] = system
            rows.append({"plan": f"{item['id']}{label}", "score": "", "comment": ""})
    (BLIND / "review.md").write_text("\n".join(text), encoding="utf-8")
    (BLIND / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    with open(BLIND / "scores.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["plan", "score", "comment"])
        writer.writeheader()
        writer.writerows(rows)


def score() -> None:
    key = json.loads((BLIND / "key.json").read_text(encoding="utf-8"))
    with open(BLIND / "scores.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if any(row["score"] not in ("0", "1", "2") for row in rows):
        sys.exit("Заповніть усі бали (0, 1 або 2) у eval/blind/scores.csv")
    quality = [
        {
            "id": row["plan"][:-1],
            "system": key[row["plan"]],
            "score": int(row["score"]),
            "comment": row["comment"] or "",
        }
        for row in rows
    ]
    (HERE / "quality.json").write_text(
        json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for system in ("team", "solo"):
        scores = [q["score"] for q in quality if q["system"] == system]
        print(system, sum(scores) / len(scores))


if __name__ == "__main__":
    {"prepare": prepare, "score": score}[sys.argv[1]]()
