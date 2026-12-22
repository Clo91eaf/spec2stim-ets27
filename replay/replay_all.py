"""Replay many archived trials in parallel and summarise.

  replay_all.py [--jobs 4] [--filter main/run3] [--method sir] [--skip-timeouts]

Writes replay-out/summary.tsv (group, design, method, rounds, result) and prints the counts.
--skip-timeouts leaves out trials with a round that hit the 2-hour solver limit (each such round
takes 2 hours again).
"""
import argparse, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ART = Path(__file__).resolve().parents[1]


def trials(flt, method, skip_timeouts):
    for t in sorted((ART / 'data').glob('**/trial.json')):
        b = t.parent
        rel = b.relative_to(ART / 'data')
        group, design, m = str(rel.parent.parent), rel.parent.name, rel.name
        if (flt and not group.startswith(flt)) or (method and m != method):
            continue
        n = json.loads(t.read_text())['round']
        slow = any('did not finish' in (json.loads((b / f'{i:03}/round.json').read_text()).get('error') or '')
                   for i in range(1, n + 1))
        if skip_timeouts and slow:
            continue
        yield group, design, m, n


def run(t):
    group, design, m, n = t
    p = subprocess.run([sys.executable, str(ART / 'replay/replay.py'), group, design, m], cwd=ART,
                       capture_output=True, text=True)
    last = (p.stdout.strip().splitlines() or ['no output'])[-1]
    print(f'{group} {design} {m}: {last}', flush=True)
    return (*t, last)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--filter', default='')
    p.add_argument('--method')
    p.add_argument('--skip-timeouts', action='store_true')
    a = p.parse_args()
    todo = list(trials(a.filter, a.method, a.skip_timeouts))
    print(f'{len(todo)} trials, {sum(t[3] for t in todo)} rounds', flush=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        res = list(pool.map(run, todo))
    out = ART / 'replay-out/summary.tsv'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join('\t'.join(map(str, r)) + '\n' for r in res))
    ok = sum(r[-1] == 'REPRODUCED' for r in res)
    print(f'{ok}/{len(res)} trials reproduced; summary in {out}')


if __name__ == '__main__':
    main()
