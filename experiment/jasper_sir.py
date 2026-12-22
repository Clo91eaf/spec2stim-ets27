"""Solve one prepared minimal-Gen round in one JasperGold FPV session.

Pass the design, the existing round directory containing build.ys and
lowered/report.json, and a fresh output directory. status.tsv records every
Jasper result. stimulus.json maps each covered Gen label to native transactions.
"""
import json
import os
import re
import signal
import subprocess

from sir_trial import native_word

BOUND = 64
IDENTIFIER = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*")
# write_verilog emits mapped flop initializers on their declarations.
INITIAL_REG = re.compile(r"^  reg (?:\[\d+:\d+\] )?(\S+)\s*=\s*([^;]+);$", re.M)


def symbolic_inputs(rtl):
    """Expose Yosys formal sources as Jasper primary inputs, preserving anyconst stability."""
    ports = []
    cells = re.compile(r"\\\$(anyconst|anyseq)\s+#\(\s*\.WIDTH\((?:\d+'d)?(\d+)\)\s*\)"
                       r"\s+\S+\s+\(\s*\.Y\(([^()]+)\)\s*\);")
    def replace(match):
        kind, width, target = match.groups()
        port = f"sir_jg_symbolic_{len(ports)}"
        ports.append(port)
        lines = [f"input [{int(width)-1}:0] {port};", f"assign {target} = {port};"]
        if kind == "anyconst":
            lines.append(f"assume property (@(posedge clk_i) sir_jg_frame != 0 |-> $stable({port}));")
        return "\n  ".join(lines)
    result = cells.sub(replace, rtl)
    if ports:
        result, count = re.subn(r"(\bmodule top\([^;]+?)\);", r"\1, " + ", ".join(ports) + ");", result)
        if count != 1:
            raise ValueError("Could not attach the symbolic inputs to the formal top")
    return result


