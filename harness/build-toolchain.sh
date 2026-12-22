#!/usr/bin/env bash
# Build the toolchain that compiles LLM-written Spec2Stim programs, from src/: compiles mlirlib, circtlib, hdl and
# spec2stim with Mill inside the Nix shell of src/flake.nix, compiles the two Scala files of the harness
# (BenchmarkPrepare, GenControl) against them and writes build/toolchain.json (compiler classpath, runtime
# classpath, scalac options, JVM options).
set -euo pipefail
ART=$(cd "$(dirname "$0")/.." && pwd)
OUT="$ART/build"; mkdir -p "$OUT/classes"
cd "$ART/src"
nix develop "path:$ART/src" -c mill --no-daemon spec2stim.goalToolchainFile
TC=$(ls out/spec2stim/goalToolchainFile.dest/toolchain.json)
nix develop "path:$ART/src" -c python3 - "$TC" "$ART" <<'PY'
import json, subprocess, sys
from pathlib import Path
tc, art = json.load(open(sys.argv[1])), Path(sys.argv[2])
opts = ['-experimental']
classes = art / 'build/classes'
suite = art / 'experiment'
cmd = ['java', '-cp', ':'.join(tc['compiler']), 'dotty.tools.dotc.Main', *opts, '-classpath', ':'.join(tc['classpath']),
       '-d', str(classes), str(suite / 'BenchmarkPrepare.scala'), str(suite / 'GenControl.scala')]
subprocess.run(cmd, check=True)
out = dict(tc, classpath=[str(classes)] + tc['classpath'], options=opts)
(art / 'build/toolchain.json').write_text(json.dumps(out, indent=2) + '\n')
print('wrote', art / 'build/toolchain.json')
PY
