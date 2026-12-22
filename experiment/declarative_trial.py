"""Run a Jasper SIR dialogue whose answers declare goal families inside goals { ... }.

The dialogue, solver, replay and stopping rules are those of jasper_trial.py. This runner changes three things:
the answer is compiled inside the declarative goal template, compiler and elaboration diagnostics refer to lines
of the model's body, and formal feedback is grouped by goal family using the provenance in report.json.
"""
import argparse
import json
import re
from pathlib import Path
from textwrap import indent
from unittest.mock import patch

import workloads

TEMPLATE = Path(__file__).with_name("GoalsDeclarative.scala.in")
BODY_MARKER = "goals { // model goal body"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
NOISE = ("Picked up JAVA_TOOL_OPTIONS:", "package scala contains", "This indicates", "The build should",
         "WARNING:", "\tat ", "1 warning found")


def generate_module(fields, body):
    """The declarative counterpart of sir_trial.generate_module."""
    t = TEMPLATE.read_text()
    start = t.index("  val init_n")
    end = t.index("@main", start)
    io = ["  val sir_reset_n = Flipped(Bool())", "  val observe = Flipped(Bool())"]
    for name, w in fields.items():
        io.append(f"  val {name} = Flipped({'Bool()' if w == 1 else f'UInt({w})'})")
    t = t[:start] + "\n".join(io) + "\n\n" + t[end:]
    return t.replace("SdramGoals", "SuiteGoals").replace("          MODEL_GOALS", indent(body, "          "))


def body_offset(work):
    """File line of the line before the model body in work/Goals.scala."""
    lines = (work / "Goals.scala").read_text().splitlines()
    return next(i for i, line in enumerate(lines) if BODY_MARKER in line) + 1


# Spec2Stim type errors that models commonly misread, with the fix stated in source terms.
HINTS = (
    (re.compile(r"Found:\s+(Const|Node|Referable)\[(\w+)\][\s|]*Required:\s+(\w+)\b(?!\])"),
     lambda m: f"Hint: a hardware {m[2]} value has type Referable[{m[2]}], not {m[3]}; delete the ': {m[3]}' result "
               "annotation of this helper and let Scala infer it."),
    (re.compile(r"Found:\s+(Bool|UInt|SInt|Bits)\b[\s|]*Required:\s+Referable\["),
     lambda m: f"Hint: an annotation ': {m[1]}' on a hardware helper hides its Referable[{m[1]}] type; delete it."),
    (re.compile(r"must be a subtype of DynamicSubfield, but got (\w+)"),
     lambda m: f"Hint: this Scala operator does not exist on hardware {m[1]}. Hardware Bool uses &, | and ! "
               "(never && or ||); UInt supports === and =/=. Do arithmetic on Scala BigInt before .U(width)."),
)


def diagnostic(text, offset, limit=2000):
    """Compact a compiler or elaboration log and renumber its lines relative to the model body."""
    def body_line(n):
        n = int(n) - offset
        return str(n) if n > 0 else "template"

    out, skipping = [], False
    for line in ANSI.sub("", text).splitlines():
        rule = re.fullmatch(r"\s*(\|)?\s*-{20,}\s*", line)
        if skipping:
            # An inline stack trace ends with a dashed rule outside the code frame.
            skipping = not (rule and not rule[1])
            continue
        if rule:
            skipping = bool(rule[1])
            continue
        if line.startswith(NOISE) or not line.strip():
            continue
        line = re.sub(r"\S*Goals\.scala:(\d+):(\d+)", lambda m: f"body line {body_line(m[1])}:{m[2]}", line)
        line = re.sub(r"^(\s*)(\d+)( \|)", lambda m: m[1] + body_line(m[2]) + m[3], line)
        line = re.sub(r"(?<!body )\bline (\d+):", lambda m: f"body line {body_line(m[1])}:", line)
        line = line.replace("spec2stim.hdl.reftpe.", "").replace("spec2stim.hdl.valuetpe.", "")
        if len(line) > 200:
            line = line[:200] + " ..."
        out.append(line.replace("SIR goal check: ", ""))
    report = "\n".join(out)
    hints = []
    for pattern, hint in HINTS:
        for match in pattern.finditer(report):
            if (text := hint(match)) not in hints:
                hints.append(text)
    return ("\n".join(hints) + "\n" + report if hints else report)[:limit]


