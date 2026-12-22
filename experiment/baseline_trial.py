"""Run one baseline dialogue (LLM4DV, PSS, HAVEN, Direct SVA) on native LLM4DV."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
from unittest.mock import patch

import workloads


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("method",choices=["direct_sva","haven","llm4dv","pss"])
    p.add_argument("design",choices=workloads.DESIGNS)
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--fixtures",type=Path,required=True)
    p.add_argument("--work",type=Path,required=True)
    p.add_argument("--artifact",type=Path,required=True)
    args=p.parse_args()
    workloads.UP=args.upstream.resolve()
    workloads.WORK=args.fixtures.resolve()
    import model
    import paper_trial as trial
    scratch=args.work.resolve()
    artifact=args.artifact.resolve()
    raw=scratch/"raw"
    work=scratch/args.design/args.method
    work.mkdir(exist_ok=True,parents=True)
    original_save=trial.save

    def publish(path):
        dest=artifact/path.relative_to(raw)
        dest.parent.mkdir(exist_ok=True,parents=True)
        tmp=dest.with_suffix(".tmp")
        tmp.write_bytes(path.read_bytes())
        tmp.replace(dest)

    def query(dest,prompt):
        response=model.query(dest,prompt)
        publish(dest/"usage.json")
        return response

    def save(path,value):
        original_save(path,value)
        if path.name in ("round.json","trial.json"):
            publish(path)

    with (work/"trial.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        base=raw/args.design/args.method
        for path in sorted(base.glob("???/*.json")):
            if path.name in ("round.json","usage.json"):
                publish(path)
        state=base/"trial.json"
        if state.exists() and json.loads(state.read_text())["stop"]:
            publish(state)
            return
        os.chdir(workloads.UP)
        with ExitStack() as patches:
            patches.enter_context(patch.multiple(trial, RESULTS=raw, SCRATCH=scratch, query=query,
                                                 save=save))
            trial.run(args.design,args.method)


if __name__=="__main__":
    main()
