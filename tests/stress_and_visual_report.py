"""Stress leger du pack et genere docs/before_after.png sans dependance externe.

Le test mesure 10 000 sessions entirely en memoire :
- avant : construction d'un enregistrement de session minimal ;
- apres : signature HMAC IPC puis verification de l'enveloppe.

Aucun sous-processus, aucun multiprocessing, aucun sommeil et aucune valeur
estimee : toutes les latences affichees proviennent de cette execution.
"""

from __future__ import annotations

import json
import math
import struct
import sys
import time
import zlib
from pathlib import Path
from typing import Any

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python_soar"))

from ipc_auth import IPCAuthenticator  # noqa: E402

SESSIONS = 10_000
SORTIE = RACINE / "docs" / "before_after.png"
LARGEUR = 1200
HAUTEUR = 700

FONT: dict[str, tuple[int, ...]] = {
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ",": (0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08),
    ":": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00),
    "-": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "/": (0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "_": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F),
}


def _percentile(valeurs: list[float], quantile: float) -> float:
    if not valeurs:
        return 0.0
    triees = sorted(valeurs)
    position = (len(triees) - 1) * quantile
    bas = math.floor(position)
    haut = math.ceil(position)
    if bas == haut:
        return triees[bas]
    return triees[bas] + (triees[haut] - triees[bas]) * (position - bas)


def _resume(valeurs: list[float]) -> dict[str, float]:
    return {
        "count": float(len(valeurs)),
        "mean_ms": sum(valeurs) / len(valeurs),
        "p50_ms": _percentile(valeurs, 0.50),
        "p95_ms": _percentile(valeurs, 0.95),
        "p99_ms": _percentile(valeurs, 0.99),
        "max_ms": max(valeurs),
    }


def _mesurer() -> dict[str, dict[str, float]]:
    avant: list[float] = []
    apres: list[float] = []
    authentificateur = IPCAuthenticator(secret=b"stress-report-secret-not-a-credential")
    for index in range(SESSIONS):
        debut = time.perf_counter()
        session = {"session_id": index, "level": 0, "action": "OBSERVE"}
        copie = dict(session)
        avant.append((time.perf_counter() - debut) * 1000.0)
        assert copie["session_id"] == index

        debut = time.perf_counter()
        enveloppe = authentificateur.requete("SESSION", session_id=index, level=0)
        valide = authentificateur.verifier(enveloppe)
        apres.append((time.perf_counter() - debut) * 1000.0)
        assert valide
    return {"before": _resume(avant), "after": _resume(apres)}


def _nouvelle_image() -> list[bytearray]:
    return [bytearray(LARGEUR * 3) for _ in range(HAUTEUR)]


def _pixel(image: list[bytearray], x: int, y: int, couleur: tuple[int, int, int]) -> None:
    if x < 0 or y < 0 or x >= LARGEUR or y >= HAUTEUR:
        return
    debut = x * 3
    image[y][debut : debut + 3] = bytes(couleur)


