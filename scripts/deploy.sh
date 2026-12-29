#!/bin/sh
# Copy the app to nt-main. The first run also installs packages, so do it before blocking the internet.
set -eu
cd "$(dirname "$0")/.."
bundle=$(mktemp)
trap 'rm -f "$bundle"' EXIT
git archive --format=tar.gz -o "$bundle" HEAD nighttwin config.json requirements.txt
chmod 644 "$bundle"
fly sprites exec -o "${FLY_ORG:-personal}" -s nt-main --no-port-forward --file "$bundle:/tmp/app.tgz" -- sh -euc '
  app=/home/sprite/night-twin
  mkdir -p $app && cd $app
  rm -rf nighttwin && tar xzf /tmp/app.tgz
  sudo rm -f /tmp/app.tgz  # It holds demo text that must not be copied to Twin A.
  .venv/bin/python -c "import fastapi, httpx, jinja2, uvicorn" 2>/dev/null || { uv venv -q --clear --python 3.12 .venv && uv pip install -q --python .venv/bin/python -r requirements.txt; }
  .venv/bin/python -m nighttwin.seed
  sprite-env service list | grep -q night-twin && sprite-env service restart http >/dev/null 2>&1 || true
  echo "Deployed to $(hostname)"'
