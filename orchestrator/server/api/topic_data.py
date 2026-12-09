"""Topic-scoped data, the webui's door (clodia-platform#590).

The gateway holds the catalog, the imports and the decision (clodia-tools
`data_catalog`, `topic_data`, `data_migration`). Here: WHO may ask.

- `GET  /clodia/data-catalog`: any person; a non-admin sees the resources
  they may import.
- `POST /clodia/data-catalog`: admins (update tier/importers, retire, sync).
  The legacy seed mode, its switch and its migration are gone (#669): scope
  imports are the only data access.
- `POST /clodia/channels/{tier}/{name}/data`: the topic's owner, a PERSON
  (import, remove, grant). The gateway re-checks importer, clearance, tier.
- `GET|POST /clodia/channels/{tier}/{name}/tools` (#609): the room's toolbox —
  read by its participants, changed by its owner (or an admin), a person.
- (`/clodia/dm-tools` was removed with the DMs, ADR 0002 R14, N10) — read
  by any person, changed by an admin.

The person is forwarded as `by` with role and clearance: the gateway trusts
those fields only on the agent-server's signed door.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, HTTPException, Request

from . import admin, topics_client

LOG = logging.getLogger("agent-server.topic_data")
router = APIRouter()

_ADMIN_ACTIONS = {"update", "retire", "sync"}


def _person(request: Request) -> str:
    from .topics import _principal_from_request
    who = _principal_from_request(request)
    if not who:
        raise HTTPException(401, "autenticazione richiesta")
    if not admin.is_human(who):
        raise HTTPException(403, "i dati di un topic li governa una persona, non un agente")
    return who


def _actor(who: str) -> dict:
    from .topics import _principal_clearance
    return {"by": who, "by_admin": bool(admin.is_admin(who)),
            "by_clearance": _principal_clearance(who)}


def _tools_changed(scope: str | None) -> None:
    """Live sessions reopen their client on their next turn, so the CLI reads
    the tools again (#543): `None` = every room."""
    from ..sdk_runtime.session import bump_tools_epoch
    bump_tools_epoch(scope)


def _gw(e: topics_client.TopicsClientError) -> HTTPException:
    if getattr(e, "is_client_error", False):
        return HTTPException(e.status, e.detail)
    return HTTPException(502, str(e)[:200])


@router.get("/clodia/data-catalog")
async def get_catalog(request: Request) -> dict:
    who = _person(request)
    try:
        out = await asyncio.to_thread(topics_client.data_catalog)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    if not admin.is_admin(who):
        # What they may import, without the topics that import it (topic names
        # of rooms they may not be in).
        out["entries"] = [{k: v for k, v in e.items() if k not in ("importing_topics", "topic")}
                          for e in out.get("entries") or []
                          if who in (e.get("importers") or [])]
    return out


@router.post("/clodia/data-catalog")
async def post_catalog(request: Request) -> dict:
    who = _person(request)
    if not admin.is_admin(who):
        raise HTTPException(403, "il catalogo dei dati lo amministra un admin")
    body = await request.json()
    if (body or {}).get("action") not in _ADMIN_ACTIONS:
        raise HTTPException(400, "azione sconosciuta")
    try:
        return await asyncio.to_thread(topics_client.data_catalog, {**body, **_actor(who)})
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.post("/clodia/channels/{tier}/{name}/data")
async def channel_data(tier: str, name: str, request: Request) -> dict:
    from .channels import _require_scope_owner
    topic = await topics_client.async_open_topic(tier, name)
    if not topic:
        raise HTTPException(404, "canale non trovato")
    who = _person(request)
    if not admin.is_admin(who):
        # The owner, or a platform admin (a topic owned by an agent has no
        # person to own it otherwise; the gateway admits admins too).
        who = _require_scope_owner(request, topic.get("meta", {}))
    if not admin.is_human(who):
        raise HTTPException(403, "i dati di un topic li governa una persona, non un agente")
    body = await request.json()
    if (body or {}).get("action") not in ("import", "remove", "grant"):
        raise HTTPException(400, "azione: import | remove | grant")
    try:
        return await asyncio.to_thread(topics_client.topic_data_action, tier, name,
                                       {**body, **_actor(who)})
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.get("/clodia/channels/{tier}/{name}/index")
async def channel_index_status(tier: str, name: str, request: Request) -> dict:
    """The room's RAG toggle and its job (#648): `{on, job: {state, done,
    total, …}}`. Any person of the room reads it; the webui polls it while a
    job runs."""
    await _room_person(request, tier, name, owner=False)
    try:
        return await asyncio.to_thread(topics_client.topic_index_status, tier, name)
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.post("/clodia/channels/{tier}/{name}/index")
async def channel_index(tier: str, name: str, request: Request) -> dict:
    """The room's RAG toggle (#648; #599 before): the owner (or an admin), a
    person. On: every file of the room (Drive included) is indexed now, and the
    chat from now on. Off: everything of the room leaves the RAG. Answers at
    once; the job runs in the gateway (see the GET)."""
    from .channels import _require_scope_owner
    topic = await topics_client.async_open_topic(tier, name)
    if not topic:
        raise HTTPException(404, "canale non trovato")
    who = _person(request)
    if not admin.is_admin(who):
        who = _require_scope_owner(request, topic.get("meta", {}))
    if not admin.is_human(who):
        raise HTTPException(403, "l'indice di un topic lo governa una persona, non un agente")
    body = await request.json()
    enabled = (body or {}).get("enabled")
    if not isinstance(enabled, bool):
        raise HTTPException(400, "enabled: true | false")
    try:
        return await asyncio.to_thread(topics_client.topic_index_action, tier, name,
                                       {"action": "enable" if enabled else "disable",
                                        **_actor(who)})
    except topics_client.TopicsClientError as e:
        raise _gw(e)


async def _room_person(request: Request, tier: str, name: str, *, owner: bool) -> str:
    """A person of the room: its owner (or an admin) to change, a participant
    to read. Agents never pass: the toolbox is a wall of the room."""
    from .channels import _require_member, _require_scope_owner
    # Who asks, before the topic is opened: an anonymous caller must not learn
    # whether a topic exists (401 vs 404).
    who = _person(request)
    topic = await topics_client.async_open_topic(tier, name)
    if not topic:
        raise HTTPException(404, "canale non trovato")
    if admin.is_admin(who):
        return who
    meta = topic.get("meta", {})
    return _require_scope_owner(request, meta) if owner else _require_member(request, meta)


@router.get("/clodia/channels/{tier}/{name}/rules")
async def channel_rules(tier: str, name: str, request: Request) -> dict:
    """The room's explicit rules (#693), those a gate wrote included: who,
    which verb, which target, which effect, from where. Any person of the room
    reads them; removing is the owner's (or an admin's)."""
    await _room_person(request, tier, name, owner=False)
    try:
        return {"rules": await asyncio.to_thread(topics_client.authz_rules, f"{tier}/{name}")}
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.delete("/clodia/channels/{tier}/{name}/rules/{rule_id}")
async def channel_rule_remove(tier: str, name: str, rule_id: str, request: Request) -> dict:
    who = await _room_person(request, tier, name, owner=True)
    try:
        removed = await asyncio.to_thread(topics_client.authz_rule_remove,
                                          f"{tier}/{name}", rule_id, who)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    if not removed:
        raise HTTPException(404, "regola non trovata")
    _tools_changed(f"{tier}/{name}")
    return {"removed": True}


@router.get("/clodia/authz/rules")
async def global_rules(request: Request) -> dict:
    """The global rules (`authz.json`, #693): an admin's."""
    who = _person(request)
    if not admin.is_admin(who):
        raise HTTPException(403, "le regole globali le vede e le toglie un admin")
    try:
        return {"rules": await asyncio.to_thread(topics_client.authz_rules, None)}
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.delete("/clodia/authz/rules/{rule_id}")
async def global_rule_remove(rule_id: str, request: Request) -> dict:
    who = _person(request)
    if not admin.is_admin(who):
        raise HTTPException(403, "le regole globali le vede e le toglie un admin")
    try:
        removed = await asyncio.to_thread(topics_client.authz_rule_remove, None, rule_id, who)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    if not removed:
        raise HTTPException(404, "regola non trovata")
    _tools_changed(None)
    return {"removed": True}


#: The actions of the room's tools (#609), and the MCP form of #620: whole
#: MCPs, their resource rows and per-method overrides (#779). No per-agent exceptions (owner, 26 Oct). The
#: gateway validates every argument; this list only keeps unknown actions off
#: its door.
_ROOM_TOOL_ACTIONS = ("enable", "disable", "enable_mcp", "disable_mcp",
                      "set_resource", "unset_resource", "set_verb", "mailbox_send")


@router.get("/clodia/channels/{tier}/{name}/tools")
async def get_channel_tools(tier: str, name: str, request: Request) -> dict:
    await _room_person(request, tier, name, owner=False)
    try:
        return await asyncio.to_thread(topics_client.topic_tools, tier, name)
    except topics_client.TopicsClientError as e:
        raise _gw(e)


@router.post("/clodia/channels/{tier}/{name}/tools")
async def post_channel_tools(tier: str, name: str, request: Request) -> dict:
    who = await _room_person(request, tier, name, owner=True)
    body = await request.json()
    if (body or {}).get("action") not in _ROOM_TOOL_ACTIONS:
        raise HTTPException(400, "azione: " + " | ".join(_ROOM_TOOL_ACTIONS))
    try:
        out = await asyncio.to_thread(topics_client.topic_tools, tier, name,
                                      {**body, **_actor(who)})
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    _tools_changed(f"{tier}/{name}")
    return out


# ── Packs active in a room (ADR 0002 §4.1, N2) ──────────────────────────────
@router.get("/clodia/channels/{tier}/{name}/packs")
async def get_room_packs(tier: str, name: str, request: Request) -> dict:
    """`{packs, skills_off, available: [{pack, skills}]}`: what the room has
    active and every installed pack it could activate, with its skills."""
    await _room_person(request, tier, name, owner=False)
    from ..agents import room_capabilities as rc
    try:
        cur = await asyncio.to_thread(topics_client.room_packs, tier, name)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    available = await asyncio.to_thread(
        lambda: [{"pack": p, "skills": rc.pack_skills(p)} for p in rc.installed_packs()])
    return {**cur, "available": available}


@router.post("/clodia/channels/{tier}/{name}/packs")
async def post_room_packs(tier: str, name: str, request: Request) -> dict:
    """`{action: activate|deactivate|skill_off|skill_on, pack?, skill?}`, owner
    only. The room's live sessions pick the new skills at their next turn."""
    who = await _room_person(request, tier, name, owner=True)
    from ..agents import room_capabilities as rc
    body = (await request.json()) or {}
    action = str(body.get("action") or "")
    if action == "activate" and body.get("pack") not in rc.installed_packs():
        raise HTTPException(400, f"pack non installato: {body.get('pack')!r}")
    try:
        out = await asyncio.to_thread(topics_client.room_packs, tier, name,
                                      {**body, **_actor(who)})
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    if out.get("changed"):
        _tools_changed(f"{tier}/{name}")
    return out


# ── The room's provider (ADR 0002 §5, N4) ───────────────────────────────────
_SEALS = ("SEAL-0", "SEAL-1", "SEAL-2", "SEAL-3", "SEAL-4")


@router.get("/clodia/channels/{tier}/{name}/provider")
async def get_room_provider(tier: str, name: str, request: Request) -> dict:
    """`{pinned, effective, fallback, eligible: [...]}` for this room: the
    pinned provider, the one turns run on now, and those whose SEAL covers it."""
    await _room_person(request, tier, name, owner=False)
    from ..sdk_runtime.session import pinned_provider_usable, agent_effective_provider_for_tier
    from ..agents.sizes import DEFAULT_ORCHESTRATOR
    from .providers import connected_provider_ids, provider_meets_tier
    try:
        topic = await asyncio.to_thread(topics_client.open_topic, tier, name)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    meta = (topic or {}).get("meta") or {}
    room_tier = meta.get("tier") or tier
    pinned = meta.get("provider") or None

    def compute():
        usable = bool(pinned) and pinned_provider_usable(DEFAULT_ORCHESTRATOR, pinned, room_tier)
        effective = pinned if usable else agent_effective_provider_for_tier(DEFAULT_ORCHESTRATOR, room_tier)
        eligible = sorted(p for p in connected_provider_ids() if provider_meets_tier(p, room_tier))
        return {"pinned": pinned, "effective": effective, "fallback": bool(pinned) and not usable,
                "tier": room_tier, "eligible": eligible}
    return await asyncio.to_thread(compute)


@router.post("/clodia/channels/{tier}/{name}/provider")
async def post_room_provider(tier: str, name: str, request: Request) -> dict:
    """`{provider: id | null}`, owner only: pin the room's provider, which must
    cover the room's SEAL, or go back to the automatic choice."""
    who = await _room_person(request, tier, name, owner=True)
    from .providers import provider_meets_tier
    body = (await request.json()) or {}
    provider = str(body.get("provider") or "").strip() or None
    if provider is not None:
        try:
            topic = await asyncio.to_thread(topics_client.open_topic, tier, name)
        except topics_client.TopicsClientError as e:
            raise _gw(e)
        room_tier = ((topic or {}).get("meta") or {}).get("tier") or tier
        if not provider_meets_tier(provider, room_tier):
            raise HTTPException(400, f"{provider} non copre il SEAL della stanza ({room_tier})")
    try:
        out = await asyncio.to_thread(topics_client.set_room_provider, tier, name, provider, who)
    except topics_client.TopicsClientError as e:
        raise _gw(e)
    return out