def prepare(work, output, selected, yosys):
    requests = json.loads((work / "lowered/report.json").read_text())["requests"]
    labels = list(requests) if selected is None else selected
    if not labels or len(set(labels)) != len(labels):
        raise ValueError("Expected one or more distinct Gen labels")
    for label in labels:
        if not IDENTIFIER.fullmatch(label) or requests[label] != {"count": 1}:
            raise ValueError(f"Expected a minimal Gen request for {label!r}")
    script = (work / "build.ys").read_text().split("design -reset\n")[-1]
    prefix, marker, _ = script.partition("\nmemory_nordff\n")
    if not marker:
        raise ValueError("Unrecognized SIR design preparation script")
    netlist = output / "model.sv"
    with (output / "prepare.log").open("w") as log:
        subprocess.run([yosys, "-Q", "-"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                       input=prefix + '\nflatten\nmemory_map\nopt_clean\nwrite_verilog -noattr "'
                       + str(netlist) + '"\n', text=True, check=True)
    rtl = netlist.read_text()
    if rtl.count("\nendmodule") != 1 or re.search(r"^  initial\b", rtl, re.M):
        raise ValueError("Expected one flattened module with register-declaration initializers")
    initial = INITIAL_REG.findall(rtl)
    if len(initial) != len(re.findall(r"^  reg [^;\n]+? = ", rtl, re.M)):
        raise ValueError("Could not export every register initializer")
    # Jasper's explicit state file starts at frame zero; it advances neither DUT nor monitor.
    with (output / "initial.state").open("w") as state:
        for reg, literal in initial:
            state.write(f"{reg}\n{literal}\n")
        state.write("sir_jg_frame\n7'd0\n")
    helper = f"""
  reg [6:0] sir_jg_frame;
  reg [31:0] sir_jg_previous;
  always @(posedge clk_i) begin
    if (sir_jg_frame <= {BOUND}) sir_jg_frame <= sir_jg_frame + 1'b1;
    sir_jg_previous <= sir_input;
  end
  assume property (@(posedge clk_i) sir_legal);
  wire sir_jg_endpoint = sir_jg_frame >= 1 && sir_jg_frame <= {BOUND}
                         && sir_input == sir_jg_previous;
"""
    for i, label in enumerate(labels):
        helper += f"  jg_cover_{i}: cover property (@(posedge clk_i) sir_jg_endpoint && sir_goal_{label});\n"
    netlist.write_text(symbolic_inputs(rtl.replace("\nendmodule", helper + "endmodule")))
    (output / "labels.txt").write_text("\n".join(labels) + "\n")
    (output / "solve.tcl").write_text(TCL)
    return labels


TCL = """if {[catch {
  clear -all
  analyze -sv12 model.sv
  elaborate -disable_auto_bbox -top top
  clock clk_i
  reset -init_state initial.state -disable_wildcard
  set_trace_optimization standard
  set f [open labels.txt r]
  set labels [split [string trim [read $f]] "\\n"]
  close $f
  set props {}
  for {set i 0} {$i < [llength $labels]} {incr i} {lappend props top.jg_cover_$i}
  prove -property $props
  set status_file [open status.tsv w]
  foreach property $props label $labels {
    set status [get_property_info $property -list status]
    puts $status_file "$label\\t$status"
    if {$status eq "covered"} {
      visualize -cover -property $property
      set f [open traces/$label.tsv w]
      foreach frame [visualize -get_value sir_jg_frame -radix bin] \
              valid [visualize -get_value valid_i -radix bin] \
              value [visualize -get_value value_i -radix bin] {
        puts $f "$frame\\t$valid\\t$value"
      }
      close $f
    }
  }
  close $status_file
} reason]} {
  puts stderr $reason
  exit 1 -force
}
exit 0 -force
"""


def bits(value):
    match = re.fullmatch(r"(?:\d+'[bB])?([01]+)", value.strip())
    if not match:
        raise ValueError(f"Expected a concrete binary value from JasperGold, got {value!r}")
    return int(match[1], 2)


def issued_words(trace):
    frames = [line.split("\t") for line in trace.read_text().splitlines()]
    if not 1 <= len(frames) - 1 <= BOUND:
        raise ValueError(f"Invalid witness length in {trace}")
    if [bits(row[0]) for row in frames] != list(range(len(frames))):
        raise ValueError(f"Trace does not start at formal frame zero or skips cycles in {trace}")
    return [bits(word) for _, valid, word in frames[:-1] if bits(valid)]


def transactions(trace, design):
    return [native_word(design, word) for word in issued_words(trace)]


# Wall-clock limit of one JasperGold call (prove and trace export).
FORMAL_TIMEOUT_S = 2 * 3600
FORMAL_TIMEOUT_MESSAGE = ("JasperGold did not finish within the 2-hour limit, so no witnesses from this reply were "
                          "replayed. Register fewer or simpler goals.")


JG = ["jg", "-no_wait", "-batch", "-tcl", "solve.tcl", "-proj", "project"]  # Cadence JasperGold, on PATH


class FormalTimeout(RuntimeError):
    pass


def run_jasper(cmd, *, check=False, **kwargs):
    """Run JasperGold in its own process group and kill the whole group at FORMAL_TIMEOUT_S."""
    proc = subprocess.Popen(cmd, start_new_session=True, **kwargs)
    try:
        proc.wait(timeout=FORMAL_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        raise FormalTimeout(FORMAL_TIMEOUT_MESSAGE)
    except BaseException:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        raise
    if check and proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, cmd)
    return subprocess.CompletedProcess(cmd, proc.returncode)


def solve(design, work, output, selected=None, yosys="yosys"):
    output.mkdir(parents=True, exist_ok=False)
    (output / "traces").mkdir()
    labels = prepare(work, output, selected, yosys)
    # JasperGold uses its own runtime libraries.
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    with (output / "jg.log").open("w") as log:
        run_jasper(JG,
                   cwd=output, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    states = dict(line.split("\t") for line in (output / "status.tsv").read_text().splitlines())
    if list(states) != labels:
        raise RuntimeError(f"Incomplete property results in {output}")
    stimuli = {label: transactions(output / "traces" / f"{label}.tsv", design)
               for label in labels if states[label] == "covered"}
    (output / "stimulus.json").write_text(json.dumps(stimuli) + "\n")
    return states, stimuli
