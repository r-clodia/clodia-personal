"""Rooms created before 0.30.3 lose the legacy `segretario` (ADR 0002 §2).

The owner found «segretario» inside a room of Clodia Personal: the default
participants of 0.30.x still seated it. Existing rooms are fixed at start."""
import tempfile
import unittest
from pathlib import Path

from .service import ORCHESTRATOR_SEEDS, TopicService
from .local_fs import LocalFsStorage


class DropLegacySeeds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.svc = TopicService(LocalFsStorage(root / "store"), rooms_parent=str(root / "Clodia"))
        self.svc.new("SEAL-0", "blog", {"owner": "davide", "title": "Blog"})
        meta, ver = self.svc._read_meta("SEAL-0", "blog")
        meta.update(participants=["davide", "clodia", "segretario"], contact_agent="segretario",
                    orchestrator="segretario")
        self.svc._write_meta("SEAL-0", "blog", meta, ver)

    def test_the_secretary_is_replaced_by_the_built_in_agents(self):
        self.assertEqual(self.svc.drop_legacy_seeds(), 1)
        meta, _ = self.svc._read_meta("SEAL-0", "blog")
        self.assertNotIn("segretario", meta["participants"])
        for name in ORCHESTRATOR_SEEDS:
            self.assertIn(name, meta["participants"])
        self.assertEqual(meta["participants"][0], "davide")
        self.assertEqual(meta["contact_agent"], "ophelia")
        self.assertNotIn("orchestrator", meta)

    def test_it_is_idempotent(self):
        self.svc.drop_legacy_seeds()
        self.assertEqual(self.svc.drop_legacy_seeds(), 0)


if __name__ == "__main__":
    unittest.main()
