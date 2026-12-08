"""Login UMANO (F2a) — identifica il principal dalla FIRMA, non dal nome.

L'utente fornisce SOLO la propria masterkey (recovery): il browser firma un
token; questo endpoint prova a verificarlo contro i cert di tutti i principal
`type: human` e ritorna quello che combacia (+ display_name/role). Una chiave
che non corrisponde a nessun cert viene rifiutata (401) → niente login con nomi
inventati. Il nome NON viene chiesto: lo deriva il server dal cert.
"""
from __future__ import annotations

import ssl
import hashlib
import json
import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

import yaml
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..colony import pki
from ..config import data_path
from . import admin
from .agents import _principal_from_request

router = APIRouter()
LOG = logging.getLogger("agent-server.api.human_auth")
AGENTS_DIR = data_path("agents")
# Certificate requests from other people are gone (ADR 0002 R15, N10): the
# app is for one person.


def _require_admin(request: Request) -> None:
    if not admin.is_admin(_principal_from_request(request)):
        raise HTTPException(403, "operazione riservata agli admin")


def _human_principals() -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    if not AGENTS_DIR.is_dir():
        return out
    for d in sorted(AGENTS_DIR.iterdir()):
        ay = d / "agent.yaml"
        if not ay.is_file():
            continue
        try:
            meta = yaml.safe_load(ay.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            continue
        if meta.get("type") == "human":
            out.append((d.name, meta))
    return out


class TokenBody(BaseModel):
    token: str


@router.post("/clodia/whoami")
async def whoami(body: TokenBody) -> dict:
    """Identifica l'utente dal token firmato (prova i cert dei principal umani)."""
    reasons = []
    for name, meta in _human_principals():
        try:
            pki.verify_token_against(body.token, name)
        except Exception as e:  # noqa: BLE001 — firma non per questo principal/scaduta
            reasons.append(f"{name}: {e}")
            continue
        LOG.info("login umano: principal '%s' identificato", name)
        return {
            "principal": name,
            "display_name": meta.get("display_name"),
            "role": meta.get("role"),
        }
    LOG.warning("whoami 401 — nessun match. Ragioni: %s", "; ".join(reasons) or "(nessun principal human)")
    raise HTTPException(401, "nessun principal corrisponde a questa chiave (o token scaduto)")
