# VNAV Pi Server

A dashboard for a Raspberry Pi. It shows how the Pi is doing now and how it did over the last day, which services and
containers are running, and what is on its disks. One small program on the Pi, one web page for every screen at home.

**[Try it in your browser](https://nodenexus.github.io/VNAV-Pi-Server/)**, with made-up values and without a Raspberry Pi.

[![The overview: processor, memory, temperature and storage, with their history below](docs/overview.png)](https://nodenexus.github.io/VNAV-Pi-Server/)

## Install

You need a Raspberry Pi with Raspberry Pi OS 12 (Bookworm) or newer. Debian and Ubuntu work too, also on a PC.

```bash
curl -fsSL https://github.com/NodeNexus/VNAV-Pi-Server/releases/latest/download/vnav-pi-server.tar.gz | tar xz
sudo vnav-pi-server/install.sh
```

At the end it tells you the address of the dashboard and the admin key. The same two lines bring an installed dashboard
up to date. Your settings, the key and your list of services stay.

| Option | |
|---|---|
| `--port 3051` | another port than 3050 |
| `--no-docker` | the dashboard may not see or touch containers |
| `--docker` | it may again |

**What the installer puts on your Pi**

| Place | What it is |
|---|---|
| `/opt/vnav-pi-server` | the program and its Python packages |
| `/etc/vnav-pi-server.env` | settings and admin key, readable for root only |
| `/var/lib/vnav-pi-server` | your list of services and how often to measure |
| service `vnav-pi-server` | starts the dashboard with the Pi |
| account `vnavpi` | runs the service and cannot log in; member of the groups `video`, `systemd-journal` and, if there is Docker, `docker` |

To remove it: `sudo /opt/vnav-pi-server/uninstall.sh`. With `--purge` the settings and the list go too.

<details>
<summary><b>With Docker instead</b></summary>

```bash
git clone https://github.com/NodeNexus/VNAV-Pi-Server.git && cd VNAV-Pi-Server
cp .env.example .env        # put a key of at least 16 characters into it
docker compose up -d --build
```

From inside a container, the dashboard cannot ask about the power supply, and 10 of the 19 commands are missing.
Everything else is the same.
</details>

<details>
<summary><b>If version 1 is running</b></summary>

Version 1 was two containers. Take them away first, they use the same port:
`sudo docker rm -f vnavhomelab-frontend vnavhomelab-backend`. Version 1 had an admin key that everybody could read in
its code. Version 2 has none until the installer, or you, choose one.
</details>

## What you see

| Page | |
|---|---|
| **Overview** | processor, memory, temperature and storage, with charts for 15 minutes, 1 hour and 24 hours |
| **System** | every core, load, clock speed, fan, swap, and whether the power supply is or was too weak |
| **Services** | whether your programs answer, and how fast. On the first start it finds 14 well-known ones by itself, for example Home Assistant, Pi-hole, Jellyfin, Grafana and Node-RED. You can add any other with an address and a port |
| **Containers** | load, memory, ports and log of each Docker container, with start, stop and restart |
| **Storage** | every disk with its free space |
| **Network** | addresses, router, traffic of each card, Tailscale and Cloudflare Tunnel |
| **Events** | what changed: a service that stopped answering, a container that ended, a Pi that got too hot |
| **Commands** | 19 commands that only look, such as `df -h`, `journalctl` or `vcgencmd measure_temp` |
| **Files** | one folder that you choose, to look at and to download from |

<img src="docs/phone.png" width="640" alt="The same dashboard on a phone: overview, containers and events">

It shows only what it has measured. If a machine does not tell a value, the page says so and shows no number instead.

## Who may do what

Everyone who can reach the port sees values, services and the names of containers. These need the **admin key**: files,
commands, logs, the buttons for containers and all settings. The browser tab forgets the key when you close it.

* **Do not open the port to the internet.** The dashboard has no accounts and no HTTPS of its own. From outside, use
  [Tailscale](https://tailscale.com) or a proxy that asks for a login.
* **Docker is a powerful right.** Technically, a program that may use Docker could take over the whole Pi. The dashboard
  only lists, starts, stops and restarts. If you do not need that, install it with `--no-docker`.
* The service can write to its own folder and nowhere else, and it cannot gain more rights.
* Commands come from a fixed list. There is no way to send your own.

## Settings

In `/etc/vnav-pi-server.env`. After a change: `sudo systemctl restart vnav-pi-server`.

| Name | Default | |
|---|---|---|
| `ADMIN_API_KEY` | none | at least 16 characters. Without it, everything that needs the key is locked |
| `HOST` | `0.0.0.0` | with `127.0.0.1` only the Pi itself can open the page |
| `PORT` | `3050` | |
| `HOMELAB_HOSTNAME` | name of the machine | the name at the top of the page |
| `ALLOWED_ROOT_PATH` | none | the folder for the page Files |

The account `vnavpi` has to be allowed to read that folder. For one below `/home/pi`:

```bash
sudo apt install acl
sudo setfacl -m u:vnavpi:x /home/pi && sudo setfacl -R -m u:vnavpi:rX,d:u:vnavpi:rX /home/pi/shared
```

## Good to know

* The history is in memory only. It starts again with the dashboard, and the SD card is spared.
* Raspberry Pi OS does not count the memory of containers by default. To see it, add `cgroup_enable=memory` to the line
  in `/boot/firmware/cmdline.txt` and restart the Pi.
* On a Raspberry Pi 4 the dashboard uses about 1 % of one core and 52 MB of memory.
* It is tested with the 64-bit system. Nobody has tried the 32-bit one yet.

## Change it

The backend is Python with FastAPI, the page is React with TypeScript.

```bash
cd backend && pip install -r requirements-dev.txt && python -m app     # http://localhost:3050
cd frontend && npm install && npm run dev                              # http://localhost:3000, takes its values from there
```

`python -m pytest` runs the tests of the backend, `npm test` those of the page, and `npm run demo` builds the page with
made-up values. For every change GitHub also installs the dashboard for real: on x64 and ARM, on Ubuntu and on Debian 12
and 13, as a service and as a container. [check.py](deploy/check.py) then compares what it shows with the machine.

[MIT](LICENSE). The mountain picture was made with Google AI. Raspberry Pi is a trademark of Raspberry Pi Ltd; this
project is not connected with them.
