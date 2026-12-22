"""One paper-aligned LLM4DV trial with a shared native feedback loop."""
import json
import random
import re
from collections import Counter
from itertools import groupby

import numpy as np
from agents.agent_LLM import rst_plan_Low_Tolerance
from models.llm_base import BaseLLM

import direct_sva
import generate_pss
import haven_trial
import jasper_direct
import jasper_trial
import sir_trial
from model import query
from opening import extract, native_prompt
from protocol import STARTUP_TRANSACTION, reachable_bins, stop_reason
from replay import replay

from workloads import ROOT, bins, spec

RESULTS = SCRATCH = None  # set by baseline_trial / monitor_reset_trial
PSSGEN = ROOT / "build/pss-gen"  # harness/build-pssgen.sh
CLASSPATH = f"{PSSGEN}/classes:{PSSGEN}/antlr-4.9.3-complete.jar"
REPLAY_RULES_INTRO = "Native RTL replay uses a single cumulative transaction stream."
FEEDBACK_MARKER = "\n@ERROR_FEEDBACK@\n"
GEN_RESULTS_MARKER = "@PREVIOUS_GEN_RESULTS@"
OVERLAP_MARKER = "@WITNESS_OVERLAP@"
NEXT_ROUND_MARKER = "@NEXT_ROUND@"
ISSUED_STREAM_MARKER = "@ISSUED_STREAM@"
PUBLIC_GAP_DEFINITIONS_MARKER = "@PUBLIC_GAP_DEFINITIONS@"


def public_gap_definitions(description, gaps, opening):
    """Quote named definitions from the opening for the gaps in this feedback."""
    frequency = Counter()
    for name in re.findall(r"^\s*[-*]\s+([^:\n]+):", gaps, re.MULTILINE):
        frequency.update(set(re.findall(r"[a-z][a-z0-9]*", name.lower())))
    definitions = {}
    for line in description.splitlines():
        match = re.match(r"^\s*[-*]\s+([A-Za-z][A-Za-z0-9]*)\s*[(:]", line)
        if match:
            key = match[1].lower()
            if key in frequency and line.strip() in opening:
                definitions.setdefault(key, line.strip())
    selected = sorted(definitions, key=frequency.__getitem__, reverse=True)[:2]
    if not selected:
        return ""
    return "From the original specification:\n" + "\n".join(definitions[key] for key in selected)


def issued_stream_feedback(rows):
    """Summarize the previous reply's accepted inputs, in actual native replay order."""
    if not rows:
        return "The previous reply issued no transactions."
    first, last = [], []
    end = groups = 0
    for row, run in groupby(rows):
        start = end + 1
        end += sum(1 for _ in run)
        position = str(start) if end == start else f"{start}-{end}"
        entry = f"{position}={json.dumps(row, separators=(',', ':'))}"
        groups += 1
        if groups <= 6:
            first.append(entry)
        else:
            last = [*last[-5:], entry]
    skipped = [f"({groups - 12} intervening runs omitted)"] if groups > 12 else []
    return (f"Your previous reply issued {end} transactions. "
            "Positions in native replay order, counting from one within that reply: "
            + ", ".join([*first, *skipped, *last]) + ".")


class Coverage:
    def __init__(self, counts): self.counts=counts
    def get_coverage_plan(self): return self.counts
    def get_coverage_rate(self): return sum(v>0 for v in self.counts.values()),len(self.counts)


def save(path,value):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value,indent=1)+"\n")
    tmp.replace(path)


class Plan(Coverage):
    def get_coverage_score(self, prioritise_harder_bins=False):
        return self.get_coverage_rate()[0]


def read(path):
    return json.loads(path.read_text())


