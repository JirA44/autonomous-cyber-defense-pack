"""Lanceur d'entree de brique du pack autonome de cyberdefense.

Pourquoi ce fichier existe : l'interpreteur Windows de la machine est compile en
mode isole (`python311._pth`), donc `PYTHONPATH` et le repertoire courant sont
ignores. Les briques exposees en module (`swarm_defense.cli`,
`python_soar.honeypot`, `python_redteam.fuzzer`) deviennent alors introuvables.

Le lanceur insere explicitement la racine du depot cible dans `sys.path` puis
execute le module demande. Il n'ecrit rien, n'ouvre aucun port et ne change
aucun etat : c'est uniquement un point d'entree.

Variables d'environnement attendues :
- `SWARM_PACK_REPO`   : racine du depot a mettre dans `sys.path` (obligatoire)
- `SWARM_PACK_MODULE` : module a executer, par exemple `python_soar.honeypot`

Usage :
    set SWARM_PACK_REPO=D:\\Code\\win-edge-soar
    set SWARM_PACK_MODULE=python_soar.honeypot
    python pack_launcher.py
"""

from __future__ import annotations

import os
import runpy
import sys

VARIABLE_REPO = "SWARM_PACK_REPO"
VARIABLE_MODULE = "SWARM_PACK_MODULE"


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    repo = os.environ.get(VARIABLE_REPO, "").strip()
    module = os.environ.get(VARIABLE_MODULE, "").strip()
    if not repo or not module:
        print(
            f"pack_launcher: {VARIABLE_REPO} et {VARIABLE_MODULE} sont requis",
            file=sys.stderr,
        )
        return 2
    racine = os.path.abspath(repo)
    if not os.path.isdir(racine):
        print(f"pack_launcher: depot absent {racine}", file=sys.stderr)
        return 3
    if racine not in sys.path:
        sys.path.insert(0, racine)
    sys.argv = [module, *arguments]
    try:
        runpy.run_module(module, run_name="__main__")
    except SystemExit as sortie:
        code = sortie.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
