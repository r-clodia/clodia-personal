"""N2 (ADR 0002 §4.1): a room's skills are its active packs' skills, minus
the switched-off ones."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from . import room_capabilities as rc
from . import skill_sync


def _skill(root: Path, plugin: str, name: str) -> None:
    d = root / plugin / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\n---\n")


class _Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        packs, catalog = root / "packs", root / "catalog"
        for pack, plugins in (("tomato-pack", ["tomato"]), ("business-pack", ["business-pack"])):
            (packs / pack).mkdir(parents=True)
            (packs / pack / "pack.yaml").write_text(f"name: {pack}\nplugins: {plugins}\n")
        _skill(catalog, "tomato", "preventivo")
        _skill(catalog, "business-pack", "fact-check")
        _skill(catalog, "business-pack", "outreach")
        for p in (patch.object(rc, "_packs_dir", lambda: packs),
                  patch.object(skill_sync, "DATA_CATALOG_DIR", catalog),
                  patch.object(skill_sync, "bundled_pack_installed", lambda p: False),
                  patch.object(skill_sync, "_off", lambda: set())):
            p.start()
            self.addCleanup(p.stop)


class CapabilitiesTests(_Fixture):
    def test_active_packs_minus_switched_off_skills(self):
        caps = rc.capabilities(["tomato-pack", "business-pack"], ["business-pack/outreach"])
        self.assertEqual(caps, ["tomato/preventivo", "business-pack/fact-check"])

    def test_a_room_without_packs_has_no_skills(self):
        self.assertEqual(rc.of_meta({}), [])

    def test_a_pack_not_installed_contributes_nothing(self):
        self.assertEqual(rc.capabilities(["ghost-pack"], []), [])

    def test_installed_packs_and_their_skills(self):
        self.assertEqual(rc.installed_packs(), ["business-pack", "tomato-pack"])
        self.assertEqual(rc.pack_skills("business-pack"),
                         ["business-pack/fact-check", "business-pack/outreach"])


class SessionInjectionTests(_Fixture):
    def test_the_room_skills_reach_the_session_override(self):
        from ..api import channels
        meta = {"packs": ["tomato-pack"]}
        with patch.object(channels.topics_client, "async_open_topic",
                          AsyncMock(return_value={"meta": meta})):
            self.assertEqual(asyncio.run(channels._room_capabilities("SEAL-1", "blog")),
                             ["tomato/preventivo"])

    def test_a_failure_is_no_skills_not_a_failed_turn(self):
        from ..api import channels
        with patch.object(channels.topics_client, "async_open_topic",
                          AsyncMock(side_effect=RuntimeError("down"))):
            self.assertEqual(asyncio.run(channels._room_capabilities("SEAL-1", "blog")), [])


class RouteTests(_Fixture):
    def _client(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from ..api import topic_data
        app = FastAPI()
        app.include_router(topic_data.router)
        self.sent, self.bumped = [], []
        for p in (patch.object(topic_data, "_room_person", AsyncMock(return_value="davide")),
                  patch.object(topic_data, "_actor", lambda w: {"by": w}),
                  patch.object(topic_data, "_tools_changed", lambda s: self.bumped.append(s)),
                  patch.object(topic_data.topics_client, "room_packs",
                               lambda t, n, body=None: (self.sent.append(body) or
                                                        {"packs": ["tomato-pack"], "skills_off": [],
                                                         "changed": body is not None}))):
            p.start()
            self.addCleanup(p.stop)
        return TestClient(app)

    def test_get_lists_what_can_be_activated(self):
        r = self._client().get("/clodia/channels/SEAL-1/blog/packs")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([a["pack"] for a in r.json()["available"]], ["business-pack", "tomato-pack"])

    def test_activating_bumps_the_room_tools_epoch(self):
        c = self._client()
        r = c.post("/clodia/channels/SEAL-1/blog/packs", json={"action": "activate", "pack": "tomato-pack"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.bumped, ["SEAL-1/blog"])
        self.assertEqual(self.sent[-1]["by"], "davide")

    def test_an_uninstalled_pack_cannot_be_activated(self):
        r = self._client().post("/clodia/channels/SEAL-1/blog/packs",
                                json={"action": "activate", "pack": "ghost"})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()
