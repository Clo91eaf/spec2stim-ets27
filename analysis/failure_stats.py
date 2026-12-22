"""§IV-B: why rounds produce no stimulus, and per-property formal outcomes (main runs 1-3).

Each round is classified by the first stage that blocked it (round.json `error`):
  Spec2Stim  - type error / declaration clash (Scala compiler), elaboration (bounds check),
               solver timeout (2 h), no transaction (all properties covered by the reset state or unreachable).
  Direct SVA - JasperGold parse/elaboration error, monitor-initialisation pre-check, output format
               (code fence in monitor.sv), vacuous (every cover hit at depth 1 with no input),
               undetermined (every cover inconclusive), solver timeout (2 h).
Per-property outcomes come from formal.tsv (solver status per property); properties of a timed-out
round that have no status are counted as unknown (declared count: requests.json / declared.txt).
Writes results/failure-stats.md.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/main'


def rounds(m):
    for run in (1, 2, 3):
        for td in sorted((DATA / f'run{run}').glob(f'*/{m}')):
            n = json.loads((td / 'trial.json').read_text())['round']
            for i in range(1, n + 1):
                yield run, td.parent.name, i, td / f'{i:03}'


def formal(r):
    f = r / 'formal.tsv'
    return [l.split('\t') for l in f.read_text().splitlines()] if f.is_file() else []


def cls_sir(e, r):
    if not e:
        return 'normal'
    if '[E164]' in e:
        return 'declaration clash (compiler)'
    if '-- [E' in e or e.startswith('Hint:') or 'Error:' in e.split('\n')[0]:
        return 'type error (compiler)'
    if 'invalid temporal bounds' in e or 'Exception' in e:
        return 'elaboration (bounds check)'
    if 'did not finish' in e:
        return 'solver timeout'
    if 'No replayable witness' in e:
        return 'no transaction'
    return 'other: ' + e[:60]


def cls_sva(e, r):
    if not e:
        return 'normal'
    if 'VERI-1068' in e:
        return 'output format'
    if '[ERROR (VERI' in e:
        return 'parse/elaboration (JasperGold)'
    if 'initializ' in e:
        return 'initialisation pre-check'
    if 'did not finish' in e:
        return 'solver timeout'
    if 'No replayable witness' in e:
        st = {s for _, s, *_ in formal(r)}
        return 'vacuous' if st == {'covered'} else 'undetermined'
    return 'other: ' + e[:60]


def section(title, m, cls, declared):
    rs = list(rounds(m))
    c = Counter()
    props = Counter()
    where = {}
    for run, d, i, r in rs:
        e = json.loads((r / 'round.json').read_text()).get('error') or ''
        k = cls(e, r)
        c[k] += 1
        where.setdefault(k, []).append(f'{d} r{run}#{i}')
        st = formal(r)
        for row in st:
            s = row[1]
            if m == 'sir' and s == 'covered' and row[2] == '0':
                s = 'covered (0 transactions)'
            if m == 'direct_sva' and k == 'vacuous':
                s = 'covered (vacuous)'
            props[s] += 1
        if k == 'solver timeout':
            props['unknown (timeout)'] += declared(r) - len(st)
    n = len(rs)
    L = [f'## {title}: {n} rounds\n', '| Round outcome | Rounds | Share | Where (design, run#round) |', '|---|---|---|---|']
    for k, v in c.most_common():
        w = '' if k == 'normal' else ', '.join(where[k])
        L.append(f'| {k} | {v} | {100 * v / n:.1f}% | {w} |')
    t = sum(props.values())
    L += ['', f'Per-property outcomes ({t} properties):', '', '| Status | Properties | Share |', '|---|---|---|']
    for k, v in sorted(props.items()):
        L.append(f'| {k} | {v} | {100 * v / t:.2f}% |')
    return L + ['']


def main():
    sir_decl = lambda r: len(json.loads((r / 'requests.json').read_text())) if (r / 'requests.json').is_file() else 0
    sva_decl = lambda r: int((r / 'declared.txt').read_text()) if (r / 'declared.txt').is_file() else 0
    L = ['# Round outcomes and per-property formal status (main runs 1-3)\n']
    L += section('Spec2Stim', 'sir', cls_sir, sir_decl)
    L += section('Direct SVA', 'direct_sva', cls_sva, sva_decl)
    out = ROOT / 'results/failure-stats.md'
    out.write_text('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
