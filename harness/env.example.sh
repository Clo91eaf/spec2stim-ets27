# Tool paths for replay.sh (copy to harness/env.local.sh). Versions used in the paper are in README.md.
export PYTHON=/path/to/python3.11                  # with cocotb, numpy, pyzmq, requests, vcdvcd, pyslang
export TOOL_PATH=/path/to/jasper/bin:/path/to/yosys/bin:/path/to/verilator/bin:/path/to/iverilog/bin:/path/to/sby/bin:/path/to/z3/bin:/path/to/jdk25/bin
export CDS_LIC_FILE=port@licence-server            # JasperGold licence
export SV2V=/path/to/sv2v
export CPATH=/path/to/zlib/include LIBRARY_PATH=/path/to/zlib/lib    # Verilator build of the native testbenches
export EXTRA_PYTHONPATH=/path/to/haven/src         # HAVEN baseline
export EXTRA_LD_LIBRARY_PATH=
export HAVEN_UVM=/path/to/uvm/src HAVEN_VERILATOR=/path/to/verilator-5.050/bin/verilator
