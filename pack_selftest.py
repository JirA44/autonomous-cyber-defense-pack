"""Auto-test du lanceur du pack autonome de cyberdefense.

Ce module sert de cible de verification : le lanceur `pack_launcher.py` doit
pouvoir importer un module d'un depot donne meme quand l'interpreteur est
compile en mode isole (`python311._pth`), c'est-a-dire quand `PYTHONPATH` et le
repertoire courant sont ignores.

Execution directe :
    python pack_selftest.py
"""

from __future__ import annotations

import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
if RACINE not in sys.path:
    sys.path.insert(0, RACINE)

MARQUEUR = "PACK_SELFTEST_OK"


def main() -> int:
    print(MARQUEUR)
    print(f"racine={RACINE}")
    print(f"interpreteur={sys.executable}")
    print(f"chemins={len(sys.path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
