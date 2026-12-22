"""Native, clock-sampled SystemVerilog covers on the LLM4DV replay bindings."""
import json
import os
import re
import subprocess

import direct_sva
from jasper_sir import INITIAL_REG, JG, FormalTimeout, bits, run_jasper, symbolic_inputs
from sir_trial import native_word
from workloads import spec


def opening(design):
    return spec(design) + """
Write a SystemVerilog coverage monitor body for the wrapper below. Cadence JasperGold
solves the cover statements on posedge clk_i for up to 64 sampled clocks. Concurrent
SVA, sequences, properties, procedural monitor state and generate loops are available.
A valid_i cycle carries one input. Each covered property's trace is replayed on the
native RTL. Return only the monitor body to insert before endmodule. Do not drive the
DUT or constrain its inputs.\n""" + direct_sva.prompt_wrapper(design) + "\n"


def base_model(design, work):
    target = work.parent / "jasper-binding.sv"
    if target.is_file() and (work.parent / "binding.state").is_file():
        return target.read_text()
    wrapper, rtl = direct_sva.binding(design)
    (work / "binding.sv").write_text(wrapper + "\nendmodule\n")
    command = "read_rtlil" if rtl.suffix == ".il" else "read_verilog -sv"
    script = f'{command} "{rtl}"\nread_verilog -formal -sv binding.sv\nhierarchy -top top\nsetattr -set keep 1 top/w:* top/c:*\nproc\nopt -full\nmemory_map\nopt -full\nwrite_json binding.json\nwrite_verilog -noattr binding-flat.sv\n'
    with (work / "binding.log").open("w") as log:
        subprocess.run(["yosys", "-Q", "-"], input=script, text=True, stdout=log,
                       stderr=subprocess.STDOUT, cwd=work, check=True)
    rtl_text = (work / "binding-flat.sv").read_text()
    start = rtl_text.index("\nmodule top(")
    end = rtl_text.index("\nendmodule", start)
    top = rtl_text[start:end] + "\n  reg [6:0] sir_jg_frame = 0;\n  always @(posedge clk_i) if (sir_jg_frame < 65) sir_jg_frame <= sir_jg_frame + 1'b1;\n"
    model = rtl_text[:start] + symbolic_inputs(top) + '\n  `include "monitor.sv"\n' + rtl_text[end:]
    # Yosys has elaborated all RTL parameters and generate blocks. Walk only
    # instances containing initialized flops; expanding expressions here can
    # be larger than running the proof itself on datapath-heavy designs.
    modules = json.loads((work / "binding.json").read_text())["modules"]
    registers = {}
    for match in re.finditer(r"(?ms)^module (\S+?)\s*\(.*?^endmodule", rtl_text):
        registers[match[1].lstrip("\\")] = INITIAL_REG.findall(match[0])
    if modules.keys() - registers.keys():
        raise RuntimeError("Could not locate normalized RTL module for initial state")
    def state_lines(module, prefix):
        for reg, value in registers[module]:
            yield f"{prefix}{reg}\n{value}\n"
        for cell, desc in modules[module]["cells"].items():
            if desc["type"] in modules:
                escaped = cell if re.fullmatch(r"[a-zA-Z_]\w*",cell) else "\\" + cell + " "
                yield from state_lines(desc["type"],prefix+escaped+".")
    (work.parent / "binding.state").write_text("".join(state_lines("top","")))
    (work.parent / "monitor-context.sv").write_text(wrapper + '\nreg [6:0] sir_jg_frame = 0;\n')
    tmp = target.with_suffix(".tmp")
    tmp.write_text(model)
    tmp.replace(target)
    return model


