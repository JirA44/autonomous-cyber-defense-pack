"""Retour d'experience : signalement de faux positifs et exceptions locales.

Deux sorties :
- ``feedback_audit.jsonl`` : journal append-only des remarques ;
- ``local_exceptions.json`` : liste d'exceptions apprises localement, qui
  permet au systeme de ne pas reproduire l'erreur.

Les exceptions ne sont appliquées qu'a la demande explicite de l'exploitant.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

__all__ = ["DefenseFeedbackSystem"]

CATEGORIES = ("FALSE_POSITIVE", "SYSTEM_CONFLICT", "TUNING_IDEA", "BUG")


class DefenseFeedbackSystem:
    def __init__(self, base_dir: Path | str | None = None) -> None:
        base = Path(base_dir) if base_dir else Path(os.environ.get("SWARM_PACK_STATE_DIR", "."))
        base.mkdir(parents=True, exist_ok=True)
        self.base_dir = base
        self.feedback_log = base / "feedback_audit.jsonl"
        self.exceptions_file = base / "local_exceptions.json"
        if not self.exceptions_file.exists():
            self._ecrire_exceptions(
                {
                    "whitelisted_ips": [],
                    "whitelisted_processes": [],
                    "notes": [],
                }
            )

    def _lire_exceptions(self) -> dict[str, Any]:
        try:
            donnees = json.loads(self.exceptions_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            donnees = {}
        donnees.setdefault("whitelisted_ips", [])
        donnees.setdefault("whitelisted_processes", [])
        donnees.setdefault("notes", [])
        return donnees

    def _ecrire_exceptions(self, donnees: dict[str, Any]) -> None:
        temporaire = self.exceptions_file.with_suffix(".tmp")
        temporaire.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporaire, self.exceptions_file)

    def submit_critique(
        self,
        category: str,
        system_context: str,
        description: str,
        whitelisted_ip: str | None = None,
        whitelisted_process: str | None = None,
    ) -> dict[str, Any]:
        categorie = str(category).upper().strip()
        if categorie not in CATEGORIES:
            categorie = "TUNING_IDEA"
        entree = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "category": categorie,
            "system_context": system_context,
            "description": description,
            "auto_exception_applied": bool(whitelisted_ip or whitelisted_process),
            "recorded_local_exception": bool(whitelisted_ip or whitelisted_process),
            "applies_containment": False,
            "changes_dry_run": False,
            "whitelisted_ip": whitelisted_ip,
            "whitelisted_process": whitelisted_process,
        }
        with open(self.feedback_log, "a", encoding="utf-8") as flux:
            flux.write(json.dumps(entree, ensure_ascii=False) + "\n")

        if whitelisted_ip or whitelisted_process:
            donnees = self._lire_exceptions()
            if whitelisted_ip and whitelisted_ip not in donnees["whitelisted_ips"]:
                donnees["whitelisted_ips"].append(whitelisted_ip)
            if whitelisted_process:
                cle = whitelisted_process.lower()
                if cle not in donnees["whitelisted_processes"]:
                    donnees["whitelisted_processes"].append(cle)
            donnees["notes"].append(
                {
                    "ts": entree["timestamp"],
                    "category": categorie,
                    "system_context": system_context,
                    "description": description,
                }
            )
            self._ecrire_exceptions(donnees)

        print(f"[FEEDBACK ENREGISTRE] ({categorie}) sur {system_context}")
        return entree

    def exceptions(self) -> dict[str, Any]:
        return self._lire_exceptions()

    def est_exception(self, processus: str | None = None, ip: str | None = None) -> bool:
        donnees = self._lire_exceptions()
        if processus and str(processus).lower() in donnees["whitelisted_processes"]:
            return True
        return bool(ip and ip in donnees["whitelisted_ips"])


if __name__ == "__main__":
    systeme = DefenseFeedbackSystem()
    print("=== SYSTEME DE REMARQUES & CORRECTION DE FAUX POSITIFS ===")
    categorie = (
        input("Categorie [FALSE_POSITIVE / SYSTEM_CONFLICT / TUNING_IDEA / BUG] : ").strip()
        or "TUNING_IDEA"
    )
    contexte = input("Systeme concerne : ").strip() or "Unknown"
    description = input("Description : ").strip()
    processus = input("Processus en liste blanche (vide = aucun) : ").strip() or None
    adresse = input("IP en liste blanche (vide = aucune) : ").strip() or None
    systeme.submit_critique(categorie, contexte, description, adresse, processus)
