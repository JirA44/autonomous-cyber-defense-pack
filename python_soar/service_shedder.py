"""Delestage progressif des services non critiques (paliers L1 a L4).

Garde-fous :
- une liste de protections en dur (services vitaux du systeme) ;
- une liste de protections declaree par l'exploitant dans ``config.yaml``
  (``service_shedding.protected_critical_services``), injectee par autopilot.py
  via la variable d'environnement ``SWARM_DEFENSE_CONFIG_JSON`` ;
- le service arrete est memorise uniquement s'il etait reellement actif et si
  l'arret a reussi, afin que la restauration ne demarre rien qui n tournait pas ;
- mode ``dry_run`` par defaut : aucune commande d'arret n'est executee.
"""

from __future__ import annotations

import json
import os
import subprocess

__all__ = ["HARDCODED_CORE_PROTECTION", "SHEDDING_POLICY", "AutonomousServiceShedder"]

IS_WINDOWS = os.name == "nt"

HARDCODED_CORE_PROTECTION = {
    "eventlog",
    "systemd-journald",
    "dbus",
    "rpcss",
    "bfe",
    "mpssvc",
    "remote registry",
    "w32time",
    "cryptsvc",
    "schedule",
}

SHEDDING_POLICY: dict[int, dict[str, list[str]]] = {
    1: {
        "win": ["SSDPSRV", "upnphost"],
        "linux": ["avahi-daemon", "rpcbind"],
    },
    2: {
        "win": ["WinRM", "sshd", "TermService"],
        "linux": ["ssh", "sshd", "cockpit"],
    },
    3: {
        "win": ["LanmanServer", "Spooler", "W3SVC"],
        "linux": ["smbd", "nmbd", "nfs-server", "docker"],
    },
    4: {
        "win": ["LanmanWorkstation", "BITS"],
        "linux": ["cron", "atd", "cups"],
    },
}


def _charger_protections() -> set[str]:
    protections = set(HARDCODED_CORE_PROTECTION)
    brut = os.environ.get("SWARM_DEFENSE_CONFIG_JSON", "")
    if not brut:
        return protections
    try:
        config = json.loads(brut)
    except json.JSONDecodeError:
        return protections
    section = config.get("service_shedding") or {}
    if not isinstance(section, dict):
        return protections
    if section.get("enabled") is False:
        return protections
    declared = section.get("protected_critical_services") or []
    if isinstance(declared, list):
        protections.update(str(entree).strip().lower() for entree in declared if str(entree).strip())
    return protections


class AutonomousServiceShedder:
    def __init__(self, dry_run: bool = True) -> None:
        self.dry_run = dry_run
        self.stopped_by_us: set[str] = set()
        self.protected_services = _charger_protections()

    def _is_protected(self, svc: str) -> bool:
        return str(svc).strip().lower() in self.protected_services

    def _is_service_running(self, svc: str) -> bool:
        if IS_WINDOWS:
            resultat = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(Get-Service -Name '{svc}' -ErrorAction SilentlyContinue).Status",
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            return resultat.stdout.strip() == "Running"
        resultat = subprocess.run(["systemctl", "is-active", "--quiet", svc], timeout=30, check=False)
        return resultat.returncode == 0

    def _stop_service(self, svc: str) -> bool:
        if self._is_protected(svc):
            print(f"[SHEDDER-GUARD] Service critique epargne : {svc}")
            return False
        if self.dry_run:
            print(f"[DRY-RUN SHEDDER] Service {svc} serait arrete.")
            return False
        if IS_WINDOWS:
            resultat = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"Stop-Service -Name '{svc}' -Force -ErrorAction SilentlyContinue",
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        else:
            resultat = subprocess.run(
                ["systemctl", "stop", svc],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        if resultat.returncode != 0:
            print(f"[SHEDDER] Arret de {svc} en erreur (code {resultat.returncode})")
            return False
        self.stopped_by_us.add(svc)
        print(f"[AUTO-SHEDDING] Service secondaire arrete : {svc}")
        return True

    def apply_level_shedding(self, level: int) -> list[str]:
        """Applique le delestage jusqu'au palier demande. Retourne les services arretes."""
        plateforme = "win" if IS_WINDOWS else "linux"
        arretees: list[str] = []
        for palier in range(1, min(int(level), 4) + 1):
            for svc in SHEDDING_POLICY.get(palier, {}).get(plateforme, []):
                if svc in self.stopped_by_us:
                    continue
                if not self._is_service_running(svc):
                    continue
                if self._stop_service(svc):
                    arretees.append(svc)
        return arretees

    def restore_shedded_services(self) -> list[str]:
        """Redemarre uniquement les services reellement arretes par ce module."""
        restaures: list[str] = []
        for svc in list(self.stopped_by_us):
            if IS_WINDOWS:
                resultat = subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        f"Start-Service -Name '{svc}' -ErrorAction SilentlyContinue",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            else:
                resultat = subprocess.run(
                    ["systemctl", "start", svc],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            if resultat.returncode == 0:
                restaures.append(svc)
                print(f"[RESTORE] Service retabli : {svc}")
            else:
                print(f"[RESTORE] Echec de retablissement de {svc} (code {resultat.returncode})")
        self.stopped_by_us.clear()
        return restaures

    def services_proteges(self) -> list[str]:
        return sorted(self.protected_services)


if __name__ == "__main__":
    module = AutonomousServiceShedder(dry_run=True)
    print("Services proteges :", ", ".join(module.services_proteges()))
