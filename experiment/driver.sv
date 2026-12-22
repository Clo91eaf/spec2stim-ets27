// Issue slots follow SimulationController.controller_loop. The low three bits
// are packed as {reset, rd_enable, wr_enable}. The issued flag is used only to decode formal traces.
module sdram_driver(input clock, init_n, input [31:0] value_i,
                    output legal, issue, cs_n, ras_n, cas_n, we_n);
  reg wr, rd, reset_active, waiting;
  reg [1:0] reset_delay;
  wire [3:0] state_cnt;
  wire busy;
  assign issue = reset_delay == 0 && (waiting || !busy) && state_cnt == 0;
  assign legal = value_i[31:3] == 0;
  sdram_controller dut(.clk(clock), .rst_n(init_n && !reset_active),
    .wr_addr(24'd0), .rd_addr(24'd0), .wr_data(16'd0),
    .wr_enable(wr), .rd_enable(rd), .busy(busy), .state_cnt(state_cnt),
    .cs_n(cs_n), .ras_n(ras_n), .cas_n(cas_n), .we_n(we_n));
  always @(posedge clock) begin
    if (!init_n) begin
      wr <= 0;
      rd <= 0;
      reset_active <= 0;
      reset_delay <= 0;
      waiting <= 1;
    end else if (issue) begin
      wr <= value_i[0];
      rd <= value_i[1];
      reset_active <= value_i[2];
      reset_delay <= value_i[2] ? 3 : 0;
      waiting <= 0;
    end else if (reset_delay != 0) begin
      reset_delay <= reset_delay - 1'b1;
    end else if (waiting || !busy) begin
      waiting <= 1;
      reset_active <= 0;
    end
  end
endmodule
