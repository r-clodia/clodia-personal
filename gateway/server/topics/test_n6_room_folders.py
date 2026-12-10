"""N6 (ADR 0002 §6): a room's files are a real folder on the computer."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from .local_fs import LocalFsStorage
from .room_folder import RoomFolderStorage, code_name, resolve_folder
from .service import TopicError, TopicService


class _Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.parent = self.root / "Clodia"
        self.svc = TopicService(LocalFsStorage(self.root / "store"), rooms_parent=str(self.parent))


class FolderAssignmentTests(_Base):
    def test_a_new_room_gets_the_default_folder(self):
        m = self.svc.new("SEAL-1", "tomato-blogging")
        self.assertEqual(m["folder"], str(self.parent / "tomato-blogging"))
        self.assertTrue(Path(m["folder"]).is_dir())

    def test_an_existing_folder_can_be_chosen_and_is_never_emptied(self):
        mine = self.root / "Documents" / "blog"
        mine.mkdir(parents=True)
        (mine / "draft.md").write_text("ciao")
        m = self.svc.new("SEAL-1", "blog", {"folder": str(mine)})
        self.assertEqual(m["folder"], str(mine.resolve()))
        files = {f["name"] for f in self.svc.list_files("SEAL-1", "blog", "local")}
        self.assertIn("draft.md", files)

    def test_a_system_root_or_home_is_refused(self):
        for bad in ("/", os.path.expanduser("~")):
            with self.subTest(bad=bad), self.assertRaises(TopicError):
                self.svc.new("SEAL-1", f"bad-{len(bad)}", {"folder": bad})

    def test_without_a_parent_new_topics_keep_the_store(self):
        svc = TopicService(LocalFsStorage(self.root / "store2"))
        self.assertNotIn("folder", svc.new("SEAL-1", "old-style"))

    def test_code_name(self):
        self.assertEqual(code_name("Bilancio Tomato 2026!"), "bilancio-tomato-2026")


class FilesInTheFolderTests(_Base):
    def setUp(self):
        super().setUp()
        self.folder = Path(self.svc.new("SEAL-1", "room")["folder"])

    def test_a_file_written_by_an_agent_is_in_the_folder(self):
        self.svc.put_file("SEAL-1", "room", "local/nota.md", b"# nota")
        self.assertEqual((self.folder / "nota.md").read_bytes(), b"# nota")

    def test_a_file_made_in_finder_is_listed_and_read(self):
        (self.folder / "sub").mkdir()
        (self.folder / "sub" / "a.txt").write_text("da Finder")
        (self.folder / ".DS_Store").write_text("x")
        names = {f["name"] for f in self.svc.list_files("SEAL-1", "room", "local")}
        self.assertIn("sub", names)
        self.assertNotIn(".DS_Store", names)
        self.assertEqual(self.svc.read_file("SEAL-1", "room", "local/sub/a.txt"), b"da Finder")

    def test_nothing_outside_the_folder_is_reachable(self):
        secret = self.root / "secret.txt"
        secret.write_text("no")
        os.symlink(secret, self.folder / "link.txt")
        for path in ("local/../secret.txt", "local/link.txt"):
            with self.subTest(path=path), self.assertRaises(Exception):
                self.svc.read_file("SEAL-1", "room", path)

    def test_archiving_the_room_keeps_the_folder(self):
        (self.folder / "keep.md").write_text("k")
        try:
            self.svc.archive("SEAL-1", "room")
        except Exception:  # noqa: BLE001 — archive semantics are not under test
            pass
        self.assertTrue((self.folder / "keep.md").is_file())


class StorageTests(unittest.TestCase):
    def test_files_keep_the_persons_mode(self):
        with tempfile.TemporaryDirectory() as d:
            st = RoomFolderStorage(d)
            st.write("x/y.txt", b"1")
            mode = os.stat(Path(d) / "x" / "y.txt").st_mode & 0o777
            self.assertNotEqual(mode, 0o600)

    def test_resolve_folder_expands_the_home(self):
        self.assertTrue(str(resolve_folder("~/Clodia/x")).endswith("/Clodia/x"))


if __name__ == "__main__":
    unittest.main()


class CreateApiTests(unittest.TestCase):
    """Only a person names a room's folder; an agent's `meta.folder` is dropped."""

    def setUp(self):
        from unittest.mock import patch
        from starlette.applications import Starlette
        from starlette.testclient import TestClient
        from .. import topics_api
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        svc = TopicService(LocalFsStorage(self.root / "store"), rooms_parent=str(self.root / "Clodia"))
        self.payload = {}
        for p in (patch.object(topics_api, "_service", lambda: svc),
                  patch.object(topics_api, "_authorize", lambda r: ("x", None)),
                  patch.object(topics_api, "_reader", lambda r: self.payload or None),
                  patch.object(topics_api, "_invalidate_list_cache", lambda: None)):
            p.start()
            self.addCleanup(p.stop)
        self.state_payload = {}
        test = self

        class _State:
            def __init__(self, app):
                self.app = app

            async def __call__(self, scope, receive, send):
                if scope["type"] == "http":
                    scope.setdefault("state", {})["auth_payload"] = test.state_payload
                await self.app(scope, receive, send)

        app = Starlette(routes=topics_api.routes)
        app.add_middleware(_State)
        self.client = TestClient(app)

    def test_an_agent_cannot_name_a_folder(self):
        evil = self.root / "secrets"
        evil.mkdir()
        r = self.client.post("/internal/topics", json={"name": "a", "tier": "SEAL-1",
                                                      "meta": {"folder": str(evil)}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["meta"]["folder"], str(self.root / "Clodia" / "a"))
        r = self.client.post("/internal/topics", json={"name": "b", "folder": str(evil)})
        self.assertEqual(r.status_code, 403)

    def test_a_person_can(self):
        self.payload = {"on_behalf": True, "principal": "davide"}
        mine = self.root / "Documents"
        mine.mkdir()
        r = self.client.post("/internal/topics", json={"name": "c", "folder": str(mine)})
        self.assertEqual(r.json()["meta"]["folder"], str(mine.resolve()))


    def test_the_agent_server_passes_the_persons_choice(self):
        """The UI creates a room through the agent-server, which has
        authenticated the person: its signed role may carry the folder."""
        from .. import pki_mint
        self.state_payload = {"role": pki_mint.ROLE_AGENT_SERVER}
        mine = self.root / "Blog"
        mine.mkdir()
        r = self.client.post("/internal/topics", json={"name": "d", "folder": str(mine)})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["meta"]["folder"], str(mine.resolve()))
        self.state_payload = {"agent": "clodia", "execution_id": "e1"}
        r = self.client.post("/internal/topics", json={"name": "e", "folder": str(mine)})
        self.assertEqual(r.status_code, 403)


class ImportTests(unittest.TestCase):
    def test_an_archive_cannot_bring_a_folder(self):
        import json
        from ..topics_api import _snapshot_meta_bytes
        raw = json.dumps({"title": "x", "folder": "/Users/someone/.ssh"}).encode()
        self.assertNotIn("folder", json.loads(_snapshot_meta_bytes(raw, "SEAL-1")))
