#!/usr/bin/env bash
# Build a self-contained Clodia Personal.app and a .dmg for macOS arm64 (ADR 0002 §12, issue N16).
#
#   build-dmg.sh [--out <dir>] [--skip-web] [--skip-app] [--smoke]
#
# Needs: git, uv, node/npm (to build the web UI and the Tauri shell), cargo,
# hdiutil, codesign, curl. The result runs with nothing else installed:
#   Clodia Personal.app/Contents/Resources/backend/
#     gateway/  orchestrator/  common/   the backends' code (git archive of HEAD)
#     gateway/runtime/  orchestrator/runtime/
#                       python-build-standalone (versions.toml) with each
#                       component's locked dependencies installed in it
#     tools/bin/        uv, node, npm, npx (per-pack environments, #753)
#     build-info.json   version and commit for /health
# Signing: CLODIA_SIGN_IDENTITY (a local certificate, ADR 0001 Q21), else ad hoc.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/dist"
SKIP_WEB=0 SKIP_APP=0 SMOKE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="${2:?}"; shift 2 ;;
    --skip-web) SKIP_WEB=1; shift ;;
    --skip-app) SKIP_APP=1; shift ;;
    --smoke) SMOKE=1; shift ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

die() { echo "error: $*" >&2; exit 1; }
step() { echo "==> $*" >&2; }
[ "$(uname -s)" = Darwin ] || die "macOS only"
[ "$(uname -m)" = arm64 ] || die "arm64 only (Windows and Intel come later)"
for t in git uv npm cargo hdiutil codesign curl; do command -v "$t" >/dev/null || die "$t is required"; done

VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
toml() { python3 -c "import tomllib,sys;print(tomllib.load(open('$ROOT/versions.toml','rb'))['$1']['$2'])"; }
PY_VER="$(toml python version)"
NODE_VER="$(toml node version)"
TARGET="${CARGO_TARGET_DIR:-$ROOT/app/src-tauri/target}"
APP="$TARGET/release/bundle/macos/Clodia Personal.app"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/clodia-dmg.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"

# 1. The web UI and the Tauri shell.
if [ "$SKIP_WEB" = 0 ]; then
  step "web UI"
  (cd "$ROOT/web" && npm ci --no-audit --no-fund --silent && PUBLIC_API_BASE_URL='' npm run build >/dev/null)
fi
if [ "$SKIP_APP" = 0 ]; then
  step "Clodia Personal.app shell $VERSION"
  (cd "$ROOT/app" && npm ci --no-audit --no-fund --silent \
    && npx tauri build --bundles app --config "{\"version\":\"$VERSION\"}" >/dev/null)
fi
[ -d "$APP" ] || die "no $APP: build the shell first (drop --skip-app)"

# 2. The backends' code: exactly what is committed.
R="$APP/Contents/Resources/backend"
step "backend code → $R"
rm -rf "$R"; mkdir -p "$R"
git -C "$ROOT" archive HEAD gateway orchestrator common versions.toml VERSION | tar -x -C "$R"
python3 "$ROOT/scripts/write-build-info.py" "$R/build-info.json" >/dev/null 2>&1 \
  || printf '{"version":"%s","commit":"%s"}\n' "$VERSION" "$(git -C "$ROOT" rev-parse --short HEAD)" > "$R/build-info.json"

# 3. One relocatable Python per component, with its locked dependencies.
step "python $PY_VER"
uv python install "$PY_VER" >/dev/null 2>&1 || true
PY_BIN="$(uv python find --python-preference only-managed "$PY_VER")"
PY_HOME="$(cd "$(dirname "$PY_BIN")/.." && pwd)"
for comp in gateway orchestrator; do
  step "$comp runtime"
  cp -R "$PY_HOME" "$R/$comp/runtime"
  rm -f "$R/$comp/runtime"/lib/python3.*/EXTERNALLY-MANAGED
  (cd "$ROOT/$comp" && uv export --frozen --no-dev --no-hashes --no-emit-project \
      --no-emit-local --quiet -o "$WORK/$comp-req.txt")
  uv pip install --quiet --python "$R/$comp/runtime/bin/python3" -r "$WORK/$comp-req.txt"
  uv pip install --quiet --no-deps --python "$R/$comp/runtime/bin/python3" "$ROOT/common"
done

# 4. Tools for the per-pack environments: uv and Node.
step "tools: uv, node $NODE_VER"
mkdir -p "$R/tools/bin"
cp "$(command -v uv)" "$R/tools/bin/uv"
NODE_TGZ="node-v$NODE_VER-darwin-arm64.tar.gz"
curl -fsSL "https://nodejs.org/dist/v$NODE_VER/$NODE_TGZ" -o "$WORK/$NODE_TGZ"
curl -fsSL "https://nodejs.org/dist/v$NODE_VER/SHASUMS256.txt" -o "$WORK/SHASUMS256.txt"
(cd "$WORK" && grep " $NODE_TGZ\$" SHASUMS256.txt | shasum -a 256 -c - >/dev/null) || die "node checksum mismatch"
tar -xzf "$WORK/$NODE_TGZ" -C "$WORK"
mv "$WORK/node-v$NODE_VER-darwin-arm64" "$R/tools/node"
for b in node npm npx; do ln -sf "../node/bin/$b" "$R/tools/bin/$b"; done

