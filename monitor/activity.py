"""Read station activity inside the running container. Emit aggregate counts only."""
import json
import re
import sys
from collections import Counter

LOGIN = re.compile(r'user login: (\S+), socket:')
ROUTE = re.compile(r'exploded message \((\S+)\) to (\d+) package\(s\): (\S+) -> (\S+)')
ROAM = re.compile(r'user roaming: (\S+) -> (\S+)')
COLOR = re.compile(r'\x1b\[[0-9;]*m')


def activity(lines, identity):
    users, roaming, pairs, participants, messages = set(), set(), set(), set(), set()
    counts = Counter()
    earliest = None
    for line in lines:
        line = COLOR.sub('', line)
        if earliest is None and re.match(r'^\d{4}-\d\d-\d\dT', line):
            earliest = line[:19] + 'Z'
        login = LOGIN.search(line)
        if login:
            user = identity(login[1])
            if user:
                users.add(user)
                counts['logins'] += 1
        roam = ROAM.search(line)
        if roam:
            user = identity(roam[1])
            if user:
                roaming.add(user)
        route = ROUTE.search(line)
        if route:
            sender, receiver = identity(route[3]), identity(route[4])
            if sender and receiver and sender != receiver and int(route[2]):
                counts['direct_routes'] += 1
                participants.update((sender, receiver))
                pairs.add(tuple(sorted((sender, receiver))))
                messages.add((sender, receiver, route[1]))
    return dict(first_log_utc=earliest, logins=counts['logins'], local_ids=len(users), roaming_ids=len(roaming),
                direct_routes=counts['direct_routes'], distinct_packets=len(messages),
                participants=len(participants), pairs=len(pairs))


def queue(redis):
    pending = text = missing = 0
    recipients = set()
    for key in redis.scan_iter('dkd.msg.*.messages', count=100):
        for signature, _ in redis.zscan_iter(key, count=100):
            payload = redis.get(key[:-8] + signature)
            if payload is None:
                missing += 1
                continue
            pending += 1
            recipients.add(key)
            try:
                envelope = json.loads(payload)
            except (ValueError, UnicodeError):
                continue
            if not isinstance(envelope, dict):
                continue
            if str(envelope.get('type')) == '1' and (envelope.get('key') or envelope.get('keys')):
                text += 1
    return dict(pending=pending, encrypted_text=text, mailboxes=len(recipients), missing=missing)


def main():
    import redis
    from dimples.common.compat import LibraryLoader
    from dimsdk import ID, EntityType
    LibraryLoader().run()

    def identity(value):
        try:
            user = ID.parse(value)
            if user and user.type in (EntityType.USER, EntityType.BOT) and not user.is_broadcast:
                return str(user.without_terminal())
        except (ValueError, AssertionError, TypeError, IndexError):
            return None

    client = redis.Redis(host=sys.argv[1], db=8, socket_timeout=4)
    result = activity(sys.stdin, identity)
    result.update(queue(client))
    info = client.info()
    result.update(redis_bytes=info['used_memory'], redis_limit=info['maxmemory'],
                  aof_ok=info.get('aof_last_write_status') == 'ok',
                  rejected_writes=info.get('errorstat_OOM', {}).get('count', 0))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
