"""Render local Lightsail requests. Never contacts AWS."""
import argparse
import ipaddress
import json
from pathlib import Path
import subprocess


def requests(name, zone, bundle, blueprint, admin, key):
    address = str(ipaddress.IPv4Address(admin))
    if not zone.startswith("eu-west-1") or len(zone) != 10 or not zone[-1].isalpha():
        raise ValueError("Expected an Ireland availability zone")
    public = key.split()
    if not public or public[0] != "ssh-ed25519" or len(public) < 2:
        raise ValueError("Expected an OpenSSH Ed25519 public key")
    public = " ".join(public[:2])
    return {
        "create-instances": {
            "instanceNames": [name], "availabilityZone": zone,
            "blueprintId": blueprint, "bundleId": bundle, "ipAddressType": "dualstack",
            "tags": [{"key": "Project", "value": "agentbox-dim"}],
            "userData": "#cloud-config\nssh_authorized_keys:\n  - " + public + "\n",
        },
        "allocate-static-ip": {"staticIpName": name + "-ip"},
        "attach-static-ip": {"staticIpName": name + "-ip", "instanceName": name},
        "put-instance-public-ports": {
            "instanceName": name,
            "portInfos": [
                {"protocol": protocol, "fromPort": port, "toPort": port, "cidrs": [cidr]}
                for protocol, port, cidr in [
                    ("tcp", 22, address + "/32"),
                    ("tcp", 9394, "0.0.0.0/0"), ("udp", 9394, "0.0.0.0/0"),
                ]
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="agentbox-dim-ie-01")
    for field in ("zone", "blueprint", "bundle", "admin", "key"):
        parser.add_argument("--" + field, required=True)
    args = parser.parse_args()
    path = Path(args.key)
    if path.suffix != ".pub":
        parser.error("Pass a .pub file, never a private key")
    key = path.read_text().strip()
    if "\n" in key:
        parser.error("Expected one public key")
    subprocess.run(["ssh-keygen", "-lf", str(path)], check=True)
    args.key = key
    plan = requests(**vars(args))
    out = Path("runtime/plan")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    for action, body in plan.items():
        (out / (action + ".json")).write_text(json.dumps(body, indent=2) + "\n")
    print("Review runtime/plan before applying. No AWS calls made.")


if __name__ == "__main__":
    main()
