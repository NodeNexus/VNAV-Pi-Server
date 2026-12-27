#!/usr/bin/env bash
# Takes the dashboard away again.
#
#   sudo /opt/vnav-pi-server/uninstall.sh [--purge]
#
#   --purge   also delete the settings with the admin key and the list of services
set -euo pipefail

purge=''
case ${1:-} in
  '') ;;
  --purge) purge=yes ;;
  *)
    sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//p}' "${BASH_SOURCE[0]}"
    exit 1
    ;;
esac
if ((EUID != 0)); then
  echo "This needs root: sudo $0" >&2
  exit 1
fi

systemctl disable --now --quiet vnav-pi-server 2>/dev/null || true
rm -f /etc/systemd/system/vnav-pi-server.service
systemctl daemon-reload
systemctl reset-failed vnav-pi-server 2>/dev/null || true
rm -rf /opt/vnav-pi-server
if id vnavpi >/dev/null 2>&1; then userdel vnavpi; fi

if [[ $purge ]]; then
  rm -rf /etc/vnav-pi-server.env /var/lib/vnav-pi-server
  echo "The dashboard, its settings and its lists are gone."
else
  echo "The dashboard is gone. /etc/vnav-pi-server.env and /var/lib/vnav-pi-server are kept for a new installation."
fi
