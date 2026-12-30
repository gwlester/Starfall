#!/usr/bin/env bash
# Build and run Sun Barons locally. Usage: ./run.sh [setup|test|build|run|dev|all|status] [--https]
#   run: accounts and lobby.  dev: also test users player1..3 and a demo game.  --https: self-signed HTTPS.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVER="$ROOT/Server"
CLIENT="$ROOT/Client"
VENV="$SERVER/.venv"
ENGINE="${KNG_ENGINE_DIR:-$(ls -d "$ROOT"/../*GameEngine 2>/dev/null | head -1)}"      # the game engine, which is not in this repository
PY="$VENV/bin/python"

say() { printf '\n== %s ==\n' "$*"; }

setup() {
  say "Server environment"
  if [ ! -x "$PY" ]; then
    python3 -m venv --without-pip "$VENV"
  fi
  if ! "$PY" -c 'import pytest, pytest_cov, xdist, boto3, moto' 2>/dev/null; then
    pip --python "$PY" install -q pytest pytest-cov pytest-xdist boto3 'moto[dynamodb,scheduler,cognitoidp,awslambda,s3,cloudfront]'
  fi
  if [ -f "$SERVER/requirements.txt" ]; then
    pip --python "$PY" install -q -r "$SERVER/requirements.txt"
  fi
  if [ -f "$CLIENT/package.json" ]; then
    say "Client dependencies"
    (cd "$CLIENT" && npm install)
  else
    echo "Client: not created yet (skipped)"
  fi
}

# All tests; also fails when the tests cover 90% or less of the lines, branches or functions (server and client).
test_all() {
  say "Server tests"
  (cd "$SERVER" && "$PY" -m pytest -q -n auto --cov --cov-report=json:.coverage.json && "$PY" tools/check_coverage.py .coverage.json)
  if [ -d "$ENGINE/gamekit" ]; then
    say "Plugin tests (the rules and the computer players)"
    (cd "$ROOT/Plugin" && KNG_ENGINE_DIR="$ENGINE" "$PY" -m pytest -q -n auto tests)
  else
    echo "Plugin tests: skipped, no game engine at $ENGINE (KNG_ENGINE_DIR)"
  fi
  if [ -f "$CLIENT/package.json" ] && grep -q '"test"' "$CLIENT/package.json"; then
    say "Client tests"
    (cd "$CLIENT" && npm run --silent test:coverage)
  fi
}

build() {
  say "Build"
  (cd "$SERVER" && "$PY" -m compileall -q app board aws local)
  echo "Server: OK"
  if [ -f "$CLIENT/package.json" ]; then
    (cd "$CLIENT" && npm run build)
  else
    echo "Client: not created yet (skipped)"
  fi
}

run() {
  pids=()
  if [ -f "$CLIENT/package.json" ]; then
    say "Client build (the local server serves it at /)"
    (cd "$CLIENT" && npm run build --silent)
    # a copy of its own: tests and releases build anew in Client/build while this server runs
    export STARFALL_PAGES="${STARFALL_PAGES:-$SERVER/local/site}"
    rm -rf "$STARFALL_PAGES"
    cp -r "$CLIENT/build" "$STARFALL_PAGES"
  fi
  trap 'kill "${pids[@]}" 2>/dev/null || true' EXIT INT TERM
  if [ -f "$SERVER/local/server.py" ]; then
    say "Local server (port 8200, reachable on the LAN)"
    (cd "$SERVER" && "$PY" -m local.server "$@") &
    pids+=($!)
  else
    echo "Local server: not written yet (Server/local/server.py)"
  fi
  if [ ${#pids[@]} -eq 0 ]; then
    echo "Nothing to run yet. Use './run.sh test' to run the engine tests."
    return 0
  fi
  wait
}

status() {
  echo "Python: $(python3 --version)   Node: $(node --version 2>/dev/null || echo missing)"
  [ -x "$PY" ] && echo "Server venv: ready" || echo "Server venv: missing (run ./run.sh setup)"
  [ -f "$SERVER/local/server.py" ] && echo "Local server: present" || echo "Local server: not written yet"
  [ -f "$CLIENT/package.json" ] && echo "Client: present" || echo "Client: not created yet"
}

case "${1:-all}" in
  setup)  setup ;;
  test)   setup; test_all ;;
  build)  setup; build ;;
  run)    setup; shift; run "$@" ;;
  dev)    setup; shift; run --dev "$@" ;;
  all)    setup; build; test_all; shift || true; run "$@" ;;
  status) status ;;
  *) echo "Usage: $0 [setup|test|build|run|dev|all|status] [--https]"; exit 2 ;;
esac
