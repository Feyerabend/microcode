// The testbench for micro.v: the world around the micro-machine, in
// simulation, as grow/tb.v is for grow/cpu.v.
//
// It fills the control store, the dispatch table and M from files that
// vrun.py writes (M holds the program and the microprogram's data),
// drives the clock, and writes each byte the machine outputs to standard
// output or standard error. When the machine halts it writes the cycles
// and the status to standard error, as lines vrun.py reads and removes.
//
//     vvp sim +store=s.hex +dispatch=d.hex +memory=m.hex +length=n [+limit=cycles]

`timescale 1ns / 1ns

module tb;
    reg clock = 0;
    reg reset = 1;
    reg [31:0] length;
    reg [1023:0] sfile, dfile, mfile;
    reg [63:0] limit;
    reg [63:0] cycles = 0;

    wire out_valid, out_err, halted, fault;
    wire [7:0] out_byte, status;

    micro machine (
        .clock(clock), .reset(reset), .code_len(length),
        .out_valid(out_valid), .out_err(out_err), .out_byte(out_byte),
        .halted(halted), .status(status), .fault(fault)
    );

    localparam STDERR = 32'h8000_0002;
    integer i;

    initial begin
        if (!$value$plusargs("store=%s", sfile) || !$value$plusargs("dispatch=%s", dfile)
            || !$value$plusargs("memory=%s", mfile) || !$value$plusargs("length=%d", length)) begin
            $fdisplay(STDERR, "usage: vvp sim +store=.. +dispatch=.. +memory=.. +length=n");
            $finish(0);
        end
        if (!$value$plusargs("limit=%d", limit))
            limit = 100000000;
        for (i = 0; i < (1 << 17); i = i + 1)
            machine.M[i] = 0;
        $readmemh(sfile, machine.store);
        $readmemh(sfile, machine.store_b);
        $readmemh(dfile, machine.dispatch);
        $readmemh(mfile, machine.M);
        #5 clock = 1;
        #5 clock = 0;
        reset = 0;
        forever begin
            #5 clock = 1;
            #5 clock = 0;
        end
    end

    // Each rising edge runs one microword, and is counted as it starts.
    always @(posedge clock)
        if (!reset && !machine.halted && !machine.fault)
            cycles = cycles + 1;

    // What a microword did is seen on the falling edge after it.
    always @(negedge clock) if (!reset) begin
        if (out_valid) begin
            if (out_err) begin
                $fflush;
                $fwrite(STDERR, "%c", out_byte);
            end else begin
                $write("%c", out_byte);
            end
        end
        if (halted) begin
            $fflush;
            $fdisplay(STDERR, "cycles %0d", cycles);
            $fdisplay(STDERR, "status %0d", status);
            $finish(0);
        end
        if (fault) begin
            $fflush;
            $fdisplay(STDERR, "micro: fault at %03x", machine.upc);
            $fdisplay(STDERR, "status 3");
            $finish(0);
        end
        if (cycles > limit) begin
            $fflush;
            $fdisplay(STDERR, "micro: no halt after %0d cycles", limit);
            $fdisplay(STDERR, "status 3");
            $finish(0);
        end
    end
endmodule
