"""N2 (ADR 0002 §4.1): the packs active in a room and its switched-off skills."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.applications import Starlette
from starlette.testclient import TestClient

from . import topics_api
from .topics.local_fs import LocalFsStorage
from .topics.service import TopicError, TopicService


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.svc = TopicService(LocalFsStorage(Path(tmp.name)))
        self.svc.new("SEAL-1", "blog")

    def test_activate_deactivate_and_skill_switches(self):
        s = self.svc
        self.assertEqual(s.room_packs("SEAL-1", "blog"), {"packs": [], "skills_off": []})
        s.set_room_packs("SEAL-1", "blog", "activate", pack="tomato-pack")
        s.set_room_packs("SEAL-1", "blog", "activate", pack="business-pack")
        r = s.set_room_packs("SEAL-1", "blog", "skill_off", skill="business-pack/outreach")
        self.assertEqual(r, {"packs": ["tomato-pack", "business-pack"],
                             "skills_off": ["business-pack/outreach"], "changed": True})
        self.assertFalse(s.set_room_packs("SEAL-1", "blog", "activate", pack="tomato-pack")["changed"])
        s.set_room_packs("SEAL-1", "blog", "deactivate", pack="tomato-pack")
        s.set_room_packs("SEAL-1", "blog", "skill_on", skill="business-pack/outreach")
        self.assertEqual(s.room_packs("SEAL-1", "blog"), {"packs": ["business-pack"], "skills_off": []})

    def test_bad_input_is_refused(self):
        for kw in ({"action": "activate", "pack": "../x"}, {"action": "skill_off", "skill": "noslash"},
                   {"action": "explode", "pack": "x"}):
            with self.subTest(kw=kw), self.assertRaises(TopicError):
                self.svc.set_room_packs("SEAL-1", "blog", kw.pop("action"), **kw)

    def test_an_archive_does_not_bring_packs(self):
        raw = json.dumps({"title": "x", "packs": ["it-pack"], "skills_off": ["a/b"]}).encode()
        out = json.loads(topics_api._snapshot_meta_bytes(raw, "SEAL-1"))
        self.assertNotIn("packs", out)
        self.assertNotIn("skills_off", out)


class RouteTests(unittest.TestCase):
    def test_get_and_post(self):
        with tempfile.TemporaryDirectory() as d:
            svc = TopicService(LocalFsStorage(Path(d)))
            svc.new("SEAL-1", "blog")
            with patch.object(topics_api, "_service", lambda: svc), \
                    patch.object(topics_api, "_authorize", lambda r: ("x", None)), \
                    patch.object(topics_api, "_invalidate_list_cache", lambda: None):
                c = TestClient(Starlette(routes=topics_api.routes))
                r = c.post("/internal/topics/SEAL-1/blog/packs",
                           json={"action": "activate", "pack": "it-pack", "by": "davide"})
                self.assertEqual(r.json()["packs"], ["it-pack"])
                self.assertEqual(c.get("/internal/topics/SEAL-1/blog/packs").json()["packs"], ["it-pack"])
                self.assertEqual(c.post("/internal/topics/SEAL-1/blog/packs",
                                        json={"action": "nope"}).status_code, 400)


class RoomProviderTests(unittest.TestCase):
    """N4: the room's pinned provider is stored in its meta."""

    def test_pin_unpin_and_refuse(self):
        with tempfile.TemporaryDirectory() as d:
            svc = TopicService(LocalFsStorage(Path(d)))
            svc.new("SEAL-2", "room")
            self.assertTrue(svc.set_room_provider("SEAL-2", "room", "aws-region-eu")["changed"])
            self.assertEqual(svc.open("SEAL-2", "room")["meta"]["provider"], "aws-region-eu")
            self.assertFalse(svc.set_room_provider("SEAL-2", "room", "aws-region-eu")["changed"])
            svc.set_room_provider("SEAL-2", "room", None)
            self.assertNotIn("provider", svc.open("SEAL-2", "room")["meta"])
            with self.assertRaises(TopicError):
                svc.set_room_provider("SEAL-2", "room", "../evil")

    def test_an_archive_does_not_pin(self):
        raw = json.dumps({"title": "x", "provider": "x"}).encode()
        self.assertNotIn("provider", json.loads(topics_api._snapshot_meta_bytes(raw, "SEAL-1")))
