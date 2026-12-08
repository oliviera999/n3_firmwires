"""Signature HMAC-SHA256 des POST, exactement comme n3_serveur docs/API_RPI.md § 2.1.

Deux mécanismes envoyés ENSEMBLE (recommandation du contrat) :
  - mode 2 « legacy », dans le corps : timestamp + signature = HMAC(ts) ou HMAC(f"{ts}|{post_id}") ;
  - mode 1 « body-signing », en en-têtes : X-Sig-Hmac = HMAC(f"{ts}\\n{nonce}\\n{corps_brut}"),
    calculé sur le corps EXACT envoyé (déjà signé en mode 2).
Pas d'api_key : la clé ne circule jamais.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import urllib.parse


def hmac_hex(secret: str, message: str) -> str:
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def legacy_message(ts: int, post_id: str | None = None) -> str:
    return f"{ts}|{post_id}" if post_id else str(ts)


def body_message(ts: int, nonce: str, body: str) -> str:
    return f"{ts}\n{nonce}\n{body}"


def sign_request(fields: dict[str, str], secret: str, ts: int, nonce_required: bool = False,
                 post_id: str | None = None, header_nonce: str | None = None) -> tuple[str, dict[str, str]]:
    """Renvoie (corps url-encodé exact, en-têtes). `fields` ne doit contenir que les données.

    post_id / header_nonce : injectables pour les tests ; tirés au hasard sinon.
    """
    corps = dict(fields)
    corps["timestamp"] = str(ts)
    if nonce_required:
        corps["post_id"] = post_id or secrets.token_hex(8)
        corps["signature"] = hmac_hex(secret, legacy_message(ts, corps["post_id"]))
    else:
        corps["signature"] = hmac_hex(secret, legacy_message(ts))
    body = urllib.parse.urlencode(corps)
    nonce = header_nonce or secrets.token_hex(8)
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Sig-Timestamp": str(ts),
        "X-Sig-Nonce": nonce,
        "X-Sig-Hmac": hmac_hex(secret, body_message(ts, nonce, body)),
    }
    return body, headers
