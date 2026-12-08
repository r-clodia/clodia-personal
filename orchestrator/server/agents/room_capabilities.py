"""What an agent can do in a room comes from the room (ADR 0002 §4.1, N2).

A room activates whole packs and may switch single skills off. The skills a
turn gets are the skills of the plugins of its active packs, minus the
switched-off ones. Packs are read from `packs/<pack>/pack.yaml` (`plugins:`),
skills from the skill catalogue (`skill_sync`).
"""
from __future__ import annotations

from .pack_state import _packs_dir, _read


def installed_packs() -> list[str]:
    root = _packs_dir()
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir()
                  if p.is_dir() and not p.name.startswith("_") and (p / "pack.yaml").is_file())


def pack_plugins(pack: str) -> list[str]:
    doc = _read(_packs_dir() / pack / "pack.yaml")
    plugins = doc.get("plugins")
    return [str(p) for p in plugins] if isinstance(plugins, list) else []


def pack_skills(pack: str) -> list[str]:
    """`<plugin>/<skill>` for every skill the pack's plugins carry."""
    from . import skill_sync
    out: list[str] = []
    for plugin in pack_plugins(pack):
        for name in skill_sync._pack_skill_names(plugin):
            ref = name if "/" in name else f"{plugin}/{name}"
            if ref not in out:
                out.append(ref)
    return out


def capabilities(packs: list[str] | None, skills_off: list[str] | None) -> list[str]:
    """The skills of a room: its active packs' skills minus the switched-off
    ones. A pack that is not installed contributes nothing."""
    installed = set(installed_packs())
    off = set(skills_off or [])
    out: list[str] = []
    for pack in packs or []:
        if pack not in installed:
            continue
        for ref in pack_skills(pack):
            if ref not in off and ref not in out:
                out.append(ref)
    return out


def of_meta(meta: dict | None) -> list[str]:
    meta = meta or {}
    return capabilities(meta.get("packs"), meta.get("skills_off"))
