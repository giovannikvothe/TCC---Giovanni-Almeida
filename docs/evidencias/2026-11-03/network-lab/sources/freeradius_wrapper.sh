#!/usr/bin/env bash
set -eu

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$SCRIPT_DIR/.venv/bin/python}"
if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN=python3
fi

# Atributos chegam pelo ambiente do exec, nunca por stdin ou argumentos.
exec "$PYTHON_BIN" "$SCRIPT_DIR/token_validator.py" --radius-env
