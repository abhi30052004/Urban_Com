#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
# A hosted deployment must use a separately provisioned PostgreSQL database.
# Use only the platform environment; never commit database or authentication secrets.
python - <<'PY'
import os
from urllib.parse import urlsplit
url=os.environ.get("DATABASE_URL","")
if not url.startswith(("postgres://","postgresql://","postgresql+psycopg://")):
    raise SystemExit("DATABASE_URL is required: add your Neon PostgreSQL connection string in Render Environment.")
if len(os.environ.get("JWT_SECRET","")) < 32:
    raise SystemExit("JWT_SECRET must contain at least 32 characters.")
PY
alembic upgrade head
python -m app.seed
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}"
