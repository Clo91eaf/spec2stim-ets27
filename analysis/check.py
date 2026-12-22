"""Compare the recomputed results with the values reported in the paper (expected/)."""
import csv, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ok = True
key = lambda r: (r['run'], r['method'], r['design'])
got = {key(r): r for r in csv.DictReader(open(ROOT / 'results/per-trial.csv'))}
want = {key(r): r for r in csv.DictReader(open(ROOT / 'expected/per-trial.csv'))}
bad = [k for k in want if got.get(k) != want[k]]
print(f'per-trial.csv: {len(want) - len(bad)}/{len(want)} trials match')
ok &= not bad
for name in ('table2-budget.tex', 'failure-stats.md'):
    same = (ROOT / 'results' / name).read_text() == (ROOT / 'expected' / name).read_text()
    print(f'{name}: {"match" if same else "DIFFERS"}')
    ok &= same
sys.exit(0 if ok else 1)
