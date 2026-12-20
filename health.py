"""Check local IPv4 sockets without sending traffic to DIM peers."""
from pathlib import Path


def bound(table, state):
    for line in table.splitlines()[1:]:
        fields = line.split()
        if fields[1] == f"00000000:{9394:04X}" and fields[3] == state:
            return True
    return False


if __name__ == "__main__":
    for protocol, state in (("tcp", "0A"), ("udp", "07")):
        if not bound(Path("/proc/net", protocol).read_text(), state):
            raise SystemExit(f"Missing {protocol} listener on 9394")
