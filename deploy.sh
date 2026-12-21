#!/bin/sh
set -eu
cd "$(dirname "$0")"
test -f runtime/config.ini || { echo "Missing runtime/config.ini" >&2; exit 1; }
python3 - <<'PY'
import configparser
import ipaddress
from pathlib import Path
cfg = configparser.ConfigParser(interpolation=None)
cfg.read("runtime/config.ini")
if (not cfg.getboolean("redis", "enable", fallback=False)
        or cfg.get("redis", "host", fallback="") != "redis"
        or cfg.getint("redis", "port", fallback=6379) != 6379):
    raise SystemExit("Configure the internal Redis queue as in config.example.ini")
node = cfg["station"]
if not ipaddress.IPv4Address(node["host"]).is_global or node.getint("port") != 9394:
    raise SystemExit("Set the advertised public IPv4 and port 9394")
if "@" not in node.get("id", "") or not any(p.is_file() for p in Path("runtime/data/private").rglob("*")):
    raise SystemExit("Generate or restore a station identity before deployment")
PY
docker compose config -q
docker compose up --build --detach --wait --wait-timeout 120
docker compose ps
