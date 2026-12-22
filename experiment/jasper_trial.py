"""Run a paper-protocol minimal SIR dialogue using JasperGold for every cover."""
import argparse
import json
import os
from pathlib import Path
import re

import workloads


def simulate(design, answer, dest, work):
    """Compile and elaborate the Spec2Stim program, solve its covers with JasperGold (monitor reset before the
    first sample) and return the witnesses as native transactions."""
    import jasper_sir
    import sir_trial as sir

    block = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", answer.strip(), re.S)
    try:
        reply = json.loads(block[1] if block else answer.strip())
        if not isinstance(reply, dict) or not isinstance(reply.get("scala"), str) or reply.get("parameters"):
            raise ValueError('Expected {"scala": "<Scala goal body>"} using Gen(goal, label)')
    except (TypeError, ValueError) as exc:
        return [], str(exc)
    fields = sir.ports(design)
    src = sir.generate_module(fields, reply["scala"])
    for path in (work, dest):
        (path / "Goals.scala").write_text(src)
    cfg = json.loads(Path(os.environ.get("SIR_GOAL_TOOLCHAIN", workloads.ROOT / "out/sir-cover-tools/toolchain.json")).read_text())
    cp = ":".join(cfg["classpath"])
    java = ["java", "-XX:ActiveProcessorCount=2", "-Xmx2g", *cfg["jvm"]]
    runtime = [*java, "-cp", str(work / "classes") + ":" + cp]
    (work / "classes").mkdir(exist_ok=True)
    for cmd, log in [
        ([*java, "-cp", ":".join(cfg["compiler"]), "dotty.tools.dotc.Main", "-experimental",
          *(x for x in cfg["options"] if x.startswith("-Xplugin")), "-classpath", cp, "-d", "classes",
          "Goals.scala"], "compile.log"),
        ([*runtime, "elaborateGoals", str(work / "lowered")], "elaborate.log")
    ]:
        error = sir.invoke(cmd, work, log)
        if error:
            return [], error
    req = json.loads((work / "lowered/report.json").read_text())["requests"]
    if not req:
        return [], "No Gen requests"
    (dest / "requests.json").write_text(json.dumps(req) + "\n")
    error = sir.invoke([*runtime, "spec2stim.BenchmarkPrepare", str(work),
                        "clock", "sir_reset_n", "observe", *fields], work, "prepare.log")
    if error:
        return [], error
    if sir.write_rtl(design, fields, req, reply["scala"], work):
        raise RuntimeError(f"RTL adaptation failed at {work}")
    import tempfile
    with tempfile.NamedTemporaryFile(dir=work, prefix="jg-", delete=True) as attempt:
        out = work / (Path(attempt.name).name + "-run")
    try:
        states, stimuli = jasper_sir.solve(design, work, out)
    except jasper_sir.FormalTimeout as timeout:
        (dest / "witnesses.json").write_text("[]\n")
        return [], str(timeout)
    (work / "solved").mkdir(exist_ok=True)
    for label, status in states.items():
        if status not in ("covered", "unreachable"):
            raise RuntimeError(f"Incomplete formal result {status!r} for {label} at {out}")
        traces = [jasper_sir.issued_words(out / "traces" / f"{label}.tsv")] if label in stimuli else []
        (work / "solved" / f"{label}.json").write_text(json.dumps(dict(status=status, transactions=traces))+"\n")
    witnesses = [trace for trace in stimuli.values() if trace]
    (dest / "witnesses.json").write_text(json.dumps(witnesses) + "\n")
    return witnesses, "" if witnesses else "No replayable witness within 64 formal steps"


if __name__ == "__main__":
    from monitor_reset_trial import main
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--upstream", type=Path, default=workloads.UP)
    parser.add_argument("--fixtures", type=Path, default=workloads.WORK)
    args, _ = parser.parse_known_args()
    workloads.UP = args.upstream.resolve()
    workloads.WORK = args.fixtures.resolve()
    main()
