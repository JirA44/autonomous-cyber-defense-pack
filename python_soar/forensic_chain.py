"""Journal forensique inalterable : chaine de hachage SHA-256 par ligne.

Chaque entree contient le hachage de l'entree precedente. Modifier, retirer ou
reordonner une ligne rompt la chaine et se detecte immediatement.

Deux precautionspectives importantes :
- le hachage est calcule sur le corps de l'entree SANS son propre champ
  ``entry_hash`` (sinon la verification serait circulaire) ;
- l'ecriture se fait en un seul appel ``write`` d'une ligne complete, ce qui
  evite les entrelacements si deux processus journalisent en meme temps.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

__all__ = ["HASH_VIDE", "MAX_ARCHIVES", "MAX_LEDGER_BYTES", "TamperEvidentLedger"]

HASH_VIDE = "0" * 64
CHAMPS_EXCLUS = ("entry_hash",)
MAX_LEDGER_BYTES = 50 * 1024 * 1024
MAX_ARCHIVES = 10


def _canonique(donnees: dict[str, Any]) -> str:
    return json.dumps(donnees, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _hachage(donnees: dict[str, Any]) -> str:
    corps = {cle: valeur for cle, valeur in donnees.items() if cle not in CHAMPS_EXCLUS}
    return hashlib.sha256(_canonique(corps).encode("utf-8")).hexdigest()


class TamperEvidentLedger:
    def __init__(
        self,
        path: Path | str = "forensic_ledger.jsonl",
        max_bytes: int = MAX_LEDGER_BYTES,
        max_archives: int = MAX_ARCHIVES,
    ) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.max_bytes = int(max_bytes)
        self.max_archives = int(max_archives)
        self.state_path = self.path.with_name(self.path.name + ".chain.json")
        self.archives: list[dict[str, str]] = self._charger_archives()
        self.last_hash = self._recover_last_hash()

    # -- chaine d'archives -------------------------------------------------
    def _charger_archives(self) -> list[dict[str, str]]:
        if not self.state_path.exists():
            return []
        try:
            brut = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        archives = brut.get("archives") if isinstance(brut, dict) else None
        if not isinstance(archives, list):
            return []
        return [dict(item) for item in archives if isinstance(item, dict)]

    def _ancrage(self) -> str:
        """Hash attendu pour la premiere entree de la plus ancienne archive."""
        if not self.archives:
            return HASH_VIDE
        return str(self.archives[0].get("first_prev", HASH_VIDE))

    def _sauver_archives(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        temporaire.write_text(
            json.dumps({"anchor": self._ancrage(), "archives": self.archives}, indent=2),
            encoding="utf-8",
        )
        os.replace(temporaire, self.state_path)

    def _recover_last_hash(self) -> str:
        if self.path.exists():
            try:
                lignes = self.path.read_text(encoding="utf-8").splitlines()
            except OSError:
                lignes = []
            for ligne in reversed(lignes):
                if not ligne.strip():
                    continue
                try:
                    return str(json.loads(ligne).get("entry_hash", HASH_VIDE))
                except json.JSONDecodeError:
                    continue
        if self.archives:
            return str(self.archives[-1].get("last_hash", HASH_VIDE))
        return HASH_VIDE

    def rotate_if_needed(self) -> str | None:
        """Archive le journal actif s'il depasse le plafond.

        Le chainage reste continu : l'archive compressee garde le lien vers
        l'archive precedente, et la premiere entree du fichier actif reprend
        le hash de tete de la derniere archive.
        """
        try:
            taille = self.path.stat().st_size
        except OSError:
            return None
        if taille < self.max_bytes:
            return None

        horodatage = int(time.time())
        suffixe = 0
        archive = self.path.with_name(f"forensic_ledger_{horodatage}.jsonl.gz")
        while archive.exists():
            suffixe += 1
            archive = self.path.with_name(f"forensic_ledger_{horodatage}_{suffixe}.jsonl.gz")
        with open(self.path, "rb") as entree, gzip.open(archive, "wb") as sortie:
            shutil.copyfileobj(entree, sortie)

        premier_prev = HASH_VIDE
        with gzip.open(archive, "rt", encoding="utf-8") as flux:
            for ligne in flux:
                if ligne.strip():
                    try:
                        premier_prev = str(json.loads(ligne).get("prev_hash", HASH_VIDE))
                    except json.JSONDecodeError:
                        break
                    break

        self.archives.append(
            {
                "name": archive.name,
                "first_prev": premier_prev,
                "last_hash": self.last_hash,
            }
        )
        self._sauver_archives()
        self.path.write_text("", encoding="utf-8")
        self._purger_archives()
        return archive.name

    def _purger_archives(self) -> None:
        while len(self.archives) > self.max_archives:
            ancien = self.archives.pop(0)
            chemin = self.path.with_name(str(ancien.get("name", "")))
            with contextlib.suppress(OSError):
                chemin.unlink()
        for chemin in self.path.parent.glob(f"{self.path.stem}_*.jsonl.gz"):
            if chemin.name not in {str(item.get("name")) for item in self.archives}:
                with contextlib.suppress(OSError):
                    chemin.unlink()
        self._sauver_archives()

    def append_event(self, level: int, category: str, details: dict[str, Any]) -> dict[str, Any]:
        self.rotate_if_needed()
        entree: dict[str, Any] = {
            "timestamp": time.time(),
            "level": int(level),
            "category": str(category),
            "details": details,
            "prev_hash": self.last_hash,
        }
        entree["entry_hash"] = _hachage(entree)
        ligne = json.dumps(entree, ensure_ascii=False) + "\n"
        with open(self.path, "a", encoding="utf-8") as flux:
            flux.write(ligne)
            flux.flush()
            os.fsync(flux.fileno())
        self.last_hash = entree["entry_hash"]
        return entree

    def _verifier_lignes(
        self, lignes: list[str], precedent: str
    ) -> tuple[bool, str, int | None]:
        index_global = 0
        for _index, ligne in enumerate(lignes):
            if not ligne.strip():
                continue
            try:
                entree = json.loads(ligne)
            except json.JSONDecodeError:
                return False, precedent, index_global
            if not isinstance(entree, dict):
                return False, precedent, index_global
            stocke = str(entree.get("entry_hash", ""))
            if entree.get("prev_hash") != precedent:
                return False, precedent, index_global
            if _hachage(entree) != stocke:
                return False, precedent, index_global
            precedent = stocke
            index_global += 1
        return True, precedent, None

    def verify_integrity(self) -> bool:
        if not self.path.exists() and not self.archives:
            return True
        precedent = self._ancrage()
        for archive in self.archives:
            chemin = self.path.with_name(str(archive.get("name", "")))
            if not chemin.exists():
                return False
            try:
                with gzip.open(chemin, "rt", encoding="utf-8") as flux:
                    lignes = flux.read().splitlines()
            except (OSError, EOFError):
                return False
            valide, precedent, _ = self._verifier_lignes(lignes, precedent)
            if not valide:
                return False
        try:
            lignes = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return False
        valide, _, _ = self._verifier_lignes(lignes, precedent)
        return valide

    def detect_first_break(self) -> int | None:
        """Retourne l'index (0-based) de la premiere ligne rompue, ou None."""
        if not self.path.exists() and not self.archives:
            return None
        precedent = self._ancrage()
        index_global = 0
        for archive in self.archives:
            chemin = self.path.with_name(str(archive.get("name", "")))
            if not chemin.exists():
                return index_global
            try:
                with gzip.open(chemin, "rt", encoding="utf-8") as flux:
                    lignes = flux.read().splitlines()
            except (OSError, EOFError):
                return index_global
            valide, precedent, rupture = self._verifier_lignes(lignes, precedent)
            if not valide:
                return index_global + (rupture or 0)
            index_global += len([ligne for ligne in lignes if ligne.strip()])
        try:
            lignes = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return index_global
        valide, _, rupture = self._verifier_lignes(lignes, precedent)
        if not valide:
            return index_global + (rupture or 0)
        return None
