"""N10: «Finish setup» runs the pack's setup directly (the helpdesk DM is gone)."""
from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import packs


class PackSetupRouteTests(unittest.TestCase):
    def _client(self, meta, setup):
        app = FastAPI()
        app.include_router(packs.router)
        self.recorded = []
        for p in (patch.object(packs.gateway_pdp, "require_authz_async", AsyncMock(return_value="davide")),
                  patch.object(packs, "_pack_meta", lambda n: meta),
                  patch.object(packs, "_merged_declarations", lambda plugins: {"requires": {"pip": ["x"]}}),
                  patch("server.api.pack_ops_logical.run_logical_setup_async", AsyncMock(return_value=setup)),
                  patch.object(packs, "record_setup_done", lambda n, by="": self.recorded.append((n, by)))):
            p.start()
            self.addCleanup(p.stop)
        return TestClient(app)

    def test_no_gaps_marks_the_setup_done(self):
        c = self._client({"plugins": ["p"]}, {"done": ["pip:x"], "gaps": []})
        r = c.post("/clodia/packs/demo/setup")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["setup_done"])
        self.assertEqual(self.recorded, [("demo", "davide")])

    def test_gaps_leave_it_pending(self):
        c = self._client({"plugins": ["p"]}, {"done": [], "gaps": [{"kind": "pip"}]})
        self.assertFalse(c.post("/clodia/packs/demo/setup").json()["setup_done"])
        self.assertEqual(self.recorded, [])

    def test_an_unknown_pack_is_404(self):
        c = self._client(None, {"done": [], "gaps": []})
        self.assertEqual(c.post("/clodia/packs/nope/setup").status_code, 404)
