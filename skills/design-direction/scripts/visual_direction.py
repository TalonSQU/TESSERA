"""Read-only, deterministic visual direction recommendations for TESSERA."""
import argparse
import json

# Original design profiles. Values describe intent, not production color tokens.
PROFILES = (
    {"id": "editorial", "contexts": ("publishing", "portfolio"), "goals": ("read", "discover"),
     "composition": "Asymmetric reading column with supporting annotations",
     "type": "Serif headings and restrained body text", "surface": "Quiet paper-like surfaces",
     "motion": "Discrete transitions"},
    {"id": "operational", "contexts": ("dashboard", "workspace"), "goals": ("compare", "operate"),
     "composition": "Aligned panels with persistent navigation and compact tables",
     "type": "Legible sans with tabular numerals", "surface": "Layered neutral panels",
     "motion": "Immediate state feedback"},
    {"id": "guided", "contexts": ("onboarding", "form"), "goals": ("complete", "learn"),
     "composition": "Single task column with progress and contextual help",
     "type": "Clear sans hierarchy with explicit field labels", "surface": "Quiet surfaces with focused accents",
     "motion": "Short progress transitions"},
    {"id": "showcase", "contexts": ("landing", "product"), "goals": ("discover", "convert"),
     "composition": "Product-led opening followed by evidence and a clear action",
     "type": "Distinct headings with readable body text", "surface": "Restrained contrast around product media",
     "motion": "Optional purposeful transitions"},
)


# Exact aliases for common Russian briefs. Unknown terms still require a brief.
CONTEXT_ALIASES = {
    "публикация": "publishing", "портфолио": "portfolio", "панель управления": "dashboard",
    "рабочее пространство": "workspace", "онбординг": "onboarding", "форма": "form",
    "лендинг": "landing", "продукт": "product",
}
GOAL_ALIASES = {
    "читать": "read", "изучить": "discover", "сравнить": "compare", "управлять": "operate",
    "завершить": "complete", "обучиться": "learn", "купить": "convert",
}


def recommend(context, goal, *, locked=None, history=()):
    """Rank original profiles by explicit brief, with stable tie breaking."""
    if not isinstance(context, str) or not context.strip() or not isinstance(goal, str) or not goal.strip():
        raise ValueError("context and goal must be nonempty strings")
    if not isinstance(history, (tuple, list)) or any(not isinstance(x, str) for x in history):
        raise ValueError("history must be a list of profile IDs")
    ids = {p["id"] for p in PROFILES}
    if locked is not None and (not isinstance(locked, str) or locked not in ids):
        raise ValueError("unknown locked profile")
    if any(x not in ids for x in history):
        raise ValueError("unknown history profile")
    context, goal = context.strip().lower(), goal.strip().lower()
    context = CONTEXT_ALIASES.get(context, context)
    goal = GOAL_ALIASES.get(goal, goal)
    ranked = []
    for p in PROFILES:
        if locked is not None and p["id"] != locked:
            continue
        reasons = []
        score = 0
        if context in p["contexts"]:
            score += 4
            reasons.append("context matches")
        if goal in p["goals"]:
            score += 2
            reasons.append("goal matches")
        # Variety only breaks ties; it cannot outweigh brief compatibility.
        recent = history[-3:]
        penalty = recent.count(p["id"])
        if penalty:
            reasons.append("recently selected")
        ranked.append((score, -penalty, p["id"], p, reasons))
    ranked.sort(key=lambda x: (-x[0], -x[1], x[2]))
    if locked is None and ranked[0][0] == 0:
        return {"status": "NEEDS_BRIEF", "recommendations": [], "writes": False}
    return {"status": "LOCKED" if locked else "RECOMMENDED", "writes": False,
            "recommendations": [{"profile": p["id"], "score": score, "reasons": reasons,
                                 "composition": p["composition"], "type": p["type"],
                                 "surface": p["surface"], "motion": p["motion"]}
                                for score, _, _, p, reasons in ranked if score > 0 or locked]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--goal", required=True)
    parser.add_argument("--locked")
    parser.add_argument("--recent", action="append", default=[])
    args = parser.parse_args()
    try:
        result = recommend(args.context, args.goal, locked=args.locked, history=args.recent)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
