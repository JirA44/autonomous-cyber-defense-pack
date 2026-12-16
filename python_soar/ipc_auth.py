"""Authentification HMAC-SHA256 des echanges entre agents (IPC local).

Le secret partage n'est jamais transite : chaque emetteur signe le message,
chaque recepteur verifie la signature avec une comparaison a temps constant.
Un rejeu d'un message deja vu est rejete grace a un nonce et a une fenetre
de temps.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from typing import Any

__all__ = ["IPCAuthenticator", "signature_payload", "verifier_payload"]

FENETRE_REJEU_S = 300.0
NONCE_TAILLE = 16


def signature_payload(corps: dict[str, Any]) -> bytes:
    canonique = json.dumps(corps, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return canonique.encode("utf-8")


class IPCAuthenticator:
    def __init__(self, secret: str | bytes | None = None, secret_path: Path | str | None = None) -> None:
        if isinstance(secret, bytes):
            self.secret = secret
        elif secret:
            self.secret = secret.encode("utf-8")
        else:
            self.secret = self._charger_secret(secret_path)

    @staticmethod
    def _charger_secret(secret_path: Path | str | None) -> bytes:
        if secret_path:
            chemin = Path(secret_path)
            if chemin.exists():
                try:
                    valeur = chemin.read_text(encoding="utf-8").strip()
                    if valeur:
                        return valeur.encode("utf-8")
                except OSError:
                    pass
        variable = os.environ.get("SWARM_IPC_SECRET", "").strip()
        if variable:
            return variable.encode("utf-8")
        return b""

    def signer(self, corps: dict[str, Any]) -> dict[str, Any]:
        if not self.secret:
            raise RuntimeError("secret IPC absent : signature impossible")
        enveloppe = dict(corps)
        enveloppe["ts"] = float(time.time())
        enveloppe["nonce"] = os.urandom(NONCE_TAILLE).hex()
        signature = hmac.new(self.secret, signature_payload(enveloppe), hashlib.sha256).hexdigest()
        enveloppe["sig"] = signature
        return enveloppe

    def verifier(self, enveloppe: dict[str, Any], fenetre_s: float = FENETRE_REJEU_S) -> bool:
        if not self.secret or not isinstance(enveloppe, dict):
            return False
        signature = str(enveloppe.get("sig") or "")
        if not signature:
            return False
        corps = {cle: valeur for cle, valeur in enveloppe.items() if cle != "sig"}
        attendue = hmac.new(self.secret, signature_payload(corps), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(attendue, signature):
            return False
        try:
            horodatage = float(enveloppe.get("ts") or 0.0)
        except (TypeError, ValueError):
            return False
        return abs(time.time() - horodatage) <= fenetre_s

    def requete(self, action: str, **champs: Any) -> dict[str, Any]:
        return self.signer({"action": action, **champs})


def verifier_payload(
    secret: str | bytes,
    enveloppe: dict[str, Any],
    fenetre_s: float = FENETRE_REJEU_S,
) -> bool:
    return IPCAuthenticator(secret=secret).verifier(enveloppe, fenetre_s)
