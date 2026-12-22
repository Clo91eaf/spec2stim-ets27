import json
import re
import subprocess
from workloads import FIELDS, OPS, spec

def opening(name):
    fields=FIELDS[name]
    desc=", ".join(f"{k} ({lo}..{hi})" for k,lo,hi in fields)
    ops=" Opcode mapping: "+", ".join(f"{i}={op}" for i,op in enumerate(OPS))+"." if name=="fetch_tag" else ""
    prompt=spec(name)+"\nWrite Accellera PSS for Andes PSSGen. Return PSS component members only, including action root_a with its activity. A supplied atomic action txn_a sends one native transaction; its rand fields are "+desc+"."+ops+" For the CPUs and decoder, a word is an unsigned instruction encoding. Use do txn_a with { field == expression; }; and repeat (N) { ... } or repeat (i : N) { ... }. You decide scenario ordering, constraints and repetition to cover the full plan. Only txn_a emits a transaction.\n"
    return prompt


def compile_reply(name,classpath,out,temp,reply):
    fields=FIELDS[name]
    body=reply.strip()
    m=re.search(r"(?ms)^```[^\n]*\n(.*?)^```[ \t]*$",body)
    if m: body=m[1]
    decls=[]
    for key,lo,hi in fields:
        typ="int" if lo<0 else "bit[31:0]"
        decls.append(f"rand {typ} {key};")
        decls.append(f"constraint {key} in [{lo}..{hi}];" if hi<2**32-1 else "")
    output=" ".join("{{"+key+"}}" for key,_,_ in fields)
    scenario="component pss_top {\naction txn_a {\n"+"\n".join(decls)+'\nexec body ASM = """TX '+output+'\n""";\n}\n'+body+"\n}\n"
    (out/"scenario.pss").write_text(scenario)
    temp.mkdir(exist_ok=True,parents=True)
    items=temp/"items.txt"
    with (temp/"gen.log").open("w") as log:
        proc=subprocess.run(["java","-cp",classpath,"PSSGenMain",str(out/"scenario.pss"),"-o",str(items),"-root","pss_top::root_a","-seed","11"],stdout=log,stderr=subprocess.STDOUT)
    if proc.returncode:
        print((temp/"gen.log").read_text()[-800:])
        raise RuntimeError("PSSGen rejected model source")
    rows=[]
    for line in items.read_text().splitlines():
        if not line.strip(): continue
        prefix,*words=line.split()
        assert prefix=="TX" and len(words)==len(fields)
        row=[int(s,0) for s in words]
        if name in ("ibex_decoder","ibex_cpu","mips_cpu") and row[0]<0:
            row[0] += 2**32
        assert all(lo<=v<=hi for v,(_,lo,hi) in zip(row,fields)),row
        if name=="fetch_tag": row[0]=OPS[row[0]]
        rows.append(row[0] if len(fields)==1 else row)
    if not rows: raise ValueError("No PSS transactions")
    (out/"transactions.json").write_text(json.dumps(rows)+"\n")
    return rows

