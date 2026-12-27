# lab03-mas

ЛР 3 «Мультиагентна система на Google ADK 2.x: графовий робочий процес і координація агентів».
Варіант 8: планування спринту.

| Шлях | Що це |
|---|---|
| `sprint-team/app/` | контракти, агенти, детерміновані вузли, граф, базова лінія, координатор |
| `sprint-team/tests/unit/` | 15 тестів з підмінною моделлю, без звернень до API |
| `sprint-team/run_cli.py` | запуск з термінала зі звітом і трасуванням |
| `sprint-team/traces/` | два трасування справжніх запусків |
| `sprint-team/eval/` | запити, результати експерименту, оцінка якості, порівняння з координатором |
| `MAS-CARD.md` | паспорт мультиагентної системи |
| `report/` | звіт (Typst і PDF) |

```bash
cd sprint-team
cp .env.example .env        # вставити ключ Gemini API
uv sync
uv run pytest -q tests/unit
uv run python run_cli.py @examples/R1.txt --mode team
uv run python -m eval.run_experiment
agents-cli playground
```

Звіт збирається з кореня репозиторію: `typst compile --root . report/ЛБ3_ШІуПІ_ПЗПІ-23-2_Краснокутська.typ`.
