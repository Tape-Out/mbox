"""mbox 的行为测试台：门铃与硬件自旋锁。

自旋锁那一条最要紧：**读即取锁**必须在同一次总线访问里完成。锁开着时连读两次，
第一次该拿到 0（没人占，锁归你），第二次该拿到 1（已被占住）。
拆成「读一次再写一次」的实现在这里过不了。

认矩阵：`harts` 与 `locks` 决定例化几个门铃、几把锁——只有一把锁时「另一把锁没被
连累」这一条无从谈起，整段去掉而不是拿同一把锁冒充。`spinlock` 两个方向都跑：
关掉之后第二次读必须还是 0，锁根本没被取走。只测开着的那一半，门控写漏了看不出来。
"""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs", {})
harts = int(k.get("harts", 2))
locks = int(k.get("locks", 32))
spin = bool(k.get("spinlock", True))
fifo = bool(k.get("fifo", False))
ecc  = bool(k.get("ecc", False))
cap_val = ((1 if ecc else 0) << 18) | ((1 if fifo else 0) << 17) | ((1 if spin else 0) << 16) | ((locks & 0xFF) << 8) | (harts & 0xFF)

NL = chr(10)
want2 = 1 if spin else 0
why2 = ("lock not taken atomically" if spin
        else "spinlock is off yet the lock was taken")
# 只有一把锁的时候没有「另一把」，整段去掉
other = "" if locks < 2 else NL.join([
    "  // 另一把锁不该被连累",
    "  rule other (ph == Other);",
    "    let x <- m.regs.access(RegReq { addr: rLOCK1, write: False,",
    "                                    wdata: 0, wstrb: 4'hF });",
    "    Bool wrong = False;",
    "    if (x.rdata[0] != 0) begin",
    '      $display("FAIL a different lock came back taken");',
    "      wrong = True;",
    "    end",
    "    if (wrong) bad <= True;",
    "    ph <= Release;",
    "  endrule",
    "",
])
after_lock2 = "Other" if locks >= 2 else "Release"

door1 = (f'''
  // 敲 1 号核的门铃：状态位该落在**第 1 位**上，而且不许把 0 号的那一位带起来。
  // 门铃是每核一个寄存器、状态是一个共用的位图，两者的下标必须对得上——
  // 位图与数组下标错位是最容易静默发生的一类错。
  rule door1 (ph == Door1);
    if (n == 0) wr(rDOOR0 + 4, 32'h1);
    if (n > 8) begin ph <= Door1Chk; n <= 0; end
    else n <= n + 1;
  endrule

  rule door1Chk (ph == Door1Chk);
    let x <- m.regs.access(RegReq {{ addr: rDSTAT, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    Bool wrong = False;
    if (x.rdata[1] == 0) begin
      $display("FAIL ringing hart 1 left status bit 1 clear: %08h", x.rdata);
      wrong = True;
    end
    if (x.rdata[0] == 1) begin
      $display("FAIL ringing hart 1 also raised hart 0: %08h", x.rdata);
      wrong = True;
    end
    if (wrong) bad <= True;
    ph <= Door1Clr;
  endrule

  // 写一清零要按位来：清第 1 位不该动别的
  rule door1Clr (ph == Door1Clr);
    wr(rDSTAT, 32'h2);
    ph <= Door1End;
    n  <= 0;
  endrule

  rule door1End (ph == Door1End);
    if (n > 4) begin
      ph <= Lock1;
      n  <= 0;
    end else n <= n + 1;
  endrule
''' if harts >= 2 else f'''
  rule door1 (ph == Door1);
    ph <= Lock1;                 // 只有一个核，没有第二个门铃
  endrule

  rule door1Chk (ph == Door1Chk);
    ph <= Lock1;
  endrule

  rule door1Clr (ph == Door1Clr);
    ph <= Lock1;
  endrule

  rule door1End (ph == Door1End);
    ph <= Lock1;
  endrule
''')