def initial(name, method, template, state, *, sir_prompt=None):
    pc = state.get("last_pc", "0x100080")
    if method == "llm4dv":
        prompt = template.generate_system_prompt() + "\n" + template.generate_initial_prompt(
            current_pc=pc, last_instr=state.get("last_insn")) + "\n"
    else:
        if method == "sir":
            interface = sir_trial.scala_opening(name, sir_prompt.partition(FEEDBACK_MARKER)[0])
            if "@FORMAL_INTERFACE@" in interface:
                interface = interface.replace("@FORMAL_INTERFACE@", direct_sva.prompt_wrapper(name))
        else:
            interface = {"pss": generate_pss.opening, "haven": haven_trial.opening,
                         "direct_sva": jasper_direct.opening}[method](name)
        extra = template._load_examples() if template.few_shot else ""
        upstream = template.code_summary + extra
        if sir_prompt and "@UPSTREAM_CONTEXT@" in sir_prompt:
            prompt = interface.replace("@UPSTREAM_CONTEXT@", upstream)
        else:
            prompt = interface + "\n" + upstream
    rules = [REPLAY_RULES_INTRO]
    if name in STARTUP_TRANSACTION:
        startup = json.dumps(STARTUP_TRANSACTION[name])
        rules.append(f"After reset, the framework sends {startup} once as a valid startup transaction, before any generated input.")
    rules.append("Transactions from all replies follow in order, with no reset at reply boundaries.")
    if method in ("sir", "direct_sva"):
        rules.append("Formal witnesses are solved from the formal model's initial state. "
                     "Within each reply, distinct witnesses are sorted lexicographically by their input sequences "
                     "and appended to the existing stream without resetting between witnesses.")
    return prompt.rstrip() + "\n\n" + " ".join(rules) + "\n"


def evaluate(name, method, answer, dest, work):
    if method == "haven":
        return haven_trial.simulate(name, answer, dest, work)
    if method in ("direct_sva", "sir"):
        if method == "sir":
            witnesses, error = jasper_trial.simulate(name, answer, dest, work)
        else:
            witnesses, error = jasper_direct.simulate(name, answer, dest, work)
        # Stable order for streams of independent witnesses. Preserve cycles within a trace.
        unique = sorted({tuple(json.dumps(x) for x in trace) for trace in witnesses},
                        key=lambda trace: [json.loads(x) for x in trace])
        return [json.loads(x) for trace in unique for x in trace], error
    if method == "llm4dv":
        try:
            rows = extract(name, answer)
        except (ValueError, IndexError):
            rows = []
        return rows, "" if rows else "No valid native transactions"
    try:
        return generate_pss.compile_reply(name, CLASSPATH, dest, work, answer), ""
    except (ValueError, RuntimeError, AssertionError) as exc:
        diagnostics = (work/"gen.log").read_text().splitlines()
        return [], next((s[s.index("PSS-ERROR:"):] for s in diagnostics if "PSS-ERROR:" in s), str(exc))[:900]


