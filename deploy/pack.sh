#!/usr/bin/env bash
# Puts everything that a Raspberry Pi needs into vnav-pi-server.tar.gz: no Git and no Node.js needed there.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ ! -f frontend/dist/index.html ]]; then
  echo "Build the web page first: (cd frontend && npm ci && npm run build)" >&2
  exit 1
fi
tar czf vnav-pi-server.tar.gz --owner=0 --group=0 --exclude=__pycache__ --transform 's,^,vnav-pi-server/,' \
  LICENSE README.md install.sh uninstall.sh deploy/vnav-pi-server.service backend/app backend/requirements.txt frontend/dist
ls -lh vnav-pi-server.tar.gz
