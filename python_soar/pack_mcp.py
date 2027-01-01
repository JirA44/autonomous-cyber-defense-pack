"""Serveur MCP stdio du pack. Observation seulement.

Le serveur parle JSON-RPC 2.0 en stdio (cadres Content-Length). Il expose
le statut, les modeles locaux, le journal et un conseil consultatif.
Il refuse --enforce, la coupure WAN et toute action de confinement.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

_RACINE = Path(__file__).resolve().parent.parent
_SOAR = Path(__file__).resolve().parent
if str(_RACINE) not in sys.path:
    sys.path.insert(0, str(_RACINE))
if str(_SOAR) not in sys.path:
    sys.path.insert(0, str(_SOAR))

from ai_models import conseiller, snapshot_ia  # noqa: E402
from journal_view import lire_journal_operateur  # noqa: E402
from system_feedback_loop import snapshot_feedback_loop  # noqa: E402

__all__ = [
    "NOM_SERVEUR",
    "OUTILS_INTERDITS",
    "config_mcp",
    "handle_rpc",
    "installer_cursor",
    "rafraichir_proposition",
    "serve_stdio",
]

NOM_SERVEUR = "autonomous-cyber-defense-pack"
PROTOCOLE = "2024-11-05"
OUTILS_INTERDITS = {
    "enforce",
    "pack_enforce",
    "cut_wan",
    "restore",
    "contain",
    "pack_contain",
}

OUTILS = [
    {
        "name": "pack_status",
        "description": (
            "Read the local pack observation status. Never enables enforce or containment."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pack_models",
        "description": "List local AI models already present. Never downloads a model.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pack_advise",
        "description": "Return an advisory local note. Never changes dry_run.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "generate": {
                    "type": "boolean",
                    "description": "If true, try a local model when RAM allows.",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "pack_journal",
        "description": "Read the operator journal tail. Forensic file stays unchanged.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pack_cli",
        "description": "List the pack CLI commands.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "pack_refresh",
        "description": (
            "Refresh the local advisory proposal. Never flips dry_run or applies containment."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def version_pack() -> str:
    try:
        valeur = (_RACINE / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"
    return valeur or "0.0.0"


def repertoire_etat() -> Path:
    surcharge = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if surcharge:
        return Path(surcharge)
    if os.name == "nt":
        return Path(r"D:\Temp\mammouth\autodefs\pack")
    return Path("/tmp/mammouth-pack")


def _dry_run() -> bool:
    try:
        import autopilot

        config = autopilot.charger_config()
        return bool((config.get("system") or {}).get("dry_run", True))
    except (OSError, ValueError, TypeError, KeyError, ImportError):
        return True


def statut_pack() -> dict[str, Any]:
    """Statut d'observation. Aucun daemon n'est demarre."""
    etat = repertoire_etat()
    journal = lire_journal_operateur(etat / "autopilot.jsonl")
    ia = snapshot_ia(generate=False)
    dry = _dry_run()
    boucle = snapshot_feedback_loop(etat, dry_run=dry, write=False)
    revue = boucle.get("operator_review") or {}
    suivante = revue.get("next_safe_action") or {
        "en": "Keep observation. Do not use --enforce.",
        "fr": "Garder l observation. Ne pas utiliser --enforce.",
        "changes_dry_run": False,
        "enables_enforce": False,
        "applies_containment": False,
    }
    return {
        "pack": NOM_SERVEUR,
        "version": version_pack(),
        "mode": "observation" if dry else "actif",
        "dry_run": dry,
        "dashboard": "http://127.0.0.1:9955",
        "cli": "python pack_cli.py",
        "mcp": "python pack_cli.py mcp",
        "ai": ia,
        "proposal_status": revue.get("proposal_status"),
        "persisted_generated_at": revue.get("persisted_generated_at"),
        "journal_tail": journal.get("events") or [],
        "journal_omitted_test_leftovers": journal.get("omitted_test_leftovers", 0),
        "applies_containment": False,
        "changes_dry_run": False,
        "enables_enforce": False,
        "next_safe_action": suivante,
    }


def rafraichir_proposition() -> dict[str, Any]:
    """Rafraichit la proposition consultative. N'active jamais --enforce."""
    dry = _dry_run()
    boucle = snapshot_feedback_loop(repertoire_etat(), dry_run=dry, write=True)
    revue = boucle.get("operator_review") or {}
    return {
        "advisory": True,
        "local_only": True,
        "changes_dry_run": False,
        "applies_containment": False,
        "enables_enforce": False,
        "dry_run": dry,
        "proposal_status": revue.get("proposal_status"),
        "next_safe_action": revue.get("next_safe_action"),
        "feedback_loop": boucle,
    }


def config_mcp() -> dict[str, Any]:
    """Snippet MCP pret a coller. Aucun secret."""
    python = sys.executable
    script = str(_RACINE / "pack_cli.py")
    return {
        "mcpServers": {
            "cyber-defense-pack": {
                "command": python,
                "args": [script, "mcp"],
            }
        }
    }


