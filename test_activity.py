import unittest

from monitor.activity import activity, bridge_activity, queue
from unittest.mock import Mock


class ActivityTests(unittest.TestCase):
    def test_bridge_counts_successful_handoffs(self):
        result = bridge_activity(['redirected msg: type=136, a', 'redirected msg: type=1, b',
                                  'failed to redirect msg: type=1, c',
                                  'redirected msg to neighbor: one', 'redirected msg to neighbor: two'])
        self.assertEqual((result['bridge_in'], result['bridge_commands'], result['bridge_out']), (2, 1, 2))

    def test_device_queues(self):
        redis = Mock()
        redis.scan_iter.return_value = [b'dkd.msg.B/1.messages', b'dkd.msg.B/2.messages']
        redis.zscan_iter.return_value = [(b'sig', 1)]
        redis.get.return_value = b'{"sender":"A","receiver":"B","type":1,"key":"test"}'
        result = queue(redis)
        self.assertEqual((result['pending'], result['queued_signatures'], result['queued_pairs']), (2, 1, 1))

    def test_colored_route_and_retries(self):
        line = 'exploded message (testSIG1) to 2 package(s): A -> B\x1b[0m'
        lines = [line, line, 'exploded message (testSIG2) to 1 package(s): B -> A',
                 'exploded message (testSIG3) to 4 package(s): B -> stations@everywhere']
        result = activity(lines, lambda value: value if value in ('A', 'B') else None)
        self.assertEqual(result['direct_routes'], 3)
        self.assertEqual(result['distinct_packets'], 2)
        self.assertEqual(result['pairs'], 1)
