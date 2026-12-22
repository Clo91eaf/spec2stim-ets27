"""Native LLM4DV prompt generator and reply extraction for each design."""
from importlib import import_module
from inspect import signature
from workloads import DESIGNS, FIELDS, UP
from stimuli_extractor import DumbExtractor, UniversalExtractor
from stimuli_filter import Filter, UniversalFilter

def native_prompt(name):
    _,_,code,klass=DESIGNS[name]
    ctor=getattr(import_module("prompt_generators.prompt_generator_template_"+code),klass)
    args=dict(bin_descr_path=str(UP/f"examples_{code}/bins_description.txt"),code_summary_type=0,sampling_missed_bins_method="RANDOM")
    if name in ("stride_detector", "ibex_decoder", "ibex_cpu", "mips_cpu"):
        args["few_shot"] = 1
    if name == "weight_bank":
        dut = UP / DESIGNS[name][0]
        args.update(code_summary_type=1, dut_code_path=str(dut/"prefetcher_weight_bank.sv"),
                    tb_code_path=str(dut/"agile_prefetcher_weight_bank_cocotb.py"))
    if "easy_cutoff" in signature(ctor).parameters:
        args["easy_cutoff"]=200 if name in ("ibex_decoder","stride_detector") else 50
    return ctor(**args)

def extract(name,answer):
    if name=="stride_detector":return Filter(-10000,10000)(DumbExtractor()(answer))
    fields=FIELDS[name]
    raw=UniversalExtractor(len(fields))(answer)
    if not raw:return []
    hex_words=name in ("ibex_cpu","mips_cpu","ibex_decoder")
    bounds=[(lo,hi) for key,lo,hi in fields]
    if name=="fetch_tag":bounds[0]=None
    parsed=UniversalFilter(bounds,hex_words)(raw)
    return [row[0] for row in parsed] if hex_words else parsed
