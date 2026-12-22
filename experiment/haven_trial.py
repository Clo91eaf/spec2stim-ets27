"""Run the upstream HAVEN sequence frontend and collect its issued UVM items."""
import json
import os
from pathlib import Path
import re
import subprocess

from workloads import FIELDS, OPS, spec


def opening(design):
    fields = ", ".join(f"{key} ({lo}..{hi})" for key, lo, hi in FIELDS[design])
    ops = " Opcode mapping: " + ", ".join(f"{i}={op}" for i, op in enumerate(OPS)) + "." if design=="fetch_tag" else ""
    return spec(design) + f"""
Write a HAVEN DSLSequenceSet as JSON, with module_name "{design}" and a sequences array.
Each sequence has a unique SV identifier name, a description, optional params, locals and
init_steps, and an ordered steps array. Sequences run in array order, using parameter defaults.
The native transaction item has these rand fields: {fields}.{ops}
The native driver accepts transaction items directly. There is no register bus or memory BFM
mapping. In this binding HAVEN emits items for randomize_send steps:
{{"type":"randomize_send","name":"send_item","repeat":1,"constraints":["field == expression"]}}.
Use native field names and SystemVerilog randomization constraints without trailing semicolons.
Choose the constraints, sequence order and repetitions to address the coverage plan.
Return the JSON only.
"""


def build_tb(design, sequence_names):
    fields=FIELDS[design]
    decl=[]
    for key,lo,hi in fields:
        typ = "int" if lo < 0 else f"bit [{max(1, hi.bit_length())-1}:0]"
        decl += [f"    rand {typ} {key};"]
        if lo != 0 or hi != (1 << hi.bit_length()) - 1:
            decl += [f"    constraint range_{key} {{ {key} inside {{[{lo}:{hi}]}}; }}"]
    item = f"""class {design}_seq_item extends uvm_sequence_item;
    `uvm_object_utils({design}_seq_item)
{chr(10).join(decl)}
    function new(string name = "item"); super.new(name); endfunction
  endclass"""
    fmt=" ".join("%0d" for _ in fields)
    values=", ".join(f"item.{key}" for key,_,_ in fields)
    calls="\n".join(f'        begin {seq} s = new("{seq}"); s.start(sequencer); end' for seq in sequence_names)
    return item, f"""`include "uvm_macros.svh"
package sequences_pkg;
  import uvm_pkg::*;
  {item}
  `include "sequences.svh"
endpackage
module haven_tb;
  import uvm_pkg::*;
  import sequences_pkg::*;
  initial begin
    uvm_sequencer #({design}_seq_item) sequencer = new("sequencer", null);
    fork
      begin
        forever begin
          {design}_seq_item item;
          sequencer.get_next_item(item);
          $display("HAVEN_TX {fmt}", {values});
          // Advance the UVM collector once per transfer so long sequences can make time progress.
          #1;
          sequencer.item_done();
        end
      end
      begin
{calls}
        $finish;
      end
    join
  end
endmodule
"""


def simulate(design, answer, folder, work):
    from haven.dsl.codegen import DSLCodegen, dsl_filter_stats
    from haven.dsl.schema import DSLSequenceSet
    from pydantic import ValidationError
    block=re.search(r"(?ms)^```[^\n]*\n(.*?)^```[ \t]*$",answer)
    source=block[1] if block else answer.strip()
    (folder/"sequence.json").write_text(source+"\n")
    try:
        plan=DSLSequenceSet.model_validate_json(source)
    except ValidationError as exc:
        return [], str(exc)[:1000]
    names=[s.name for s in plan.sequences]
    if plan.module_name != design or not names or len(names)!=len(set(names)) or not all(re.fullmatch(r"[a-zA-Z_]\w*",s) for s in names):
        return [], f"Expected module_name {design!r} and distinct SystemVerilog sequence names."
    item,tb=build_tb(design,names)
    dsl_filter_stats.reset()
    code=DSLCodegen().generate(plan, seq_item_code=item)
    (work/"sequences.svh").write_text("\n".join(code))
    (folder/"constraint-filter.json").write_text(json.dumps(dsl_filter_stats.to_dict())+"\n")
    (work/"tb.sv").write_text(tb)
    uvm=Path(os.environ["HAVEN_UVM"]).resolve()
    cache=work.parent/"uvm-obj"
    with (work/"build.log").open("w") as fp:
        proc=subprocess.run([os.environ.get("HAVEN_VERILATOR","verilator"),"--binary","--assert","--timing","-j","2","-Wno-fatal","+define+UVM_NO_DPI","-I"+str(uvm),"-I"+str(work),str(uvm/"uvm_pkg.sv"),str(work/"tb.sv"),"--top-module","haven_tb","--Mdir",str(cache)],cwd=work,stdout=fp,stderr=subprocess.STDOUT)
    if proc.returncode:
        errs=[s for s in (work/"build.log").read_text(errors="replace").splitlines() if s.startswith("%Error") and "sequences.svh" in s]
        if errs: return [], "\n".join(errs[:5])[:1000]
        raise RuntimeError(f"HAVEN build failed at {work/'build.log'}")
    with (work/"items.log").open("w") as fp:
        proc=subprocess.run([cache/"Vhaven_tb","+verilator+seed+11"],cwd=work,stdout=fp,stderr=subprocess.STDOUT)
    if proc.returncode:
        lines=(work/"items.log").read_text(errors="replace").splitlines()
        if any("randomiz" in line.lower() or "sequences.svh" in line for line in lines):
            return [], "\n".join(lines[-5:])[:1000]
        raise RuntimeError(f"HAVEN sequence execution failed at {work/'items.log'}")
    fields=FIELDS[design]
    rows=[]
    for line in (work/"items.log").read_text().splitlines():
        if not line.startswith("HAVEN_TX "): continue
        row=list(map(int,line.split()[1:]))
        if len(row)!=len(fields) or any(not lo<=x<=hi for x,(_,lo,hi) in zip(row,fields)):
            raise ValueError(f"Invalid native sequence item: {row}")
        if design=="fetch_tag": row[0]=OPS[row[0]]
        rows.append(row[0] if len(row)==1 else row)
    (folder/"transactions.json").write_text(json.dumps(rows)+"\n")
    return rows, "" if rows else "No native sequence items were issued"
