import unittest

from health import bound
from lightsail import requests


class StationTests(unittest.TestCase):
    def render(self, zone="eu-west-1a", admin="192.0.2.10"):
        return requests("test", zone, "size", "image", admin, "ssh-ed25519 test comment")

    def test_scope(self):
        create = self.render()["create-instances"]
        self.assertEqual(create["tags"], [{"key": "Project", "value": "agentbox-dim"}])
        self.assertNotIn("comment", create["userData"])
        with self.assertRaises(ValueError):
            self.render(zone="us-west-2a")
        with self.assertRaises(ValueError):
            self.render(admin="0.0.0.0/0")

    def test_firewall(self):
        rules = self.render()["put-instance-public-ports"]["portInfos"]
        self.assertEqual([(x["protocol"], x["fromPort"], x["cidrs"][0]) for x in rules],
                         [("tcp", 22, "192.0.2.10/32"), ("tcp", 9394, "0.0.0.0/0"),
                          ("udp", 9394, "0.0.0.0/0")])
        self.assertTrue(all(x["fromPort"] == x["toPort"] for x in rules))

    def test_listeners(self):
        row = "header\n0: 00000000:24B2 00000000:0000 0A"
        self.assertTrue(bound(row, "0A"))
        self.assertFalse(bound(row, "07"))
        self.assertFalse(bound(row.replace("24B2", "0016"), "0A"))
