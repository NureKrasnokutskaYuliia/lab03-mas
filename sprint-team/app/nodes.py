"""Детерміновані вузли графа: перевірки, обчислення і маршрутизація без LLM."""

import re

from google.adk import Context, Event

MAX_DRAFTS = 3
MAX_REQUEST_CHARS = 4000
MIN_BACKLOG = 3
FIBONACCI = (1, 2, 3, 5, 8, 13)
SPRINT_DAYS = re.compile(r"(\d+)\s+робоч\w*\s+д", re.IGNORECASE)
SECTION = re.compile(r"^\s*(команда|беклог)\s*:\s*$", re.IGNORECASE)
BULLET = re.compile(r"^\s*[-*•]\s+(.+)$")


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def parse_request(text: str) -> tuple[dict, list[str]]:
    """Розбирає запит на тривалість, команду і беклог; повертає дані та помилки."""
    sections: dict[str, list[str]] = {"команда": [], "беклог": []}
    current = None
    for line in text.splitlines():
        if header := SECTION.match(line):
            current = header.group(1).lower()
        elif current and (bullet := BULLET.match(line)):
            sections[current].append(bullet.group(1).strip())
    days = SPRINT_DAYS.search(text)
    errors = []
    if len(text) > MAX_REQUEST_CHARS:
        errors.append(f"запит довший за {MAX_REQUEST_CHARS} символів")
    if not days or not 1 <= int(days.group(1)) <= 30:
        errors.append("вкажіть тривалість спринту, наприклад «Спринт: 10 робочих днів»")
    if not sections["команда"]:
        errors.append("немає розділу «Команда:» зі списком учасників")
    if len(sections["беклог"]) < MIN_BACKLOG:
        errors.append(f"у розділі «Беклог:» менше {MIN_BACKLOG} задач")
    data = {
        "sprint_days": int(days.group(1)) if days else 0,
        "team": sections["команда"],
        "backlog": {f"B{i}": t for i, t in enumerate(sections["беклог"], 1)},
    }
    return data, errors


def numbered_request(text: str, backlog: dict[str, str]) -> str:
    """Дописує до запиту беклог з ідентифікаторами, на які посилаються агенти."""
    items = "\n".join(f"{key}: {title}" for key, title in backlog.items())
    return f"{text}\n\nЗадачі з ідентифікаторами:\n{items}"


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє запит користувача і готує стан."""
    text = as_text(node_input).strip()
    data, errors = parse_request(text)
    if errors:
        return Event(route="reject", output="; ".join(errors))
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["plan_issues"] = []
    ctx.state["trimmed"] = []
    ctx.state["backlog"] = data["backlog"]
    ctx.state["sprint_days"] = data["sprint_days"]
    ctx.state["request"] = numbered_request(text, data["backlog"])
    return Event(route="ok", output=ctx.state["request"])


def normalize_estimates(estimates: dict, backlog: dict) -> tuple[dict, list[str]]:
    """Лишає наявні задачі, округлює оцінки вгору до ряду Фібоначчі."""
    items, warnings = {}, []
    for item in estimates.get("items", []):
        key = item["id"]
        if key not in backlog or key in items:
            warnings.append(f"Оцінку «{key}» відкинуто: невідома або повторна задача.")
            continue
        points = next((f for f in FIBONACCI if f >= item["points"]), FIBONACCI[-1])
        if points != item["points"]:
            warnings.append(f"{key}: оцінку {item['points']} замінено на {points}.")
        depends = [d for d in item.get("depends_on", []) if d in backlog and d != key]
        items[key] = {**item, "points": points, "depends_on": depends}
    for key in backlog:
        if key not in items:
            warnings.append(f"{key}: немає оцінки, задачу не можна взяти у спринт.")
    return {"items": list(items.values())}, warnings


def capacity_points(capacity: dict, sprint_days: int) -> int:
    """Місткість команди: сума днів, помножених на фокус-фактор, округлена вниз."""
    total = sum(
        min(m["available_days"], sprint_days) * m["focus_factor"]
        for m in capacity.get("members", [])
    )
    return int(total + 1e-9)


def limits(ctx: Context, node_input) -> Event:
    """Після збирання гілок рахує місткість і приводить оцінки до ряду Фібоначчі."""
    estimates, warnings = normalize_estimates(
        ctx.state.get("estimates") or {}, ctx.state["backlog"]
    )
    ctx.state["estimates"] = estimates
    ctx.state["estimate_warnings"] = warnings
    points = capacity_points(ctx.state.get("capacity") or {}, ctx.state["sprint_days"])
    ctx.state["capacity_points"] = points
    return Event(output={"capacity_points": points, "warnings": warnings})


def plan_issues(plan: dict, estimates: dict, capacity: int) -> list[str]:
    """Обов'язкові вимоги до плану, які перевіряє код, а не модель."""
    known = {e["id"]: e for e in estimates.get("items", [])}
    selected = plan.get("selected") or []
    issues = []
    if not selected:
        issues.append("План порожній: не вибрано жодної задачі.")
    if len(set(selected)) != len(selected):
        issues.append("Задачі у плані повторюються.")
    if unknown := [s for s in selected if s not in known]:
        issues.append(f"Невідомі або неоцінені задачі: {', '.join(unknown)}.")
    total = plan_points(plan, estimates)
    if total > capacity:
        issues.append(f"Сума {total} SP перевищує місткість {capacity} SP.")
    for key in selected:
        missing = [
            d for d in known.get(key, {}).get("depends_on", []) if d not in selected
        ]
        if missing:
            issues.append(
                f"{key} залежить від {', '.join(missing)}, яких немає у плані."
            )
    return issues


