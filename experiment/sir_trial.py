"""Model-facing Spec2Stim interface for the native LLM4DV trial."""
import re
from workloads import FIELDS, WORK, spec

def ports(name):
    descriptions = {
        "stride_detector":"value_i:32 stride_1_o:5 stride_2_o:5 stride_1_valid_o stride_2_valid_o",
        "ibex_cpu":"value_i:32 instr_req instr_gnt instr_rvalid instr_addr:32 instr_rdata:32 data_req data_we data_addr:32 data_gnt data_rvalid data_wdata:32 data_rdata:32 rst_ni",
        "mips_cpu":"value_i:32 ibus_address:32",
        "sdram_controller":"value_i:32 cs_n ras_n cas_n we_n issue init_n",
        "async_fifo":"value_i:6 rinc winc hold_ns:4 wstep rstep wfull awfull rempty arempty wptr:5 rptr:5 rq2_wptr:5 wq2_rptr:5",
        "fetch_tag":"value_i:29 opcode:3 nodeslot:6 feature_count:10 neighbour_count:10 tag_free req_ready resp_valid adj_fetch msg_fetch scale_factor_queue_full",
        "weight_bank":"value_i:14 in_features:7 out_features:7 req_ready resp_valid resetn done valid_mask:1024 req_ready_channel",
    }
    if name=="ibex_decoder":
        src=(WORK/name/"decoder.v").read_text()
        outputs=re.findall(r"^\s*output (?:wire|reg)\s*(?:\[(\d+):0\])?\s*(\w+);",src,re.M)
        descriptions[name]="value_i:32 "+" ".join(f"{n}:{int(w)+1}" if w else n for w,n in outputs)
    items = {}
    for item in ("valid_i "+descriptions[name]).split():
        key,_,w=item.partition(":")
        items[key]=int(w or 1)
    return items


import json
import subprocess
from pathlib import Path
from textwrap import indent
from workloads import OPS

def scala_opening(name, template):
    binding = {
        "sdram_controller": "value_i[2:0] = {reset, rd_enable, wr_enable}; issue marks an available input slot.",
        "stride_detector": "value_i is the signed transaction in 32-bit two's complement. valid_i becomes true after two startup clocks.",
        "ibex_decoder": "value_i is the unsigned instruction word. Every cycle is valid.",
        "ibex_cpu": "value_i is the 32-bit instruction word supplied on an instruction grant.",
        "mips_cpu": "value_i is the 32-bit instruction word supplied on a fetch.",
        "weight_bank": "value_i = {in_features[6:0], out_features[6:0]}. Each formal witness issues at most one request.",
        "fetch_tag": "value_i = {opcode[2:0], nodeslot[5:0], feature_count[9:0], neighbour_count[9:0]}; opcode order is " + ", ".join(OPS) + ".",
        "async_fifo": "value_i = {hold_ns[3:0], rinc, winc}. The harness computes hold_ns between successive read or write clock edges; rinc and winc are controllable.",
    }
    fields = ports(name)
    signals = ", ".join(f"io.{key}: " + ("Bool" if width == 1 else f"UInt({width})")
                        for key, width in fields.items())
    references = ", ".join(
        f"io.{key}: Referable[Bool]" if width == 1
        else f"io.{key}: Referable[UInt] ({width} bits)" for key, width in fields.items()
    )
    native_fields = ", ".join(f"{key} ({lo}..{hi})" for key, lo, hi in FIELDS[name])
    return spec(name) + "\n" + (template.replace("@BINDING@", binding[name])
                                .replace("@NATIVE_FIELDS@", native_fields)
                                .replace("@PORTS@", signals)
                                .replace("@REFERENCES@", references))


def gen_feedback(archive, work, *, include_overlap=False):
    manifest = archive / "requests.json"
    if not manifest.is_file():
        return ""
    labels = json.loads(manifest.read_text())
    matched_empty = []
    no_witness = []
    trace_owners = {}
    minimum = maximum = None
    for label in labels:
        result = work / "solved" / f"{label}.json"
        if not result.is_file():
            return ""
        traces = json.loads(result.read_text())["transactions"]
        lengths = [len(trace) for trace in traces if trace]
        if lengths:
            lo, hi = min(lengths), max(lengths)
            minimum = lo if minimum is None else min(minimum, lo)
            maximum = hi if maximum is None else max(maximum, hi)
            if include_overlap:
                for trace in {tuple(values) for values in traces if values}:
                    trace_owners.setdefault(trace, []).append(label)
        elif traces:
            matched_empty.append(label)
        else:
            no_witness.append(label)
    if not labels:
        return ""
    emitted = len(labels) - len(matched_empty) - len(no_witness)
    lines = [f"Previous formal results: {emitted}/{len(labels)} Gen requests produced issued input."]
    if minimum is not None:
        lines.append(f"Nonempty witnesses contained {minimum} to {maximum} issued transactions.")
    if trace_owners:
        repeated = sum(len(owners) > 1 for owners in trace_owners.values())
        if repeated:
            trace, owners = max(trace_owners.items(), key=lambda entry: len(entry[1]))
            examples = ", ".join(label[:64] for label in owners[:3])
            words = ", ".join(hex(word) for word in trace[:3])
            if len(trace) > 3:
                words += ", ..."
            lines.append(f"Of {len(trace_owners)} distinct nonempty input sequences, {repeated} occurred under multiple Gen labels. "
                         f"One sequence of {len(trace)} accepted transaction(s) [{words}] occurred under {len(owners)} labels including {examples}. "
                         "Native replay issues each distinct sequence once. Compare the required event order in those Scala cases with the returned inputs.")
    for description, names in (("matched but issued zero transactions", matched_empty),
                               ("returned no witness", no_witness)):
        if names:
            examples = ", ".join(names[:3])
            lines.append(f"{len(names)} requests {description} (e.g. {examples}).")
    return " ".join(lines)


