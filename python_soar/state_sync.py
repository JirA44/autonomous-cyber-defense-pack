"""Ecriture atomique de l'etat d'execution partage entre les boucliers.

L'etat est ecrit dans un fichier temporaire du meme repertoire puis renomme :
sur Windows comme sur POSIX, ``os.replace`` est atomique, donc un lecteur
concurrent voit soit l'ancien etat, soit le nouveau, jamais un fichier
tronque. L'ecriture est protegee par un verrou de fichier pour eviter que
deux processus ne s'ecrasent mutuellement.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

__all__ = ["StateSync", "etat_par_defaut"]

SCHEMA_VERSION = 1


def etat_par_defaut() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "level": 0,
        "updated_at": time.time(),
        "t3_blocked": 0,
        "nat_spared": 0,
        "events": [],
        "processes": {},
        "dry_run": True,
    }


class StateSync:
    """Etat partage : lecture, ecriture atomique et fusion de champs."""

    def __init__(self, path: Path | str, dry_run: bool = True) -> None:
        self.path = Path(path)
        self.dry_run = dry_run
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _verrou(self):
        fichier_verrou = self.path.with_suffix(self.path.suffix + ".lock")
        handle = open(fichier_verrou, "a+", encoding="utf-8")
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except (OSError, ImportError):
            pass
        return handle

    def _deverrou(self, handle) -> None:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except (OSError, ImportError):
            pass
        finally:
            handle.close()

    def load(self) -> dict[str, Any]:
        try:
            donnees = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return etat_par_defaut()
        if not isinstance(donnees, dict):
            return etat_par_defaut()
        base = etat_par_defaut()
        base.update(donnees)
        base["schema_version"] = SCHEMA_VERSION
        return base

    def save(self, etat: dict[str, Any]) -> Path:
        etat = dict(etat)
        etat["schema_version"] = SCHEMA_VERSION
        etat["updated_at"] = time.time()
        etat["dry_run"] = self.dry_run
        handle = self._verrou()
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=str(self.path.parent),
                prefix=self.path.name + ".",
                suffix=".tmp",
                delete=False,
            ) as temporaire:
                json.dump(etat, temporaire, ensure_ascii=False, indent=2, default=str)
                temporaire.flush()
                os.fsync(temporaire.fileno())
                chemin_temporaire = temporaire.name
            os.replace(chemin_temporaire, self.path)
        finally:
            self._deverrou(handle)
        return self.path

    def merge(self, champs: dict[str, Any]) -> dict[str, Any]:
        etat = self.load()
        etat.update(champs)
        self.save(etat)
        return etat

    def push_event(self, message: str, **champs: Any) -> dict[str, Any]:
        etat = self.load()
        evenements = list(etat.get("events") or [])
        evenements.append({"ts": time.time(), "message": message, **champs})
        etat["events"] = evenements[-200:]
        self.save(etat)
        return etat
