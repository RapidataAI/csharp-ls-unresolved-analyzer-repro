#!/usr/bin/env bash
# A/B reproduction: the only variable is whether the analyzer project has been built.
set -euo pipefail
CSHARP_LS="${1:?usage: ./repro.sh /path/to/csharp-ls}"

echo "=== A: restore only — analyzer reference is UNRESOLVED ==="
rm -rf src/*/bin src/*/obj csharp-ls-stderr.log
dotnet restore Repro.sln >/dev/null
python3 probe.py "$PWD" "$CSHARP_LS"
grep -c UnresolvedAnalyzerReference csharp-ls-stderr.log 2>/dev/null \
  | sed 's/^/    UnresolvedAnalyzerReference in server stderr: /' || true

echo
echo "=== B: after build — analyzer reference RESOLVES ==="
rm -f csharp-ls-stderr.log
dotnet build Repro.sln -v q --nologo >/dev/null
python3 probe.py "$PWD" "$CSHARP_LS"
