"""Passeelle de confiance binaire + reaction aux alertes antivirus.

Anti-Self-DoS : un binaire signe par un editeur de confiance n'est pas traite
comme une cible de confinement automatique. La verification de signature est
mise en cache (chemin -> resultat) pour eviter de lancer PowerShell a chaque
cycle.

Reaction antivirus : la lecture du journal Windows Defender (Event ID 1116) est
basee sur un estampille de temps, ce qui evite de rejouer une alerte ancienne au
demarrage. Le meme mecanisme existe pour ClamAV via son fichier de journal.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

__all__ = ["TRUSTED_PUBLISHERS", "BinaryTrustAndAVGuard"]

IS_WINDOWS = os.name == "nt"

TRUSTED_PUBLISHERS = {
    "Microsoft Corporation",
    "Microsoft Windows",
    "Google LLC",
    "Mozilla Corporation",
    "Apple Inc.",
    "Valve Corp.",
    "Docker Inc",
    "The Postgres Project",
}

DEFAUT_CLAMAV = Path("/var/log/clamav/clamav.log")


class BinaryTrustAndAVGuard:
    def __init__(self, clamav_log: Path | str | None = None) -> None:
        self._signature_cache: dict[str, bool] = {}
        self.last_defender_alert_ts: float = 0.0
        self.last_clamav_alert_ts: float = 0.0
        self.clamav_log = Path(clamav_log) if clamav_log else DEFAUT_CLAMAV

    def is_trusted_binary(self, exe_path: str | None) -> bool:
        if not exe_path or not os.path.exists(exe_path):
            return False
        cle = str(exe_path).lower()
        if cle in self._signature_cache:
            return self._signature_cache[cle]
        fiable = False
        if IS_WINDOWS:
            chemin = str(exe_path).replace("'", "''")
            commande = (
                f"$sig = Get-AuthenticodeSignature -FilePath '{chemin}'; "
                "if ($sig.Status -eq 'Valid' -and $sig.SignerCertificate) "
                "{ $sig.SignerCertificate.Subject }"
            )
            try:
                resultat = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", commande],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                sujet = (resultat.stdout or "").strip()
                fiable = any(edition in sujet for edition in TRUSTED_PUBLISHERS)
            except (OSError, subprocess.SubprocessError):
                fiable = False
        else:
            for commande in (["dpkg", "-S", str(exe_path)], ["rpm", "-qf", str(exe_path)]):
                try:
                    resultat = subprocess.run(
                        commande,
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                except (OSError, subprocess.SubprocessError):
                    continue
                if resultat.returncode == 0:
                    fiable = True
                    break
        self._signature_cache[cle] = fiable
        return fiable

    def poll_antivirus_alerts(self) -> list[dict[str, Any]]:
        """Retourne les nouvelles alertes antivirus detectees depuis le dernier appel."""
        alertes: list[dict[str, Any]] = []
        if IS_WINDOWS:
            alerte = self._poll_defender()
            if alerte:
                alertes.append(alerte)
        else:
            alerte = self._poll_clamav()
            if alerte:
                alertes.append(alerte)
        return alertes

    def _poll_defender(self) -> dict[str, Any] | None:
        commande = (
            "Get-WinEvent -FilterHashtable "
            "@{LogName='Microsoft-Windows-Windows Defender/Operational'; Id=1116} "
            "-MaxEvents 1 -ErrorAction SilentlyContinue | "
            "Select-Object TimeCreated,Id,Message | ConvertTo-Json -Compress"
        )
        try:
            resultat = subprocess.run(
                ["powershell", "-NoProfile", "-Command", commande],
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        sortie = (resultat.stdout or "").strip()
        if not sortie:
            return None
        try:
            evenement = json.loads(sortie)
        except json.JSONDecodeError:
            return None
        if not isinstance(evenement, dict):
            return None
        try:
            horodatage = float(evenement.get("TimeCreated"))
        except (TypeError, ValueError):
            return None
        if horodatage <= self.last_defender_alert_ts:
            return None
        self.last_defender_alert_ts = horodatage
        return {
            "source": "windows_defender",
            "event_id": evenement.get("Id"),
            "ts": horodatage,
            "detail": str(evenement.get("Message") or "")[:500],
        }

    def _poll_clamav(self) -> dict[str, Any] | None:
        if not self.clamav_log.exists():
            return None
        try:
            contenu = self.clamav_log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        lignes = contenu.splitlines()
        if not lignes:
            return None
        motif = re.compile(r"FOUND", re.IGNORECASE)
        for ligne in reversed(lignes):
            if not motif.search(ligne):
                continue
            try:
                horodatage = self._horodatage_clamav(ligne)
            except ValueError:
                continue
            if horodatage <= self.last_clamav_alert_ts:
                return None
            self.last_clamav_alert_ts = horodatage
            return {"source": "clamav", "ts": horodatage, "detail": ligne[:500]}
        return None

    @staticmethod
    def _horodatage_clamav(ligne: str) -> float:
        entete = ligne.split(":", 1)[0].strip()
        formats = ("%a %b %d %H:%M:%S %Y", "%Y-%m-%d %H:%M:%S")
        for format_ in formats:
            try:
                return time.mktime(time.strptime(entete, format_))
            except ValueError:
                continue
        raise ValueError(f"horodatage ClamAV illisible : {entete}")
