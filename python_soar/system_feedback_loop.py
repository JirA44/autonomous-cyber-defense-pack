"""Local user-system feedback loop: collect, persist, propose.

This module stays on the host. It never uploads telemetry, never flips
``dry_run``, and never applies containment, WAN cut, remediation, or
``--enforce``. Adaptation proposals are advisory.

Deux sorties locales dans le repertoire d'etat du pack :
- ``system_profile.json`` : profil minimal non secret ;
- ``adaptation_proposal.json`` : proposition consultative ;
- ``proposal_operator_notes.jsonl`` : notes locales d'acceptation ou de rejet.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

__all__ = [
    "LocalFeedbackLoop",
    "collect_system_profile",
    "prochaine_action_sure",
    "snapshot_feedback_loop",
]

PROFILE_FILE = "system_profile.json"
PROPOSAL_FILE = "adaptation_proposal.json"
OPERATOR_NOTES_FILE = "proposal_operator_notes.jsonl"
MAX_REMARKS = 200
MAX_CONTEXT = 200
MAX_DESCRIPTION = 2000
MAX_OPERATOR_NOTE = 500
STALE_AFTER = timedelta(hours=24)
DECISIONS_OPERATEUR = ("accept", "dismiss")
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
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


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


def _parse_iso(valeur: Any) -> datetime | None:
    texte = str(valeur or "").strip()
    if not texte:
        return None
    try:
        instant = datetime.fromisoformat(texte.replace("Z", "+00:00"))
    except ValueError:
        return None
    if instant.tzinfo is None:
        return instant.replace(tzinfo=timezone.utc)
    return instant.astimezone(timezone.utc)


def _horodatage_remarque(remarque: dict[str, Any] | None) -> datetime | None:
    if not remarque:
        return None
    brut = remarque.get("timestamp")
    if isinstance(brut, (int, float)):
        try:
            return datetime.fromtimestamp(float(brut), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    return _parse_iso(brut)


def _identite_source_proposition(
    persistee: dict[str, Any] | None,
) -> tuple[bool, int | None, Any]:
    """Lit l'identite des remarques deja incluses dans la proposition persistee."""
    if not isinstance(persistee, dict) or "source_remark_count" not in persistee:
        return False, None, None
    compte = persistee.get("source_remark_count")
    if not isinstance(compte, int):
        return False, None, None
    return True, compte, persistee.get("source_latest_remark_timestamp")


def _lire_proposition_persistee(chemin: Path) -> dict[str, Any] | None:
    if not chemin.is_file():
        return None
    try:
        charge = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return charge if isinstance(charge, dict) else None


