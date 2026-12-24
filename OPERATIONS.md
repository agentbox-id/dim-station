# Operating the Ireland station

## Prepare a host

Use an independent, least-privileged AWS CLI profile for Ireland. Never put AWS credentials on the relay. The request generator needs Python 3 and OpenSSH. The host needs Ubuntu with cloud-init, Python 3, Git, Docker Engine with BuildKit and Compose v2.20+.

Check the account, zone, Linux image and monthly price first. Set the environment variables below in a dedicated terminal. Use an Ubuntu blueprint and a compatible dual-stack bundle. Use a stable administrator IPv4 that you control.

```sh
export AWS_PROFILE=agentbox-dim AWS_REGION=eu-west-1
aws sts get-caller-identity
aws lightsail get-regions --include-availability-zones
aws lightsail get-blueprints
aws lightsail get-bundles
python3 lightsail.py --zone eu-west-1a --blueprint "$IMAGE" --bundle "$SIZE" \
  --admin "$ADMIN_IPV4" --key "$PUBLIC_KEY_PATH"
```

Review all four files in `runtime/plan`. The generator does not provision anything. Use a new instance name. The firewall request **replaces** the complete rule set: SSH from one IPv4 /32, public TCP and UDP 9394, no IPv6 ingress. Do not reuse it on a shared instance.

**Billable operations.** After approval, run individually. Check each returned operation with `aws lightsail get-operation --operation-id ID` before continuing. Wait for the instance to run and apply the firewall promptly. Verify the public key login before relying on it. Do not leave static IPs unattached.

```sh
aws lightsail create-instances --cli-input-json file://runtime/plan/create-instances.json
aws lightsail put-instance-public-ports --cli-input-json file://runtime/plan/put-instance-public-ports.json
aws lightsail allocate-static-ip --cli-input-json file://runtime/plan/allocate-static-ip.json
aws lightsail attach-static-ip --cli-input-json file://runtime/plan/attach-static-ip.json
aws lightsail get-static-ip --static-ip-name agentbox-dim-ie-01-ip
```

## Install and register

On the host, clone this repository into a private directory. Check SSH host keys independently. Use a trusted admin account with Docker access. On **first install only**:

```sh
umask 077
mkdir -p runtime
cp config.example.ini runtime/config.ini
sudo install -d -m 700 -o 10001 -g 10001 runtime/data
docker compose build station
```

Set the advertised host to the static IPv4. Make the config readable by the container UID (10001) and not world-readable. Run from the repository root:

```sh
sudo chown 10001:10001 runtime/config.ini
sudo chmod 600 runtime/config.ini
docker compose up -d --wait redis
docker compose run --rm --no-deps station python tests/register.py --config=/etc/dim/config.ini generate
```

Choose **2 (Station)**, a unique name, the static IPv4 and port 9394. Keep the generated data private. Use `sudoedit runtime/config.ini` to set `id` under `[station]` to the complete generated identifier. Verify ownership after editing. Review the peer list and provider with the network operators before enabling the bridge's directory source. Never rely on unauthenticated HTTP alone to establish trusted peers.

```sh
sudo sh deploy.sh
sudo docker compose logs --since 5m bridge | grep -oE 'handshake success: [A-Za-z0-9_-]+@' | sort -u
```

## Commission and monitor

Keep raw logs private: handshake retries can contain session keys. For a reviewed, static peer list, leave `source` unset and install the verified JSON array of station entries at `runtime/data/cfg_stations.json` (UID/GID 10001, mode 0600). Verify peer IDs after restarting the bridge. Local ID generation and outbound handshakes do not publish a station in the provider directory.

- Check `docker compose ps` for a healthy station and running bridge. The probe reads local TCP and UDP socket tables. It cannot establish external reachability or peer connectivity.
- Verify a DIM handshake and a message round trip with a consenting external test peer. Confirm both transports independently and inspect bridge logs for neighbor sessions. Do not advertise an isolated relay.
- Publish a DNS-only A record for the static IP once validated. Repeat tests by hostname. Coordinate directory listing with the provider, then update the README with the public ID and actual status.
- Alert on repeated restarts, unhealthy listeners, missing peers and low disk space. Keep logs private. Docker restart policies act on exits, not unhealthy status alone.

## Usage

Monitoring is optional. The sampler requires Docker, station-py logs and the dimples Redis queue in DB 8. From the repository root, install the local sampler and report:

```sh
sudo install -d -m 755 /opt/agentbox-usage
sudo install -m 644 monitor/{activity,sample,report,settings}.py monitor/monitor.example.json /opt/agentbox-usage/
sudo install -m 644 monitor/agentbox-usage.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start agentbox-usage.service
sudo systemctl enable --now agentbox-usage.timer
```

The sampler stores aggregate counts every five minutes in `/var/lib/agentbox-usage` for about 90 days. Override any fields from [the example](monitor/monitor.example.json) in `/etc/agentbox-usage/monitor.json`. Each run reads the file anew. Set `station` to the main container name, `services` to the other container names to inspect (use an empty list for the station alone) and `redis_host` to the hostname reachable from the station. Keep Telegram credentials in their separate file.

