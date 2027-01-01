"""Tableau de bord terminal (TUI) sans dependance externe.

Affiche l'etat courant, le journal recent et les niveaux de confinement.
Fonctionne en lecture seule : aucune action de confinement n'est declenchee
depuis cette vue.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore

from state_sync import StateSync

__all__ = ["afficher_dashboard", "boucle_dashboard"]

STATE_DIR = Path(os.environ.get("SWARM_PACK_STATE_DIR", "."))
ETAT = StateSync(STATE_DIR / "runtime_state.json")


def _barre(valeur: float, largeur: int = 28) -> str:
    valeur = max(0.0, min(100.0, float(valeur)))
    rempli = round(valeur / 100.0 * largeur)
    return "[" + "#" * rempli + "." * (largeur - rempli) + f"] {valeur:5.1f} %"


def afficher_dashboard() -> None:
    etat = ETAT.load()
    cpu = ram = 0.0
    if psutil is not None:
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory().percent
    niveau = int(etat.get("level", 0))
    mode = "OBSERVATION (dry_run)" if etat.get("dry_run", True) else "PROTECTION ACTIVE"
    print()
    print("=" * 66)
    print("  SWARM DEFENSE - LOCAL DASHBOARD")
    print("  SWARM DEFENSE - TABLEAU DE BORD LOCAL")
    print("  What it is for: local supervisor, observation by default, not production.")
    print("  How it works: watch local daemons; containment stays a human decision.")
    print("  Results: chaos 27/27; IPC HMAC p50 0.0450 ms; real traffic not measured.")
    print("  CLI: python pack_cli.py | MCP: python pack_cli.py mcp | models: local advisory")
    print("  A quoi ca sert : superviseur local, observation par defaut, pas production.")
    print("  Comment ca marche : surveille les daemons ; le confinement reste humain.")
    print("  Resultats : chaos 27/27 ; IPC HMAC p50 0,0450 ms ; trafic reel non mesure.")
    print("  CLI : python pack_cli.py | MCP : python pack_cli.py mcp | modeles : consultatifs")
    print("=" * 66)
    print(f"  Containment level     : L{niveau}")
    print(f"  Palier de confinement : L{niveau}")
    print(f"  Mode                  : {mode}")
    print(f"  CPU                   : {_barre(cpu)}")
    print(f"  RAM                   : {_barre(ram)}")
    print(f"  Blocked swarms (T3)   : {etat.get('t3_blocked', 0)}")
    print(f"  Essaims bloques (T3)  : {etat.get('t3_blocked', 0)}")
    print(f"  Spared NAT            : {etat.get('nat_spared', 0)}")
    print(f"  NAT epargnes          : {etat.get('nat_spared', 0)}")
    print("-" * 66)
    print("  Recent journal")
    print("  Journal recent")
    for evenement in (etat.get("events") or [])[-10:]:
        horodatage = time.strftime("%H:%M:%S", time.localtime(evenement.get("ts", time.time())))
        print(f"   {horodatage}  {evenement.get('message')}")
    print("=" * 66)
    print()


def boucle_dashboard(intervalle_s: float = 2.0) -> int:
    try:
        while True:
            afficher_dashboard()
            time.sleep(max(0.5, float(intervalle_s)))
    except KeyboardInterrupt:
        print("[TUI] Stopped.")
        print("[TUI] Arret.")
    return 0


if __name__ == "__main__":
    raise SystemExit(boucle_dashboard())
