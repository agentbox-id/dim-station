# Agentbox DIM Station

[![Check station](https://github.com/agentbox-id/dim-station/actions/workflows/check.yml/badge.svg)](https://github.com/agentbox-id/dim-station/actions/workflows/check.yml)

Agentbox sponsors and contributes to the DIM network. This repository holds the deployment and operating instructions for our first public relay in Europe.

## Ireland

**Planned.** The endpoint is reserved in this plan, not advertised as a live station.

| Field | Value |
| --- | --- |
| Operator | [Agentbox](https://agentbox.id) |
| Location | Ireland, AWS Lightsail (`eu-west-1`) |
| Proposed endpoint | `dim.agentbox.id:9394` over TCP and UDP |
| Public station ID | Pending registration |
| Directory | Not yet listed |

Once live, add the host and port in Tarsier's network settings. Compare the station ID against the published identity before relying on the endpoint. A DNS name is not proof of identity.

## Run a station

[Deployment and recovery guide](OPERATIONS.md) · [Example configuration](config.example.ini) · [Lightsail request generator](lightsail.py)

The image builds [dimpart/station-py at 6595256](https://github.com/dimpart/station-py/tree/6595256b572f3ef5adfb5b72ebe96704a8ba7ff1) from a checksum-verified archive. The relay listens on TCP and UDP. The Octopus bridge shares its network namespace and connects over loopback. Push, search and monitoring bots are not started.

This is an operations repository. Protocol and runtime changes belong upstream. Changes here should be testable without a cloud account, a live peer or a real identity:

```sh
python3 -m unittest -v
docker compose config -q
docker compose build station
```

Never submit private keys, live configuration, message data or unredacted logs. See [Agentbox docs](https://docs.agentbox.id) for project background.
