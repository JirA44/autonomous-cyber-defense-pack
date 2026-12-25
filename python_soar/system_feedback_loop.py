"""Local user-system feedback loop: collect, persist, propose.

This module stays on the host. It never uploads telemetry, never flips
``dry_run``, and never applies containment, WAN cut, remediation, or
``--enforce``. Adaptation proposals are advisory.

Deux sorties locales dans le repertoire d'etat du pack :
- ``system_profile.json`` : profil minimal non secret ;
- ``adaptation_proposal.json`` : proposition consultative.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

__all__ = [
    "LocalFeedbackLoop",
    "collect_system_profile",
    "snapshot_feedback_loop",
]

PROFILE_FILE = "system_profile.json"
PROPOSAL_FILE = "adaptation_proposal.json"
MAX_REMARKS = 200
MAX_CONTEXT = 200
MAX_DESCRIPTION = 2000
_SECRET_MARKERS = (
    "token",
    "secret",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "authorization",
    "bearer ",
    "private_key",
    "ipc_secret",
)


def repertoire_etat_defaut() -> Path:
    """Repertoire d'etat : variable d'env, sinon D: sous Windows, sinon /tmp."""
    surcharge = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if surcharge:
        return Path(surcharge)
    if os.name == "nt":
        return Path(r"D:\Temp\mammouth\autodefs\pack")
    return Path("/tmp/mammouth-pack")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _empreinte_hote() -> str:
    """Hash court du hostname : identifiant local non secret."""
    try:
        brut = socket.gethostname() or "unknown-host"
    except OSError:
        brut = "unknown-host"
    return hashlib.sha256(brut.encode("utf-8", errors="replace")).hexdigest()[:16]


def _texte_sans_secret(valeur: Any, limite: int) -> str:
    texte = str(valeur or "").strip()[:limite]
    minuscule = texte.lower()
    if any(marqueur in minuscule for marqueur in _SECRET_MARKERS):
        return "[redacted-local-note]"
    return texte


def _ecrire_json_atomique(chemin: Path, charge: dict[str, Any]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(chemin.suffix + ".tmp")
    temporaire.write_text(json.dumps(charge, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporaire, chemin)


def _exceptions_locales(chemin: Path) -> dict[str, Any]:
    """Lit les exceptions sans creer de fichier : --check-only reste hors ecriture."""
    donnees: dict[str, Any] = {
        "whitelisted_ips": [],
        "whitelisted_processes": [],
        "notes": [],
    }
    if not chemin.is_file():
        return donnees
    try:
        charge = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return donnees
    if not isinstance(charge, dict):
        return donnees
    donnees["whitelisted_ips"] = list(charge.get("whitelisted_ips") or [])
    donnees["whitelisted_processes"] = list(charge.get("whitelisted_processes") or [])
    donnees["notes"] = list(charge.get("notes") or [])
    return donnees


_PROFIL_STATIQUE: dict[str, str] = {}


def _profil_statique() -> dict[str, str]:
    """Cache OS et label machine : le premier appel Windows peut etre lent."""
    if not _PROFIL_STATIQUE:
        _PROFIL_STATIQUE.update(
            {
                "os": platform.system() or "unknown",
                "os_release": platform.release() or "",
                "python_version": platform.python_version(),
                "machine_label": _empreinte_hote(),
            }
        )
    return dict(_PROFIL_STATIQUE)


def collect_system_profile(remarks: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Profil minimal : OS, hash d'hote, contextes logiciels deja fournis."""
    contextes: list[str] = []
    vus: set[str] = set()
    for remarque in remarks or []:
        contexte = _texte_sans_secret(remarque.get("system_context"), MAX_CONTEXT)
        if not contexte or contexte in vus:
            continue
        vus.add(contexte)
        contextes.append(contexte)
    profil = _profil_statique()
    return {
        "collected_at": _utc_now(),
        "os": profil["os"],
        "os_release": profil["os_release"],
        "python_version": profil["python_version"],
        "machine_label": profil["machine_label"],
        "software_contexts": contextes,
        "secrets_collected": False,
        "raw_user_files_collected": False,
        "hostname_plaintext": False,
    }


