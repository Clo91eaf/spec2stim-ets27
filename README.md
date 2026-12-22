# Spec2Stim (ETS 2027): experiment artifact

## Dependencies

- Python 3.11 with numpy, matplotlib, cocotb 1.9.2, pyzmq, requests, vcdvcd, pyslang
- Nix (builds `src/` with JDK 25, Mill 1.1.2 and MLIR/CIRCT)
- Cadence JasperGold
- Yosys 0.55, Z3 4.16.0, Verilator 5.038, Icarus Verilog 13.0, SymbiYosys, sv2v, zlib
- HAVEN and its UVM library, Verilator 5.050 (HAVEN baseline)
- Submodules: LLM4DV and PSSGen (`git clone --recursive`)

## Scripts

```bash
./reproduce.sh    # tables, statistics and figures of the paper from the archived records -> results/
./replay.sh       # reruns the pipeline on the archived LLM replies -> replay-out/
```

`replay.sh` needs the tool paths in `harness/env.local.sh` (template: `harness/env.example.sh`).
