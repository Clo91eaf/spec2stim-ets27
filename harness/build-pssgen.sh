#!/usr/bin/env bash
# Build PSSGen (third-party/pss-gen, generator of the PSS baseline) with ANTLR 4.9.3 -> build/pss-gen. Needs curl and a JDK.
set -euo pipefail
ART=$(cd "$(dirname "$0")/.." && pwd)
SRC="$ART/third-party/pss-gen"; OUT="$ART/build/pss-gen"
ANTLR="$OUT/antlr-4.9.3-complete.jar"
rm -rf "$OUT/generated" "$OUT/classes"; mkdir -p "$OUT/generated" "$OUT/classes"
[ -f "$ANTLR" ] || curl -sfL -o "$ANTLR" https://repo1.maven.org/maven2/org/antlr/antlr4/4.9.3/antlr4-4.9.3-complete.jar
(cd "$SRC/src/main/antlr" && java -jar "$ANTLR" -visitor -no-listener -package pssgen.parser -o "$OUT/generated" PSS.g4)
javac -nowarn -encoding UTF-8 -cp "$ANTLR" -d "$OUT/classes" $(find "$SRC/src/main/java" "$OUT/generated" -name '*.java') 2>/dev/null
