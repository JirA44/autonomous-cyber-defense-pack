"""CLI operateur du pack autonome de cyberdefense.

Commandes d'observation : doctor, status, models, advise, mcp, check.
Aucune commande n'active --enforce ni le confinement.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
SOAR = RACINE / "python_soar"
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))
if str(SOAR) not in sys.path:
    sys.path.insert(0, str(SOAR))

from ai_models import conseiller, snapshot_ia  # noqa: E402
from pack_mcp import (  # noqa: E402
    config_mcp,
    installer_cursor,
    rafraichir_proposition,
    serve_stdio,
    statut_pack,
    version_pack,
)

__all__ = ["main"]


def _json(charge: object) -> int:
    print(json.dumps(charge, ensure_ascii=False, indent=2))
    return 0


def cmd_doctor() -> int:
    statut = statut_pack()
    ia = statut.get("ai") or {}
    runtime = ia.get("runtime") or {}
    rapport = {
        "ok": True,
        "version": version_pack(),
        "python": sys.executable,
        "dry_run": statut.get("dry_run"),
        "mode": statut.get("mode"),
        "cli": True,
        "mcp": True,
        "ai_runtime_reachable": bool(runtime.get("reachable")),
        "ai_models": runtime.get("models") or [],
        "ai_selected": runtime.get("selected"),
        "ai_timeout_seconds": runtime.get("timeout_seconds"),
        "ai_latency_ms": runtime.get("latency_ms"),
        "ai_attempts": runtime.get("attempts"),
        "ai_skipped_nonlocal": runtime.get("skipped_nonlocal") or [],
        "ai_error": runtime.get("error"),
        "ai_stale": bool(runtime.get("stale")),
        "ai_inventory_source": runtime.get("inventory_source") or "none",
        "ai_last_good_age_seconds": runtime.get("last_good_age_seconds"),
        "dashboard": statut.get("dashboard"),
        "proposal_status": statut.get("proposal_status"),
        "next_safe_action": statut.get("next_safe_action"),
        "enforces": False,
        "notes": {
            "en": "Observation only. MCP, CLI and local models never enable --enforce.",
            "fr": "Observation seulement. MCP, CLI et modeles locaux n activent jamais --enforce.",
        },
    }
    if statut.get("dry_run") is not True:
        rapport["ok"] = False
        rapport["notes"]["en"] = "dry_run is false; restore observation before any other action."
        rapport["notes"]["fr"] = "dry_run est faux ; retablir l observation avant toute autre action."
    return _json(rapport)


def cmd_status() -> int:
    return _json(statut_pack())


def cmd_models() -> int:
    return _json(snapshot_ia(generate=False))


def cmd_advise(generate: bool) -> int:
    return _json(conseiller({"mode": "observation"}, generate=generate))


def cmd_refresh() -> int:
    return _json(rafraichir_proposition())


def cmd_check() -> int:
    import autopilot

    return int(autopilot.main(["--check-only"]))


def cmd_mcp_config() -> int:
    return _json(config_mcp())


def cmd_mcp_install() -> int:
    resultat = installer_cursor()
    _json(resultat)
    return 0 if resultat.get("ok") else 1


def construire_parseur() -> argparse.ArgumentParser:
    parseur = argparse.ArgumentParser(
        prog="pack_cli.py",
        description=(
            "Local operator CLI for the cyberdefense pack. "
            "CLI operateur local du pack de cyberdefense."
        ),
    )
    sous = parseur.add_subparsers(dest="commande")
    sous.add_parser("doctor", help="Check CLI, MCP, models, observation. Verifie CLI, MCP, modeles.")
    sous.add_parser("status", help="Print observation status. Affiche le statut d observation.")
    sous.add_parser("models", help="List local AI models. Liste les modeles IA locaux.")
    advise = sous.add_parser("advise", help="Advisory note. Note consultative.")
    advise.add_argument(
        "--generate",
        action="store_true",
        help="Try a local model if RAM allows. Essaie un modele local si la RAM le permet.",
    )
    sous.add_parser("mcp", help="Run the MCP stdio server. Lance le serveur MCP stdio.")
    sous.add_parser("mcp-config", help="Print Cursor MCP snippet. Affiche l extrait MCP Cursor.")
    sous.add_parser("mcp-install", help="Merge pack MCP into Cursor mcp.json. Fusionne le MCP pack.")
    sous.add_parser("check", help="Same as autopilot --check-only. Comme autopilot --check-only.")
    sous.add_parser(
        "refresh",
        help=(
            "Refresh the advisory proposal locally. Never flips dry_run. "
            "Rafraichit la proposition consultative en local. Ne bascule jamais dry_run."
        ),
    )
    return parseur


def main(argv: list[str] | None = None) -> int:
    parseur = construire_parseur()
    args = parseur.parse_args(argv)
    commande = args.commande or "doctor"
    if commande == "doctor":
        return cmd_doctor()
    if commande == "status":
        return cmd_status()
    if commande == "models":
        return cmd_models()
    if commande == "advise":
        return cmd_advise(bool(getattr(args, "generate", False)))
    if commande == "mcp":
        return serve_stdio()
    if commande == "mcp-config":
        return cmd_mcp_config()
    if commande == "mcp-install":
        return cmd_mcp_install()
    if commande == "check":
        return cmd_check()
    if commande == "refresh":
        return cmd_refresh()
    parseur.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
