"""Console de crise texte (TTY) : de secours, sans navigateur ni reseau.

Elle lit le meme etat que la console web et propose les actions elementaires
sur le clavier. Les actions sont enregistrees dans le fichier de commande, ce
qui laisse l'agent appliquer la decision.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore

from state_sync import StateSync

__all__ = ["executer_console"]

STATE_DIR = Path(os.environ.get("SWARM_PACK_STATE_DIR", "."))
ETAT = StateSync(STATE_DIR / "runtime_state.json")
COMMANDE_FILE = STATE_DIR / "manual_override.cmd"

AIDE = """
Commandes :
  s        afficher l'etat
  c        demander la coupure reseau (L4)
  r        demander le retablissement du reseau
  q        quitter
"""


def _afficher_etat() -> None:
    etat = ETAT.load()
    cpu = ram = "n/a"
    if psutil is not None:
        cpu = f"{psutil.cpu_percent(interval=None):.1f} %"
        ram = f"{psutil.virtual_memory().percent:.1f} %"
    print("-" * 62)
    print(f"PALIER            : L{etat.get('level', 0)}")
    print(f"Mode             : {'observation' if etat.get('dry_run', True) else 'ACTIF'}")
    print(f"CPU / RAM        : {cpu} / {ram}")
    print(f"Essaims T3       : {etat.get('t3_blocked', 0)}")
    print(f"NAT epargnes     : {etat.get('nat_spared', 0)}")
    evenements = etat.get("events") or []
    print("Derniers evenements :")
    for evenement in evenements[-8:]:
        print(f"  - {evenement.get('message')}")
    print("-" * 62)


def _enregistrer(action: str) -> None:
    COMMANDE_FILE.parent.mkdir(parents=True, exist_ok=True)
    COMMANDE_FILE.write_text(action, encoding="utf-8")
    ETAT.push_event(f"Action console TTY demandee : {action}")
    print(f"[CONSOLE] Action enregistree : {action} (executee par l'agent)")


def executer_console() -> int:
    print("=== CONSOLE DE CRISE SWARM DEFENSE (hors-ligne) ===")
    print(AIDE)
    while True:
        try:
            commande = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if commande in {"q", "quit", "exit"}:
            return 0
        if commande in {"s", "status", ""}:
            _afficher_etat()
            continue
        if commande in {"c", "cut"}:
            _enregistrer("CUT_WAN")
            continue
        if commande in {"r", "restore"}:
            _enregistrer("RESTORE")
            continue
        print("Commande inconnue. 'h' pour l'aide.")


if __name__ == "__main__":
    raise SystemExit(executer_console())
