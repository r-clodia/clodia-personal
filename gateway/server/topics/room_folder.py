"""A room's files are a real folder on the computer (ADR 0002 §6, issue N6).

`RoomFolderStorage` is the local storage rooted at the room's folder: the same
confinement as the topics store (a path, resolved through symlinks, must stay
inside the folder), but the person's own file modes — the folder is theirs,
opened in Finder and by other apps — and hidden entries (`.DS_Store`, a
`.clodia/` subfolder) are not listed.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .local_fs import LocalFsStorage
from .storage import Entry

#: The default parent of room folders (ADR 0002 R8): visible in Finder, apart
#: from `~/.clodia/` (clodia-cli's session).
DEFAULT_PARENT = "Clodia"
_CODE = re.compile(r"[^a-z0-9._-]+")


def code_name(name: str) -> str:
    """A room's name as a folder name: lowercase, `[a-z0-9._-]`."""
    return _CODE.sub("-", str(name).lower()).strip("-.") or "room"


def default_parent(home: str | Path | None = None) -> Path:
    """`~/Clodia`."""
    return Path(home or os.path.expanduser("~")) / DEFAULT_PARENT


def resolve_folder(raw: str) -> Path:
    """The folder a person typed: `~` expanded, absolute, never a system root."""
    p = Path(os.path.expanduser(str(raw).strip())).resolve()
    if not p.is_absolute() or p == Path(p.anchor) or p == Path.home().resolve():
        raise ValueError(f"cartella non ammessa per una stanza: {raw!r}")
    return p


class RoomFolderStorage(LocalFsStorage):
    def __init__(self, root: str | Path):
        super().__init__(root)

    def capability(self):
        cap = super().capability()
        cap.name = "room-folder"
        return cap

    def _set_mode(self, p: Path) -> None:
        """The person's umask, as any file they create: no 0600 here."""
        return None

    def list(self, path: str) -> list[Entry]:
        return [e for e in super().list(path) if not e.name.startswith(".")]
