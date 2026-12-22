"""data/ -> results/per-trial.csv: one row per (run, method, design) trial.

Coverage per round is hit/total from round.json (ibex_decoder: 2042 reachable bins); tokens are the
cumulative input + output tokens from usage.json. Every trial is cut at its first full-coverage round
(the stop rule of the paper). Column names and run labels follow the paper's figure scripts.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / 'data', ROOT / 'results'
DESIGNS = ['sdram_controller', 'stride_detector', 'fetch_tag', 'async_fifo', 'ibex_cpu', 'ibex_decoder', 'weight_bank', 'mips_cpu']
HARD = {'stride_detector', 'fetch_tag', 'ibex_cpu', 'mips_cpu'}
NAME = {'sir': 'SIR', 'direct_sva': 'Direct SVA', 'pss': 'PSS', 'llm4dv': 'LLM4DV', 'haven': 'HAVEN'}  # SIR = Spec2Stim
ABL = {'no-property-templates': ['no goal families', 'no goal templates (run 2)', 'no goal templates (run 3)'],
       'no-property-dsl': ['plain scala (run 1)', 'plain scala (run 2)', 'plain scala (run 3)'],
       'no-spec2stim-feedback': ['no SIR feedback', 'no SIR feedback (run 2)', 'no SIR feedback (run 3)']}


def trial(b):
    t = json.loads((b / 'trial.json').read_text())
    rows, ti, to = [], 0, 0
    for n in range(1, t['round'] + 1):
        r = json.loads((b / f'{n:03}/round.json').read_text())
        u = json.loads((b / f'{n:03}/usage.json').read_text())
        ti += u['input_tokens']; to += u['output_tokens']
        rows.append((r['hit'], r['total'], ti, to, r['issued']))
    tot = 2042 if b.parent.name == 'ibex_decoder' else rows[0][1]
    rows = [(min(h, tot), tot, a, o, c) for h, _, a, o, c in rows]
    first = next((i + 1 for i, r in enumerate(rows) if r[0] == r[1]), None)
    if first and len(rows) > first:  # stop rule: stop at the first full-coverage round
        rows, t['stop'] = rows[:first], 'full_coverage'
    k = min(5, len(rows)) - 1
    pct = lambda r: 100 * r[0] / tot
    return dict(curve=' '.join(f'{pct(r):.3f}' for r in rows), tok_curve=' '.join(str(r[2] + r[3]) for r in rows),
                tok_all=rows[-1][2] + rows[-1][3], tok1=rows[0][2] + rows[0][3], r1=pct(rows[0]), r5=pct(rows[k]),
                final=pct(rows[-1]), rounds=len(rows), stop=t['stop'], full_round=first,
                tok5=rows[k][2] + rows[k][3], out5=rows[k][3],
                tok_full=(rows[first - 1][2] + rows[first - 1][3]) if first else None,
                issued_full=sum(r[4] for r in rows[:first]) if first else None)


def main():
    cohorts = json.loads((DATA / 'cohorts.json').read_text())
    recs = []
    for run in (1, 2, 3):
        for m in NAME:
            for d in DESIGNS:
                b = DATA / f'main/run{run}' / d / m
                if (b / 'trial.json').is_file():
                    recs.append(dict(run=run, method=NAME[m], design=d, hard=d in HARD, pending_timeout_rerun=False,
                                     cohort=cohorts[f'main/run{run}/{m}'], **trial(b)))
    labels = [(f'full SIR (run {k})', f'main/run{k}', 'main/run{k}/sir'.format(k=k)) for k in (1, 2, 3)]
    labels += [(lab, f'ablation/{arm}/run{k}', f'ablation/{arm}/run{k}') for arm, ls in ABL.items() for k, lab in enumerate(ls, 1)]
    for lab, g, key in labels:
        for d in DESIGNS:
            b = DATA / g / d / 'sir'
            if (b / 'trial.json').is_file():
                recs.append(dict(run='ablation:' + lab, method='SIR', design=d, hard=d in HARD, pending_timeout_rerun=False,
                                 cohort=cohorts[key], **trial(b)))
    OUT.mkdir(exist_ok=True)
    with (OUT / 'per-trial.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(recs[0])); w.writeheader(); w.writerows(recs)
    print(f'{len(recs)} trials -> {OUT / "per-trial.csv"}')


if __name__ == '__main__':
    main()
