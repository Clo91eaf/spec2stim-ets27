"""Replay one archived trial through the experiment pipeline, using the archived LLM reply of every round.

Each round's prompt is regenerated from the specification and the previous feedback; the reply is the archived one
(no LLM is called). The pipeline compiles the program, elaborates the SVA cover properties, runs JasperGold, replays
the witnesses in the native LLM4DV testbench and scores coverage. A round reproduces when coverage (hit/total) and
the number of issued transactions match the archive.

  replay/replay.py main/run3 sdram_controller sir
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

ART = Path(__file__).resolve().parents[1]
EXP = ART / 'experiment'
# Prompt templates of the plans -> this repository.
TEMPLATES = {'ablation-primitive-ltl.txt': 'experiment/prompts/ablation-primitive-ltl.txt',
             'primitive-individual-goals.txt': 'experiment/prompts/primitive-individual-goals.txt',
             'primitive-native-feedback.txt': 'experiment/prompts/primitive-native-feedback.txt',
             'plain-scala.txt': 'experiment/plain-scala/plain-scala.txt'}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('group', help='e.g. main/run3 or ablation/no-property-dsl/run1')
    p.add_argument('design')
    p.add_argument('method', choices=('sir', 'direct_sva', 'pss', 'llm4dv', 'haven'))
    p.add_argument('--out', type=Path, default=ART / 'replay-out')
    a = p.parse_args()
    data = ART / 'data' / a.group / a.design / a.method
    cohorts = json.loads((ART / 'data/cohorts.json').read_text())
    cohort = cohorts.get(f'{a.group}/{a.method}') or cohorts[a.group]
    plan_file = ART / 'data/plans' / f'{cohort}.json'
    if not plan_file.is_file():
        sys.exit(f'{a.group} {a.method}: no plan (run 1 of PSS and LLM4DV used an earlier protocol)')
    plan = json.loads(plan_file.read_text())
    if plan.get('template'):
        plan['template'] = TEMPLATES[Path(plan['template']).name]

    work = (a.out / cohort).resolve()
    raw = work / 'raw' / a.design / a.method
    shutil.rmtree(raw, ignore_errors=True)
    shutil.rmtree(work / a.design / a.method, ignore_errors=True)
    check = work / 'checkpoints'
    check.mkdir(parents=True, exist_ok=True)
    plan['raw_output'] = os.path.relpath(work, ART)
    (check / 'evaluation-plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    for r in sorted(data.glob('[0-9][0-9][0-9]')):
        (raw / r.name).mkdir(parents=True)
        for f in ('answer.txt', 'usage.json'):
            shutil.copy2(r / f, raw / r.name / f)
    fixtures = work / 'fixtures'
    (fixtures / a.design).mkdir(parents=True, exist_ok=True)

    frontend = plan.get('frontend') or a.method
    runner = EXP / ('plain-scala/repeat_dialogue.py' if frontend == 'plain-scala' else 'repeat_dialogue.py')
    cmd = [str(ART / 'harness/run-env'), '-u', str(runner), frontend, a.design, '--work', str(work),
           '--checkpoints', str(check), '--upstream', str(ART / 'third-party/llm4dv'), '--fixtures', str(fixtures)]
    log = work / f'{a.design}.{a.method}.log'
    with log.open('w') as fp:
        rc = subprocess.run(cmd, cwd=ART, stdout=fp, stderr=subprocess.STDOUT).returncode

    n = json.loads((data / 'trial.json').read_text())['round']
    ok = rc == 0
    keys = ('hit', 'total', 'issued')
    for i in range(1, n + 1):
        want = json.loads((data / f'{i:03}/round.json').read_text())
        f = raw / f'{i:03}/round.json'
        got = json.loads(f.read_text()) if f.is_file() else None
        same = got is not None and all(got.get(k) == want.get(k) for k in keys)
        ok &= same
        state = 'match' if same else (f'DIFFERS got={ {k: got.get(k) for k in keys} } want={ {k: want.get(k) for k in keys} }'
                                      if got else 'not reached')
        print(f'{a.group} {a.design} {a.method} round {i:03}: {state}')
    print('REPRODUCED' if ok else f'NOT REPRODUCED (exit {rc}, log {log})')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
