"""Готові відповіді агентів для тестів: місткість 14 SP, оцінки 5 + 8 + 5 + 3."""

REQUEST = """Мета: студент може записатися на консультацію.
Спринт: 10 робочих днів
Команда:
- Оля, backend
- Ігор, frontend
Беклог:
- API розкладу консультацій
- Форма запису
- Сповіщення на пошту
- Темна тема
"""
ESTIMATES = {
    "items": [
        {"id": "B1", "points": 5, "depends_on": [], "rationale": "API"},
        {"id": "B2", "points": 8, "depends_on": ["B1"], "rationale": "форма"},
        {"id": "B3", "points": 5, "depends_on": [], "rationale": "пошта"},
        {"id": "B4", "points": 3, "depends_on": [], "rationale": "стилі"},
    ]
}
CAPACITY = {
    "members": [
        {
            "name": "Оля",
            "available_days": 10,
            "focus_factor": 0.7,
            "reason": "повний час",
        },
        {
            "name": "Ігор",
            "available_days": 10,
            "focus_factor": 0.7,
            "reason": "повний час",
        },
    ]
}
RISKS = {
    "risks": [
        {
            "item_id": "B1",
            "level": "high",
            "description": "немає формату розкладу",
            "mitigation": "узгодити формат у перший день",
        }
    ]
}
PLAN = {
    "sprint_goal": "Студент записується на консультацію",
    "selected": ["B1", "B2"],
    "risk_actions": ["B1: узгодити формат у перший день"],
    "rationale": "обидві задачі потрібні для цілі",
}
OVERLOADED = {**PLAN, "selected": ["B1", "B2", "B3", "B4"]}
APPROVE = {"decision": "APPROVE", "comments": []}
REVISE = {"decision": "REVISE", "comments": ["поясни, чому відкладено B3"]}
