"""Solve model-authored clocked covers and replay the returned input sequences."""
import os
import re
import shutil
import subprocess
from pathlib import Path


import cpu_binding
import fifo_binding
import weight_cone
from workloads import DESIGNS, UP, WORK

STRIDE = """module top(input clk_i, input signed [31:0] transaction);
  reg [1:0] phase = 0;
  always @(posedge clk_i) if (phase != 2) phase <= phase + 1'b1;
  wire rst_ni = phase != 0;
  wire valid_i = phase == 2;
  wire signed [31:0] value_i = valid_i ? transaction : (rst_ni ? 32'hbaaddead : 32'h0);
  always @* if (valid_i) assume(value_i >= -10000 && value_i <= 10000);
  wire [4:0] stride_1_o, stride_2_o;
  wire stride_1_valid_o, stride_2_valid_o;
  stride_detector dut(.*);
"""

SDRAM = """module top(input clk_i, input [31:0] value_i);
  reg init_n = 0;
  always @(posedge clk_i) init_n <= 1;
  wire issue, legal, cs_n, ras_n, cas_n, we_n;
  (* keep *) wire valid_i = init_n && issue;
  always @* if (init_n) assume(legal);
  sdram_driver dut(.clock(clk_i), .init_n, .value_i, .issue, .legal, .cs_n, .ras_n, .cas_n, .we_n);
"""


def binding(name):
    dut = UP / DESIGNS[name][0]
    if name in ("ibex_cpu","mips_cpu"):
        return cpu_binding.build(name, dut, WORK/name)
    if name == "async_fifo":
        return fifo_binding.build(dut, WORK/name)
    if name == "stride_detector":
        return STRIDE, dut / "stride_detector.sv"
    if name in ("fetch_tag", "weight_bank"):
        rtl = WORK/name/f"{name}.v"
        sources = ["top_pkg.sv", "ultraram.v", "ultraram_fifo.sv", "prefetcher_weight_bank.sv"]
        if name == "fetch_tag":
            sources = ["top_pkg.sv", "prefetcher_pkg.sv", "bram_fifo.sv", "ultraram.v", "ultraram_fifo.sv",
                       "prefetcher_streaming_manager.sv", "prefetcher_fetch_tag.sv"]
        sv2v = os.environ.get("SV2V") or shutil.which("sv2v") or WORK / "tools/sv2v"
        if not rtl.exists():
            subprocess.run([sv2v, "-w", rtl, *(dut/source for source in sources)], check=True)
        if name == "weight_bank":
            rtl = weight_cone.bounded_shift(WORK/name, weight_cone.build(WORK/name, rtl))
        return Path(__file__).with_name(f"{name}.sv.in").read_text(), rtl
    if name == "sdram_controller":
        work = WORK/name/"formal"
        subprocess.run([Path(__file__).with_name("prepare-rtl"), UP, work], check=True)
        return SDRAM, work/"driver_flat.sv"
    if name != "ibex_decoder":
        raise ValueError(f"No validated Direct SVA binding for {name}")
    flat = WORK / name / "decoder.v"
    sv2v = os.environ.get("SV2V") or shutil.which("sv2v") or WORK / "tools/sv2v"
    subprocess.run([sv2v, "-w", flat, dut/"ibex_pkg.sv", dut/"ibex_decoder.sv"], check=True)
    return decoder_wrapper(flat), flat


def decoder_wrapper(flat):
    # Match the native decoder wrapper's constant inputs, exporting real DUT outputs.
    ports = re.findall(r"^\s*output (?:wire|reg)\s*(\[\d+:\d+\])?\s*(\w+);", flat.read_text(), re.M)
    if not ports:
        raise RuntimeError("No decoder outputs found")
    declarations = "\n".join(f"  wire {width} {key};" for width, key in ports)
    outputs = ", ".join(f".{key}({key})" for _, key in ports)
    return f"""module top(input clk_i, input [31:0] value_i);
  wire valid_i = 1'b1;
{declarations}
  ibex_decoder #(.BranchTargetALU(1)) dut(.clk_i(1'b0), .rst_ni(1'b0),
    .branch_taken_i(1'b1), .instr_first_cycle_i(1'b1), .instr_rdata_i(value_i),
    .instr_rdata_alu_i(value_i), .illegal_c_insn_i(1'b0), {outputs});
"""


def prompt_wrapper(name):
    template = Path(__file__).with_name(f"{name}.sv.in")
    if template.is_file():
        return template.read_text()
    if name == "stride_detector":
        return STRIDE
    if name == "async_fifo":
        return fifo_binding.WRAPPER
    if name == "sdram_controller":
        return SDRAM
    flat = WORK / "ibex_decoder/decoder.v"
    if name == "ibex_decoder" and flat.is_file():
        return decoder_wrapper(flat)
    return binding(name)[0]
