"""Vue operateur du journal superviseur. Aucune ecriture.

Les restes de tests (fake_service, chemins swarm_tests_) restent sur disque
pour la chaine forensique, mais ils sont omis de la queue operateur.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = ["est_reste_test", "lire_journal_operateur", "lire_journal_recent"]

CLES_DETAIL = (
    "service",
    "depot",
    "note",
    "code",
    "proposal_status",
    "remark_count",
    "last_decision",
)


def est_reste_test(charge: dict[str, Any]) -> bool:
    """Vrai si l'evenement vient d'un scenario de test, pas de l'operateur."""
    if str(charge.get("service") or "") == "fake_service":
        return True
    for cle in ("calibrateur", "path", "note", "depot"):
        texte = str(charge.get(cle) or "").replace("\\", "/")
        if "swarm_tests_" in texte:
            return True
    return False


def _message_evenement(charge: dict[str, Any]) -> str:
    evenement = str(charge.get("event") or "event")
    details = []
    for cle in CLES_DETAIL:
        valeur = charge.get(cle)
        if valeur not in (None, ""):
            details.append(f"{cle}={valeur}")
    if not details:
        return evenement
    return evenement + " " + " ".join(str(item) for item in details)


def lire_journal_operateur(chemin: Path, limite: int = 16) -> dict[str, Any]:
    """Lit la queue operateur et compte les restes de tests omis."""
    vide = {"events": [], "omitted_test_leftovers": 0}
    if not chemin.is_file():
        return vide
    try:
        lignes = chemin.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return vide
    recentes: list[dict[str, Any]] = []
    omis = 0
    for brut in lignes[-400:]:
        ligne = brut.strip()
        if not ligne:
            continue
        try:
            charge = json.loads(ligne)
        except json.JSONDecodeError:
            recentes.append({"ts": "", "message": ligne[:240]})
            continue
        if not isinstance(charge, dict):
            continue
        if est_reste_test(charge):
            omis += 1
            continue
        recentes.append(
            {
                "ts": str(charge.get("ts") or ""),
                "message": _message_evenement(charge)[:240],
            }
        )
    compactes: list[dict[str, Any]] = []
    for item in recentes:
        if compactes and compactes[-1].get("message") == item.get("message"):
            compactes[-1]["repeat"] = int(compactes[-1].get("repeat") or 1) + 1
            compactes[-1]["ts"] = item.get("ts") or compactes[-1].get("ts")
            compactes[-1]["message"] = str(item.get("message") or "")
            continue
        compactes.append(dict(item))
    for item in compactes:
        repetition = int(item.get("repeat") or 1)
        if repetition > 1:
            item["message"] = f"{item.get('message')} x{repetition}"[:240]
    return {
        "events": compactes[-max(1, int(limite)) :],
        "omitted_test_leftovers": omis,
    }


def lire_journal_recent(chemin: Path, limite: int = 16) -> list[dict[str, Any]]:
    """Queue operateur seulement. Compatible avec l'ancien contrat liste."""
    return list(lire_journal_operateur(chemin, limite=limite)["events"])