def _lire_remarques(journal: Path) -> list[dict[str, Any]]:
    if not journal.is_file():
        return []
    remarques: list[dict[str, Any]] = []
    try:
        lignes = journal.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for ligne_brute in lignes[-MAX_REMARKS:]:
        ligne = ligne_brute.strip()
        if not ligne:
            continue
        try:
            charge = json.loads(ligne)
        except json.JSONDecodeError:
            continue
        if not isinstance(charge, dict):
            continue
        remarques.append(
            {
                "timestamp": charge.get("timestamp"),
                "category": str(charge.get("category") or "TUNING_IDEA")[:32],
                "system_context": _texte_sans_secret(charge.get("system_context"), MAX_CONTEXT),
                "description": _texte_sans_secret(charge.get("description"), MAX_DESCRIPTION),
                "whitelisted_process": _texte_sans_secret(charge.get("whitelisted_process"), 120)
                or None,
                "whitelisted_ip": _texte_sans_secret(charge.get("whitelisted_ip"), 64) or None,
            }
        )
    return remarques


def _compter_categories(remarques: list[dict[str, Any]]) -> dict[str, int]:
    comptes = {
        "FALSE_POSITIVE": 0,
        "SYSTEM_CONFLICT": 0,
        "TUNING_IDEA": 0,
        "BUG": 0,
    }
    for remarque in remarques:
        categorie = str(remarque.get("category") or "")
        if categorie in comptes:
            comptes[categorie] += 1
    return comptes


def build_adaptation_proposal(
    *,
    remarks: list[dict[str, Any]],
    exceptions: dict[str, Any],
    profile: dict[str, Any],
    dry_run: bool,
) -> dict[str, Any]:
    """Construit une proposition consultative. N'ecrit aucune politique."""
    notes: list[str] = [
        (
            f"Observed host profile: {profile.get('os', 'unknown')} "
            f"{profile.get('os_release', '')}".strip()
            + f", machine_label={profile.get('machine_label', '')}."
        ),
        "Keep observation mode until a human reviews this proposal.",
    ]
    candidats: list[dict[str, str]] = []
    vus_candidats: set[tuple[str, str]] = set()
    idees: list[str] = []
    for remarque in remarks:
        categorie = str(remarque.get("category") or "")
        contexte = str(remarque.get("system_context") or "")
        description = str(remarque.get("description") or "")
        if categorie == "FALSE_POSITIVE":
            notes.append(
                f"False positive reported on {contexte or 'unspecified context'}: {description}"
            )
        elif categorie == "SYSTEM_CONFLICT":
            notes.append(
                f"Local software conflict on {contexte or 'unspecified context'}: {description}"
            )
        elif categorie == "BUG":
            notes.append(f"Functional defect reported: {description}")
        elif categorie == "TUNING_IDEA" and description:
            idees.append(description)
        processus = remarque.get("whitelisted_process")
        adresse = remarque.get("whitelisted_ip")
        if processus:
            cle = ("process", str(processus).lower())
            if cle not in vus_candidats:
                vus_candidats.add(cle)
                candidats.append(
                    {
                        "kind": "process",
                        "value": str(processus).lower(),
                        "reason": "operator false-positive remark",
                    }
                )
        if adresse:
            cle = ("ip", str(adresse))
            if cle not in vus_candidats:
                vus_candidats.add(cle)
                candidats.append(
                    {
                        "kind": "ip",
                        "value": str(adresse),
                        "reason": "operator false-positive remark",
                    }
                )
    for processus in exceptions.get("whitelisted_processes") or []:
        cle = ("process", str(processus).lower())
        if cle not in vus_candidats:
            vus_candidats.add(cle)
            candidats.append(
                {
                    "kind": "process",
                    "value": str(processus).lower(),
                    "reason": "already recorded local exception; still advisory here",
                }
            )
    for adresse in exceptions.get("whitelisted_ips") or []:
        cle = ("ip", str(adresse))
        if cle not in vus_candidats:
            vus_candidats.add(cle)
            candidats.append(
                {
                    "kind": "ip",
                    "value": str(adresse),
                    "reason": "already recorded local exception; still advisory here",
                }
            )
    if not remarks:
        notes.append("No operator remark is stored yet. The proposal stays observational.")
        idees.append("Submit a local remark on the tracking console to seed adaptation.")
    if profile.get("software_contexts"):
        idees.append(
            "Review thresholds against the local software contexts already reported: "
            + ", ".join(str(item) for item in profile["software_contexts"][:8])
            + "."
        )
    idees.append(
        "Do not treat this proposal as production tuning. Threshold approval stays human."
    )
    return {
        "generated_at": _utc_now(),
        "advisory": True,
        "local_only": True,
        "telemetry_upload": False,
        "applies_containment": False,
        "changes_dry_run": False,
        "enables_enforce": False,
        "enables_wan_cut": False,
        "enables_remediation": False,
        "human_approval_required": True,
        "production_tuning": False,
        "dry_run_observed": bool(dry_run),
        "observation_notes": notes[:24],
        "exception_candidates": candidats[:32],
        "tuning_ideas": idees[:16],
        "disclaimer_en": (
            "These proposals are advisory. They do not change containment thresholds, "
            "do not activate protection, and are not production tuning."
        ),
        "disclaimer_fr": (
            "Ces propositions sont consultatives. Elles ne changent pas les seuils de "
            "confinement, n'activent pas la protection, et ne sont pas un reglage de "
            "production."
        ),
    }


