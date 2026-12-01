`timescale 1ns / 1ns

// Chapter 11: the circuit of chapter 6, with the microword prefetched.
//
// In chapter 6 a cycle read its microword from the control store, ran it,
// chose the next address, and gave that address back to the control store,
// all in one clock. Here the next microword is read while this one runs:
// both its possible successors at once, `next` from one copy of the control
// store and `alt` (or the return address) from a second copy. At the end
// of the cycle the branch only chooses between two words already read.
// A dispatch cannot be read ahead, since its target depends on its result:
// the cycle after a dispatch is empty, a bubble, while its target is read.
// The microcode means what it meant; it costs one cycle more a dispatch,
// and a second copy of the control store.
//
// The same machine as micro.c, word for word and cycle for cycle. The control store and the
// dispatch table are memories, filled from the assembled microprogram,
// so the circuit does not know which macro machine it runs: change the
// microprogram, and it is another machine. Compare grow/cpu.v, where the
// macro machine is the circuit.
//
// The microword (see micro.c):
//
//   63-60 alu  59-56 a  55-52 b  51 k  50-47 dest  46 we  45-44 mem
//   43-40 cond  39-30 next  29-20 alt  19-0 const
//
// The world sees three things: a byte written (out_valid, out_err for
// standard error, out_byte); the halt (halted, with status); and a fault
// of the micro-machine itself (a memory address out of range, or the
// return stack over- or underflowing), which micro.c reports as exit 3.

module micro #(
    parameter STORE = 1024,         // words of control store
    parameter MBITS = 17            // M has 2^MBITS words
) (
    input  wire        clock,
    input  wire        reset,
    input  wire [31:0] code_len,    // put in r0 at reset
    output reg         out_valid,
    output reg         out_err,
    output reg   [7:0] out_byte,
    output reg         halted,
    output reg   [7:0] status,
    output reg         fault
);

    localparam A = 0, B = 1, ADD = 2, SUB = 3, AND = 4, OR = 5, XOR = 6,
               SHL = 7, SHR = 8, ZERO = 9, INC = 10, DEC = 11, NOT = 12;
    localparam NEVER = 0, IFZ = 1, IFNZ = 2, IFC = 3, IFNC = 4, IFN = 5,
               IFNN = 6, IFLT = 7, IFGE = 8, DISPATCH = 9, CALL = 10,
               RET = 11, HALT = 15;
    localparam NOMEM = 0, READ = 1, WRITE = 2, OUT = 3;

    reg [63:0] store    [0:STORE-1];    // the control store
    reg [63:0] store_b  [0:STORE-1];    // its copy, for the second successor
    reg  [9:0] dispatch [0:32];         // opcodes 0 to 31, then the default
    reg [31:0] M        [0:(1 << MBITS)-1];
    reg [31:0] r        [0:15];
    reg  [9:0] rstack   [0:7];          // the return stack of call and ret
    reg  [3:0] rsp;
    // The prefetch: wa and wb are the two successors read in the last cycle,
    // from the addresses ua and ub; sel says which the branch chose. After
    // a dispatch, bubble is set, and pend is its target, being read.
    reg [63:0] wa, wb;
    reg  [9:0] ua, ub, pend;
    reg        sel, bubble;
    wire [9:0] upc = sel ? ub : ua;

    // The current microword, taken apart (a bubble is the word 0: nothing).
    wire [63:0] w     = bubble ? 64'd0 : sel ? wb : wa;
    wire  [3:0] alu   = w[63:60];
    wire  [3:0] fa    = w[59:56];
    wire  [3:0] fb    = w[55:52];
    wire        k     = w[51];
    wire  [3:0] dest  = w[50:47];
    wire        we    = w[46];
    wire  [1:0] mem   = w[45:44];
    wire  [3:0] cond  = w[43:40];
    wire  [9:0] next  = w[39:30];
    wire  [9:0] alt   = w[29:20];
    wire [31:0] konst = {{12{w[19]}}, w[19:0]};

    wire [31:0] x = r[fa];
    wire [31:0] y = k ? konst : r[fb];
    wire [31:0] mread = M[x[MBITS-1:0]];  // what a read would give

    // The ALU, and the carry and overflow, as in micro.c.
    reg [31:0] res;
    reg        c, v;
    always @* begin
        c = 0;
        v = 0;
        case (alu)
            A:    res = x;
            B:    res = y;
            ADD:  begin {c, res} = {1'b0, x} + {1'b0, y};
                        v = (x[31] == y[31]) && (res[31] != x[31]); end
            SUB:  begin res = x - y; c = x >= y;
                        v = (x[31] != y[31]) && (res[31] != x[31]); end
            AND:  res = x & y;
            OR:   res = x | y;
            XOR:  res = x ^ y;
            SHL:  begin res = x << 1; c = x[31]; end
            SHR:  begin res = x >> 1; c = x[0]; end
            ZERO: res = 0;
            INC:  begin res = x + 1; c = res == 0; v = res == 32'h8000_0000; end
            DEC:  begin res = x - 1; c = x != 0; v = x == 32'h8000_0000; end
            default: res = ~x;      // NOT
        endcase
        if (mem == READ)
            res = mread;
        else if (mem != NOMEM)
            res = y;
        if (mem != NOMEM) begin
            c = 0;
            v = 0;
        end
    end

    wire z = res == 0;
    wire n = res[31];
    reg take;
    always @* begin
        case (cond)
            IFZ:  take = z;
            IFNZ: take = !z;
            IFC:  take = c;
            IFNC: take = !c;
            IFN:  take = n;
            IFNN: take = !n;
            IFLT: take = n != v;
            IFGE: take = n == v;
            default: take = 0;
        endcase
    end

    // Is an address of M in range? (micro.c checks the same.)
    wire out_of_range = !bubble && (mem == READ || mem == WRITE) && (x >> MBITS) != 0;

    // What to read in this cycle, for the next.
    wire [9:0] addr_a = bubble ? pend : next;
    wire [9:0] addr_b = bubble ? pend : cond == RET ? rstack[rsp[2:0] - 3'd1] : alt;

    integer i;
    always @(posedge clock) begin
        out_valid <= 0;
        if (reset) begin
            wa <= store[0];
            ua <= 0;
            sel <= 0;
            bubble <= 0;
            rsp <= 0;
            halted <= 0;
            fault <= 0;
            status <= 0;
            for (i = 0; i < 16; i = i + 1)
                r[i] <= 0;
            r[0] <= code_len;
        end else if (!halted && !fault) begin
            if (out_of_range) begin
                fault <= 1;
            end else begin
                // Read both successors, for the next cycle to choose from.
                wa <= store[addr_a];
                wb <= store_b[addr_b];
                ua <= addr_a;
                ub <= addr_b;
                bubble <= 0;
                if (we)
                    r[dest] <= res;
                if (mem == WRITE)
                    M[x[MBITS-1:0]] <= y;
                if (mem == OUT) begin
                    out_valid <= 1;
                    out_err <= fa[0];
                    out_byte <= y[7:0];
                end
                case (cond)
                    DISPATCH: begin             // not read ahead: a bubble
                        bubble <= 1;
                        pend <= dispatch[res < 32 ? res[5:0] : 6'd32];
                        sel <= 0;
                    end
                    CALL: begin
                        if (rsp == 8) fault <= 1;
                        rstack[rsp[2:0]] <= next;
                        rsp <= rsp + 1;
                        sel <= 1;               // alt: the subroutine
                    end
                    RET: begin
                        if (rsp == 0) fault <= 1;
                        rsp <= rsp - 1;
                        sel <= 1;               // the return address, read as b
                    end
                    HALT: begin
                        halted <= 1;
                        status <= konst[7:0];
                    end
                    default: sel <= take;
                endcase
            end
        end
    end
endmodule