# 5. Smoke: the bundled backends import and the gateway answers /health.
# Nothing may be written inside the bundle, or its signature breaks and macOS
# calls the downloaded app "damaged": bytecode goes to a prefix outside it.
if [ "$SMOKE" = 1 ]; then
  step "smoke test"
  export PYTHONPYCACHEPREFIX="$WORK/pycache"
  "$R/gateway/runtime/bin/python3" -c "import mcp, starlette, onnxruntime, sqlite_vec, clodia_common" \
    || die "gateway runtime is missing dependencies"
  (cd "$R/orchestrator" && ./runtime/bin/python3 -c "import fastapi, claude_agent_sdk, clodia_common") \
    || die "orchestrator runtime is missing dependencies"
  H="$WORK/home"; mkdir -p "$H"
  gport=$((20000 + RANDOM % 20000)); oport=$((gport + 1))
  secret="$(openssl rand -hex 32)"; osecret="$(openssl rand -hex 32)"
  # The environment the app gives its children (supervisor::child_env).
  childenv=(HOME="$WORK" PATH="$R/tools/bin:/usr/bin:/bin" CLODIA_HOME="$H" CLODIA_BUNDLE_ROOT="$R"
            CLODIA_ISOLATION_SELFCHECK=native CLODIA_MCP_SANDBOX=off
            CLODIA_GATEWAY_INTERNAL_SOCKET="$WORK/gw.sock" CLODIA_GATEWAY_PORT="$gport"
            CLODIA_ORCH_PORT="$oport" SERVER_HOST=127.0.0.1
            CLODIA_TOOLS_MCP_URL="http://127.0.0.1:$gport/mcp/" CLODIA_APP_SECRET="$secret"
            CLODIA_ORCHESTRATOR_SECRET="$osecret" CLODIA_BUILD_INFO="$R/build-info.json"
            PYTHONPYCACHEPREFIX="$WORK/pycache")
  (cd "$R/gateway" && exec env -i "${childenv[@]}" ./runtime/bin/python3 cli.py --http \
     --host 127.0.0.1 --port "$gport" > "$WORK/gw.log" 2>&1) &
  gw=$!
  up() { for _ in $(seq 1 90); do curl -fsS -m 2 "$1" >/dev/null 2>&1 && return 0; sleep 1; done; return 1; }
  up "http://127.0.0.1:$gport/health" || { kill $gw; tail -30 "$WORK/gw.log" >&2; die "the bundled gateway did not answer /health"; }
  (cd "$R/orchestrator" && exec env -i "${childenv[@]}" ./runtime/bin/python3 -m server.main \
     > "$WORK/orch.log" 2>&1) &
  orch=$!
  if ! up "http://127.0.0.1:$oport/health"; then
    kill $gw $orch 2>/dev/null; wait $gw $orch 2>/dev/null
    tail -30 "$WORK/orch.log" >&2; die "the bundled orchestrator did not answer /health"
  fi
  curl -fsS "http://127.0.0.1:$oport/health" | grep -q "$VERSION" || echo "warning: /health does not show $VERSION" >&2
  kill $gw $orch 2>/dev/null; wait $gw $orch 2>/dev/null || true
  echo "smoke: gateway and orchestrator /health ok" >&2
fi

# 6. Sign last, so the signature covers exactly what ships: a local
# certificate when given, else ad hoc. The bytecode is rebuilt first as
# unchecked-hash .pyc, which Python never rewrites: a child started without
# the app's PYTHONPYCACHEPREFIX (supervisor::child_env), such as an isolated
# `python -I` probe, finds it valid and writes nothing into the bundle.
step "bytecode"
find "$APP" -name __pycache__ -type d -prune -exec rm -rf {} +
for comp in gateway orchestrator; do
  env -u PYTHONPYCACHEPREFIX "$R/$comp/runtime/bin/python3" -m compileall -q -j 0 \
    --invalidation-mode unchecked-hash "$R/$comp" "$R/common" >/dev/null || true
done
ID="${CLODIA_SIGN_IDENTITY:--}"
step "codesign (${ID/#-/ad hoc})"
codesign --force --deep --sign "$ID" "$APP" 2>/dev/null
codesign --verify --deep --strict "$APP" || die "the signature of $APP does not verify"

# 7. The .dmg: the app and a link to /Applications.
DMG="$OUT/ClodiaPersonal-$VERSION-arm64.dmg"
step "dmg → $DMG"
mkdir -p "$WORK/dmg"
cp -R "$APP" "$WORK/dmg/"
ln -s /Applications "$WORK/dmg/Applications"
rm -f "$DMG"
hdiutil create -quiet -volname "Clodia Personal $VERSION" -srcfolder "$WORK/dmg" -ov -format UDZO "$DMG"
shasum -a 256 "$DMG" | tee "$DMG.sha256"
echo "built $DMG ($(du -h "$DMG" | cut -f1))"
