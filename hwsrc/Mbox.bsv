package Mbox;

import FIFOF::*;
import Vector::*;
import RegIf::*;
import Ecc::*;
import MboxRegs::*;

typedef struct {
  Bool spinlock;
  Bool fifo;
  Bool ecc;
} MboxCfg;

interface MboxIfc#(numeric type aw, numeric type dw,
                   numeric type harts, numeric type locks);
  interface RegIf#(aw, dw) regs;
  (* always_ready *) method Bit#(harts) irqs;
endinterface

function Bit#(39) eccInject(Bit#(32) d, Bit#(1) sbe, Bit#(1) dbe);
  Bit#(39) cw = eccEncode32(d);
  Bit#(39) mask = (dbe == 1) ? 39'h3 : ((sbe == 1) ? 39'h1 : 39'h0);
  return cw ^ mask;
endfunction

module mkMbox#(MboxCfg cfg)(MboxIfc#(aw, dw, harts, locks))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 12, aw), Add#(_b, 1, dw),
              Add#(_c, 8, dw), Add#(_d, harts, 8), Add#(_e, 32, dw),
              Add#(_g, 4, dw), Log#(TAdd#(harts, 1), _f));

  MboxRegsIfc#(aw, dw, harts, locks) r <- mkMboxRegs(
      MboxRegsCfg { spinlock: cfg.spinlock, fifo: cfg.fifo, ecc: cfg.ecc });

  FIFOF#(Bit#(39)) msgF <- mkUGSizedFIFOF(4);
  Reg#(Bit#(4))  msgCnt  <- mkReg(0);
  Reg#(Bit#(39)) eccWord <- mkReg(0);

  Reg#(Bit#(8))          irqSetPend[2]  <- mkCReg(2, 0);
  Reg#(Maybe#(Bit#(32))) msgPushPend[2] <- mkCReg(2, tagged Invalid);
  Reg#(Bool)             msgPopPend[2]  <- mkCReg(2, False);
  Reg#(Maybe#(Bit#(32))) eccWrPend[2]   <- mkCReg(2, tagged Invalid);
  Reg#(Bool)             eccRdPend[2]   <- mkCReg(2, False);

  rule mark;
    if (r.irq_set_wr) irqSetPend[1] <= irqSetPend[1] | r.irq_set_wr_val;
    if (cfg.fifo && r.msg_tx_wr) msgPushPend[1] <= tagged Valid r.msg_tx_wr_val;
    if (cfg.fifo && r.msg_rx_rd) msgPopPend[1]  <= True;
    if (cfg.ecc && r.ecc_wdata_wr) eccWrPend[1] <= tagged Valid r.ecc_wdata_wr_val;
    if (cfg.ecc && r.ecc_rdata_rd) eccRdPend[1] <= True;
  endrule

  Bit#(8) h8 = fromInteger(valueOf(harts));
  Bit#(8) l8 = fromInteger(valueOf(locks));
  rule drive_ids;
    r.arch_id_in(32'h0600_0016);
    r.cap_in({ 13'h0, pack(cfg.ecc), pack(cfg.fifo), pack(cfg.spinlock), l8, h8 });
    r.version_in(32'h0001_0000);
    if (cfg.fifo) begin
      r.msg_sts_empty_in(pack(!msgF.notEmpty));
      r.msg_sts_full_in(pack(!msgF.notFull));
      r.msg_sts_count_in(msgCnt);
    end
    if (cfg.ecc) begin
      match {.dec, .ce, .ue} = eccDecode32(eccWord);
      r.ecc_rdata_in(dec);
    end
  endrule

  rule drive_msg_head (cfg.fifo && msgF.notEmpty);
    match {.dec, .ce, .ue} = eccDecode32(msgF.first);
    r.msg_rx_in(cfg.ecc ? dec : truncate(msgF.first));
  endrule

  rule ring;
    Bit#(8) hit = irqSetPend[0];
    Bit#(TLog#(TAdd#(harts, 1))) idx = 0;
    Bool any = False;
    for (Integer i = 0; i < valueOf(harts); i = i + 1)
      if (r.doorbell[i] == 1) begin
        hit[i] = 1;
        if (!any) begin
          idx = fromInteger(i);
          any = True;
        end
      end
    r.dstat_set(hit);
    irqSetPend[0] <= 0;
    if (any) r.doorbell_in(idx, 0);

    Bool sbeEv = False;
    Bool dbeEv = False;

    if (cfg.fifo) begin
      Bool doPush = False;
      Bool doPop  = False;
      if (msgPushPend[0] matches tagged Valid .w &&& msgF.notFull) begin
        Bit#(39) cw = cfg.ecc ? eccInject(w, r.ecc_inj_sbe, r.ecc_inj_dbe) : {7'h0, w};
        msgF.enq(cw);
        doPush = True;
      end
      if (msgPopPend[0] && msgF.notEmpty) begin
        if (cfg.ecc) begin
          match {.dec, .ce, .ue} = eccDecode32(msgF.first);
          if (ce) sbeEv = True;
          if (ue) dbeEv = True;
        end
        msgF.deq;
        doPop = True;
      end
      if (doPush && !doPop) msgCnt <= msgCnt + 1;
      else if (!doPush && doPop) msgCnt <= msgCnt - 1;
      msgPushPend[0] <= tagged Invalid;
      msgPopPend[0]  <= False;
    end

    if (cfg.ecc) begin
      if (eccWrPend[0] matches tagged Valid .w) begin
        eccWord <= eccInject(w, r.ecc_inj_sbe, r.ecc_inj_dbe);
      end
      if (eccRdPend[0]) begin
        match {.dec, .ce, .ue} = eccDecode32(eccWord);
        if (ce) sbeEv = True;
        if (ue) dbeEv = True;
      end
      r.ecc_sts_sbe_set(pack(sbeEv));
      r.ecc_sts_dbe_set(pack(dbeEv));
      eccWrPend[0] <= tagged Invalid;
      eccRdPend[0] <= False;
    end
  endrule

  interface regs = r.regs;
  method Bit#(harts) irqs = truncate(r.dstat & r.irq_en);
endmodule

endpackage
