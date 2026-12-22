"""Use the ordered union of positive read and write edges as the formal clock."""
import re


# Controller starts at t=117 ns, following the 117 ns read edge.
# Change enables between edges. The first native transaction ends at 121 ns.
WRAPPER = """module top(input clk_i, input rinc, input winc);
  reg valid_i = 0;
  reg [3:0] until_w = 3, until_r = 13;
  wire [3:0] delta = until_w < until_r ? until_w : until_r;
  reg first = 1;
  wire [3:0] hold_ns = delta + first;
  (* keep *) wire [5:0] value_i = {hold_ns, rinc, winc};
  wire wstep = until_w == delta, rstep = until_r == delta;
  always @(posedge clk_i) begin
    valid_i <= 1;
    if (valid_i) begin
      first <= 0;
      until_w <= wstep ? 10 : until_w - delta;
      until_r <= rstep ? 13 : until_r - delta;
    end
  end
  wire wfull, awfull, rempty, arempty;
  wire [4:0] wptr, rptr, wq2_rptr, rq2_wptr;
  wptr_full w(.wclk(clk_i), .tick(wstep), .wrst_n(valid_i), .winc(winc),
              .wq2_rptr(wq2_rptr), .wptr(wptr), .wfull(wfull), .awfull(awfull));
  rptr_empty r(.rclk(clk_i), .tick(rstep), .rrst_n(valid_i), .rinc(rinc),
               .rq2_wptr(rq2_wptr), .rptr(rptr), .rempty(rempty), .arempty(arempty));
  sync_r2w sw(.wclk(clk_i), .tick(wstep), .wrst_n(valid_i), .rptr(rptr), .wq2_rptr(wq2_rptr));
  sync_w2r sr(.rclk(clk_i), .tick(rstep), .rrst_n(valid_i), .wptr(wptr), .rq2_wptr(rq2_wptr));
"""


def build(dut, work):
    src = dut / "src"
    modules = []
    # The coverage monitor observes only the pointer/control cone. Retain the
    # upstream pointer logic and synchronize both sides on coincident edges.
    for filename, edge in (("sync_r2w", "w"), ("sync_w2r", "r"),
                           ("wptr_full", "w"), ("rptr_empty", "r")):
        module = (src / (filename + ".v")).read_text()
        module, ports = re.subn(r"(input\s+wire\s+" + edge + r"clk\s*,)",
                                r"\1\n    input wire tick,", module)
        module, flops = re.subn(r"(always\s*@\s*\(posedge\s+" + edge + r"clk\s+or\s+negedge\s+" + edge + r"rst_n\)\s*)begin",
                                 f"always @(posedge {edge}clk) if (tick || !{edge}rst_n) begin", module)
        if ports != 1 or not flops:
            raise RuntimeError(f"Unrecognized upstream FIFO control module {filename}")
        modules.append(module)
    rtl = work / "fifo_control.v"
    rtl.write_text("\n".join(modules))
    return WRAPPER, rtl
