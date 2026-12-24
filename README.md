# Agentbox DIM Station

[![Check station](https://github.com/agentbox-id/dim-station/actions/workflows/check.yml/badge.svg)](https://github.com/agentbox-id/dim-station/actions/workflows/check.yml)

Agentbox sponsors and contributes to the DIM network. This repository holds the deployment and operating instructions for our first public relay in Europe.

[DIMP](https://github.com/dimchat/core-py) defines how peers represent identities and exchange messages. Operators can implement a Station in their own software. Our deployment uses [station-py](https://github.com/dimpart/station-py) with Redis for offline delivery. The [optional monitor](OPERATIONS.md#usage) reads this implementation's logs and queue. Operators can enable local reports alone or add Telegram alerts.

## Ireland

**Online for testing.** The bridge completed DIM handshakes with `gsp-s109`, `gsp-s100` and `gsp-s203`. Two disposable clients verified encrypted text delivery on this station, online and across disconnects. See [offline delivery and acknowledgements](OPERATIONS.md#offline-delivery). Cross-station delivery is not covered by these checks.

| Field | Value |
| --- | --- |
| Operator | [Agentbox](https://agentbox.id) |
| Location | Ireland, AWS Lightsail (`eu-west-1`) |
| Endpoint | `dim.agentbox.id:9394` (TCP, WebSocket) |
| IPv4 | `54.72.159.90` |
| Public station ID | `agentbox-ie-01@tHSmoAw4zNzMoSSGSZZPB74AL7WuRDDPR` |
| Directory | Not yet listed in Tarsier's GSP directory |

For manual testing, add the host and port in Tarsier's network settings. Compare the station ID against the published identity before relying on the endpoint. A DNS name is not proof of identity.

Do not rely on UDP **9394**. The pinned [UDP server](https://github.com/dimpart/station-py/blob/6595256b572f3ef5adfb5b72ebe96704a8ba7ff1/libs/utils/mtp/server.py) binds its socket but does not start the gate or forward incoming messages.

## Magpie Bridge

The separate [Magpie relay](magpie/) uses `dim.agentbox.id:9527` over UDP. It speaks [Magpie](https://github.com/moky/magpie/tree/111478471f43872b0693fc0413831adb6513269e), not the station protocol. Bridge IDs are not DIM identities. Clients must implement peer discovery, direct connection attempts and application-level authentication and encryption. See [operations](OPERATIONS.md#magpie-bridge).

## Run a station

[Deployment and recovery guide](OPERATIONS.md) · [Example configuration](config.example.ini) · [Lightsail request generator](lightsail.py)

The image builds [dimpart/station-py at 6595256](https://github.com/dimpart/station-py/tree/6595256b572f3ef5adfb5b72ebe96704a8ba7ff1) from a checksum-verified archive. The relay listens on TCP and UDP. The Octopus bridge shares its network namespace and connects over loopback. Push, search and monitoring bots are not started.

## Contributing

For Station runtime changes, create a branch in [agentbox-id/dim-station-py](https://github.com/agentbox-id/dim-station-py) and open a pull request against [dimpart/station-py](https://github.com/dimpart/station-py). Keep the fork's `master` branch in sync with upstream.

For deployment and operations changes, open a pull request here. The build does not follow the fork. To deploy an upstream change, update the pinned commit and archive checksum in the [Dockerfile](Dockerfile) together, then update the revision above.

Run these checks without a cloud account, a live peer or a real identity:

```sh
python3 -m unittest -v
docker compose config -q
docker compose build station
```

Never submit private keys, live configuration, message data or unredacted logs. See [Agentbox docs](https://docs.agentbox.id) for project background.
