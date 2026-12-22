"""Use the native basic_test and controller; substitute only the request transport."""
from copy import copy
import importlib
import json
import os
import pickle
from pathlib import Path
from global_shared_types import GlobalCoverageDatabase
from workloads import DESIGNS

name = os.environ["SUITE_DESIGN"]
dut_dir, module_name, _, _ = DESIGNS[name]
upstream = importlib.import_module(module_name)
upstream.input = lambda _: "0"
rows = json.loads(Path(os.environ["SUITE_INPUT"]).read_text())

def stride_counter_refs(db):
    # Apply the upstream name mapping to references into the live native counters.
    def cells(sequence):
        return [(sequence, index) for index in range(len(sequence))]

    refs = copy(db)
    refs.stride_1_seen = cells(db.stride_1_seen)
    refs.stride_2_seen = [cells(row) for row in db.stride_2_seen]
    refs.misc_bins = {key: (db.misc_bins, key) for key in db.misc_bins}
    return GlobalCoverageDatabase(refs).get_coverage_plan()


class Transport:
    def __init__(self):
        self.index = 0
        self.first = {}
        self.pending = None
        self.result = Path(os.environ["SUITE_SCORE"])

    def socket(self, _):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def term(self):
        pass

    def bind(self, _):
        pass

    def recv_pyobj(self):
        if self.index == len(rows) and name == "ibex_decoder":
            return None
        row = rows[self.index]
        self.index += 1
        if name == "ibex_decoder":
            return row
        value = [row] if name in ("ibex_cpu","mips_cpu") else row
        return upstream.Stimulus(value,self.index==len(rows))

    def recv(self):
        return pickle.dumps(self.recv_pyobj())

    def send_pyobj(self, reply):
        if isinstance(reply,tuple):
            state, db = reply
            self.state = vars(state)
        else:
            db = reply
            self.state = {}
        if name == "stride_detector":
            if self.pending is None:
                self.pending = stride_counter_refs(db)
            hits = [label for label, (row, key) in self.pending.items() if row[key] > 0]
            for label in hits:
                self.first[label] = self.index
                del self.pending[label]
        else:
            plan = GlobalCoverageDatabase(db).get_coverage_plan()
            for label, count in plan.items():
                if count > 0:
                    self.first.setdefault(label, self.index)
        if self.index==len(rows):
            plan = GlobalCoverageDatabase(db).get_coverage_plan()
            self.result.write_text(json.dumps(dict(transactions=len(rows),counts=plan,
                first_hit=self.first,state=self.state),default=int)+"\n")

original = upstream.SimulationController.__init__
def initialize(self,*args,**kwargs):
    original(self,*args,**kwargs)
    self.zmq_context.term()
    self.zmq_context=Transport()

upstream.SimulationController.__init__=initialize
basic_test=upstream.basic_test
