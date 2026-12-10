"""The import of topics refuses a room's «download zip» with a clear message.

The owner tried to import the files zip of tomato-blogging (from terra's
«scarica zip»): it is not a snapshot, and the way in is to unpack it and create
the room on that folder (ADR 0002 §6)."""
import asyncio
import io
import json
import unittest
import zipfile
from unittest import mock

from server import topics_api


class _Req:
    def __init__(self, body: bytes):
        self._body = body

    async def body(self):
        return self._body


class NotASnapshotZip(unittest.TestCase):
    def test_a_zip_is_refused_with_the_way_in(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("local/a.md", "x")
        with mock.patch.object(topics_api, "_authorize", return_value=("admin", None)):
            r = asyncio.run(topics_api.import_topics(_Req(buf.getvalue())))
        self.assertEqual(r.status_code, 400)
        out = json.loads(r.body)
        self.assertEqual(out["error"], "not_a_snapshot")
        self.assertIn("crea la stanza", out["detail"])


if __name__ == "__main__":
    unittest.main()
