"""Certify and remove unreachable row operations in the 64-step Weight Bank model."""
import re
import subprocess
from pathlib import Path


def build(work, full):
    reduced = work / "bounded_weight.v"
    if reduced.exists():
        return reduced
    src = full.read_text()
    wrapper = Path(__file__).with_name("weight_bank.sv.in").read_text()
    proof = work/"row-bound-control"
    proof.mkdir(exist_ok=True)
    # The FIFO responses are arbitrary in this proof. Every control trace of
    # the full design is included, even if an actual FIFO could never respond.
    lo = src.index("ultraram_fifo #(", src.index("localparam row = _gv_row_1;"))
    hi = src.index("assign row_fifo_push[row]", lo)
    abstract = src[:lo] + """
    (* anyseq *) wire [2:0] fifo_response;
    assign {row_fifo_empty[row],row_fifo_full[row],row_fifo_out_valid[row]} = fifo_response;
    """ + src[hi:]
    # A completed dump can return only to WAITING. Abstracting its
    # termination condition removes all response payload logic from this proof.
    abstract, n = re.subn(r"4'd5: weight_bank_state_n = [^;]+;",
                          "4'd5: weight_bank_state_n = leave_dump ? 4'd4 : 4'd5;", abstract)
    if n != 1:
        raise ValueError("Unexpected dump-state transition")
    abstract = abstract.replace("reg [3:0] weight_bank_state;", "(* anyseq *) reg leave_dump; reg [3:0] weight_bank_state;")
    abstract = abstract.replace("module prefetcher_weight_bank (","module prefetcher_weight_bank (\n upper_push,")
    declaration = "wire [MAX_FEATURE_COUNT - 1:0] row_fifo_push;"
    abstract = abstract.replace(declaration, declaration+"\n output wire upper_push; assign upper_push = (weight_bank_state == 3) && (rows_fetched > 4);")
    if "module prefetcher_weight_bank (\n upper_push," not in abstract:
        raise ValueError("Cannot expose the row-push predicate")
    (proof/"abstract.v").write_text(abstract)
    (proof/"top.sv").write_text(wrapper.replace("prefetcher_weight_bank dut(", "wire upper_push;\n  prefetcher_weight_bank dut(.upper_push(upper_push),")
                              + "\n always @(posedge clk_i) if (resetn) assert(!upper_push);\nendmodule\n")
    (proof/"check.sby").write_text("""[options]
mode bmc
depth 65
[engines]
smtbmc z3
[script]
read_verilog -sv abstract.v
read_verilog -formal -sv top.sv
prep -flatten -top top
[files]
abstract.v
top.sv
""")
    with (proof/"sby.log").open("w") as log:
        subprocess.run(["sby","-f","check.sby"], cwd=proof, stdout=log, stderr=subprocess.STDOUT, check=True)
    if (proof/"check/status").read_text().split()[0] != "PASS":
        raise RuntimeError("Row bound not proved")
    # An upper row starts empty, never receives a push, and RTL gates pop by
    # !empty. Both enables stay zero. Keep the leaf itself, including RAM Xs.
    for port in ("push","pop"):
        src, n = re.subn(r"(assign row_fifo_" + port + r"\[row\] = )", r"\1(row < 4) && ", src)
        if n != 1:
            raise ValueError("Unexpected FIFO row binding")
    reduced.write_text(src)
    return reduced


def bounded_shift(work, bank):
    """A 64-step trace cannot shift bit 0 beyond position 63 after reset."""
    target = work/"certified64"/"bounded_weight.v"
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        return target
    proof = work/"shift-bound"
    proof.mkdir(exist_ok=True)
    (proof/"top.sv").write_text("""module top(input clk, input shift, clear, head);
  reg [1023:0] q = 0;
  always @(posedge clk) begin
    if (clear) q <= 0;
    else if (shift) q <= {q[1022:0], head};
    assert(q[1023:64] == 0);
  end
endmodule
""")
    (proof/"check.sby").write_text("""[options]
mode bmc
depth 65
[engines]
smtbmc z3
[script]
read_verilog -formal -sv top.sv
prep -top top
[files]
top.sv
""")
    with (proof/"sby.log").open("w") as log:
        subprocess.run(["sby","-f","check.sby"],cwd=proof,stdout=log,stderr=subprocess.STDOUT,check=True)
    if (proof/"check/status").read_text().split()[0] != "PASS":
        raise RuntimeError("Shift bound not proved")
    src = bank.read_text()
    old = "row_pop_shift[row] <= row_pop_shift[row - 1];"
    if src.count(old) != 1 or src.count("row_pop_shift[row] <= 1'sb0;") != 2:
        raise ValueError("Unexpected weight-bank shift register writes")
    target.write_text(src.replace(old, "row_pop_shift[row] <= (row < 64) && row_pop_shift[row - 1];"))
    return target


def certify_issue(work):
    """Check that the first legal request always finds the bank idle."""
    proof = work/"issue-ready"
    proof.mkdir(exist_ok=True)
    if (proof/"check/status").exists() and (proof/"check/status").read_text().split()[0] == "PASS":
        return
    original = work/"row-bound-control"
    (proof/"abstract.v").write_bytes((original/"abstract.v").read_bytes())
    test = (original/"top.sv").read_text().replace("assert(!upper_push)", "assert(started || req_ready)")
    (proof/"top.sv").write_text(test)
    (proof/"check.sby").write_bytes((original/"check.sby").read_bytes())
    with (proof/"sby.log").open("w") as log:
        subprocess.run(["sby","-f","check.sby"],cwd=proof,stdout=log,stderr=subprocess.STDOUT,check=True)
    if (proof/"check/status").read_text().split()[0] != "PASS":
        raise RuntimeError("Issue-ready equivalence not established")
