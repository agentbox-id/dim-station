import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from monitor import notify


class NotificationTests(unittest.TestCase):
    def test_transitions_and_weekly_summary(self):
        now = datetime(2026, 12, 28, 1, 2, tzinfo=timezone.utc).timestamp()
        sample = dict(sample_utc=now, services={
            name: dict(status='running', health='healthy') for name in notify.SERVICES
        }, aof_ok=True, redis_bytes=1, redis_limit=40, available_mib=300, disk_used_pct=10)
        state = {}
        send = Mock()
        with patch.object(notify.report, 'report'):
            for value in (None, None, None, sample, sample):
                notify.check(state, value, now, send)
        self.assertEqual([call.args[0] for call in send.call_args_list],
                         ['每周摘要', '告警', '恢复'])
