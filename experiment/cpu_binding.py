"""Lower the upstream core and its bus interface for formal instruction generation."""
import os
import re
import shutil
import subprocess
from pathlib import Path
from workloads import WORK


def build(name, dut, work):
    rtl = work / "formal_cpu.v"
    if not rtl.exists():
        lower_cpu(name, dut, rtl)
    if name == "mips_cpu":
        init = work/"booted.il"
        if not init.exists():
            warmup = Path(__file__).with_name("mips_warmup.sv")
            script = (f"read_verilog -sv {rtl} {warmup}; prep -flatten -top mips_booted; "
                      "opt -full; setundef -undriven -zero; sim -clock clk_i -zinit -n 2055 -w; "
                      f"write_rtlil {work/'booted.tmp'}")
            with (work/"warmup.log").open("w") as log:
                subprocess.run(["yosys","-Q","-p",script], stdout=log, stderr=subprocess.STDOUT,check=True)
            (work/"booted.tmp").replace(init)
        rtl = init
    return Path(__file__).with_name(f"{name}.sv.in").read_text(), rtl


def lower_cpu(name, dut, target):
    sv2v = os.environ.get("SV2V") or shutil.which("sv2v") or WORK / "tools/sv2v"
    ibex = name == "ibex_cpu"
    module = "cocotb_ibex" if ibex else "cocotb_mips"
    if ibex:
        make = (dut / "Makefile").read_text()
        files = [dut / x for x in re.findall(r"\$\(PWD\)/([^\s\\]+?\.(?:sv|v))(?=\s)", make)]
        includes = ["-I" + str(dut / x) for x in re.findall(r"\+incdir\+\$\(PWD\)/([^\s]+)", make)]
    else:
        files = [x for x in sorted((dut/"src").rglob("*")) if x.suffix in (".sv", ".v")
                 and not x.name.startswith("fpu_") and x.stem != "cp0_forward"]
        files.append(dut / "cocotb_mips.sv")
        includes = ["-I" + str(dut/"src")]
    cmd = [sv2v, "-DSYNTHESIS", "-DRVFI", *includes, "--top="+module, *files]
    v = subprocess.check_output(cmd, text=True)
    if ibex:
        # This plusarg controls an optional display of the memory hierarchy only.
        v = v.replace('$value$plusargs("show_mem_paths=%0b", show_mem_paths);', "show_mem_paths = 0;")
        # These two RVFI extension counters terminate at the removed text
        # logger. They are hierarchical debug taps, outside the bus cone.
        v = re.sub(r"cs_registers_i\.mhpmcounter\[k \+ 3\]\[(?:31:0|63:32)\]", "32'd0", v)
        # The passive instruction-trace logger has inputs only and writes a text file.
        v, n = re.subn(r"module ibex_tracer\s*\(.*?\nendmodule", "", v, flags=re.S)
        if n != 1:
            raise RuntimeError("Could not isolate Ibex simulation logger")
        v, n = re.subn(r"ibex_tracer u_ibex_tracer\(.*?\);", "", v, flags=re.S)
        if n != 1:
            raise RuntimeError("Missing trace logger instantiation")
    else:
        # sv2v preserves explicit modport references in assignments. The master
        # and slave names designate views onto the same elaborated interface nets.
        v = re.sub(r"\b(ibus_if|dbus_if|dbus_uncached_if)\.(?:slave|master)\.", r"\1.", v)
        v = v.replace("cocotb_mips.", "")
        v = v.replace("module cocotb_mips (", "module cocotb_mips (\n  ibus_read, ibus_address,")
        v = v.replace("reg ibus_read;", "output reg ibus_read;").replace("reg [31:0] ibus_address;", "output reg [31:0] ibus_address;")
    target.write_text(v)