def reset_file(work):
    """Export elaborated static initializers. Jasper reset -init_state otherwise ignores them."""
    from pyslang import ast, syntax
    comp = ast.Compilation()
    comp.addSyntaxTree(syntax.SyntaxTree.fromText((work.parent / "monitor-context.sv").read_text() + (work / "monitor.sv").read_text() + "\nendmodule"))
    states = {}

    def assign(name, expr):
        if not name.startswith("top.") or expr is None:
            return
        value = expr.constant
        if value is None:
            raise ValueError(f"Nonconstant initialization of {name}; initialize this monitor state on its first clock.")
        states[name[4:].strip()] = str(value)

    def initial(stmt):
        if isinstance(stmt, ast.BlockStatement):
            initial(stmt.body)
        elif isinstance(stmt, ast.StatementList):
            for child in stmt.list:
                initial(child)
        elif isinstance(stmt, ast.ExpressionStatement) and isinstance(stmt.expr, ast.AssignmentExpression) and isinstance(stmt.expr.left, ast.NamedValueExpression):
            assign(stmt.expr.left.symbol.hierarchicalPath, stmt.expr.right)
        else:
            raise ValueError("Use a constant declaration initializer or clocked reset for monitor state.")

    def visit(node):
        if isinstance(node, ast.VariableSymbol) and node.lifetime == ast.VariableLifetime.Static:
            assign(node.hierarchicalPath, node.initializer)
        elif isinstance(node, ast.ProceduralBlockSymbol) and node.procedureKind == ast.ProceduralBlockKind.Initial:
            initial(node.body)
    comp.getRoot().visit(visit)
    if "sir_jg_frame" not in states:
        raise RuntimeError("Missing initial state of benchmark frame counter")
    base = (work.parent / "binding.state").read_text().splitlines()
    merged = dict(zip(base[::2],base[1::2]))
    merged.update(states)
    (work / "initial.state").write_text("".join(f"{k}\n{v}\n" for k,v in merged.items()))


TCL = """if {[catch {
  clear -all
  analyze -sv12 model.sv
  elaborate -disable_auto_bbox -top top
  clock clk_i
  reset -init_state initial.state -disable_wildcard
  set props [get_property_list -no_task_prefix -include {type cover precondition 0}]
  set_max_trace_length 64
  set_trace_optimization standard
  if {[llength $props]} {prove -property $props -engine_mode B -iter 64}
  set f [open status.tsv w]
  set n 0
  foreach p $props {
    set status [get_property_info $p -list status]
    puts $f "$n\\t$p\\t$status\\t[get_property_info $p -list min_length]"
    if {$status eq "covered"} {
      visualize -cover -property $p
      set trace [open traces/$n.tsv w]
      foreach frame [visualize -get_value sir_jg_frame -radix bin] valid [visualize -get_value valid_i -radix bin] word [visualize -get_value value_i -radix bin] {
        puts $trace "$frame\\t$valid\\t$word"
      }
      close $trace
    }
    incr n
  }
  close $f
} reason]} {
  puts stderr $reason
  exit 1 -force
}
exit 0 -force
"""


def simulate(design, answer, folder, work, **kwargs):
    block = re.search(r"(?ms)^```[^\n]*\n(.*?)^```[ \t]*$", answer)
    source = block[1] if block else answer
    (folder / "monitor.sv").write_text(source)
    (work / "monitor.sv").write_text(source)
    if not re.search(r"\bcover\b", source):
        return [], "No cover statements in candidate"
    (work / "model.sv").write_text(base_model(design, work))
    try:
        reset_file(work)
    except ValueError as exc:
        return [], str(exc)
    (work / "traces").mkdir(exist_ok=True)
    (work / "solve.tcl").write_text(TCL)
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    log = work / "jasper.log"
    with log.open("w") as stream:
        try:
            job = run_jasper(JG,
                             cwd=work, env=env, stdout=stream, stderr=subprocess.STDOUT)
        except FormalTimeout as timeout:
            (folder / "witnesses.json").write_text("[]\n")
            return [], str(timeout)
    if job.returncode:
        errors = [line for line in log.read_text(errors="replace").splitlines() if "monitor.sv" in line and "ERROR" in line.upper()]
        if errors:
            return [], "\n".join(errors)[:1200]
        raise RuntimeError(f"JasperGold failed; see {log}")
    witnesses = []
    for result in (work / "status.tsv").read_text().splitlines():
        idx, label, status, minimum = result.split("\t")
        if status == "unreachable" or (status in ("undetermined", "bounded_unreachable") and int(minimum) >= 65):
            continue
        if status != "covered":
            raise RuntimeError(f"Incomplete cover result {label}: {status}, bound {minimum}")
        rows = [line.split("\t") for line in (work / "traces" / f"{idx}.tsv").read_text().splitlines()]
        if not 1 <= len(rows) <= 64 or [bits(r[0]) for r in rows] != list(range(len(rows))):
            raise RuntimeError(f"Incorrect cover sample alignment at {label}")
        trace = [native_word(design, bits(word)) for _, valid, word in rows if bits(valid)]
        if trace:
            witnesses.append(trace)
    (folder / "witnesses.json").write_text(json.dumps(witnesses)+"\n")
    return witnesses, "" if witnesses else "No replayable witness within 64 formal steps"