def _resume(
    remarks: list[dict[str, Any]],
    exceptions: dict[str, Any],
    profile: dict[str, Any],
    proposal: dict[str, Any],
) -> dict[str, Any]:
    derniere = remarks[-1] if remarks else None
    return {
        "remark_count": len(remarks),
        "categories": _compter_categories(remarks),
        "latest_remark": derniere,
        "exception_process_count": len(exceptions.get("whitelisted_processes") or []),
        "exception_ip_count": len(exceptions.get("whitelisted_ips") or []),
        "profile": {
            "os": profile.get("os"),
            "os_release": profile.get("os_release"),
            "machine_label": profile.get("machine_label"),
            "software_contexts": profile.get("software_contexts") or [],
        },
        "proposal_generated_at": proposal.get("generated_at"),
        "advisory": True,
        "local_only": True,
    }


class LocalFeedbackLoop:
    """Boucle locale : collecte, persistance, proposition consultative."""

    def __init__(self, base_dir: Path | str | None = None, *, dry_run: bool = True) -> None:
        self.base_dir = Path(base_dir) if base_dir else repertoire_etat_defaut()
        self.dry_run = bool(dry_run)
        self.feedback_log = self.base_dir / "feedback_audit.jsonl"
        self.exceptions_file = self.base_dir / "local_exceptions.json"
        self.profile_path = self.base_dir / PROFILE_FILE
        self.proposal_path = self.base_dir / PROPOSAL_FILE

    def snapshot(self, *, write: bool = False) -> dict[str, Any]:
        """Lit le feedback local et produit un resume. N'active jamais la protection."""
        remarks = _lire_remarques(self.feedback_log)
        exceptions = _exceptions_locales(self.exceptions_file)
        profile = collect_system_profile(remarks)
        proposal = build_adaptation_proposal(
            remarks=remarks,
            exceptions=exceptions,
            profile=profile,
            dry_run=self.dry_run,
        )
        if write:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            _ecrire_json_atomique(self.profile_path, profile)
            _ecrire_json_atomique(self.proposal_path, proposal)
        return {
            "enabled": True,
            "local_only": True,
            "telemetry_upload": False,
            "siem_telemetry_enabled": False,
            "advisory": True,
            "applies_containment": False,
            "changes_dry_run": False,
            "enables_enforce": False,
            "continuous_refresh": True,
            "auto_apply_enforcement": False,
            "human_approval_required": True,
            "production_tuning": False,
            "state_dir": str(self.base_dir),
            "profile_path": str(self.profile_path),
            "proposal_path": str(self.proposal_path),
            "feedback_log": str(self.feedback_log),
            "exceptions_path": str(self.exceptions_file),
            "summary": _resume(remarks, exceptions, profile, proposal),
            "proposal": proposal,
            "refreshed_at": _utc_now(),
            "persisted": bool(write or self.proposal_path.is_file()),
        }

    def refresh(self) -> dict[str, Any]:
        """Persiste le profil et la proposition. Ne change pas dry_run."""
        return self.snapshot(write=True)


def snapshot_feedback_loop(
    base_dir: Path | str | None = None,
    *,
    dry_run: bool = True,
    write: bool = False,
) -> dict[str, Any]:
    """Point d'entree partage par --check-only, la console et le superviseur."""
    boucle = LocalFeedbackLoop(base_dir, dry_run=dry_run)
    return boucle.snapshot(write=write)


if __name__ == "__main__":
    instantane = snapshot_feedback_loop(write=True)
    print(json.dumps(instantane, ensure_ascii=False, indent=2))
