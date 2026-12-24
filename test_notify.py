import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from monitor import notify, pair_bot, settings


class NotificationTests(unittest.TestCase):
    def test_custom_schedule_and_threshold(self):
        path = Mock()
        path.read_text.return_value = '{"weekly_day": 2, "weekly_time": "09:15", "alert_checks": 1}'
        config = settings.load(path)
        now = datetime(2026, 12, 29, 1, 15, tzinfo=timezone.utc).timestamp()
        send = Mock()
        state = {}
        with patch.object(notify, 'SETTINGS', config), patch.object(notify.report, 'report'):
            notify.check(state, None, now - 60, send)
            notify.check(state, None, now, send)
        self.assertEqual([call.args[0] for call in send.call_args_list], ['告警', 'DIM 日报', '每周摘要'])

    def test_reject_duplicate_station(self):
        path = Mock()
        path.read_text.return_value = '{"station":"node","services":["node"]}'
        with self.assertRaises(ValueError):
            settings.load(path)

    def test_direct_id_skips_pairing_and_requires_delivery(self):
        with patch('sys.stdin', __import__('io').StringIO('{"bot_token":"test","chat_id":123}')), \
                patch.object(pair_bot, 'pair') as pair, \
                patch.object(pair_bot, 'send', side_effect=TimeoutError) as send, \
                patch.object(pair_bot, 'CONFIG') as config:
            with self.assertRaises(TimeoutError):
                pair_bot.main()
            pair.assert_not_called()
            self.assertEqual(send.call_args.args[2]['chat_id'], 123)
            config.parent.mkdir.assert_not_called()

    def test_private_pairing(self):
        def update(number, kind, text):
            return dict(update_id=number, message=dict(chat=dict(id=number, type=kind), text=text))

        updates = [update(1, 'group', '/start test'), update(2, 'private', '/start wrong'),
                   update(3, 'private', '/start test')]
        with patch.object(pair_bot.secrets, 'token_urlsafe', return_value='test'), \
                patch.object(pair_bot, 'api', side_effect=[{'username': 'testbot'}, {'url': ''}, updates]), \
                patch('builtins.print'):
            self.assertEqual(pair_bot.pair('test'), 3)

    def test_failed_alert_is_retried(self):
        state = {'failures': 1}
        send = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            notify.check(state, None, 0, send)
        self.assertNotIn('alert', state)
        send.side_effect = None
        notify.check(state, None, 0, send)
        self.assertEqual(send.call_count, 2)
        self.assertTrue(state['alert'])

    def test_telegram_delivery(self):
        with patch.object(notify, 'api', return_value={'chat': {'id': 9, 'type': 'private'}}) as api:
            notify.send('告警', '测试', {'bot_token': 'test', 'chat_id': 9})
            api.assert_called_once_with('test', 'sendMessage', chat_id=9,
                                        text='Agentbox DIM 爱尔兰节点 · 告警\n\n测试')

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
                         ['DIM 日报', '每周摘要', '告警', '恢复'])

    def test_daily_retry_and_change(self):
        now = datetime(2026, 12, 25, 1, tzinfo=timezone.utc).timestamp()
        state = {}
        send = Mock(side_effect=TimeoutError)
        sample = dict(sample_utc=now, services={
            name: dict(status='running', health='healthy') for name in notify.SERVICES
        }, aof_ok=True, redis_bytes=1, redis_limit=40, available_mib=300, disk_used_pct=10,
            logins=3, local_ids=1, roaming_ids=2, distinct_packets=1, pairs=1,
            pending=7, mailboxes=2, encrypted_text=5, load_5m=0.2, bridge_in=8,
            bridge_commands=6, bridge_out=2)
        notify.check(state, sample, now - 1, send)
        with self.assertRaises(TimeoutError):
            notify.check(state, sample, now, send)
        send.side_effect = None
        notify.check(state, sample, now, send)
        notify.check(state, sample, now + 300, send)
        self.assertEqual(send.call_count, 2)
        sample.update(sample_utc=now + 86400, pending=9)
        notify.check(state, sample, now + 86400, send)
        self.assertIn('较上次日报 +2', send.call_args.args[1])
        self.assertIn('75.0%', send.call_args.args[1])
