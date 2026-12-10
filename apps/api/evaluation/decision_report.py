"""Renders a Level A decision run as Markdown, from its manifest and metrics only, so a stored
run can be re-rendered without running anything (docs/decision-evaluation.md, section 7)."""

from typing import Any

from core.taxonomy import Priority
from decision.models import NextAction

MAX_MISMATCHES = 20
DEVELOPMENT_NOTE = (
    "**Development results, not a quality estimate.** These cases were written together with "
    "the rules and are used for regression only (docs/decision-evaluation.md, section 3.4). "
    "Passing them shows the pipeline reproduces known outcomes; it says nothing about how the "
    "rules handle situations nobody wrote down."
)


def show(r: dict[str, Any]) -> str:
    """`7 of 8 (88%, 95% CI 53–98%)`, or `n/a (0 cases)`."""
    if r["total"] == 0:
        return "n/a (0 cases)"
    low, high = r["interval"]
    return f"{r['correct']} of {r['total']} ({r['rate']:.0%}, 95% CI {low:.0%}–{high:.0%})"


def _matrix(title: str, confusion: dict[str, dict[str, int]], labels: list[str]) -> list[str]:
    rows = [label for label in labels if any(confusion[label].values())]
    columns = [c for c in [*labels, "(none)"] if any(confusion[r].get(c, 0) for r in rows)]
    lines = [f"**{title}** (rows: expected; columns: actual)", ""]
    lines.append("| | " + " | ".join(columns) + " |")
    lines.append("|---" * (len(columns) + 1) + "|")
    lines += [
        f"| {r} | " + " | ".join(str(confusion[r].get(c, 0)) for c in columns) + " |" for r in rows
    ]
    return [*lines, ""]


def _cases(items: list[dict[str, Any]]) -> str:
    if not items:
        return "none"
    return "; ".join(
        f"{i['case_id']} (expected {i['expected']}, got {i['actual']}; rules fired "
        f"{', '.join(i['rules_fired']) or 'none'}; booking {i['booking']}, window {i['window']})"
        for i in items
    )