def installer_cursor(chemin: Path | None = None) -> dict[str, Any]:
    """Fusionne le serveur pack dans mcp.json Cursor. Sauvegarde avant ecriture."""
    cible = chemin or (Path.home() / ".cursor" / "mcp.json")
    existant: dict[str, Any] = {"mcpServers": {}}
    if cible.exists():
        try:
            charge = json.loads(cible.read_text(encoding="utf-8"))
            if isinstance(charge, dict):
                existant = charge
        except (OSError, json.JSONDecodeError):
            return {"ok": False, "error": "mcp.json illisible", "path": str(cible)}
        try:
            sauvegarde = cible.with_suffix(".json.bak-pack")
            sauvegarde.write_text(cible.read_text(encoding="utf-8"), encoding="utf-8")
        except OSError:
            return {"ok": False, "error": "sauvegarde mcp.json impossible", "path": str(cible)}
    serveurs = existant.get("mcpServers")
    if not isinstance(serveurs, dict):
        serveurs = {}
        existant["mcpServers"] = serveurs
    serveurs["cyber-defense-pack"] = config_mcp()["mcpServers"]["cyber-defense-pack"]
    try:
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(json.dumps(existant, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as erreur:
        return {"ok": False, "error": str(erreur), "path": str(cible)}
    return {
        "ok": True,
        "path": str(cible),
        "server": "cyber-defense-pack",
        "backup": str(cible.with_suffix(".json.bak-pack")),
    }


def _texte(charge: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(charge, ensure_ascii=False, indent=2)}],
        "isError": False,
    }


def _erreur_outil(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "isError": True,
    }


def appeler_outil(nom: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments if isinstance(arguments, dict) else {}
    if nom in OUTILS_INTERDITS:
        return _erreur_outil("refused: containment and --enforce stay human-gated")
    if nom == "pack_status":
        return _texte(statut_pack())
    if nom == "pack_models":
        return _texte(snapshot_ia(generate=False))
    if nom == "pack_advise":
        generate = bool(args.get("generate", False))
        conseil = conseiller({"mode": "observation"}, generate=generate)
        conseil["applies_containment"] = False
        conseil["changes_dry_run"] = False
        return _texte(conseil)
    if nom == "pack_journal":
        vue = lire_journal_operateur(repertoire_etat() / "autopilot.jsonl")
        return _texte(vue)
    if nom == "pack_refresh":
        return _texte(rafraichir_proposition())
    if nom == "pack_cli":
        return _texte(
            {
                "commands": [
                    "python pack_cli.py doctor",
                    "python pack_cli.py status",
                    "python pack_cli.py models",
                    "python pack_cli.py advise",
                    "python pack_cli.py mcp",
                    "python pack_cli.py mcp-config",
                    "python pack_cli.py mcp-install",
                    "python pack_cli.py check",
                    "python pack_cli.py refresh",
                ]
            }
        )
    return _erreur_outil(f"unknown tool: {nom}")


def handle_rpc(message: dict[str, Any]) -> dict[str, Any] | None:
    """Traite une requete JSON-RPC. Les notifications n'ont pas de reponse."""
    methode = str(message.get("method") or "")
    ident = message.get("id")
    if ident is None:
        return None
    if methode == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": ident,
            "result": {
                "protocolVersion": PROTOCOLE,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": NOM_SERVEUR, "version": version_pack()},
            },
        }
    if methode == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}
    if methode == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": OUTILS}}
    if methode == "tools/call":
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        nom = str(params.get("name") or "")
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        return {"jsonrpc": "2.0", "id": ident, "result": appeler_outil(nom, arguments)}
    if methode in {"resources/list", "prompts/list"}:
        cle = "resources" if methode.startswith("resources") else "prompts"
        return {"jsonrpc": "2.0", "id": ident, "result": {cle: []}}
    return {
        "jsonrpc": "2.0",
        "id": ident,
        "error": {"code": -32601, "message": f"Method not found: {methode}"},
    }


def _lire_message(flux) -> dict[str, Any] | None:
    ligne = flux.readline()
    if not ligne:
        return None
    if ligne.lower().startswith(b"content-length:"):
        try:
            taille = int(ligne.split(b":", 1)[1].strip())
        except ValueError:
            return None
        while True:
            suite = flux.readline()
            if suite in {b"\r\n", b"\n", b""}:
                break
        brut = flux.read(taille)
        if not brut:
            return None
        try:
            charge = json.loads(brut.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return charge if isinstance(charge, dict) else None
    texte = ligne.decode("utf-8", errors="replace").strip()
    if not texte:
        return _lire_message(flux)
    try:
        charge = json.loads(texte)
    except json.JSONDecodeError:
        return None
    return charge if isinstance(charge, dict) else None


def _ecrire_message(flux, charge: dict[str, Any]) -> None:
    brut = json.dumps(charge, ensure_ascii=False).encode("utf-8")
    flux.write(f"Content-Length: {len(brut)}\r\n\r\n".encode("ascii") + brut)
    flux.flush()


def serve_stdio() -> int:
    """Boucle MCP stdio. stdout reserve au protocole."""
    entree = sys.stdin.buffer
    sortie = sys.stdout.buffer
    while True:
        message = _lire_message(entree)
        if message is None:
            break
        reponse = handle_rpc(message)
        if reponse is not None:
            _ecrire_message(sortie, reponse)
    return 0
