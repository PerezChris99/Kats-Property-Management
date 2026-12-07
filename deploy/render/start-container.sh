#!/bin/sh
set -eu

PORT="${PORT:-10000}"
case "$PORT" in
  ''|*[!0-9]*) echo "[BLOCKED] PORT must be a numeric TCP port" >&2; exit 1 ;;
esac
export PORT

envsubst '${PORT}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf

if [ "${KATS_RUN_MUKONO_PROVISION:-0}" = "1" ]; then
  : "${KATS_MUKONO_OWNER_DATABASE_URL:?owner URL missing for one-time provisioning}"
  : "${KATS_MUKONO_RUNTIME_DATABASE_URL:?runtime URL missing for one-time provisioning}"
  export APP_ENV=staging
  export DATABASE_URL="$KATS_MUKONO_OWNER_DATABASE_URL"
  echo "[KATS] Running guarded Mukono provisioning and acceptance checks."
  python /app/ops/setup_mukono_neon_demo.py
  export DATABASE_URL="$KATS_MUKONO_RUNTIME_DATABASE_URL"
  unset KATS_MUKONO_OWNER_DATABASE_URL
  unset KATS_MUKONO_RUNTIME_DATABASE_URL
  unset KATS_MUKONO_OPERATOR_RUN
  unset KATS_MUKONO_NEON_SETUP
  unset KATS_MUKONO_DEMO_SEED
  unset KATS_MUKONO_NEON_PROJECT_ID
  unset KATS_MUKONO_NEON_BRANCH_ID
  unset KATS_MUKONO_DEMO_PASSWORD
  unset KATS_RUN_MUKONO_PROVISION
  echo "[KATS] One-time owner and provisioning credentials removed from the application process; runtime URL selected."
fi

export APP_ENV=production
python - <<'PY'
import os
from urllib.parse import parse_qs, urlparse

url = os.environ.get("DATABASE_URL", "")
parsed = urlparse(url)
mode = parse_qs(parsed.query).get("sslmode", [""])[0]
if (
    parsed.username != "kats_runtime"
    or parsed.hostname != "ep-lucky-wildflower-bc3vozmv-pooler.c-16.us-east-1.aws.neon.tech"
    or parsed.path != "/katsproperty"
    or mode != "verify-full"
    or not parsed.password
):
    raise SystemExit("[BLOCKED] App must start only with kats_runtime on the verified pooled TLS branch.")
PY

unset KATS_MUKONO_RUNTIME_DATABASE_URL
nginx -t
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/kats.conf
