"""Endurance sous siege continu (24x7) : memoire bornee, quarantaine exponentielle,
délestage du honeypot.

Trois contraintes traitées :
1. Les tables en memoire (quarantaines actives, historique d'infractions) sont
   plafonnees : les entrees les plus anciennes sont evincees en O(1).
2. La quarantaine n'est plus une duree fixe : 3 min, puis 30 min, puis 24 h
   pour les recidivistes, ce qui casse les attaques par vagues.
3. Sous forte charge du honeypot, la decision passe en rejet noyau silencieux
   (``KERNEL_DROP``) : aucun flux n'atteint la pile Python.
"""

from __future__ import annotations

import json
import os
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

__all__ = [
    "MODE_HONEYPOT",
    "MODE_KERNEL_DROP",
    "QUARANTINE_TIERS_SECONDS",
    "ContinuousSiegeEnduranceGuard",
    "LongTermSignatureVault",
]

QUARANTINE_TIERS_SECONDS = (180, 1800, 86400)
MODE_HONEYPOT = "HONEYPOT_DIVERT"
MODE_KERNEL_DROP = "KERNEL_DROP"

SIGNATURE_TTL_SECONDS = 180 * 86400
SIGNATURE_VAULT_FILE = Path(
    os.environ.get("SWARM_SIGNATURE_VAULT", "D:/Temp/mammouth/autodefs/pack/permanent_signatures.json")
)
SIGNATURES_NEURONALES_GENERIQUES = ("t13d1500_chrome", "t13d1510_chrome", "t13d1516_chrome")


class ContinuousSiegeEnduranceGuard:
    def __init__(
        self,
        max_entries: int = 65536,
        honeypot_max_conns: int = 500,
        kernel_drop_on_repeat: bool = True,
    ) -> None:
        self.max_entries = max(1, int(max_entries))
        self.honeypot_max_conns = max(1, int(honeypot_max_conns))
        self.kernel_drop_on_repeat = bool(kernel_drop_on_repeat)
        self.active_quarantines: OrderedDict[str, float] = OrderedDict()
        self.offense_history: OrderedDict[str, int] = OrderedDict()

    def _evict_if_full(self, store: OrderedDict) -> None:
        while len(store) >= self.max_entries:
            store.popitem(last=False)

    def register_quarantine(self, ip: str, active_honeypot_conns: int = 0) -> dict[str, Any]:
        maintenant = time.time()

        infractions = self.offense_history.get(ip, 0) + 1
        if ip in self.offense_history:
            self.offense_history.move_to_end(ip)
        else:
            self._evict_if_full(self.offense_history)
        self.offense_history[ip] = infractions

        palier = min(infractions - 1, len(QUARANTINE_TIERS_SECONDS) - 1)
        ttl = QUARANTINE_TIERS_SECONDS[palier]

        if ip in self.active_quarantines:
            self.active_quarantines.move_to_end(ip)
        else:
            self._evict_if_full(self.active_quarantines)
        self.active_quarantines[ip] = maintenant + ttl

        saturation = int(active_honeypot_conns) >= self.honeypot_max_conns
        recidive = infractions >= 2 and self.kernel_drop_on_repeat
        mode = MODE_KERNEL_DROP if (saturation or recidive) else MODE_HONEYPOT

        return {
            "ip": ip,
            "offense_count": infractions,
            "ttl_seconds": ttl,
            "tier": palier + 1,
            "mode": mode,
            "honeypot_saturated": saturation,
        }

    def pop_expired_quarantines(self) -> list[str]:
        """Retourne les IPs dont la quarantaine est expiree et les retire."""
        maintenant = time.time()
        expirees = [ip for ip, fin in self.active_quarantines.items() if maintenant >= fin]
        for ip in expirees:
            del self.active_quarantines[ip]
        return expirees

    def stats(self) -> dict[str, Any]:
        return {
            "quarantines_actives": len(self.active_quarantines),
            "historique_infractions": len(self.offense_history),
            "plafond_entrees": self.max_entries,
            "plafond_honeypot": self.honeypot_max_conns,
            "memoire_estimee_mo": round(
                (len(self.active_quarantines) + len(self.offense_history)) * 96 / (1024 * 1024), 2
            ),
        }


class LongTermSignatureVault:
    """Memoire longue de la signature technique de l'outil d'attaque.

    L'adresse IP est oubliee au plus tard apres 24 h (elle peut etre
    reattribuee a un utilisateur legitime). L'empreinte de l'outil (JA4
    TLS/QUIC ou hash de parcours C3) est, elle, conservee 180 jours : un
    attaquant qui revient des mois plus tard depuis une autre IP est
    reconnu des son premier paquet.
    """

    def __init__(
        self,
        chemin: Path | str = SIGNATURE_VAULT_FILE,
        ttl_seconds: int = SIGNATURE_TTL_SECONDS,
    ) -> None:
        self.path = Path(chemin)
        self.ttl_seconds = int(ttl_seconds)
        self.signatures: dict[str, float] = {}
        self._charger()

    def _charger(self) -> None:
        if not self.path.exists():
            return
        try:
            brut = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(brut, dict):
            return
        maintenant = time.time()
        self.signatures = {
            str(sig): float(exp)
            for sig, exp in brut.items()
            if isinstance(exp, (int, float)) and float(exp) > maintenant
        }

    def _sauver(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.path.with_suffix(self.path.suffix + ".tmp")
        temporaire.write_text(
            json.dumps(self.signatures, indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(temporaire, self.path)

    def ban_attacker_signature(self, signature: str) -> bool:
        """Memorise l'empreinte d'un outil d'attaque. Retourne False si refusee."""
        cle = str(signature or "").strip()
        if not cle:
            return False
        if cle.startswith(SIGNATURES_NEURONALES_GENERIQUES):
            return False
        self.signatures[cle] = time.time() + self.ttl_seconds
        self._sauver()
        return True

    def is_known_attacker_tool(self, signature: str) -> bool:
        expiration = self.signatures.get(str(signature or "").strip(), 0.0)
        return time.time() < expiration

    def purger_expires(self) -> int:
        maintenant = time.time()
        expires = [sig for sig, exp in self.signatures.items() if exp <= maintenant]
        for sig in expires:
            del self.signatures[sig]
        if expires:
            self._sauver()
        return len(expires)
