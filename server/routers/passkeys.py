"""Passkey (WebAuthn) registration, sign-in and management."""

from __future__ import annotations

import datetime
import json
import secrets
import time
from typing import Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import InvalidAuthenticationResponse, InvalidRegistrationResponse
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from ..db import models
from . import api

router = APIRouter(prefix="/api/passkeys")

_CHALLENGE_TTL_SECONDS = 300
_MAX_PENDING_CHALLENGES = 1000
# challenge id -> (challenge, purpose, user id or None, expires at).
# In-process: fine because Observer runs exactly one worker (AGENTS.md).
_challenges: dict[str, tuple[bytes, str, Optional[int], float]] = {}


def _new_challenge(purpose: str, user_id: Optional[int]) -> tuple[str, bytes]:
    now = time.monotonic()
    for key in [k for k, v in _challenges.items() if v[3] < now]:
        del _challenges[key]
    # Login options are public: cap the store so a flood can't grow memory.
    while len(_challenges) >= _MAX_PENDING_CHALLENGES:
        del _challenges[next(iter(_challenges))]
    challenge_id = secrets.token_urlsafe(16)
    challenge = secrets.token_bytes(32)
    _challenges[challenge_id] = (challenge, purpose, user_id, now + _CHALLENGE_TTL_SECONDS)
    return challenge_id, challenge


def _take_challenge(challenge_id: str, purpose: str, user_id: Optional[int]) -> bytes:
    """Single use: the entry is removed whether or not it matches."""
    entry = _challenges.pop(challenge_id or "", None)
    if (
        entry is None
        or entry[1] != purpose
        or entry[2] != user_id
        or entry[3] < time.monotonic()
    ):
        raise HTTPException(status_code=400, detail="passkeyChallengeExpired")
    return entry[0]


async def _relying_party(request: Request, session: AsyncSession) -> tuple[str, list[str]]:
    """(rp_id, accepted origins). The configured base URL wins; without one,
    use the host the browser reached us on."""
    res = await session.execute(
        select(models.Setting).where(models.Setting.key == "primaryBaseURL")
    )
    setting = res.scalar_one_or_none()
    base = setting.value if setting else None
    try:
        base = json.loads(base) if base else None
    except (TypeError, ValueError):
        pass
    if base:
        parts = urlsplit(base)
        return parts.hostname, [f"{parts.scheme}://{parts.netloc}"]
    host = request.headers.get("host", "")
    hostname = urlsplit(f"//{host}").hostname or ""
    # A TLS-terminating proxy without trusted proxy headers makes the request
    # look like http; the browser still reports https.
    return hostname, [f"https://{host}", f"http://{host}"]


class RegisterOptionsRequest(BaseModel):
    current_password: str = Field(..., alias="currentPassword")


class RegisterRequest(BaseModel):
    challenge_id: str = Field(..., alias="challengeId")
    credential: dict
    name: str = Field(..., min_length=1, max_length=255)


class LoginRequest(BaseModel):
    challenge_id: str = Field(..., alias="challengeId")
    credential: dict


@router.get("")
async def list_passkeys(
    user: models.User = Depends(api.get_current_user),
    session: AsyncSession = Depends(api.get_session),
):
    res = await session.execute(
        select(models.Passkey)
        .where(models.Passkey.user_id == user.id)
        .order_by(models.Passkey.created_at)
    )
    return [
        {
            "id": p.id,
            "name": p.name,
            "created_at": p.created_at.isoformat() + "Z",
            "last_used_at": p.last_used_at.isoformat() + "Z" if p.last_used_at else None,
        }
        for p in res.scalars().all()
    ]


@router.post("/register/options")
async def register_options(
    req: RegisterOptionsRequest,
    request: Request,
    user: models.User = Depends(api.get_current_user),
    session: AsyncSession = Depends(api.get_session),
):
    key = api._login_key(api._client_ip(request), user.username)
    api._check_login_rate(key)
    if not api.pwd_context.verify(req.current_password, user.password):
        api._record_login_failure(key)
        raise HTTPException(status_code=403, detail="invalidCurrentPassword")

    rp_id, _ = await _relying_party(request, session)
    res = await session.execute(
        select(models.Passkey.credential_id).where(models.Passkey.user_id == user.id)
    )
    challenge_id, challenge = _new_challenge("register", user.id)
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name="Observer",
        user_name=user.username,
        user_id=str(user.id).encode(),
        challenge=challenge,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(cid))
            for cid in res.scalars().all()
        ],
    )
    return {"challengeId": challenge_id, "options": json.loads(options_to_json(options))}


@router.post("/register")
async def register(
    req: RegisterRequest,
    request: Request,
    user: models.User = Depends(api.get_current_user),
    session: AsyncSession = Depends(api.get_session),
):
    challenge = _take_challenge(req.challenge_id, "register", user.id)
    rp_id, origins = await _relying_party(request, session)
    try:
        verified = verify_registration_response(
            credential=req.credential,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origins,
            require_user_verification=True,
        )
    except (InvalidRegistrationResponse, ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail="passkeyInvalid") from exc

    passkey = models.Passkey(
        user_id=user.id,
        credential_id=bytes_to_base64url(verified.credential_id),
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        name=req.name.strip(),
    )
    session.add(passkey)
    try:
        await session.commit()
    except api.IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=400, detail="passkeyAlreadyRegistered") from exc
    return {"ok": True, "id": passkey.id}


@router.delete("/{passkey_id}")
async def delete_passkey(
    passkey_id: int,
    user: models.User = Depends(api.get_current_user),
    session: AsyncSession = Depends(api.get_session),
):
    res = await session.execute(
        delete(models.Passkey).where(
            models.Passkey.id == passkey_id, models.Passkey.user_id == user.id
        )
    )
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="passkeyNotFound")
    await session.commit()
    return {"ok": True}


@router.post("/login/options")
async def login_options(request: Request, session: AsyncSession = Depends(api.get_session)):
    rp_id, _ = await _relying_party(request, session)
    challenge_id, challenge = _new_challenge("login", None)
    # No allow list: the browser offers the user's discoverable passkeys.
    options = generate_authentication_options(
        rp_id=rp_id,
        challenge=challenge,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return {"challengeId": challenge_id, "options": json.loads(options_to_json(options))}


@router.post("/login")
async def login(
    req: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(api.get_session),
):
    key = api._login_key(api._client_ip(request), "passkey")
    api._check_login_rate(key)
    challenge = _take_challenge(req.challenge_id, "login", None)

    res = await session.execute(
        select(models.Passkey).where(
            models.Passkey.credential_id == str(req.credential.get("rawId") or req.credential.get("id") or "")
        )
    )
    passkey = res.scalar_one_or_none()
    user = await session.get(models.User, passkey.user_id) if passkey else None
    if passkey is None or user is None or not user.active:
        api._record_login_failure(key)
        raise HTTPException(status_code=401, detail="passkeyInvalid")

    rp_id, origins = await _relying_party(request, session)
    try:
        verified = verify_authentication_response(
            credential=req.credential,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origins,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except (InvalidAuthenticationResponse, ValueError, KeyError) as exc:
        api._record_login_failure(key)
        raise HTTPException(status_code=401, detail="passkeyInvalid") from exc

    passkey.sign_count = verified.new_sign_count
    passkey.last_used_at = datetime.datetime.utcnow()
    await session.commit()
    api._clear_login_failures(key)
    # User verification (PIN or biometric) makes the passkey a second factor
    # on its own, so TOTP is not asked for here.
    return {"token": api.generate_token(user), "username": user.username}
