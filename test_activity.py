import unittest

from monitor.activity import activity


class ActivityTests(unittest.TestCase):
    def test_colored_route_and_retries(self):
        line = 'exploded message (testSIG1) to 2 package(s): A -> B\x1b[0m'
        lines = [line, line, 'exploded message (testSIG2) to 1 package(s): B -> A',
                 'exploded message (testSIG3) to 4 package(s): B -> stations@everywhere']
        result = activity(lines, lambda value: value if value in ('A', 'B') else None)
        self.assertEqual(result['direct_routes'], 3)
        self.assertEqual(result['distinct_packets'], 2)
        self.assertEqual(result['pairs'], 1)