def native_word(name, word):
    if name=="stride_detector" and word >= 2**31: return word-2**32
    if name=="async_fifo": return [word>>2,(word>>1)&1,word&1]
    if name=="sdram_controller": return [(word>>n)&1 for n in range(3)]
    if name=="weight_bank": return [word>>7,word&127]
    if name=="fetch_tag": return [OPS[word>>26],(word>>20)&63,(word>>10)&1023,word&1023]
    return word

def invoke(cmd, work, log):
    with (work/log).open("w") as out:
        proc=subprocess.run(cmd,cwd=work,stdout=out,stderr=subprocess.STDOUT)
    if proc.returncode<0: raise RuntimeError(f"Process terminated by signal {-proc.returncode}: {work/log}")
    if proc.returncode:
        return tool_diagnostic((work/log).read_text(errors="replace"), proc.returncode)
    return ""

def tool_diagnostic(text, returncode):
    lines = re.sub(r"\x1b\[[0-9;]*m", "", text).splitlines()
    report = [line for line in lines if not line.startswith(("Picked up JAVA_TOOL_OPTIONS:", "package scala contains", "This indicates", "The build should", "WARNING:", "\tat "))]
    return "\n".join(report)[:1600] or f"Tool returned {returncode}"

def generate_module(fields, body):
    t=Path(__file__).with_name("Goals.scala.in").read_text()
    start=t.index("  val init_n")
    end=t.index("@main",start)
    io=["  val sir_reset_n = Flipped(Bool())","  val observe = Flipped(Bool())"]
    for name,w in fields.items():
        tipe="Bool()" if w==1 else f"UInt({w})"
        io.append(f"  val {name} = Flipped({tipe})")
    t=t[:start]+"\n".join(io)+"\n\n"+t[end:]
    return t.replace("SdramGoals","SuiteGoals").replace("        MODEL_GOALS", indent(body,"        "))


def write_rtl(name,fields,labels,source,work):
    """The JasperGold model: DUT binding, monitor (reset before the first DUT sample) and one cover wire per goal."""
    import direct_sva
    wrapper,rtl=direct_sva.binding(name)
    if name=="weight_bank" and not any("io."+p in source for p in ("resp_valid","valid_mask","done","req_ready","req_ready_channel")):
        direct_sva.weight_cone.certify_issue(WORK/name)
        wrapper=wrapper.replace("resetn && !started && req_ready","resetn && !started")
    # firtool may drop unused input ports. Only connect ports present in the lowered module.
    decl=(work/"monitor.sv").read_text()
    header=decl.split(");",1)[0]
    conns=[]
    for p in ("clock","sir_reset_n","observe",*fields):
        if re.search(r'\b'+p+r'\b',re.sub(r'//[^\n]*','',header)):
            signal={"clock":"clk_i","observe":"1'b1"}.get(p,p)
            conns.append(f".{p}({signal})")
    wrapper+="\n  wire sir_reset_n = 1'b1;\n"
    raw="{rinc,winc}" if name=="async_fifo" else "value_i"
    wrapper+=f"  (* keep *) wire [31:0] sir_input = {raw};\n  (* keep *) wire sir_legal = 1;\n"
    for label in labels:
        wire="sir_goal_"+label
        wrapper+=f"  wire {wire}_now; (* keep *) reg {wire} = 0; always @(posedge clk_i) {wire} <= {wire}_now;\n"
        conns.append(f".{label}({wire}_now)")
    wrapper+="  SuiteGoals mon("+", ".join(conns)+");\nendmodule\n"
    (work/"top.sv").write_text(wrapper)
    keep={"valid_i","value_i"}
    read="read_rtlil" if rtl.suffix==".il" else "read_verilog -sv"
    prep = "prep -flatten -top top\nopt -full" if name in ("weight_bank","mips_cpu","stride_detector") else "prep -top top"
    monitor_files = "read_verilog -formal -sv monitor.sv top.sv"
    init = ""
    # Only the monitor gets a reset edge. Preserve the warm-started DUT's
    # first fetch and leave hardware without a reset value unconstrained.
    input_names = re.sub(r'//[^\n]*', '', header)
    if all(re.search(r'\b'+p+r'\b', input_names) for p in ("clock","sir_reset_n")):
        init = """read_verilog -formal -sv monitor.sv
hierarchy -top SuiteGoals
proc
opt_clean
sim -clock clock -resetn sir_reset_n -rstlen 2 -n 1 -w SuiteGoals
write_rtlil monitor_after_reset.il
design -reset
"""
        monitor_files = "read_rtlil monitor_after_reset.il\nread_verilog -formal -sv top.sv"
    script=f"""{init}{read} {rtl}
{monitor_files}
setattr -set keep 1 {' '.join('top/w:'+x for x in sorted(keep))}
{prep}
memory_nordff
"""
    (work/"build.ys").write_text(script)
    if not init:
        return ""
    (work/"reset-monitor.ys").write_text(init)
    return invoke(["yosys", "-Q", "-s", "reset-monitor.ys"], work, "yosys.log")