def plan_points(plan: dict, estimates: dict) -> int:
    points = {e["id"]: e["points"] for e in estimates.get("items", [])}
    return sum(points.get(key, 0) for key in plan.get("selected") or [])


def trim_plan(plan: dict, estimates: dict, capacity: int) -> tuple[dict, list[str]]:
    """Останній захист: прибирає задачі з кінця плану, доки він не стане коректним."""
    known = {e["id"]: e for e in estimates.get("items", [])}
    original = plan.get("selected") or []
    selected = [k for k in dict.fromkeys(original) if k in known]
    while selected:
        orphan = next(
            (k for k in selected if set(known[k]["depends_on"]) - set(selected)), None
        )
        if orphan:
            selected.remove(orphan)
        elif sum(known[k]["points"] for k in selected) > capacity:
            selected.pop()
        else:
            break
    removed = [k for k in dict.fromkeys(original) if k not in selected]
    return {**plan, "selected": selected}, removed


def plan_check(ctx: Context, node_input) -> Event:
    """Некоректний план повертає scrum master без витрат на рецензента."""
    ctx.state["drafts"] = ctx.state.get("drafts", 0) + 1
    plan = node_input or {}
    estimates, capacity = ctx.state["estimates"], ctx.state["capacity_points"]
    issues = plan_issues(plan, estimates, capacity)
    ctx.state["plan_issues"] = issues
    ctx.state["trimmed"] = []
    if issues and ctx.state["drafts"] < MAX_DRAFTS:
        ctx.state["feedback"] = "Виправ план: " + " ".join(issues)
        return Event(route="fix", output=issues)
    if issues:
        plan, removed = trim_plan(plan, estimates, capacity)
        ctx.state["plan"] = plan
        ctx.state["trimmed"] = removed
    return Event(route="ok", output=plan)


def gate(ctx: Context, node_input) -> Event:
    """Рішення рецензента і ліміт чернеток визначають, куди йти далі."""
    verdict = node_input or {}
    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if ctx.state.get("drafts", 0) >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=verdict)
    ctx.state["feedback"] = "; ".join(verdict.get("comments", []))
    return Event(route="revise", output=verdict)


def render_report(state: dict, with_decision: bool = True) -> str:
    """Збирає підсумковий Markdown зі стану сесії."""
    plan = state.get("plan") or {}
    backlog = state.get("backlog") or {}
    estimates = state.get("estimates") or {}
    known = {e["id"]: e for e in estimates.get("items", [])}
    selected = plan.get("selected") or []
    capacity = state.get("capacity_points", 0)

    def row(key: str) -> str:
        item = known.get(key, {})
        depends = ", ".join(item.get("depends_on", [])) or "—"
        return f"| {key} | {backlog.get(key, '?')} | {item.get('points', '?')} | {depends} |"

    header = ["| ID | Задача | SP | Залежить від |", "|---|---|---|---|"]
    lines = [
        "# План спринту",
        "",
        f"**Ціль:** {plan.get('sprint_goal', '')}",
        "",
        f"**Навантаження:** {plan_points(plan, estimates)} SP з {capacity} SP місткості.",
        "",
        "## Задачі спринту",
        *header,
        *[row(k) for k in selected],
        "",
        "## Відкладено",
        *header,
        *[row(k) for k in backlog if k not in selected],
        "",
        f"Обґрунтування: {plan.get('rationale', '')}",
        "",
        "## Місткість команди",
        *[
            f"- {m['name']}: {m['available_days']:g} дн. × {m['focus_factor']:g} ({m['reason']})"
            for m in (state.get("capacity") or {}).get("members", [])
        ],
        "",
        "## Ризики",
        *[
            f"- **{r['item_id']}, {r['level']}**: {r['description']} → {r['mitigation']}"
            for r in (state.get("risks") or {}).get("risks", [])
        ],
        "",
        "## Дії щодо ризиків",
        *[f"- {a}" for a in plan.get("risk_actions", [])],
    ]
    if with_decision:
        verdict = state.get("verdict") or {}
        lines += [
            "",
            "## Рішення",
            f"{verdict.get('decision', '?')}, чернеток: {state.get('drafts', 0)}, "
            f"причина зупинки: {state.get('stop_reason', '?')}.",
        ]
        if verdict.get("decision") == "REVISE":
            lines += ["", "Невиконані зауваження:"]
            lines += [f"- {c}" for c in verdict.get("comments", [])]
        if state.get("trimmed"):
            lines += ["", f"Прибрано програмою: {', '.join(state['trimmed'])}."]
    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    """Формує звіт зі стану сесії."""
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    """Пояснює користувачу, чого бракує у запиті."""
    return Event(message=f"Запит відхилено: {node_input}", output=None)
