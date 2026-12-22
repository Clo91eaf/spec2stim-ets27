"""No property DSL ablation: plain Scala registration (Gen(target, label) only, checked by GenControl.scalaGen) with
the Spec2Stim feedback wherever it applies without property templates: compiler and elaboration diagnostics as in
declarative_trial.diagnostic, and formal results named per goal."""
import argparse
import json
from pathlib import Path
import runpy
import sys
from textwrap import indent
from unittest.mock import patch

SUITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUITE))
import workloads  # noqa: E402

WRAP = "sirbench.GenControl.scalaGen {"
NO_GAIN = (" None of these witnesses added a native bin, so the goals describe other scenarios than the "
           "missing bins. Describe each missing bin by the DUT outputs or state that define it after a real "
           "accepted input, leave the inputs that reach it unconstrained for the formal tool, and add a few "
           "alternatives that vary operands, spacing or preconditions.")


def body_offset(work):
    lines = (work / "Goals.scala").read_text().splitlines()
    return next(i for i, line in enumerate(lines) if WRAP in line) + 1


def per_goal(archive, work, base):
    import declarative_trial as dt
    manifest = archive / "requests.json"
    if not base or not manifest.is_file():
        return base
    base = base.replace("Gen requests", "goals")
    labels = json.loads(manifest.read_text())
    failed = {}
    for label in labels:
        result = work / "solved" / f"{label}.json"
        if not result.is_file():
            return base
        solved = json.loads(result.read_text())
        traces = solved["transactions"]
        if any(traces):
            continue
        outcome = ("zero transactions" if traces else
                   "proved unreachable" if solved.get("status") == "unreachable" else "no witness")
        failed.setdefault(outcome, []).append(label)
    if not failed:
        message = base + f" All {len(labels)} goals issued input."
        return message + (NO_GAIN if not dt.native_gain(archive) else "")
    parts = [f"{kind} for {', '.join(ls[:12])}{', ...' if len(ls) > 12 else ''}" for kind, ls in failed.items()]
    return base + " By goal: " + "; ".join(parts) + "."


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frontend", choices=("plain-scala",))
    p.add_argument("design", choices=workloads.DESIGNS)
    for name in ("work", "checkpoints", "upstream", "fixtures"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    workloads.UP = args.upstream.resolve()
    workloads.WORK = args.fixtures.resolve()
    import declarative_trial as dt
    import sir_trial

    module = sir_trial.generate_module
    invoke0 = sir_trial.invoke
    feedback0 = sir_trial.gen_feedback

    def gen_module(fields, body):
        return module(fields, WRAP + "\n" + indent(body, "  ") + "\n}")

    def invoke(cmd, work, log, **kwargs):
        error = invoke0(cmd, work, log, **kwargs)
        if error and log in ("compile.log", "elaborate.log"):
            return dt.diagnostic((work / log).read_text(errors="replace"), body_offset(work))
        return error

    def gen_feedback(archive, work, *, include_overlap=False):
        return per_goal(archive, work, feedback0(archive, work, include_overlap=include_overlap))

    sys.argv = [str(SUITE / "jasper_trial.py"), str(args.checkpoints / "evaluation-plan.json"), args.design,
                "--upstream", str(workloads.UP), "--fixtures", str(workloads.WORK)]
    with patch.multiple(sir_trial, generate_module=gen_module, invoke=invoke, gen_feedback=gen_feedback):
        runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
