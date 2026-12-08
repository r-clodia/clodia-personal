"""N1 (ADR 0002 §3): three agents by size, built in, with the model mapping."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import sizes
from .loader import AgentRegistry


class _Home(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        p = patch.dict(os.environ, {"CLODIA_HOME": str(self.home)})
        p.start()
        self.addCleanup(p.stop)


class MappingTests(_Home):
    def test_claude_providers_map_the_three_sizes(self):
        self.assertEqual(sizes.model_for("clodia", "claude-team"), ("claude-opus-5-5", "large"))
        self.assertEqual(sizes.model_for("ophelia", "aws-region-eu"), ("claude-sonnet-5", "medium"))
        self.assertEqual(sizes.model_for("elia", "anthropic-api"), ("claude-haiku-4-5", "small"))

    def test_a_missing_size_uses_the_nearest_larger_first(self):
        self.assertEqual(sizes.model_for("elia", "scaleway"), ("glm-5.2", "large"))
        with patch.dict(sizes.DEFAULT_MAPPING, {"x": {"large": "L", "small": "S"}}):
            self.assertEqual(sizes.model_for("ophelia", "x"), ("L", "large"))

    def test_an_unmapped_provider_has_no_model(self):
        self.assertEqual(sizes.model_for("clodia", "generic-openai"), (None, None))
        self.assertEqual(sizes.model_for("nobody", "claude-team"), (None, None))

    def test_the_owner_override_wins_and_can_be_removed(self):
        sizes.set_override("generic-openai", "medium", "llama-4")
        self.assertEqual(sizes.model_for("ophelia", "generic-openai"), ("llama-4", "medium"))
        self.assertEqual(sizes.model_for("clodia", "generic-openai"), ("llama-4", "medium"))
        sizes.set_override("claude-team", "large", "claude-opus-5")
        self.assertEqual(sizes.model_for("clodia", "claude-team")[0], "claude-opus-5")
        sizes.set_override("claude-team", "large", None)
        self.assertEqual(sizes.model_for("clodia", "claude-team")[0], "claude-opus-5-5")
        with self.assertRaises(ValueError):
            sizes.set_override("claude-team", "huge", "x")

    def test_the_table_marks_stand_ins(self):
        row = next(r for r in sizes.table() if r["provider"] == "scaleway")
        self.assertTrue(row["agents"]["elia"]["stand_in"])
        self.assertFalse(row["agents"]["clodia"]["stand_in"])


class RegistryTests(_Home):
    def _seed(self, name, typ):
        d = self.home / "seeds" / name
        d.mkdir(parents=True)
        (d / "agent.yaml").write_text(
            f"name: {name}\ndisplay_name: {name}\ndescription: x\ntype: {typ}\n")

    def test_the_app_registry_has_exactly_the_three_bots(self):
        self._seed("fullstack-dev", "bot")
        self._seed("davide", "human")
        reg = AgentRegistry(self.home / "seeds", builtin=True)
        reg.load()
        bots = sorted(s.name for s in reg.list() if s.type == "bot")
        self.assertEqual(bots, ["clodia", "elia", "ophelia"])
        self.assertIsNotNone(reg.get_by_name("davide"))           # people still load
        self.assertIsNone(reg.get_by_name("fullstack-dev"))
        self.assertIn("ADR 0002", reg.warnings()["fullstack-dev"][0])

    def test_a_builtin_agent_has_its_prompt_and_per_provider_models(self):
        reg = AgentRegistry(self.home / "seeds", builtin=True)
        reg.load()
        o = reg.get_by_name("ophelia")
        self.assertTrue((Path(o.agent_dir) / "system-prompt.md").read_text().startswith("# ophelia"))
        self.assertEqual(o.provider_models["claude-team"], "claude-sonnet-5")
        self.assertNotIn("generic-openai", o.providers)
        self.assertTrue(str(o.agent_dir).startswith(str(self.home)))

    def test_a_fixture_registry_keeps_reading_its_bots(self):
        self._seed("worker", "bot")
        reg = AgentRegistry(self.home / "seeds")
        reg.load()
        self.assertEqual([s.name for s in reg.list()], ["worker"])


if __name__ == "__main__":
    unittest.main()


class MappingApiTests(_Home):
    def _client(self, admin=True):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from ..api import agent_registry
        app = FastAPI()
        app.include_router(agent_registry.router)
        for p in (patch.object(agent_registry, "_principal_from_request", return_value="davide"),
                  patch.object(agent_registry.admin, "is_admin", return_value=admin),
                  patch.object(agent_registry.registry, "load", lambda: None)):
            p.start()
            self.addCleanup(p.stop)
        return TestClient(app)

    def test_get_lists_the_table(self):
        r = self._client().get("/api/agents/model-mapping")
        self.assertEqual(r.status_code, 200)
        team = next(x for x in r.json()["providers"] if x["provider"] == "claude-team")
        self.assertEqual(team["agents"]["elia"]["model"], "claude-haiku-4-5")

    def test_put_is_admin_only_and_writes_the_override(self):
        self.assertEqual(self._client(admin=False).put(
            "/api/agents/model-mapping",
            json={"provider": "claude-team", "size": "small", "model": "x"}).status_code, 403)
        r = self._client().put("/api/agents/model-mapping",
                               json={"provider": "claude-team", "size": "small", "model": "claude-haiku-5-5"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(sizes.model_for("elia", "claude-team")[0], "claude-haiku-5-5")
        self.assertEqual(self._client().put("/api/agents/model-mapping",
                         json={"provider": "claude-team", "size": "xl", "model": "x"}).status_code, 400)


class AuthorTests(unittest.TestCase):
    def test_a_size_agent_speaks_without_a_spawn_number(self):
        from ..api import channels
        with patch.object(channels, "spawn_dirs_of", lambda chat: [Path("/x/ophelia-1192")]):
            self.assertEqual(channels._spawn_label(object(), "ophelia"), "ophelia")
            self.assertEqual(channels._spawn_label(object(), "worker"), "ophelia-1192")
