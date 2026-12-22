// The native harness resets the core and waits for both BTB ways to clear.
// Fold this deterministic part into the initial state of the search.
module mips_booted(input clk_i, input [31:0] value_i, output valid_i, output [31:0] ibus_address);
  reg [11:0] cycles = 0;
  localparam START = 2055;
  wire rst = cycles >= 3 && cycles < 6;
  always @(posedge clk_i) if (cycles < START) cycles <= cycles + 1'b1;
  wire ibus_read;
  assign valid_i = cycles == START && ibus_read;
  reg [31:0] instruction = 0;
  always @(posedge clk_i) if (ibus_read) instruction <= valid_i ? value_i : 32'd0;
  cocotb_mips dut(.clk(clk_i), .rst(rst), .intr(5'd0), .ibus_read(ibus_read), .ibus_address(ibus_address),
    .ibus_stall(1'b0), .ibus_rddata({32'b0,instruction}), .ibus_valid(1'b1),
    .ibus_ready(1'b1), .ibus_rddata_extra(64'd0), .ibus_extra_valid(1'b0),
    .dbus_stall(1'b0), .dbus_rddata(64'd0), .dbus_trans_out(1'b1),
    .dbus_uncached_stall(1'b0), .dbus_uncached_rddata(64'd0), .dbus_uncached_trans_out(1'b1));
endmodule