def run(name, method, *, sir_prompt=None):
    base = RESULTS / name / method
    scratch = SCRATCH
    random.seed(11)
    np.random.seed(11)
    template = native_prompt(name)
    # Take only the ordered native bin schema, never the legacy hit counts.
    counts = dict.fromkeys(bins(name), 0)
    eligible = reachable_bins(name, counts)
    total = len(eligible)
    plan = Plan(counts)
    memory = BaseLLM(best_iter_buffer_resetting="STABLE", prioritise_harder_bins=False)
    opening = initial(name, method, template, {}, sir_prompt=sir_prompt)
    dialogue = []
    history = []
    state = {}
    stream = [STARTUP_TRANSACTION[name]] if name in STARTUP_TRANSACTION else []
    tokens = 0
    error = ""
    while not (stop := stop_reason(history, tokens, total, token_budget=None)):
        idx = len(history) + 1
        dest = base / f"{idx:03}"
        work = scratch/name/method/f"{idx:03}"
        dest.mkdir(parents=True, exist_ok=True)
        work.mkdir(parents=True, exist_ok=True)
        if not dialogue:
            prompt = initial(name, method, template, state, sir_prompt=sir_prompt) if state else opening
            question = prompt
        else:
            question = template.generate_iterative_prompt(plan, response_invalid=bool(error),
                update_invalid=False, current_pc=state.get("last_pc"), last_instr=state.get("last_insn"))
            if method != "llm4dv":
                gaps = question.split("UNREACHED BINS\n", 1)[1].split("------", 1)[0]
                question = f"Native coverage: {history[-1]}/{len(counts)}.\nUNREACHED BINS\n{gaps}"
                if name in ("ibex_cpu", "mips_cpu"):
                    question += f"\nNative CPU state: {state}"
                question += f"\nReturn another complete {method} candidate using the original interface."
                if error:
                    question += "\nTool diagnostic: " + error
                if method == "sir" and sir_prompt:
                    guides = sir_prompt.partition(FEEDBACK_MARKER)[2].replace(GEN_RESULTS_MARKER, "").replace(OVERLAP_MARKER, "")
                    if PUBLIC_GAP_DEFINITIONS_MARKER in guides:
                        guides = guides.replace(PUBLIC_GAP_DEFINITIONS_MARKER,
                                                public_gap_definitions(spec(name), gaps, opening))
                    if ISSUED_STREAM_MARKER in guides:
                        previous_rows = read(base / f"{idx - 1:03}" / "stream-delta.json")
                        guides = guides.replace(ISSUED_STREAM_MARKER, issued_stream_feedback(previous_rows))
                    error_guide, _, round_guide = guides.partition(NEXT_ROUND_MARKER)
                    if error and error_guide.strip():
                        question += "\n" + error_guide.strip()
                    if round_guide.strip():
                        question += "\n" + round_guide.strip()
                if method == "sir" and sir_prompt and GEN_RESULTS_MARKER in sir_prompt:
                    previous = f"{idx - 1:03}"
                    detail = sir_trial.gen_feedback(base / previous, scratch / name / method / previous,
                                                    include_overlap=OVERLAP_MARKER in sir_prompt)
                    if detail:
                        question += "\n" + detail
            # Upstream mixed policy keeps the opening and selects two successful exchanges
            # plus the most recent once the live dialogue reaches five exchanges.
            prior = [s for pair in dialogue for s in pair]
            if len(dialogue) >= 5:
                successful = [x["content"] for x in memory._select_successful(n_best=2)]
                prior = [*dialogue[0], *successful, *dialogue[-1]]
            prompt = "\n".join([*prior, question]) + "\n"
        answer, usage = query(dest, prompt)
        tokens += usage["input_tokens"] + usage["output_tokens"]
        if dialogue:
            memory.total_msg_cnt = idx
            memory.append_successful({"role":"user","content":question}, {"role":"assistant","content":answer}, plan)
        if (dest/"round.json").exists():
            record = read(dest/"round.json")
            rows = read(dest/"stream-delta.json")
            error = record["error"]
        else:
            rows, error = evaluate(name, method, answer, dest, work)
            save(dest/"stream-delta.json", rows)
            record = None
        stream.extend(rows)
        if rows:
            score = read(dest/"score.json") if record else replay(name, stream, work/"native")
            if score["transactions"] != len(stream) or any(n and not score["counts"][k] for k,n in counts.items()):
                raise RuntimeError(f"Native stream accounting mismatch at {dest}")
            if not record:
                save(dest/"score.json", score)
            counts = score["counts"]
            plan = Plan(counts)
            state = score["state"]
        hit = sum(counts[key] > 0 for key in eligible)
        if dialogue:
            memory.update_successful(plan)
        dialogue.append((question, answer))
        history.append(hit)
        result = dict(round=idx, hit=hit, total=total, tokens=tokens, issued=len(rows), error=error)
        if record and record != result:
            raise RuntimeError(f"Frozen round disagrees with native score at {dest}")
        if not record:
            save(dest/"round.json", result)
        stop = stop_reason(history, tokens, total, token_budget=None)
        save(base/"trial.json", dict(design=name, method=method, **result, stop=stop))
        print(name, method, idx, hit, total, tokens, stop, flush=True)
        if rst_plan_Low_Tolerance(history[-len(dialogue):], history, len(counts)):
            dialogue.clear()
            template.reset()

