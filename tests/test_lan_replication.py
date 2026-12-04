import json
import socket
import sys
import types
import unittest

from Cryptodome.PublicKey import ECC


class _Window:
    values = {}
    def setProperty(self, key, value): self.values[key] = value
    def getProperty(self, key): return self.values.get(key, "")
    def clearProperty(self, key): self.values.pop(key, None)


sys.modules.setdefault("xbmc", types.SimpleNamespace(
    LOGWARNING=2, LOGERROR=4, LOGDEBUG=0, log=lambda *_args: None,
    getInfoLabel=lambda _name: "21.1", getCondVisibility=lambda _name: True,
    executeJSONRPC=lambda _request: '{"jsonrpc":"2.0","id":1,"result":"OK"}',
))
sys.modules.setdefault("xbmcgui", types.SimpleNamespace(Window=lambda _id: _Window()))
sys.modules.setdefault("xbmcvfs", types.SimpleNamespace(translatePath=lambda value: value))

import xbmcgui
from resources.lib import lan_replication


class LanReplicationProtocolTest(unittest.TestCase):
    def test_ephemeral_ecdh_matches_without_exposing_a_private_key(self):
        source = ECC.generate(curve="P-256")
        destination = ECC.generate(curve="P-256")
        source_public = lan_replication._b64(source.public_key().export_key(format="DER"))
        destination_public = lan_replication._b64(destination.public_key().export_key(format="DER"))
        self.assertEqual(
            lan_replication._shared(source, destination_public),
            lan_replication._shared(destination, source_public),
        )
        self.assertNotIn("PRIVATE", source_public)
        self.assertNotIn("PRIVATE", destination_public)

    def test_signalling_frame_is_bounded_and_round_trips(self):
        left, right = socket.socketpair()
        try:
            value = {"public": "p" * 256, "offset": 4096}
            lan_replication._send_json(left, value)
            self.assertEqual(lan_replication._recv_json(right), value)
            with self.assertRaisesRegex(ValueError, "lan_signal_too_large"):
                lan_replication._send_json(left, {"offer": "x" * lan_replication.MAX_SIGNAL_BYTES})
        finally:
            left.close()
            right.close()

    def test_only_worker_paired_destination_key_is_authorized(self):
        destination = ECC.generate(curve="P-256")
        public = lan_replication._b64(destination.public_key().export_key(format="DER"))
        lan_replication.authorize_peer("operation-1", public)
        self.assertEqual(xbmcgui.Window(10000).getProperty(lan_replication._peer_property("operation-1")), public)
        with self.assertRaises((ValueError, IndexError)):
            lan_replication.authorize_peer("operation-2", "not-a-public-key")

    def test_explicit_cancel_is_scoped_to_the_operation(self):
        lan_replication.request_cancel("operation-cancel")
        with self.assertRaisesRegex(InterruptedError, "lan_cancelled"):
            lan_replication._check_cancel("operation-cancel")
        # A resumable network interruption does not arm cancellation for another transfer.
        lan_replication._check_cancel("operation-resume")


if __name__ == "__main__":
    unittest.main()
