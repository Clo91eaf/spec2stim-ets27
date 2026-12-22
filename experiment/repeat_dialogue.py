"""Run one dialogue: Spec2Stim through declarative_trial.py, the baselines through baseline_trial.py."""
import argparse
from pathlib import Path
import runpy
import sys

import workloads


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frontend", choices=("sir", "llm4dv", "direct_sva", "pss", "haven"))
    p.add_argument("design", choices=workloads.DESIGNS)
    for name in ("work", "checkpoints", "upstream", "fixtures"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    workloads.UP = args.upstream.resolve()
    workloads.WORK = args.fixtures.resolve()
    suite = Path(__file__).resolve().parent
    common = ["--upstream", str(workloads.UP), "--fixtures", str(workloads.WORK)]
    if args.frontend == "sir":
        runner = "declarative_trial.py"
        params = [str(args.checkpoints / "evaluation-plan.json"), args.design, *common]
    else:
        runner = "baseline_trial.py"
        params = [args.frontend, args.design, "--work", str(args.work), "--artifact", str(args.checkpoints), *common]
    sys.argv = [str(suite / runner), *params]
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
