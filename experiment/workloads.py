"""Native LLM4DV launch parameters and transaction-port bindings."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "third-party/llm4dv"
WORK = ROOT / "replay-out/fixtures"
# name: upstream directory, cocotb test module, description, prompt class
DESIGNS = {
    "sdram_controller": ("sdram_controller","sdram_controller_cocotb","SDRAM","TemplatePromptGeneratorSDRAM"),
    "stride_detector": ("stride_detector","stride_detector_cocotb","SD","TemplatePromptGenerator4SD1"),
    "ibex_decoder": ("ibex_decoder","ibex_decoder_cocotb","ID","TemplatePromptGenerator4ID1"),
    "ibex_cpu": ("ibex_cpu","cocotb_ibex","IC","TemplatePromptGenerator4IC2"),
    "mips_cpu": ("mips_cpu","cocotb_mips","MC","TemplatePromptGenerator4MC"),
    "weight_bank": ("agile_prefetcher/weight_bank","agile_prefetcher_weight_bank_cocotb","AG_WB","TemplatePromptGeneratorAG_WB"),
    "fetch_tag": ("agile_prefetcher/fetch_tag","agile_prefetcher_fetch_tag_cocotb","AG_FT","TemplatePromptGeneratorAG_FT"),
    "async_fifo": ("async_fifo","async_fifo_cocotb","AF","TemplatePromptGeneratorAF"),
}
FIELDS = {
    "sdram_controller":[("wr_enable",0,1),("rd_enable",0,1),("reset",0,1)],
    "stride_detector": [("value",-10000,10000)],
    "ibex_decoder": [("word",0,2**32-1)], "ibex_cpu":[("word",0,2**32-1)],
    "mips_cpu":[("word",0,2**32-1)],
    "weight_bank":[("in_features",1,64),("out_features",1,64)],
    "fetch_tag":[("opcode",0,4),("nodeslot",0,63),("feature_count",1,1023),("neighbour_count",1,1023)],
    "async_fifo":[("hold_ns",1,1000),("read_en",0,1),("write_en",0,1)],
}
OPS = ["allocate","deallocate","adjacency_write","message_write","scale_write"]
def bins(name):
    """Native coverage bins of the LLM4DV testbench, in its order."""
    return json.loads((ROOT / "experiment/bins" / f"{name}.json").read_text())


def spec(name):
    return (UP / ("examples_"+DESIGNS[name][2]) / "bins_description.txt").read_text()
