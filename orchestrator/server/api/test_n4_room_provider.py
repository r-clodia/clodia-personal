"""N4 (ADR 0002 §5): the room's provider — pinned, or the automatic choice,
with an announced fallback when the pinned one cannot serve."""
from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from ..sdk_runtime import session as S


class OverrideTests(unittest.TestCase):
    def test_a_usable_pin_wins(self):
        with patch.object(S, "pinned_provider_usable", lambda k, p, t: True), \
                patch.object(S, "agent_effective_provider_for_tier", lambda k, t: "claude-team"), \
                patch.object(S, "_runtime_model", lambda k, o: "m"):
            o = S.topic_runtime_override("ophelia", "SEAL-2", "aws-region-eu")
        self.assertEqual((o["provider"], o.get("fallback_from")), ("aws-region-eu", None))

    def test_an_unusable_pin_falls_back_and_says_so(self):
        with patch.object(S, "pinned_provider_usable", lambda k, p, t: False), \
                patch.object(S, "agent_effective_provider_for_tier", lambda k, t: "claude-team"), \
                patch.object(S, "_runtime_model", lambda k, o: "m"):
            o = S.topic_runtime_override("ophelia", "SEAL-1", "aws-region-eu")
        self.assertEqual((o["provider"], o["fallback_from"]), ("claude-team", "aws-region-eu"))

    def test_no_provider_at_all_is_still_refused(self):
        with patch.object(S, "pinned_provider_usable", lambda k, p, t: False), \
                patch.object(S, "agent_effective_provider_for_tier", lambda k, t: None):
            with self.assertRaises(S.ProviderNotConnected):
                S.topic_runtime_override("ophelia", "SEAL-4", "x")


class AnnounceTests(unittest.TestCase):
    def test_the_fallback_is_announced_once_in_the_channel(self):
        from . import channels
        posted = AsyncMock()
        with patch.object(channels.topics_client, "async_post_message", posted):
            asyncio.run(channels._announce_fallback("SEAL-1", "r", {"provider": "b", "fallback_from": "a"}))
            asyncio.run(channels._announce_fallback("SEAL-1", "r", {"provider": "b"}))
        self.assertEqual(posted.await_count, 1)
        self.assertIn("**a**", posted.await_args.args[3])


class RouteTests(unittest.TestCase):
    def _client(self, room_tier="SEAL-2"):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from . import topic_data
        app = FastAPI()
        app.include_router(topic_data.router)
        self.sent = []
        for p in (patch.object(topic_data, "_room_person", AsyncMock(return_value="davide")),
                  patch.object(topic_data.topics_client, "open_topic",
                               lambda t, n: {"meta": {"tier": room_tier, "provider": None}}),
                  patch.object(topic_data.topics_client, "set_room_provider",
                               lambda t, n, p, by: self.sent.append((p, by)) or {"provider": p, "changed": True})):
            p.start()
            self.addCleanup(p.stop)
        return TestClient(app)

    def test_a_provider_below_the_room_seal_is_refused(self):
        with patch("server.api.providers.provider_meets_tier", lambda p, t: False):
            r = self._client().post("/clodia/channels/SEAL-2/r/provider", json={"provider": "claude-team"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.sent, [])

    def test_pin_and_unpin(self):
        c = self._client()
        with patch("server.api.providers.provider_meets_tier", lambda p, t: True):
            self.assertEqual(c.post("/clodia/channels/SEAL-2/r/provider",
                                    json={"provider": "aws-region-eu"}).status_code, 200)
        self.assertEqual(c.post("/clodia/channels/SEAL-2/r/provider", json={"provider": None}).status_code, 200)
        self.assertEqual(self.sent, [("aws-region-eu", "davide"), (None, "davide")])


if __name__ == "__main__":
    unittest.main()


class LiveSessionTests(unittest.TestCase):
    def test_a_new_pin_recreates_an_idle_session(self):
        from . import channels
        deleted = AsyncMock()
        with patch.object(channels.manager, "get", lambda cid: object()), \
                patch.object(channels, "session_provider", lambda chat: "claude-team"), \
                patch.object(channels, "_room_pinned_provider", AsyncMock(return_value="aws-region-eu")), \
                patch.object(channels, "_chat_busy", lambda cid: False), \
                patch.object(S, "pinned_provider_usable", lambda k, p, t: True), \
                patch.object(channels.manager, "delete", deleted):
            ok = asyncio.run(channels._provider_della_stanza_ancora_valido(
                "SEAL-2", "r", "SEAL-2", type("Spec", (), {"name": "ophelia"})(), "chan:x"))
        self.assertTrue(ok)
        deleted.assert_awaited_once_with("chan:x")
