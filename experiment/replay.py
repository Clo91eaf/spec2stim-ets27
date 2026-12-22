import json
import os
from pathlib import Path
import subprocess
import re
from functools import cache

@cache
def libpython():
    return subprocess.check_output(["cocotb-config","--libpython"], text=True).strip()

import xml.etree.ElementTree as ET
from workloads import DESIGNS, WORK, UP

def replay(name,rows,work):
    work.mkdir(parents=True,exist_ok=True)
    (work/"input.json").write_text(json.dumps(rows)+"\n")
    dut=UP/DESIGNS[name][0]
    if name=="ibex_cpu":
        (work/"test_prog.bin").write_bytes((dut/"test_prog.bin").read_bytes())
    elif name=="mips_cpu":
        # The upstream streaming memory returns the instruction queue or zero.
        # load_bin opens this file, but run_mem never reads the loaded map.
        (work/"test_prog.bin").touch()
    env=dict(os.environ, SUITE_DESIGN=name,SUITE_INPUT=str(work/"input.json"),
             SUITE_SCORE=str(work/"score.json"),RANDOM_SEED="11",
             PYTHONPATH=os.pathsep.join(map(str,[Path(__file__).resolve().parent,dut,UP]))+os.pathsep+os.environ.get("PYTHONPATH",""))
    binary = WORK/name/"sim/Vtop"
    if binary.exists():
        module = re.search(r"^TOPLEVEL\s*[:?]?=\s*(\w+)", (dut/"Makefile").read_text(), re.M)
        env.update(MODULE="suite_tb", TOPLEVEL=module[1], TOPLEVEL_LANG="verilog",
                   LIBPYTHON_LOC=libpython(), COCOTB_RESULTS_FILE=str(work/"results.xml"))
        cmd = [str(binary)]
    else:
        cmd = ["make", "-f", str(dut/"Makefile"), f"PWD={dut}", f"SIM_BUILD={WORK/name/'sim'}","MODULE=suite_tb"]
    for old in ("score.json","results.xml"):
        (work/old).unlink(missing_ok=True)
    with (work/"replay.log").open("w") as log:
        subprocess.run(cmd,cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=ET.parse(work/"results.xml")
    if len(result.findall(".//testcase"))!=1 or result.find(".//failure") is not None or result.find(".//error") is not None:
        raise RuntimeError(f"native replay failed: {work/'replay.log'}")
    return json.loads((work/"score.json").read_text())