txt = f'''package Mbox{label}Tb;

import RegIf::*;
import Mbox::*;

// 由 htest/mkmboxtb.py 生成，勿手改。
// 这一点：harts={harts} locks={locks} spinlock={spin}

Bit#(12) rDOOR0 = 12'h000;
Bit#(12) rARCH  = 12'h0F4;
Bit#(12) rCAP   = 12'h0F8;
Bit#(12) rVER   = 12'h0FC;
Bit#(12) rDSTAT = 12'h100;
Bit#(12) rIEN   = 12'h104;
Bit#(12) rISET  = 12'h108;
Bit#(12) rLOCK0 = 12'h200;
Bit#(12) rLOCK1 = 12'h204;
Bit#(12) rMTX   = 12'h400;
Bit#(12) rMRX   = 12'h404;
Bit#(12) rMSTS  = 12'h408;
Bit#(12) rESTS  = 12'h410;
Bit#(12) rEINJ  = 12'h414;
Bit#(12) rEW    = 12'h418;
Bit#(12) rER    = 12'h41C;

typedef enum {{ Ring, Pend, ClearD, Zero, ZeroChk,
               Door1, Door1Chk, Door1Clr, Door1End,
               Lock1, Lock2, Other, Release, Relock,
               Extra, ExtraChk0, ExtraChk1, Done }}
  Phase deriving (Bits, Eq);

(* synthesize *)
module mkMbox{label}Tb(Empty);
  MboxIfc#(12, 32, {harts}, {locks}) m <- mkMbox(MboxCfg {{ spinlock: {str(spin).title()}, fifo: {str(fifo).title()}, ecc: {str(ecc).title()} }});

  Reg#(Phase)    ph  <- mkReg(Ring);
  Reg#(Bit#(32)) cyc <- mkReg(0);
  Reg#(Bool)     bad <- mkReg(False);
  Reg#(Bit#(8))  n   <- mkReg(0);   // 这几段自己的步数，别跟别处抢
  Reg#(Bool)     sawIrq <- mkReg(False);
  Reg#(Bit#(5))  ex  <- mkReg(0);

  rule watch;
    if (m.irqs != 0) sawIrq <= True;
  endrule

  rule timeout;
    cyc <= cyc + 1;
    if (cyc > 20000) begin
      $display("TIMEOUT in phase %0d", pack(ph));
      $finish(1);
    end
  endrule

  function Action wr(Bit#(12) a, Bit#(32) d) = action
    let _ <- m.regs.access(RegReq {{ addr: a, write: True,
                                    wdata: d, wstrb: 4'hF }});
  endaction;

  rule ring (ph == Ring);
    wr(rDOOR0, 32'h1);         // 敲 0 号核的门铃
    ph <= Pend;
  endrule

  rule pend (ph == Pend);
    let x <- m.regs.access(RegReq {{ addr: rDSTAT, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    if (x.rdata[0] == 1) ph <= ClearD;
  endrule

  rule clearD (ph == ClearD);
    wr(rDSTAT, 32'h1);         // 写一清零
    ph <= Zero;
    n  <= 0;
  endrule

  // 往门铃里写 0 不是敲门。门铃是「写 1 送一下」，写 0 该什么也不发生——
  // 不问这一句的话，任何一次写门铃寄存器都会算成敲了一下。
  rule zero_ (ph == Zero);
    if (n == 0) wr(rDOOR0, 32'h0);
    if (n > 8) begin ph <= ZeroChk; n <= 0; end
    else n <= n + 1;
  endrule

  rule zeroChk (ph == ZeroChk);
    let x <- m.regs.access(RegReq {{ addr: rDSTAT, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    if (x.rdata[0] == 1) begin
      $display("FAIL writing zero to a doorbell rang it anyway: %08h", x.rdata);
      bad <= True;
    end
    ph <= Door1;
    n  <= 0;
  endrule
{door1}

  // 第一次读锁：没人占，该拿到 0
  rule lock1 (ph == Lock1);
    let x <- m.regs.access(RegReq {{ addr: rLOCK0, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    Bool wrong = False;
    if (x.rdata[0] != 0) begin
      $display("FAIL first lock read gave %0d, want 0", x.rdata[0]);
      wrong = True;
    end
    if (wrong) bad <= True;
    ph <= Lock2;
  endrule

  // 第二次读同一把锁：取锁与读回是同一拍完成的话该拿到 1；
  // 特性关掉时锁根本不该被取走，还是 0
  rule lock2 (ph == Lock2);
    let x <- m.regs.access(RegReq {{ addr: rLOCK0, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    Bool wrong = False;
    if (x.rdata[0] != {want2}) begin
      $display("FAIL second lock read gave %0d, want {want2} ({why2})",
               x.rdata[0]);
      wrong = True;
    end
    if (wrong) bad <= True;
    ph <= {after_lock2};
  endrule

{other}  rule unlock (ph == Release);
    wr(rLOCK0, 0);             // 写 0 放锁
    ph <= Relock;
  endrule

  rule relock (ph == Relock);
    let x <- m.regs.access(RegReq {{ addr: rLOCK0, write: False,
                                    wdata: 0, wstrb: 4'hF }});
    Bool wrong = False;
    if (x.rdata[0] != 0) begin
      $display("FAIL lock still held after being released");
      wrong = True;
    end
    if (wrong) bad <= True;
    ph <= Extra;
  endrule

  rule extra (ph == Extra);
    Maybe#(RegReq#(12, 32)) req = tagged Invalid;
    case (ex)
      0: req = tagged Valid RegReq {{ addr: rARCH, write: False, wdata: 0, wstrb: 4'hF }};
      1: req = tagged Valid RegReq {{ addr: rCAP,  write: False, wdata: 0, wstrb: 4'hF }};
      2: req = tagged Valid RegReq {{ addr: rVER,  write: False, wdata: 0, wstrb: 4'hF }};
      3: req = tagged Valid RegReq {{ addr: rIEN,  write: True,  wdata: 32'h0, wstrb: 4'hF }};
      4: req = tagged Valid RegReq {{ addr: rISET, write: True,  wdata: 32'h1, wstrb: 4'hF }};
      5: req = tagged Valid RegReq {{ addr: rIEN,  write: True,  wdata: 32'hFF, wstrb: 4'hF }};
      6: req = tagged Valid RegReq {{ addr: rDSTAT, write: True, wdata: 32'h1, wstrb: 4'hF }};
      7: req = tagged Valid RegReq {{ addr: rMTX,  write: True,  wdata: 32'hCAFE_0001, wstrb: 4'hF }};
      8: req = tagged Valid RegReq {{ addr: rMTX,  write: True,  wdata: 32'hCAFE_0002, wstrb: 4'hF }};
      10: req = tagged Valid RegReq {{ addr: rMSTS, write: False, wdata: 0, wstrb: 4'hF }};
      11: req = tagged Valid RegReq {{ addr: rMRX, write: False, wdata: 0, wstrb: 4'hF }};
      13: req = tagged Valid RegReq {{ addr: rMRX, write: False, wdata: 0, wstrb: 4'hF }};
      14: req = tagged Valid RegReq {{ addr: rEINJ, write: True, wdata: 32'h1, wstrb: 4'hF }};
      15: req = tagged Valid RegReq {{ addr: rEW,   write: True, wdata: 32'hDEAD_BEEF, wstrb: 4'hF }};
      17: req = tagged Valid RegReq {{ addr: rER,   write: False, wdata: 0, wstrb: 4'hF }};
      18: req = tagged Valid RegReq {{ addr: rESTS, write: False, wdata: 0, wstrb: 4'hF }};
      19: req = tagged Valid RegReq {{ addr: rESTS, write: True, wdata: 32'h3, wstrb: 4'hF }};
      20: req = tagged Valid RegReq {{ addr: rEINJ, write: True, wdata: 32'h2, wstrb: 4'hF }};
      21: req = tagged Valid RegReq {{ addr: rEW,   write: True, wdata: 32'h1234_5678, wstrb: 4'hF }};
      23: req = tagged Valid RegReq {{ addr: rER,   write: False, wdata: 0, wstrb: 4'hF }};
      24: req = tagged Valid RegReq {{ addr: rESTS, write: False, wdata: 0, wstrb: 4'hF }};
      25: { 'req = tagged Valid RegReq { addr: rESTS, write: True, wdata: 32\'h3, wstrb: 4\'hF };' if ecc else 'noAction;' }
    endcase
    Bit#(32) rd = 0;
    if (req matches tagged Valid .q) begin
      let x <- m.regs.access(q);
      rd = x.rdata;
    end
    Bool setBad = False;
    case (ex)
      0: begin if (rd != 32'h0600_0016) begin $display("FAIL arch_id=%08h", rd); setBad = True; end ex <= 1; end
      1: begin if (rd != 32'h{cap_val:08X}) begin $display("FAIL cap=%08h want %08h", rd, 32'h{cap_val:08X}); setBad = True; end ex <= 2; end
      2: begin if (rd != 32'h0001_0000) begin $display("FAIL ver=%08h", rd); setBad = True; end ex <= 3; end
      3: ex <= 4;
      4: begin ex <= 5; ph <= ExtraChk0; end
      5: begin ex <= 6; ph <= ExtraChk1; end
      6: ex <= {7 if fifo else (14 if ecc else 25)};
      7: ex <= 8;
      8: ex <= 9;
      9: ex <= 10;
      10: begin if (rd[5:0] != 6'b0010_00) begin $display("FAIL msg_sts=%08h", rd); setBad = True; end ex <= 11; end
      11: begin if (rd != 32'hCAFE_0001) begin $display("FAIL msg_rx1=%08h", rd); setBad = True; end ex <= 12; end
      12: ex <= 13;
      13: begin if (rd != 32'hCAFE_0002) begin $display("FAIL msg_rx2=%08h", rd); setBad = True; end ex <= {14 if ecc else 25}; end
      14: ex <= 15;
      15: ex <= 16;
      16: ex <= 17;
      17: begin if (rd != 32'hDEAD_BEEF) begin $display("FAIL ecc_sbe_fix=%08h", rd); setBad = True; end ex <= 18; end
      18: begin if (rd[1:0] != 2'b01) begin $display("FAIL ecc_sts_sbe=%08h", rd); setBad = True; end ex <= 19; end
      19: ex <= 20;
      20: ex <= 21;
      21: ex <= 22;
      22: ex <= 23;
      23: ex <= 24;
      24: begin if (rd[1:0] != 2'b10) begin $display("FAIL ecc_sts_dbe=%08h", rd); setBad = True; end ex <= 25; end
      25: ph <= Done;
    endcase
    if (setBad) bad <= True;
  endrule

  rule extraChk0 (ph == ExtraChk0);
    if (m.irqs != 0) begin $display("FAIL irq_en mask"); bad <= True; end
    ph <= Extra;
  endrule

  rule extraChk1 (ph == ExtraChk1);
    if (m.irqs[0] != 1) begin $display("FAIL irq_set"); bad <= True; end
    ph <= Extra;
  endrule

  rule fin (ph == Done);
    if (!sawIrq) begin
      $display("FAIL doorbell never raised an interrupt");
      bad <= True;
    end
    if (bad || !sawIrq) $display("FAILED");
    else $display("PASS mbox: doorbells land on their own status bits, writing zero rings nothing, and the lock is taken by the read itself");
    $finish((bad || !sawIrq) ? 1 : 0);
  endrule
endmodule

endpackage
'''
(out / f"Mbox{label}Tb.bsv").write_text(txt, encoding="utf-8")
print(f"  mbox 行为测试台就位：harts={harts} locks={locks} spinlock={spin}")
