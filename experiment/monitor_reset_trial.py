"""Run one SIR dialogue with the cover monitor reset before the first DUT sample."""
import argparse
import fcntl
import json
import os
from pathlib import Path
from unittest.mock import patch

import workloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="evaluation-plan.json")
    parser.add_argument("design", choices=workloads.DESIGNS)
    parser.add_argument("--upstream", type=Path, default=workloads.UP)
    parser.add_argument("--fixtures", type=Path, default=workloads.WORK)
    args = parser.parse_args()
    # The native adapters bind these directories when imported.
    workloads.UP = args.upstream.resolve()
    workloads.WORK = args.fixtures.resolve()
    import model
    import paper_trial

    published = args.plan.resolve().parent
    plan = json.loads(args.plan.read_text())
    if (args.design not in plan["designs"] or plan["monitor_initialization"] != "before_first_sample"
            or plan["model"] != "deepseek-flash" or plan["native_seed"] != 11):
        parser.error("The plan does not cover this design")
    template = (workloads.ROOT / plan["template"]).read_text()
    scratch = workloads.ROOT / plan["raw_output"]
    raw = scratch / "raw"
    work = scratch / args.design / "sir"
    work.mkdir(parents=True, exist_ok=True)

    def publish(path):
        dest = published / path.relative_to(raw)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(path.read_bytes())
        tmp.replace(dest)

    def query(folder, prompt):
        response = model.query(folder, prompt)
        publish(folder / "usage.json")
        return response

    save = paper_trial.save

    def checkpoint(path, value):
        save(path, value)
        if path.name in ("trial.json", "round.json"):
            publish(path)

    with (work / "trial.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        base = raw / args.design / "sir"
        for path in sorted(base.glob("???/*.json")):
            if path.name in ("round.json", "usage.json"):
                publish(path)
        terminal = base / "trial.json"
        if terminal.exists() and json.loads(terminal.read_text()).get("stop"):
            publish(terminal)
            return
        os.chdir(workloads.UP)
        with patch.multiple(paper_trial, RESULTS=raw, SCRATCH=scratch, query=query,
                            save=checkpoint):
            paper_trial.run(args.design, "sir", sir_prompt=template)
