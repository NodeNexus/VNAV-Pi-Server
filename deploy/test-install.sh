#!/usr/bin/env bash
# Tries the installer on a machine that is thrown away afterwards: install, use, update, break, remove.
#
#   sudo deploy/test-install.sh FOLDER COMMANDS     FOLDER is the unpacked release file
#
# COMMANDS are the ids that check.py expects to be installed. With Docker on the machine, containers are tested too.
set -euo pipefail

release=$(cd "$1" && pwd) commands=$2
check=$(cd "$(dirname "$0")" && pwd)/check.py
settings=/etc/vnav-pi-server.env
data=/var/lib/vnav-pi-server
shared=/home/tester/shared

title() { echo -e "\n=== $*"; }
fail() {
  echo "FAILED: $*" >&2
  journalctl --unit vnav-pi-server --lines 40 --no-pager >&2 || true
  exit 1
}
trap 'fail "line $LINENO"' ERR
refuses() { # refuses "text that has to be said" command …
  local text=$1 said
  shift
  if said=$("$@" 2>&1); then fail "this had to be refused: $*"; fi
  echo "$said"
  grep -qF "$text" <<<"$said" || fail "it did not say: $text"
}
may_use_docker() { grep -qw docker <<<"$(id -nG vnavpi)"; }

title "A port in use is noticed before anything is changed"
python3 -m http.server 3050 >/dev/null 2>&1 &
blocker=$!
sleep 1
refuses "Port 3050 is already used by python3" "$release/install.sh"
kill "$blocker"
[[ ! -e /opt/vnav-pi-server && ! -e $settings ]] || fail "something was installed"
if id vnavpi 2>/dev/null; then fail "the account was created"; fi

title "Install"
"$release/install.sh"
[[ $(stat -c '%a %U' "$settings") == "600 root" ]] || fail "others can read the key"
[[ $(ps -o user= -p "$(systemctl show --property MainPID --value vnav-pi-server)") == vnavpi ]] || fail "wrong account"
systemctl is-enabled vnav-pi-server
systemd-analyze security vnav-pi-server --no-pager | tail -n 1

title "A folder in the home of somebody else"
useradd --create-home tester
chmod 700 /home/tester
mkdir -p "$shared/folder"
echo "Hello, Grüße" >"$shared/hello.txt"
ln -s /etc "$shared/outside"
sed -i "s|^#ALLOWED_ROOT_PATH=.*|ALLOWED_ROOT_PATH=$shared|" "$settings"
systemctl restart vnav-pi-server || true
sleep 2
[[ $(systemctl is-failed vnav-pi-server) == failed ]] || fail "it should not be able to open the folder"
journalctl --unit vnav-pi-server --lines 5 --no-pager --output cat | grep "is not a folder that this service can open"
# the commands from README.md
setfacl -m u:vnavpi:x /home/tester && setfacl -R -m u:vnavpi:rX,d:u:vnavpi:rX "$shared"
systemctl restart vnav-pi-server
echo "added later" >"$shared/folder/new.txt"
started=$(date '+%Y-%m-%d %H:%M:%S')

title "Compare with this machine"
container=()
if command -v docker >/dev/null; then
  docker run --detach --init --name hello alpine:3 sh -c 'echo hello from inside; while :; do sleep 0.1; done' >/dev/null
  container=(--container hello)
  may_use_docker || fail "no access to Docker"
fi
python3 "$check" http://127.0.0.1:3050 --files "$shared" --commands "$commands" "${container[@]}"

title "Update: settings, key and lists stay"
before=$(sha256sum "$settings" "$data/services.json")
"$release/install.sh"
[[ $before == "$(sha256sum "$settings" "$data/services.json")" ]] || fail "the settings changed"

title "Without Docker, and an update does not give the right back"
"$release/install.sh" --no-docker
"$release/install.sh"
if may_use_docker; then fail "it may use Docker again"; fi
python3 "$check" http://127.0.0.1:3050 --files "$shared"

title "Another port"
"$release/install.sh" --port 3051
python3 "$check" http://127.0.0.1:3051 --files "$shared"
if command -v docker >/dev/null; then
  "$release/install.sh" --docker
  python3 "$check" http://127.0.0.1:3051 --container hello
fi

title "Nothing went wrong unseen"
if journalctl --unit vnav-pi-server --since "$started" --no-pager | grep -E "Traceback|ERROR|Error"; then fail "errors in the journal"; fi

title "A wrong setting is explained, and there is no endless loop of restarts"
sed -i 's/^ADMIN_API_KEY=.*/ADMIN_API_KEY=short/' "$settings"
systemctl restart vnav-pi-server || true
sleep 2
[[ $(systemctl is-failed vnav-pi-server) == failed ]] || fail "it should have given up"
journalctl --unit vnav-pi-server --lines 5 --no-pager --output cat | grep "at least 16 characters"

title "Remove"
/opt/vnav-pi-server/uninstall.sh
[[ ! -e /opt/vnav-pi-server && ! -e /etc/systemd/system/vnav-pi-server.service && -e $settings && -e $data ]] || fail "wrong files left"
if id vnavpi 2>/dev/null; then fail "the account is still there"; fi
"$release/uninstall.sh" --purge
[[ ! -e $settings && ! -e $data ]] || fail "--purge left something"

title "Everything works"