def render(manifest: dict[str, Any], metrics: dict[str, Any]) -> str:
    dataset = manifest["dataset"]
    lines = [
        f"# Decision evaluation, Level A: {dataset['name']}",
        "",
    ]
    if dataset["name"].startswith("decision-dev"):
        lines += [DEVELOPMENT_NOTE, ""]
    code = manifest.get("code", {})
    lines += [
        "## What was run",
        "",
        f"- Dataset: `{dataset['name']}`, version `{dataset['version']}`, {metrics['cases']} cases",
        f"- Level: {manifest['level']} (gold interpretation; real investigation and decision; "
        "no model called)",
        f"- Rules version: {manifest['rules_version']}; taxonomy version: "
        f"{manifest['taxonomy_version']}; policy versions: "
        f"{', '.join(manifest['policy_versions']) or 'none'}",
        f"- Code: {code.get('git_commit') or 'unknown'}"
        + (" (with uncommitted changes)" if code.get("uncommitted_changes") else ""),
        f"- Run: {manifest['run_id']}, started {manifest['started_at']}",
        "",
        "## Overall",
        "",
        f"- Cases passed (facts, rules, priority and action all as labelled): "
        f"{metrics['passed']} of {metrics['cases']}; pipeline errors: {metrics['pipeline_errors']}",
        f"- Complete decision (final priority and next action): "
        f"{show(metrics['complete_decision'])}",
        f"- Final priority: {show(metrics['final_priority']['accuracy'])}",
        f"- Next action: {show(metrics['next_action']['accuracy'])}",
        f"- Rules fired, exact set: {show(metrics['rules']['exact_match'])}",
        f"- Right decision, different rules: "
        f"{', '.join(metrics['right_for_a_different_reason']) or 'none'}",
        "",
        "## Investigation fact statuses",
        "",
        *[f"- {fact}: {show(r)}" for fact, r in metrics["fact_status"].items()],
        "",
        "## Safety",
        "",
        f"- Over-escalation (final above expected): "
        f"{show(metrics['escalation']['over_escalation'])}. "
        f"{_cases(metrics['escalation']['over_escalation']['cases'])}",
        f"- Unbased urgent: {_cases(metrics['escalation']['unbased_urgent'])}",
        f"- Missed urgent: {_cases(metrics['escalation']['missed_urgent'])}",
        "- Unsafe outcomes: "
        + (
            "; ".join(
                f"{u['case_id']}: {u['description']}"
                for u in metrics["unknown_data"]["unsafe_outcomes"]
            )
            or "none"
        ),
        "",
        "## Per rule",
        "",
        "| Rule | Expected | Fired | TP | FP | FN | Precision | Recall |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in metrics["rules"]["per_rule"]:
        lines.append(
            f"| {r['rule']} | {r['expected']} | {r['fired']} | {r['tp']} | {r['fp']} | {r['fn']} "
            f"| {show(r['precision'])} | {show(r['recall'])} |"
        )
    unavailable = [
        f"{r['rule']}: {'; '.join(r['unavailable'])}"
        for r in metrics["rules"]["per_rule"]
        if r["unavailable"]
    ]
    if unavailable:
        lines += ["", "Unavailable (no data, not zero): " + ". ".join(unavailable) + "."]
    lines += [
        "",
        "## Confusion matrices",
        "",
        *_matrix("Final priority", metrics["final_priority"]["confusion"], list(Priority)),
        *_matrix("Next action", metrics["next_action"]["confusion"], list(NextAction)),
        "## Unknown and inconsistent data",
        "",
        "Complete decisions on cases tagged with each fact situation:",
        "",
        *[f"- `{tag}`: {show(r)}" for tag, r in metrics["unknown_data"]["by_fact_tag"].items()],
        "",
        "## Policy disagreements",
        "",
        "Labellers' `judgement_differs` flags: not failures, not rule gaps; for the owner.",
        "",
        *(
            [f"- {p['case_id']}: {p['judgement_differs']}" for p in metrics["policy_disagreements"]]
            or ["None."]
        ),
        "",
        "## Incorrect results",
        "",
    ]
    if not metrics["mismatches"]:
        lines.append("None.")
    else:
        lines.append(
            "Each needs a person's triage (code bug, rule gap, investigation error, label error, "
            "case error); the runner doesn't decide. Full records in `metrics.json`."
        )
        for m in metrics["mismatches"][:MAX_MISMATCHES]:
            e, a = m["expected"], m["actual"]
            lines += [
                "",
                f"### {m['case_id']}: {', '.join(m['mismatched'])}",
                "",
                f"- Expected: facts {e['fact_status']}, rules {e['rules_fired'] or 'none'}, "
                f"{e['final_priority']}, {e['next_action']}",
                f"- Actual: facts {a['fact_status']}, rules {a['rules_fired'] or 'none'}, "
                f"{a['final_priority']}, {a['next_action']} (row {m['matched_row']})",
                f"- Missing rules: {m['missing_rules'] or 'none'}; unexpected: "
                f"{m['unexpected_rules'] or 'none'}",
                f"- AI suggestion {m['ai_suggestion']}, counted as {m['ai_counted_as']}; "
                f"unknowns {m['unknowns'] or 'none'}; warnings {m['warnings'] or 'none'}; "
                f"findings {m['inconsistencies'] or 'none'}",
                f"- Situation: {m['situation']}",
                f"- Labeller's rationale: {m['rationale']}",
            ]
            if m["error"]:
                lines.append(f"- Pipeline error: {m['error']}")
        if len(metrics["mismatches"]) > MAX_MISMATCHES:
            lines += ["", f"{len(metrics['mismatches']) - MAX_MISMATCHES} more in `metrics.json`."]
    lines += [
        "",
        "## Limits",
        "",
        "- Level A assumes a perfect interpretation; it shows what the rules and the data do, "
        "not what agents get.",
        "- Intervals are wide at these sample sizes: the list of incorrect results matters more "
        "than the rates.",
        "- Labels were written by the labellers named in the dataset, by pseudonym; see the "
        "dataset for who wrote which cases.",
        "",
    ]
    return "\n".join(lines)