def native_gain(archive):
    """New native bins from the round archived in `archive`, or None when unknown."""
    try:
        current = json.loads((archive / "round.json").read_text())["hit"]
        index = int(archive.name)
        previous = json.loads((archive.parent / f"{index - 1:03}" / "round.json").read_text())["hit"] if index > 1 else 0
    except (OSError, ValueError, KeyError):
        return None
    return current - previous


def family_feedback(archive, work, base):
    """Group the previous round's formal outcomes by goal family and parameter."""
    report = work / "lowered" / "report.json"
    if not base or not report.is_file():
        return base
    base = base.replace("Gen requests", "goals")
    provenance = json.loads(report.read_text()).get("provenance", {})
    families = {}
    for label, origin in provenance.items():
        result = work / "solved" / f"{label}.json"
        if not result.is_file():
            return base
        solved = json.loads(result.read_text())
        traces = solved["transactions"]
        if any(traces):
            outcome = "issued"
        elif traces:
            outcome = "zero transactions"
        elif solved.get("status") == "unreachable":
            outcome = "proved unreachable"
        else:
            outcome = "no witness"
        family = families.setdefault(origin["family"], {"line": origin["line"], "goals": 0, "issued": 0, "failed": {}})
        family["goals"] += 1
        if outcome == "issued":
            family["issued"] += 1
        else:
            family["failed"].setdefault(outcome, []).append(origin["parameter"])
    if not families:
        return base
    offset = body_offset(work)
    failing = sorted(((name, f) for name, f in families.items() if f["failed"]),
                     key=lambda item: item[1]["issued"] - item[1]["goals"])
    if not failing:
        message = base + f" All {len(families)} families issued input for every goal."
        if not native_gain(archive):
            # Every witness replayed yet no bin was added: the goals describe different scenarios from the bins.
            message += (" None of these witnesses added a native bin, so the goals describe other scenarios than the "
                        "missing bins. Describe each missing bin by the DUT outputs or state that define it after a real "
                        "accepted input, leave the inputs that reach it unconstrained for the formal tool, and add a few "
                        "alternatives that vary operands, spacing or preconditions.")
        return message
    parts = []
    for name, f in failing[:12]:
        # A single goal() has no parameter to name.
        detail = "; ".join(kind if params == ["()"] else
                           f"{kind} for {', '.join(params[:6])}{', ...' if len(params) > 6 else ''}"
                           for kind, params in f["failed"].items())
        parts.append(f"{name} (body line {f['line'] - offset}): {f['issued']}/{f['goals']} issued input; {detail}")
    more = f" {len(failing) - 12} more families also failed." if len(failing) > 12 else ""
    return base + " By family: " + " | ".join(parts) + "." + more


def main(*, refinement=True):
    import sir_trial
    from monitor_reset_trial import main as run

    original_invoke = sir_trial.invoke
    original_feedback = sir_trial.gen_feedback

    def invoke(cmd, work, log, **kwargs):
        error = original_invoke(cmd, work, log, **kwargs)
        if error and log in ("compile.log", "elaborate.log"):
            return diagnostic((work / log).read_text(errors="replace"), body_offset(work))
        return error

    def gen_feedback(archive, work, *, include_overlap=False):
        return family_feedback(archive, work, original_feedback(archive, work, include_overlap=include_overlap))

    with patch.multiple(sir_trial, generate_module=generate_module,
                        invoke=invoke if refinement else original_invoke,
                        gen_feedback=gen_feedback if refinement else (lambda *args, **kwargs: "")):
        run()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--upstream", type=Path, default=workloads.UP)
    parser.add_argument("--fixtures", type=Path, default=workloads.WORK)
    parser.add_argument("plan", type=Path)
    args, _ = parser.parse_known_args()
    workloads.UP = args.upstream.resolve()
    workloads.WORK = args.fixtures.resolve()
    main(refinement=json.loads(args.plan.read_text()).get("ablation") != "no-refinement")
