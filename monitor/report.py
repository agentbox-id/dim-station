"""Last available rolling 24-hour sample per UTC day."""
import json
import time
from datetime import datetime, timezone

if __package__:
    from .sample import ROOT
else:
    from sample import ROOT


def report():
    cutoff = time.time() - 7 * 86400
    daily = {}
    for path in sorted(ROOT.glob('????-??-??.jsonl'))[-8:]:
        with path.open() as records:
            for line in records:
                if not line.endswith('\n'):
                    continue
                sample = json.loads(line)
                timestamp = sample['sample_utc']
                if timestamp >= cutoff:
                    day = datetime.fromtimestamp(timestamp, timezone.utc).date()
                    daily[day] = sample
    print('UTC sample | logins | local IDs | roaming IDs | direct packets | pairs | pending | text | RAM free MiB | disk % | load 5m')
    for sample in daily.values():
        timestamp = datetime.fromtimestamp(sample['sample_utc'], timezone.utc)
        fields = ('logins', 'local_ids', 'roaming_ids', 'distinct_packets', 'pairs',
                  'pending', 'encrypted_text', 'available_mib', 'disk_used_pct', 'load_5m')
        print(timestamp.strftime('%Y-%m-%d %H:%M'), *(sample[field] for field in fields), sep=' | ')


if __name__ == '__main__':
    report()
