#!/usr/bin/env bash
#
# Run the Auth + Firestore + Functions + Storage suite locally on macOS.
#
# Why this script exists
# ----------------------
# Two macOS-only obstacles stop a plain `npm run test:full-stack` on this host.
# Both are test-environment problems. Neither is a defect in product code, and
# neither affects Linux CI.
#
# 1. Runtime discovery. The Firebase CLI resolves the Python runtime by running
#    `python3.12` *inside* functions/venv, because firebase.emulator.json
#    declares "runtime": "python312". A venv built from any other minor version
#    has no python3.12 binary, so discovery fails with "Failed to find location
#    of Firebase Functions SDK" and the emulator loads ZERO function
#    definitions. Calls then fail with "Function us-east1-<name> does not
#    exist, valid functions are:" and an empty list.
#
# 2. fork() safety. functions-framework serves through gunicorn, which forks a
#    worker process. On macOS the forked child aborts with
#
#      objc[NNNNN]: +[NSMutableString initialize] may have been in progress in
#      another thread when fork() was called. We cannot safely call it or
#      ignore it in the fork() child process. Crashing instead.
#
#    during the Storage Admin SDK call in purge_account() (functions/
#    account_deletion.py), which lists blobs under syllabi/<uid>/ and
#    study_images/<uid>/. gunicorn then reports
#    "Worker (pid:NNNNN) was sent SIGKILL!" and the callable returns
#    {'code': 'ECONNRESET'}.
#
#    Notes on this failure, each checked on this host:
#      * It is NOT Python-version specific. It reproduces identically with
#        functions/venv on Python 3.11.15 and on Python 3.14.4.
#      * The same Storage call succeeds in an ordinary (non-forked) process, so
#        the Storage code and bucket name are fine.
#      * OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES only suppresses the abort
#        message. The worker still dies and the call still returns ECONNRESET.
#      * Linux CI has no Objective-C runtime, so the same commit passes there.
#
#    Running functions-framework with --debug uses the Flask development
#    server, which does not fork, and the case passes.
#
# Everything this script changes is confined to the git-ignored functions/venv.
# It does not touch product code, CI, or anything that gets deployed.
#
# Usage:
#   scripts/run_local_fullstack_macos.sh [pytest-args...]
#
# Examples:
#   scripts/run_local_fullstack_macos.sh
#   scripts/run_local_fullstack_macos.sh -k account_deletion -v
#
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

venv="functions/venv"
venv_bin="$venv/bin"

note() { printf '==> %s\n' "$*"; }
fail() { printf 'error: %s\n' "$*" >&2; exit 1; }

# --- Java, needed by the Firestore and Storage emulators ----------------------
if ! java -version >/dev/null 2>&1; then
  jbr="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
  if [ -x "$jbr/bin/java" ]; then
    export JAVA_HOME="$jbr"
    export PATH="$JAVA_HOME/bin:$PATH"
    note "using Android Studio's bundled JDK for the emulators"
  else
    fail "no Java runtime found. Install a JDK, or set JAVA_HOME to one."
  fi
fi

# Keep downloaded emulator jars outside the repo and off the default cache,
# matching how the existing local suites were run.
export FIREBASE_EMULATORS_PATH="${FIREBASE_EMULATORS_PATH:-/tmp/focusnflow-firebase-emulators}"

# --- Python virtualenv --------------------------------------------------------
if [ ! -x "$venv_bin/python" ]; then
  interpreter=""
  for candidate in python3.12 python3.11 python3.13; do
    if command -v "$candidate" >/dev/null 2>&1; then
      interpreter="$candidate"
      break
    fi
  done
  [ -n "$interpreter" ] || fail "need python3.12 (preferred, matches CI), 3.11 or 3.13 on PATH."
  note "creating $venv with $interpreter"
  "$interpreter" -m venv "$venv"
  "$venv_bin/pip" install --quiet --upgrade pip
  "$venv_bin/pip" install --quiet -r functions/requirements.txt pytest
fi

venv_python_version="$("$venv_bin/python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
note "functions/venv runs Python $venv_python_version (CI uses 3.12)"

# Obstacle 1: give the CLI the python3.12 name it insists on calling.
if [ ! -e "$venv_bin/python3.12" ]; then
  ln -s "python${venv_python_version}" "$venv_bin/python3.12"
  note "linked $venv_bin/python3.12 -> python${venv_python_version} for CLI runtime discovery"
fi

# Obstacle 2: serve via the non-forking Flask dev server.
if [ ! -e "$venv_bin/functions-framework-real" ]; then
  mv "$venv_bin/functions-framework" "$venv_bin/functions-framework-real"
  cat > "$venv_bin/functions-framework" <<'SHIM'
#!/bin/sh
# Local macOS workaround: --debug selects the Flask development server, which
# does not fork, avoiding the ObjC fork-safety crash that kills the gunicorn
# worker during the Storage call in delete_account. See
# scripts/run_local_fullstack_macos.sh for the full explanation.
exec "$(dirname "$0")/functions-framework-real" "$@" --debug
SHIM
  chmod +x "$venv_bin/functions-framework"
  note "installed non-forking functions-framework shim"
fi

# --- Emulator configuration ---------------------------------------------------
# firebase.emulator.json puts Firestore on 8080. Stale emulators from earlier
# sessions often still hold 8080-8083 on this host, so prefer the untracked
# local override (Firestore on 8084) when it is present.
config="firebase.emulator.json"
[ -f "firebase.emulator.local.json" ] && config="firebase.emulator.local.json"
note "emulator config: $config"

firebase_bin="./node_modules/.bin/firebase"
[ -x "$firebase_bin" ] || fail "missing $firebase_bin. Run 'npm install' first."

export GCLOUD_PROJECT=demo-focusnflow

pytest_args=("$@")
[ ${#pytest_args[@]} -eq 0 ] && pytest_args=("-q")

note "running tests/full_stack"
exec "$firebase_bin" emulators:exec \
  --config "$config" \
  --only auth,firestore,functions,storage \
  --project demo-focusnflow \
  "$venv_bin/pytest ${pytest_args[*]} tests/full_stack"
