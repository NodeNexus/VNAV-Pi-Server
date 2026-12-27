#!/usr/bin/env bash
# Installs the dashboard as a service of this machine, or brings an installed one up to date.
#
#   sudo ./install.sh [--port NUMBER] [--docker | --no-docker]
#
#   --port NUMBER   where the dashboard answers (at first 3050)
#   --no-docker     the dashboard may not see or touch containers
#   --docker        it may; this is the default if Docker is installed before the dashboard
#
# What this script creates is listed in README.md. uninstall.sh takes it away again.
set -euo pipefail

NAME=vnav-pi-server
ACCOUNT=vnavpi
PLACE=/opt/$NAME
SETTINGS=/etc/$NAME.env
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

step() { echo "- $*"; }
stop() {
  echo "$*" >&2
  exit 1
}

# ---------- what is wanted ----------
port='' docker=''
while (($#)); do
  case $1 in
    --port)
      port=${2:-}
      if ! [[ $port =~ ^[1-9][0-9]{0,4}$ ]] || ((port > 65535)); then stop "--port needs a number from 1 to 65535."; fi
      shift
      ;;
    --docker) docker=yes ;;
    --no-docker) docker=no ;;
    -h | --help)
      sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//p}' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *) stop "Unknown option: $1. Possible are --port NUMBER, --docker and --no-docker." ;;
  esac
  shift
done

# ---------- look first, change nothing yet ----------
((EUID == 0)) || stop "This needs root: sudo $0"
[[ -d /run/systemd/system ]] || stop "This machine does not use systemd. README.md shows how to run the dashboard with Docker."
[[ -f $here/frontend/dist/index.html ]] ||
  stop "The web page is not built. Take the file vnav-pi-server.tar.gz from the releases, or build it: (cd frontend && npm ci && npm run build)"
command -v python3 >/dev/null || stop "Python is missing: sudo apt install python3 python3-venv"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || stop "Python 3.10 or newer is needed. This machine has $(python3 --version)."

setting() { [[ -f $SETTINGS ]] && sed -n "s/^$1=//p" "$SETTINGS" | tail -n 1; }
chosen=${port:-$(setting PORT || true)}
chosen=${chosen:-3050}
own=$(systemctl show --property MainPID --value "$NAME" 2>/dev/null || true)
other=$(ss -Hltnp "sport = :$chosen" 2>/dev/null | grep -v "pid=${own:-0}," | head -n 1 || true)
if [[ $other ]]; then
  if command -v docker >/dev/null && grep -qx vnavhomelab-frontend <<<"$(docker ps --format '{{.Names}}' 2>/dev/null)"; then
    stop "Version 1 of this dashboard still runs in Docker and uses port $chosen. Take it away first, then start this again:
  sudo docker rm -f vnavhomelab-frontend vnavhomelab-backend"
  fi
  program=$(sed -n 's/.*users:(("\([^"]*\)".*/\1/p' <<<"$other")
  stop "Port $chosen is already used by ${program:-another program}. Choose another one: sudo $0 --port 3051"
fi

# ---------- packages ----------
if ! python3 -c 'import ensurepip, venv' 2>/dev/null; then
  command -v apt-get >/dev/null || stop "The Python modules venv and ensurepip are missing."
  step "Installing python3-venv"
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-venv >/dev/null
fi

step "Installing the Python packages into $PLACE/venv"
mkdir -p "$PLACE"
"$PLACE/venv/bin/python" -m pip --version >/dev/null 2>&1 || python3 -m venv --clear "$PLACE/venv" # also after an upgrade of Python
"$PLACE/venv/bin/python" -m pip install --quiet --disable-pip-version-check --requirement "$here/backend/requirements.txt"

# ---------- account ----------
new=''
if ! id "$ACCOUNT" >/dev/null 2>&1; then
  step "Creating the account $ACCOUNT, which cannot log in"
  useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$ACCOUNT"
  new=yes
fi
join() { getent group "$1" >/dev/null && usermod --append --groups "$1" "$ACCOUNT"; }
join video || true           # vcgencmd: power supply, clock speed
join systemd-journal || true # the last system messages
if [[ $docker == no ]]; then
  gpasswd --delete "$ACCOUNT" docker >/dev/null 2>&1 || true
elif [[ $docker == yes || $new ]]; then # an update never gives new rights
  join docker || { [[ $docker != yes ]] || stop "There is no group docker. Install Docker first."; }
fi

# ---------- files ----------
step "Copying the program to $PLACE"
put() {
  rm -rf "$PLACE/$2.new"
  cp -R "$here/$1" "$PLACE/$2.new"
  chown -R root:root "$PLACE/$2.new"
  chmod -R u=rwX,go=rX "$PLACE/$2.new"
  rm -rf "${PLACE:?}/$2"
  mv "$PLACE/$2.new" "$PLACE/$2"
}
put backend/app app
put frontend/dist web
"$PLACE/venv/bin/python" -m compileall -q "$PLACE/app"
install -m 755 "$here/uninstall.sh" "$PLACE/uninstall.sh"
install -m 644 "$here/deploy/$NAME.service" "/etc/systemd/system/$NAME.service"

key=''
if [[ ! -f $SETTINGS ]]; then
  step "Writing the settings to $SETTINGS, with a new admin key"
  key=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
  (
    umask 077
    cat >"$SETTINGS" <<EOF
# Settings of the dashboard. After a change: sudo systemctl restart $NAME

# Opens files, commands, container buttons and settings. At least 16 characters.
ADMIN_API_KEY=$key

# Where the dashboard answers. With HOST=127.0.0.1 only this machine reaches it.
HOST=0.0.0.0
PORT=$chosen

# The name at the top of the page. Without it: the name of this machine.
#HOMELAB_HOSTNAME=

# The folder for the page "Files". The account $ACCOUNT has to be allowed to read it.
#ALLOWED_ROOT_PATH=/srv
EOF
  )
elif [[ $port ]]; then
  sed -i "/^PORT=/d" "$SETTINGS"
  echo "PORT=$port" >>"$SETTINGS"
fi

# ---------- start ----------
step "Starting the service $NAME"
systemctl daemon-reload
systemctl enable --quiet "$NAME"
systemctl restart "$NAME"

host=$(setting HOST || true)
[[ $host && $host != 0.0.0.0 ]] || host=127.0.0.1
[[ $host == *:* ]] && host="[$host]"
answers() {
  python3 -c 'import sys, urllib.request; urllib.request.urlopen(sys.argv[1], timeout=2)' "http://$host:$chosen/api/health" 2>/dev/null
}
for ((second = 0; second < 40; second++)); do
  if answers || systemctl is-failed --quiet "$NAME"; then break; fi
  sleep 1
done
if ! answers; then
  journalctl --unit "$NAME" --lines 15 --no-pager >&2
  stop "The program is installed, but the dashboard does not answer. Its last messages are above."
fi

address=$(ip -4 route get 192.0.2.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' || true)
[[ $host == 127.0.0.1 && $(setting HOST || true) != 127.0.0.1 ]] || address=${host}
echo
echo "The dashboard runs: http://${address:-$host}:$chosen"
if [[ $key ]]; then
  echo "Admin key:          $key"
  echo "                    (to read it again: sudo cat $SETTINGS)"
else
  echo "The settings and the admin key in $SETTINGS are unchanged."
fi
if grep -qw docker <<<"$(id -nG "$ACCOUNT")"; then
  echo "It may use Docker, so whoever has the admin key can start and stop containers. Without: sudo $0 --no-docker"
fi
