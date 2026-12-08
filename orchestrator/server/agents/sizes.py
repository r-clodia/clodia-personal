"""The three agents of the room-centric model (ADR 0002 §3, issue N1).

No seeds: **clodia** (large), **ophelia** (medium) and **elia** (small) are built
in. In a room they have the same skills, rules, tools and data — all the
room's — and differ only by the model, taken from the mapping of the room's
provider. A provider without a size uses the nearest one, larger first
(ADR 0002 §13.3); `agents/model-mapping.json` in the orchestrator's state
overrides any entry.
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from clodia_common import paths as _paths

LOG = logging.getLogger("agent-server.agents.sizes")

#: name → size, largest first.
AGENTS: dict[str, str] = {"clodia": "large", "ophelia": "medium", "elia": "small"}
SIZES = ("large", "medium", "small")
DISPLAY = {"clodia": "Clodia", "ophelia": "Ophelia", "elia": "Elia"}
COLORS = {"clodia": "#ff6b3d", "ophelia": "#7c5cff", "elia": "#2bb3a3"}
#: The room's orchestrator when the room names none (ADR 0002 R3).
DEFAULT_ORCHESTRATOR = "ophelia"

_CLAUDE = {"large": "claude-opus-5-5", "medium": "claude-sonnet-5", "small": "claude-haiku-4-5"}
#: provider id → size → model. Only the sizes a provider really serves are
#: listed; the rest fall back to the nearest one (`model_for`).
DEFAULT_MAPPING: dict[str, dict[str, str]] = {
    "anthropic-api": dict(_CLAUDE),
    "claude-pro-max": dict(_CLAUDE),
    "claude-team": dict(_CLAUDE),
    "aws-region-eu": dict(_CLAUDE),
    "openai-api": {"large": "gpt-6-astra"},
    "codex": {"large": "gpt-6-astra"},
    "scaleway": {"large": "glm-5.2"},
}

_BUILTIN_PROMPTS = Path(__file__).with_name("builtin")


def is_size_agent(name: str | None) -> bool:
    return (name or "") in AGENTS


def _override_file() -> Path:
    return _paths.orch_state() / "model-mapping.json"


def mapping() -> dict[str, dict[str, str]]:
    """The effective mapping: defaults, then the owner's overrides."""
    out = {p: dict(v) for p, v in DEFAULT_MAPPING.items()}
    try:
        raw = json.loads(_override_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = {}
    except (OSError, ValueError) as e:
        LOG.warning("model-mapping.json illeggibile (%s): uso i default", e)
        raw = {}
    for provider, sizes in (raw.items() if isinstance(raw, dict) else []):
        if not isinstance(sizes, dict):
            continue
        row = out.setdefault(str(provider), {})
        for size, model in sizes.items():
            if size in SIZES and isinstance(model, str) and model.strip():
                row[size] = model.strip()
            elif size in SIZES and model in (None, ""):
                row.pop(size, None)
    return out


def set_override(provider: str, size: str, model: str | None) -> dict:
    """Write one override (`model=None` restores the default)."""
    if size not in SIZES:
        raise ValueError(f"size: {', '.join(SIZES)}")
    f = _override_file()
    try:
        raw = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    row = raw.setdefault(provider, {})
    if model:
        row[size] = model
    else:
        row.pop(size, None)
        if not row:
            raw.pop(provider, None)
    _paths.make_private(f.parent)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(f)
    return mapping()


def _nearest(size: str) -> list[str]:
    """`size` first, then the others: larger before smaller at equal distance."""
    i = SIZES.index(size)
    return sorted(SIZES, key=lambda s: (abs(SIZES.index(s) - i), SIZES.index(s)))


def model_for(agent: str, provider: str | None) -> tuple[str | None, str | None]:
    """`(model, size it really is)` for `agent` on `provider`. `(None, None)`
    when the provider has no model at all (e.g. a generic endpoint the owner
    has not mapped)."""
    size = AGENTS.get(agent)
    row = mapping().get(provider or "", {})
    if not size or not row:
        return None, None
    for s in _nearest(size):
        if row.get(s):
            return row[s], s
    return None, None


def table() -> list[dict]:
    """The AGENTS page's table: per provider, each agent's model and whether
    it stands in for a missing size."""
    out = []
    for provider in sorted(mapping()):
        row = {"provider": provider, "agents": {}}
        for agent, size in AGENTS.items():
            model, real = model_for(agent, provider)
            row["agents"][agent] = {"model": model, "size": size,
                                    "stand_in": bool(model and real != size)}
        out.append(row)
    return out


def _agent_dir(name: str) -> Path:
    """`<data>/agents/builtin/<name>/` with the current prompt: the session and
    the AGENTS page read `agent_dir`, never the bundle directly."""
    d = _paths.orch_state() / "builtin" / name
    _paths.make_private(d)
    shutil.copyfile(_BUILTIN_PROMPTS / f"{name}.md", d / "system-prompt.md")
    return d


def builtin_specs() -> list:
    from .models import AgentSpec
    m = mapping()
    providers = sorted(m)
    specs = []
    for name, size in AGENTS.items():
        per_provider = {}
        for p in providers:
            model, _real = model_for(name, p)
            if model:
                per_provider[p] = model
        default = per_provider.get("claude-team") or next(iter(per_provider.values()), None)
        spec = AgentSpec.model_validate({
            "name": name,
            "display_name": DISPLAY[name],
            "description": f"Agente {size} ({DISPLAY[name]}): lavora con le capacità della stanza.",
            "type": "bot",
            "model": default,
            "providers": [p for p in providers if p in per_provider],
            "provider_models": per_provider,
            "avatar_color": COLORS[name],
            "system_prompt": "system-prompt.md",
            "capabilities": [],
        })
        spec.agent_dir = str(_agent_dir(name))
        specs.append(spec)
    return specs
