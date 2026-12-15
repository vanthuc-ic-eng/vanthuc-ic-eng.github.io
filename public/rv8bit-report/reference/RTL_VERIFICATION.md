# RV8bit v0.2.7 — RTL-derived schematic and connection audit

**Source revision:** `c907231e1e3507338757cab50eec57df9c272195` in `united-research-collective/rv_8bit`. This revision is identified as the tested RTL/physical configuration in `doc/ppa/prototype-gate-audit.md`. The drawings document the selected two-stage CPU core, not the original multicycle processor or the later SRAM integration.

**Primary sources:** [core](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/riscv_mini.sv), [controller](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/controller.sv), [datapath](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/datapath.sv), [ALU](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/alu.sv), [immediate extension](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/extend.sv), [register file](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/regfile.sv), [PC multiplexer](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/rtl/mux3.sv), [ISA](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/doc/isa.md), [interface](https://github.com/united-research-collective/rv_8bit/blob/c907231e1e3507338757cab50eec57df9c272195/doc/interface.md). Also inspected `flopenr.sv`, `flopr.sv`, `mux2.sv`, `mux4.sv`, `top.sv`, `imem.sv`, `dmem.sv`. The wrapper memories are shown outside the ASIC core boundary.

## 1. Corrections to the previous illustration

| Previous illustration | Selected RTL |
|---|---|
| Legacy multicycle FSM, FETCH/DECODE/EXEC/MEM/WB as separate states | Fetch overlaps execution. Controller state consists of `valid_q` and `mem_pending_q`. |
| Common line joins independent control signals | All control nets are individually labeled; matching terminals represent the same net. |
| 8-bit IR / PC+4 (first illustration) | 16-bit IR; byte-addressed `pc_q + 8'd2`, modulo 256. |
| Common memory / AdrSrc mux | Separate instruction and data interfaces; no address-source mux. |
| PCWrite controls a select input | `pc_write` controls `u_pc_reg.en_i`; `pc_src[1:0]` selects PC mux input. |
| A, B, MDR, ALUOut registers | Removed in this revision; RF read outputs, ALU result and DMEM read data are combinational paths. |
| Missing instruction PC / data address storage | `old_pc_q[7:0]` captures instruction PC; `u_mem_addr_reg` holds effective address. |
| Generic funct3 and opcode routed to RF | Custom 4-bit opcode goes to controller; RF indices are independent bit slices. No funct field is decoded. |
| ALU SrcA/SrcB 3:1 muxes | Independent 2:1 mux expressions, with one-bit select each. |
| ALU Zero branch output | Separate combinational `rd1 == rd2`; ALU has no Zero port. |
| Multiple or reversed write-back mux outputs | Single `writeback_data` net drives RF write-data input. WB selects memory data or ALU result. |
| ALUOut / result mux drives store data | Store data is `rd2`; data address is registered ALU result. |
| Jump from register/relative offset | Absolute 8-bit jump target from `imm_ext`. BEQ uses OldPC plus signed byte displacement. |
| Reset on every register | PC, MAR, register file and controller state reset asynchronously low; IR and OldPC are not reset, and valid gating suppresses invalid side effects. |

## 2. Functional block and port inventory

Port names in backticks are actual RTL names where instantiated; named mux expressions are logical functions, not extra RTL module instances. All state is clocked on rising `clk_i`. A superscript-style range is not implicit: widths are listed explicitly.

| Block / RTL implementation | Inputs (width in bits) | Outputs / state (width) |
|---|---|---|
| `riscv_mini` core | `clk_i` 1, `rst_ni` 1, `imem_rdata_i` 16, `dmem_rdata_i` 8 | `imem_addr_o` 8, `dmem_addr_o` 8, `dmem_wdata_o` 8, `dmem_we_o` 1 |
| `u_controller` | `clk_i` 1, `rst_ni` 1, `op_i` 4, `branch_equal_i` 1 | `pc_write_o`, `mem_write_o`, `mem_addr_write_o`, `ir_write_o`, `reg_write_o`, `alu_src_pc_o`, `alu_src_imm_o`, `writeback_alu_o` each 1; `imm_src_o`, `pc_src_o` each 2; `alu_ctrl_o` 3; internal `valid_q`, `mem_pending_q` each 1 |
| `u_datapath` | `clk_i`, `rst_ni`, `pc_write_i`, `ir_write_i`, `reg_write_i`, `mem_addr_write_i`, `alu_src_pc_i`, `alu_src_imm_i`, `writeback_alu_i` each 1; `imm_src_i`, `pc_src_i` each 2; `alu_ctrl_i` 3; `imem_rdata_i` 16; `dmem_rdata_i` 8 | `op_o` 4, `branch_equal_o` 1, `imem_addr_o`, `dmem_addr_o`, `dmem_wdata_o` each 8 |
| PC register (`u_pc_reg`, `flopenr`) | `d_i` 8, `en_i` 1, `clk_i` 1, `rst_ni` 1 | `q_o` 8 (`pc_q`) |
| PC increment (`pc_q + 8'd2`) | `pc_q` 8, constant 2 of width 8 | `pc_plus_two` 8 |
| IR / `instr_q` | `imem_rdata_i` 16, `ir_write_i` 1, `clk_i` 1 | `instr_q` 16; no reset |
| OldPC / `old_pc_q` | `pc_q` 8, `ir_write_i` 1, `clk_i` 1 | `old_pc_q` 8; no reset |
| Static bit slicing | `instr_q` 16 | `op` 4, `rs1` 3, `rs2` 3, `rd` 3, extension input 12 (overlapping slices of one instruction, not separate registers) |
| `u_regfile` | `clk_i` 1, `rst_ni` 1, `we_i` 1, `raddr1_i` 3, `raddr2_i` 3, `waddr_i` 3, `wdata_i` 8 | `rdata1_o` 8, `rdata2_o` 8; 8 writable 8-bit registers |
| `u_extend` | `instr_i` 12, `imm_src_i` 2 | `imm_ext_o` 8 |
| Equality expression | `rd1` 8, `rd2` 8 | `branch_equal_o` 1 |
| SrcA mux expression | `rd1` 8, `old_pc_q` 8, `alu_src_pc_i` 1 | `src_a` 8 |
| SrcB mux expression | `rd2` 8, `imm_ext` 8, `alu_src_imm_i` 1 | `src_b` 8 |
| `u_alu` | `a_i` 8, `b_i` 8, `alu_ctrl_i` 3 | `result_o` 8 |
| MAR (`u_mem_addr_reg`, `flopenr`) | `d_i` 8, `en_i` 1, `clk_i` 1, `rst_ni` 1 | `q_o` 8 (`dmem_addr_o`) |
| WB mux expression | `dmem_rdata_i` 8, `alu_result` 8, `writeback_alu_i` 1 | `writeback_data` 8 |
| `u_pc_mux` (`mux3`) | `d0_i`, `d1_i`, `d2_i` each 8; `sel_i` 2 | `y_o` 8 (`pc_next`) |
| External `u_imem` wrapper model | `addr_i` 8 | `rdata_o` 16, combinational read of two little-endian bytes from 256-byte ROM |
| External `u_dmem` wrapper model | `clk_i` 1, `we_i` 1, `addr_i` 8, `wdata_i` 8 | `rdata_o` 8, combinational read, rising-edge write to 256-byte RAM |

Widths: `DATA_W=8`, `INSTR_W=16`, `PC_W=8`, `ADDR_W=8`, `REG_ADDR_W=3` are descriptive constants, not parameter names declared by this core. Immediate encoding is 6 bits for I/S/B, 8 bits for J; extension input is 12 bits, output is 8 bits. Opcode is 4 bits. There is no separate funct field. All clock, reset, enables and branch equality are 1 bit.

## 3. Connection audit

The machine-readable companion `net_connections.csv` records each net's source and loads, including named terminals and wrapper aliases. The diagram uses a single driver per net; repeated labels are intentional continuity, not a junction between independent signals. Slice labels at the IR Q boundary denote combinational extraction from the same 16-bit register. Controller output ports and datapath input ports share the matching top-level nets. `mem_write_o` is connected directly to `dmem_we_o` at core level and is not a datapath control input.

| Source | Destination | Width |
|---|---|---:|
| PC mux `y_o` | PC `d_i` | 8 |
| PC `q_o` | IMEM address; OldPC D; PC+2 input | 8 |
| External IMEM read data | IR D | 16 |
| IR `[15:12]` | Controller `op_i` via `op_o` | 4 |
| IR `[8:6]` | RF `raddr1_i` | 3 |
| IR `[5:3]` | RF `raddr2_i` | 3 |
| IR `[11:9]` | RF `waddr_i` | 3 |
| IR `[11:0]` | Extend `instr_i` | 12 |
| RF `rdata1_o` | SrcA d0; equality comparator A | 8 |
| RF `rdata2_o` | SrcB d0; equality comparator B; DMEM write data | 8 |
| OldPC Q | SrcA d1 | 8 |
| Extend `imm_ext_o` | SrcB d1; PC mux d2 | 8 |
| Equality comparator | Controller `branch_equal_i` | 1 |
| SrcA / SrcB outputs | ALU `a_i` / `b_i` | 8 each |
| ALU `result_o` | MAR D; WB d1; PC mux d0 | 8 |
| MAR Q | DMEM address | 8 |
| DMEM read data | WB d0 | 8 |
| WB output | RF `wdata_i` | 8 |
| PC+2 output | PC mux d1 | 8 |

Control routing (controller output to named load):

| Top-level net | Width | Load |
|---|---:|---|
| `pc_write` | 1 | PC register enable |
| `ir_write` | 1 | IR and OldPC capture enable |
| `reg_write` | 1 | RF `we_i` |
| `mem_addr_write` | 1 | MAR enable |
| `dmem_we_o` | 1 | External DMEM write enable |
| `imm_src` | 2 | Extend `imm_src_i` |
| `alu_src_pc` | 1 | SrcA select |
| `alu_src_imm` | 1 | SrcB select |
| `pc_src` | 2 | PC mux `sel_i` |
| `writeback_alu` | 1 | WB select |
| `alu_ctrl` | 3 | ALU `alu_ctrl_i` |
| `clk_i` | 1 | Controller state, PC, IR, OldPC, RF, MAR, external DMEM wrapper |
| `rst_ni` | 1 | Controller state, PC, RF, MAR (not IR, OldPC or memory) |

## 4. MUX and decode encodings

| Select | Code | Source / operation |
|---|---|---|
| `pc_src[1:0]` | `00` | `alu_result` (taken BEQ target) |
| | `01` | `pc_plus_two` (normal fetch) |
| | `10` | `imm_ext` (absolute J target) |
| | `11` | zero (default in `mux3`; never emitted by reachable controller logic) |
| `alu_src_pc` | `0` | `rd1` |
| | `1` | `old_pc_q` (BEQ) |
| `alu_src_imm` | `0` | `rd2` (R-type ALU) |
| | `1` | `imm_ext` (all other opcodes) |
| `writeback_alu` | `0` | `dmem_rdata_i` |
| | `1` | `alu_result` (R-type ALU, ADDI) |
| `imm_src[1:0]` | `00` | Sign-extend `instr_q[5:0]` to 8 bits |
| | `01` | Sign-extend `{instr_q[11:9], instr_q[2:0]}` to 8 bits |
| | `10` | `instr_q[7:0]` unchanged |
| | `11` | zero (default) |
| `alu_ctrl[2:0]` | `000` | ADD (also address and branch target calculation) |
| | `001` | SUB |
| | `010` | AND |
| | `011` | OR |
| | `101` | signed SLT (0 or 1) |
| | other | zero |

The controller chooses ALU operation from the opcode alone. Opcodes `0,1,2,4,5` are register ALU operations; `3` is ADDI; `8` LB; `9` SB; `A` BEQ; `B` J. Other opcodes retire without changing architectural registers or data memory. The low three bits of R-type instructions do not determine the ALU operation.

## 5. State transition and instruction-path checks

The tuple is `(valid_q, mem_pending_q)`, not an enum. Asynchronous reset sets both to zero. The IR and OldPC can capture during reset because they have no reset branch; no instruction retires until valid becomes asserted after reset release.

| Current | Condition | Next | Actions at rising edge |
|---|---|---|---|
| 00 | Reset released | 10 | Capture instruction and its PC; advance PC by 2. No retirement or architectural write. |
| 10 | R-type, ADDI, reserved, BEQ not taken | 10 | Retire; ALU operations write RF; fetch next instruction and advance PC. |
| 10 | LB or SB | 11 | MAR captures `rd1 + imm_ext`; hold PC, IR and OldPC; no retirement. |
| 10 | J or taken BEQ | 00 | Update PC to target; capture sequential payload but invalidate it. No wrong-path retirement. |
| 11 | Held LB or SB | 10 | LB writes RF directly from DMEM read; SB asserts memory write with RD2; retire and resume fetch. |

State 01 is unreachable after reset. In state 11 the opcode must still be LB or SB, because entering it requires the memory-address cycle and `ir_write=0` holds IR. The companion Python script enumerates 68 relevant combinations of reachable state, opcode and comparator output under this invariant. It verifies the five reachable transitions, no `pc_src=11`, no writes when invalid, no retire/PC/IR update during address stall, and no simultaneous RF and DMEM writes. This is a derived Boolean check, not formal equivalence or a simulation of the full RTL.

Additional path review:

- Fetch: PC→IMEM, 16-bit read→IR; OldPC captures the same byte address, PC normally advances by two modulo 256.
- Decode: separate index bit slices; no phantom funct signal or address-source mux.
- Execute: direct combinational RF read and immediate extension to ALU muxes. RF writeback from the ALU without an ALUOut register.
- Load: effective address latched into MAR; next cycle reads external DMEM and writes RF directly.
- Store: same effective-address phase; next cycle asserts DMEM WE; store value is RD2, not the ALU result.
- Branch: comparator checks equality of RF reads; ALU computes OldPC plus signed split immediate. Only a valid retiring equal BEQ redirects.
- Jump: `imm_ext` supplies absolute byte address; wrong-path payload is invalidated.
- Reset: asynchronous active-low for PC, MAR, RF and state bits; IR/OldPC use validity protection. External memories are not reset by the core.
- Memory integration: no request/ready handshake or wait-state control. The external read must satisfy the documented sample edge. Synchronous SRAM integration is a separate revision and is not illustrated here.

## 6. Drawing conventions and verification limits

- Black wires are data; blue wires are control (including the opcode bus). All unindexed blue nets are 1 bit. Repeated net labels connect the corresponding signal logically. Unmarked crossings are not electrical junctions; solid dots indicate true fanout.
- `PC`, `OldPC`, `IR`, `MAR` and state bits are architectural/RTL storage; the logical 2:1 mux expressions, comparator and incrementer are depicted as functions, not claims about synthesized cells. The design drawing is not a transistor schematic or extracted gate-level netlist.
- SVGs were generated from explicit geometry and parsed as XML; PNGs were rendered from those exact SVGs. The diagrams were inspected at reduced resolution. The wiring was reviewed against the pinned RTL declarations and assignments. The controller truth table was independently enumerated from the equations with the held-opcode invariant.
- No RTL simulation, elaborated-netlist equivalence proof, ERC, LVS, or actual physical-design rerun was performed for these drawings. These files do not constitute an independently certified electrical netlist, and no absolute zero-error guarantee is made. No separate textbook reference image was available in the final request; the drawing follows the requested professional textbook conventions rather than reproducing a specific figure.
- Source revision is pinned for reproducibility. If the local checkout differs, do not relabel these drawings as that checkout without a new comparison.