def _lire_notes_operateur(chemin: Path) -> list[dict[str, Any]]:
    if not chemin.is_file():
        return []
    notes: list[dict[str, Any]] = []
    try:
        lignes = chemin.read_text(encoding="utf-8").splitlines()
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
        if isinstance(charge, dict):
            notes.append(charge)
    return notes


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
    notes_fr: list[str] = [
        (
            f"Profil d'hote observe : {profile.get('os', 'unknown')} "
            f"{profile.get('os_release', '')}".strip()
            + f", machine_label={profile.get('machine_label', '')}."
        ),
        "Garder le mode observation jusqu'a relecture humaine de cette proposition.",
    ]
    candidats: list[dict[str, str]] = []
    vus_candidats: set[tuple[str, str]] = set()
    idees: list[str] = []
    idees_fr: list[str] = []
    for remarque in remarks:
        categorie = str(remarque.get("category") or "")
        contexte = str(remarque.get("system_context") or "")
        description = str(remarque.get("description") or "")
        if categorie == "FALSE_POSITIVE":
            notes.append(
                f"False positive reported on {contexte or 'unspecified context'}: {description}"
            )
            notes_fr.append(
                f"Faux positif signale sur {contexte or 'contexte non precise'} : {description}"
            )
        elif categorie == "SYSTEM_CONFLICT":
            notes.append(
                f"Local software conflict on {contexte or 'unspecified context'}: {description}"
            )
            notes_fr.append(
                f"Conflit logiciel local sur {contexte or 'contexte non precise'} : {description}"
            )
        elif categorie == "BUG":
            notes.append(f"Functional defect reported: {description}")
            notes_fr.append(f"Defaut fonctionnel signale : {description}")
        elif categorie == "TUNING_IDEA" and description:
            idees.append(description)
            idees_fr.append(description)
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
                        "reason_fr": "remarque operateur de faux positif",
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
                        "reason_fr": "remarque operateur de faux positif",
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
                    "reason_fr": "exception locale deja enregistree ; toujours consultative ici",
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
                    "reason_fr": "exception locale deja enregistree ; toujours consultative ici",
                }
            )
    if not remarks:
        notes.append("No operator remark is stored yet. The proposal stays observational.")
        notes_fr.append(
            "Aucune remarque operateur n'est encore stockee. La proposition reste observationnelle."
        )
        idees.append("Submit a local remark on the tracking console to seed adaptation.")
        idees_fr.append(
            "Deposer une remarque locale sur la console de suivi pour amorcer l'adaptation."
        )
    if profile.get("software_contexts"):
        contextes = ", ".join(str(item) for item in profile["software_contexts"][:8])
        idees.append(
            "Review thresholds against the local software contexts already reported: "
            + contextes
            + "."
        )
        idees_fr.append(
            "Relire les seuils au regard des contextes logiciels locaux deja signales : "
            + contextes
            + "."
        )
    idees.append(
        "Do not treat this proposal as production tuning. Threshold approval stays human."
    )
    idees_fr.append(
        "Ne pas traiter cette proposition comme un reglage de production. "
        "L'approbation des seuils reste humaine."
    )
    return {
        "generated_at": _utc_now(),
        "source_remark_count": len(remarks),
        "source_latest_remark_timestamp": (remarks[-1].get("timestamp") if remarks else None),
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
        "observation_notes_fr": notes_fr[:24],
        "exception_candidates": candidats[:32],
        "tuning_ideas": idees[:16],
        "tuning_ideas_fr": idees_fr[:16],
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


def _decision_couvre_remarques(
    note: dict[str, Any] | None,
    remarks: list[dict[str, Any]],
) -> bool:
    """Vrai si la derniere note locale couvre encore les remarques courantes."""
    if not isinstance(note, dict) or not remarks:
        return False
    if "source_remark_count" in note:
        compte = note.get("source_remark_count")
        if not isinstance(compte, int):
            return False
        derniere = remarks[-1].get("timestamp")
        return compte == len(remarks) and note.get("source_latest_remark_timestamp") == derniere
    horodatage_note = _parse_iso(note.get("timestamp"))
    horodatage_remarque = _horodatage_remarque(remarks[-1])
    if horodatage_note is None or horodatage_remarque is None:
        return False
    return horodatage_note >= horodatage_remarque


def prochaine_action_sure(
    *,
    proposal_status: str,
    dry_run: bool = True,
    last_decision: dict[str, Any] | None = None,
    decision_covers_current: bool = False,
) -> dict[str, Any]:
    """Prochaine action operateur sure. N'applique rien et ne change pas dry_run."""
    if not dry_run:
        anglais = (
            "Return to observation. Active mode stays a human decision "
            "and is not started from this console."
        )
        francais = (
            "Revenir a l'observation. Le mode actif reste une decision humaine "
            "et n'est pas demarre depuis cette console."
        )
    elif proposal_status == "empty":
        anglais = (
            "Submit a local remark on the tracking console, then keep observation. "
            "Saving a remark does not apply containment."
        )
        francais = (
            "Deposer une remarque locale sur la console de suivi, puis garder "
            "l'observation. Enregistrer une remarque n'applique pas le confinement."
        )
    elif proposal_status == "stale":
        anglais = (
            "Refresh the persisted proposal with python pack_cli.py refresh, "
            "or start observation with python autopilot.py. Do not use --enforce. "
            "Accept or dismiss stays blocked until the proposal is current."
        )
        francais = (
            "Rafraichir la proposition persistee avec python pack_cli.py refresh, "
            "ou demarrer l'observation avec python autopilot.py. Ne pas utiliser --enforce. "
            "Accepter ou rejeter reste bloque tant que la proposition n'est pas a jour."
        )
    elif decision_covers_current and isinstance(last_decision, dict):
        choix = str(last_decision.get("decision") or "review")
        anglais = (
            f"Keep observation. A local {choix} note already covers the current remarks. "
            "Do not use --enforce. Submit a new remark only if host behavior changed."
        )
        francais = (
            f"Garder l'observation. Une note locale {choix} couvre deja les remarques "
            "courantes. Ne pas utiliser --enforce. Deposer une nouvelle remarque seulement "
            "si le comportement de l'hote a change."
        )
    else:
        anglais = (
            "Review the bilingual proposal, then accept or dismiss it as a local note. "
            "Threshold approval stays human."
        )
        francais = (
            "Relire la proposition bilingue, puis l'accepter ou la rejeter comme note locale. "
            "L'approbation des seuils reste humaine."
        )
    return {
        "language_order": ["en", "fr"],
        "en": anglais,
        "fr": francais,
        "dry_run_required": True,
        "changes_dry_run": False,
        "applies_containment": False,
        "enables_enforce": False,
        "human_approval_required": True,
    }


def evaluer_revue_operateur(
    *,
    remarks: list[dict[str, Any]],
    proposal: dict[str, Any],
    persisted: dict[str, Any] | None,
    notes_operateur: list[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Statut lisible : vide, perime ou courant. N'applique aucune politique."""
    maintenant = now or datetime.now(timezone.utc)
    vide = len(remarks) == 0
    raisons: list[str] = []
    raisons_fr: list[str] = []
    persistee = persisted if isinstance(persisted, dict) else None
    genere_persiste = _parse_iso((persistee or {}).get("generated_at"))
    derniere = remarks[-1] if remarks else None
    horodatage_remarque = _horodatage_remarque(derniere)
    identite_connue, compte_source, derniere_source = _identite_source_proposition(persistee)
    identite_a_jour = (
        identite_connue
        and compte_source == len(remarks)
        and derniere_source == (derniere.get("timestamp") if derniere else None)
    )
    if remarks and persistee is None:
        raisons.append("persisted proposal is missing while local remarks exist")
        raisons_fr.append("proposition persistee absente alors que des remarques locales existent")
    if remarks and persisted is not None and genere_persiste is None:
        raisons.append("persisted proposal has no readable timestamp")
        raisons_fr.append("proposition persistee sans horodatage lisible")
    if genere_persiste is not None and maintenant - genere_persiste > STALE_AFTER:
        raisons.append("persisted proposal is older than 24 hours")
        raisons_fr.append("proposition persistee plus vieille que 24 heures")
    if remarks and persistee is not None and identite_connue and not identite_a_jour:
        raisons.append("local remarks changed since the persisted proposal")
        raisons_fr.append("des remarques locales ont change depuis la proposition persistee")
    elif (
        not identite_a_jour
        and genere_persiste is not None
        and horodatage_remarque is not None
        and horodatage_remarque > genere_persiste
    ):
        raisons.append("a local remark is newer than the persisted proposal")
        raisons_fr.append("une remarque locale est plus recente que la proposition persistee")
    perime = bool(raisons) and not vide
    if vide:
        statut = "empty"
        statut_en = (
            "Empty proposal: no operator remark is stored yet. "
            "The live view stays observational."
        )
        statut_fr = (
            "Proposition vide : aucune remarque operateur n'est encore stockee. "
            "La vue courante reste observationnelle."
        )
    elif perime:
        statut = "stale"
        statut_en = "Stale proposal: " + "; ".join(raisons) + "."
        statut_fr = "Proposition perimee : " + " ; ".join(raisons_fr) + "."
    else:
        statut = "current"
        statut_en = "Current advisory proposal. Human review stays required."
        statut_fr = "Proposition consultative a jour. La relecture humaine reste obligatoire."
    derniere_note = notes_operateur[-1] if notes_operateur else None
    couvre = _decision_couvre_remarques(derniere_note, remarks)
    candidats_lisibles_en = [
        f"{item.get('kind', 'item')}: {item.get('value', '')} ({item.get('reason', '')})"
        for item in (proposal.get("exception_candidates") or [])
    ]
    candidats_lisibles_fr = [
        (
            f"{item.get('kind', 'item')} : {item.get('value', '')} "
            f"({item.get('reason_fr') or item.get('reason', '')})"
        )
        for item in (proposal.get("exception_candidates") or [])
    ]
    return {
        "proposal_status": statut,
        "empty": vide,
        "stale": perime,
        "stale_reasons": raisons,
        "stale_reasons_fr": raisons_fr,
        "status_en": statut_en,
        "status_fr": statut_fr,
        "persisted_generated_at": (persistee or {}).get("generated_at"),
        "live_generated_at": proposal.get("generated_at"),
        "last_decision": derniere_note,
        "decision_covers_current_remarks": couvre,
        "review_allowed": statut == "current",
        "accept_applies_containment": False,
        "dismiss_applies_containment": False,
        "changes_dry_run": False,
        "human_approval_required": True,
        "next_safe_action": prochaine_action_sure(
            proposal_status=statut,
            dry_run=bool(proposal.get("dry_run_observed", True)),
            last_decision=derniere_note,
            decision_covers_current=couvre,
        ),
        "readable": {
            "language_order": ["en", "fr"],
            "en": {
                "heading": "Latest advisory proposal",
                "status": statut_en,
                "observation_notes": list(proposal.get("observation_notes") or []),
                "exception_candidates": candidats_lisibles_en,
                "tuning_ideas": list(proposal.get("tuning_ideas") or []),
                "disclaimer": proposal.get("disclaimer_en"),
                "review_help": (
                    "Accept or dismiss records a local note only. "
                    "It does not change dry_run, thresholds, or containment."
                ),
            },
            "fr": {
                "heading": "Derniere proposition consultative",
                "status": statut_fr,
                "observation_notes": list(proposal.get("observation_notes_fr") or []),
                "exception_candidates": candidats_lisibles_fr,
                "tuning_ideas": list(
                    proposal.get("tuning_ideas_fr") or proposal.get("tuning_ideas") or []
                ),
                "disclaimer": proposal.get("disclaimer_fr"),
                "review_help": (
                    "Accepter ou rejeter enregistre seulement une note locale. "
                    "Cela ne change ni dry_run, ni les seuils, ni le confinement."
                ),
            },
        },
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
        self.operator_notes_path = self.base_dir / OPERATOR_NOTES_FILE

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
        persistee = proposal if write else _lire_proposition_persistee(self.proposal_path)
        notes_operateur = _lire_notes_operateur(self.operator_notes_path)
        revue = evaluer_revue_operateur(
            remarks=remarks,
            proposal=proposal,
            persisted=persistee,
            notes_operateur=notes_operateur,
        )
        resume = _resume(remarks, exceptions, profile, proposal)
        resume["proposal_status"] = revue["proposal_status"]
        resume["empty"] = revue["empty"]
        resume["stale"] = revue["stale"]
        resume["next_safe_action"] = revue["next_safe_action"]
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
            "operator_notes_path": str(self.operator_notes_path),
            "feedback_log": str(self.feedback_log),
            "exceptions_path": str(self.exceptions_file),
            "summary": resume,
            "proposal": proposal,
            "operator_review": revue,
            "refreshed_at": _utc_now(),
            "persisted": bool(write or self.proposal_path.is_file()),
        }

    def refresh(self) -> dict[str, Any]:
        """Persiste le profil et la proposition. Ne change pas dry_run."""
        return self.snapshot(write=True)

    def record_operator_decision(self, decision: str, note: str = "") -> dict[str, Any]:
        """Enregistre acceptation ou rejet comme note locale. N'applique rien."""
        choix = str(decision or "").strip().lower()
        if choix not in DECISIONS_OPERATEUR:
            raise ValueError("operator decision refused")
        instantane = self.snapshot(write=False)
        revue = instantane.get("operator_review") or {}
        statut = str(revue.get("proposal_status") or "empty")
        if statut != "current":
            raise ValueError("operator decision refused: proposal is not current")
        remarques = _lire_remarques(self.feedback_log)
        derniere = remarques[-1] if remarques else None
        entree = {
            "timestamp": _utc_now(),
            "decision": choix,
            "note": _texte_sans_secret(note, MAX_OPERATOR_NOTE),
            "proposal_generated_at": (instantane.get("proposal") or {}).get("generated_at"),
            "proposal_status": statut,
            "source_remark_count": len(remarques),
            "source_latest_remark_timestamp": (derniere.get("timestamp") if derniere else None),
            "advisory": True,
            "local_only": True,
            "applies_containment": False,
            "changes_dry_run": False,
            "applies_exceptions": False,
            "enables_enforce": False,
            "human_approval_required": True,
        }
        self.base_dir.mkdir(parents=True, exist_ok=True)
        with self.operator_notes_path.open("a", encoding="utf-8") as flux:
            flux.write(json.dumps(entree, ensure_ascii=False) + "\n")
        return self.snapshot(write=False)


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
