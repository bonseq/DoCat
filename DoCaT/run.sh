#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
docat_env_args=()
if [ -f .env ]; then
    docat_env_args=(--env-file .env)
fi
# Sin proxy externo: no aceptar cabeceras que permitan falsear la IP del cliente.
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "${DOCAT_PORT:-8000}" --no-proxy-headers "${docat_env_args[@]}"