For a new deployment, set `label` to your station's display name. The example uses Ireland's thresholds. Set `weekly_day` from 1 (Monday) to 7 (Sunday), `weekly_time` in 24-hour HH:MM format and `utc_offset_minutes` to a fixed offset from UTC. The next check on that day at or after the configured time sends the report.

Run `sudo python3 -B /opt/agentbox-usage/report.py` for the latest sample per UTC date. Each row covers the preceding 24 hours of available logs. Check `first_log_utc` for truncated coverage. Direct packets count user or bot routing events deduplicated by endpoint IDs and signature suffix. This includes protocol traffic. Pairs count unordered endpoints. Login and roaming counts can overlap. Queue and resource values are snapshots.

### Telegram notifications

Install `notify.py` and `pair_bot.py` alongside the sampler and install `agentbox-notify.service` and `agentbox-notify.timer` under `/etc/systemd/system/`. Reload systemd and enable the timer. Pipe the private JSON over SSH to `sudo python3 -B /opt/agentbox-usage/pair_bot.py`. Set `bot_token` and your numeric Telegram user ID as `chat_id`. Start the bot in private chat first. For a dedicated bot, you can also leave `chat_id` null and send the displayed pairing command. The script tests delivery before saving credentials in `/etc/agentbox-usage/telegram.json` (root only). The service skips checks until that file exists.

The timer checks every five minutes. By default, two consecutive abnormal checks trigger an alert. A healthy check clears the alert and sends a recovery notice. Weekly summaries default to Monday after 09:00 Beijing time. A host outage also stops the local notifier.

The Telegram daily report defaults to 09:00 at the configured UTC offset. Set `daily_time` to HH:MM or null to disable. Set `bridge` to a container listed in `services` to count successful bridge handoffs, including fan-out. Queue deltas compare successive reports. Signature suffix counts estimate distinct messages across device queues. The report covers this station's observations only.

## Offline delivery

Keep the Redis service on the internal queue network only. Never publish 6379. When upgrading an existing station, back up its INI and change only the Redis section to match the example. Start Redis first; recreate both station and bridge together because they share a network namespace. Do not regenerate the station identity.

Redis DB 8 holds queued envelopes. The payload TTL is seven days, not a promise of retention. The server also uses other logical databases. Treat the entire volume as sensitive. AOF syncs every second; monitor free disk, AOF write status, rejected writes and memory against the 40 MiB no-eviction limit. A station receipt saying `Message cached.` is not proof of a successful write or peer delivery.

Acceptance check (disposable accounts with known public documents):

1. Disconnect B. Send encrypted text from A, verify the station receipt against the original signature, then disconnect A. Check only the test queue's length and TTL, not message contents.
2. Connect B to `ws://dim.agentbox.id:9394/`. To enable WebSocket acknowledgement mode, send a binary frame containing `ACK:{"signature":"<outer signature>"}` for the verified DIM? response **before** the restart handshake. ACK DIM! as well. Buffer peer frames arriving during login.
3. Verify, decrypt and persist the peer message before acknowledging its outer signature. Deduplicate by sender and signature. Without ACK mode the server may remove a packet on socket send. Transport ACKs are not read receipts.
4. Withhold the first peer ACK and disconnect. Verify that B receives the same signature on reconnect, then ACK it. Check that the test queue is empty and another login does not redeliver the packet.

## Magpie Bridge

This is a separate Compose project with no station volumes. The public test relay uses Magpie's default plaintext handshake. Never send credentials or unencrypted sensitive data. The image pins the upstream source archive by checksum. Queue sizes, record count and packet forwarding are limited for the shared host; monitor bandwidth separately.

From the repository root:

```sh
cd magpie
sudo docker compose config -q
sudo docker compose up --build -d --wait --wait-timeout 90
sudo docker compose exec -T relay python probe.py 127.0.0.1
```

After local validation, add **only UDP 9527** to the instance's public IPv4 rules. The station firewall template does not include Magpie: applying it replaces all rules. From an external machine with the same image, run:

```sh
docker compose run --rm --no-deps relay python probe.py dim.agentbox.id
```

The health check performs a signed heartbeat. The full probe also tests two clients, mutual acceptance, both transfer directions and COPY receipts. Neither test establishes NAT hole punching. For rollback, remove only the UDP 9527 rule and run `sudo docker compose down` inside `magpie/`. Do not stop the parent project.

## Recovery

Stop bridge and station first, then Redis. Take a consistent encrypted backup of `runtime/config.ini`, `runtime/data` and the entire `queue-data` volume including its AOF directory. Never use `down -v` on a live deployment. Record the working image digests and keep offline image copies. Test restores in isolation. Never publish backups or run two live copies of one identity.

For rollback, restore matching files with UID/GID 10001, load the known-good image under the local Compose tag and run `docker compose up -d --no-build --wait`. Verify identity and repeat commissioning checks. If the station key is lost, retire the old ID and register a new one. Repoint DNS and update directory records only after verification.