def _rectangle(
    image: list[bytearray],
    x: int,
    y: int,
    largeur: int,
    hauteur: int,
    couleur: tuple[int, int, int],
) -> None:
    for ligne in range(max(0, y), min(HAUTEUR, y + hauteur)):
        debut = max(0, x) * 3
        fin = min(LARGEUR, x + largeur) * 3
        if fin > debut:
            image[ligne][debut:fin] = bytes(couleur) * ((fin - debut) // 3)


def _texte(
    image: list[bytearray],
    x: int,
    y: int,
    valeur: str,
    couleur: tuple[int, int, int],
    echelle: int = 2,
) -> None:
    curseur = x
    for caractere in valeur.upper():
        glyphe = FONT.get(caractere, FONT[" "])
        for ligne, bits in enumerate(glyphe):
            for colonne in range(5):
                if bits & (1 << (4 - colonne)):
                    _rectangle(
                        image,
                        curseur + colonne * echelle,
                        y + ligne * echelle,
                        echelle,
                        echelle,
                        couleur,
                    )
        curseur += 6 * echelle


def _chunk_png(type_png: bytes, donnees: bytes) -> bytes:
    return (
        struct.pack(">I", len(donnees))
        + type_png
        + donnees
        + struct.pack(">I", zlib.crc32(type_png + donnees) & 0xFFFFFFFF)
    )


def _ecrire_png(chemin: Path, image: list[bytearray], metadonnees: dict[str, Any]) -> None:
    brut = b"".join(b"\x00" + bytes(ligne) for ligne in image)
    entete = struct.pack(">IIBBBBB", LARGEUR, HAUTEUR, 8, 2, 0, 0, 0)
    texte = json.dumps(metadonnees, ensure_ascii=False, sort_keys=True).encode("utf-8")
    donnees = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk_png(b"IHDR", entete)
        + _chunk_png(b"tEXt", b"Description\x00" + texte)
        + _chunk_png(b"IDAT", zlib.compress(brut, level=9))
        + _chunk_png(b"IEND", b"")
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(donnees)


def _generer_image(stats: dict[str, dict[str, float]]) -> None:
    fond = (13, 17, 23)
    grille = (48, 54, 61)
    texte = (230, 237, 243)
    faible = (139, 148, 158)
    avant_couleur = (88, 166, 255)
    apres_couleur = (63, 185, 80)
    image = _nouvelle_image()
    for ligne in image:
        for debut in range(0, len(ligne), 3):
            ligne[debut : debut + 3] = bytes(fond)

    _texte(image, 40, 32, "PACK STRESS 10000 SESSIONS - MEASURED LATENCY", texte, 3)
    _texte(image, 40, 78, "BASELINE SESSION RECORD VS HMAC IPC SIGN AND VERIFY", faible, 2)
    _rectangle(image, 40, 120, 28, 18, avant_couleur)
    _texte(image, 78, 120, "BEFORE - SESSION RECORD", texte, 2)
    _rectangle(image, 420, 120, 28, 18, apres_couleur)
    _texte(image, 458, 120, "AFTER - HMAC SIGN AND VERIFY", texte, 2)

    gauche = 170
    largeur_max = 850
    valeurs_max = max(
        stats["before"]["max_ms"],
        stats["after"]["max_ms"],
        0.000001,
    ) * 1.18
    for index, cle in enumerate(("p50_ms", "p95_ms", "p99_ms", "max_ms")):
        y = 185 + index * 100
        _texte(image, 40, y + 18, cle.replace("_ms", "").upper(), texte, 3)
        for ligne in range(y, y + 66):
            if ligne % 20 == 0:
                _rectangle(image, gauche, ligne, largeur_max, 1, grille)
        largeur_avant = max(1, int(largeur_max * stats["before"][cle] / valeurs_max))
        largeur_apres = max(1, int(largeur_max * stats["after"][cle] / valeurs_max))
        _rectangle(image, gauche, y + 6, largeur_avant, 20, avant_couleur)
        _rectangle(image, gauche, y + 36, largeur_apres, 20, apres_couleur)
        _texte(
            image,
            gauche + largeur_avant + 10,
            y + 7,
            f"{stats['before'][cle]:.4f} MS",
            faible,
            2,
        )
        _texte(
            image,
            gauche + largeur_apres + 10,
            y + 37,
            f"{stats['after'][cle]:.4f} MS",
            faible,
            2,
        )
    _texte(image, 40, 650, "ALL VALUES MEASURED IN MEMORY - NO SUBPROCESS - NO ESTIMATED VALUE", faible, 2)
    _ecrire_png(
        SORTIE,
        image,
        {
            "sessions": SESSIONS,
            "before": stats["before"],
            "after": stats["after"],
            "method": {
                "before": "in-memory session record creation and copy",
                "after": "HMAC-SHA256 IPC signature and verification",
            },
        },
    )


def _valider_png(chemin: Path) -> None:
    donnees = chemin.read_bytes()
    if donnees[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("signature PNG invalide")
    if struct.unpack(">II", donnees[16:24]) != (LARGEUR, HAUTEUR):
        raise RuntimeError("dimensions PNG invalides")
    if not donnees.endswith(b"IEND\xae\x42\x60\x82"):
        raise RuntimeError("chunk PNG final absent")


def main() -> int:
    stats = _mesurer()
    _generer_image(stats)
    _valider_png(SORTIE)
    print(json.dumps({"sessions": SESSIONS, **stats, "png": str(SORTIE)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
