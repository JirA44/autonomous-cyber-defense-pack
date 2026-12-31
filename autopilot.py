"""Pack autonome de cyberdefense — superviseur maître.

Responsabilités : détecter l'OS, préparer les dépôts, démarrer les boucliers,
les surveiller, recalibrer périodiquement et journaliser chaque décision.
Le superviseur n'exécute jamais de confinement lui-même : l'actuateur reste
responsable et applique son propre mode observation (dry_run).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
IS_WINDOWS = platform.system() == "Windows"
PACK_URL = "https://github.com/JirA44/autonomous-cyber-defense-pack"
_SOAR_DIR = str(BASE_DIR / "python_soar")
if _SOAR_DIR not in sys.path:
    sys.path.insert(0, _SOAR_DIR)

from system_feedback_loop import snapshot_feedback_loop  # noqa: E402


def version_pack() -> str:
    """Lit VERSION a la racine du pack ; repli explicite si le fichier manque."""
    try:
        valeur = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"
    return valeur or "0.0.0"


def presentation_pack() -> dict[str, Any]:
    """Reponses d'ouverture : utilite, fonctionnement, resultats mesures."""
    return {
        "language_order": ["en", "fr"],
        "en": {
            "what_it_is_for": (
                "Local supervisor for four existing cyberdefense tools. "
                "It is for an operator who wants one place to see the plan, "
                "start observation, keep a forensic journal, and keep containment "
                "behind a human decision. It is not a production shield."
            ),
            "how_it_works": (
                "autopilot.py reads config.yaml, finds the real entry points, "
                "and by default watches local daemons in observation "
                "(dry_run: true) and serves the tracking page at "
                "http://127.0.0.1:9955. Local user-system feedback refreshes "
                "advisory adaptation proposals. The tracking console shows "
                "operator status, the local journal, and the next safe action. "
                "The operator can accept or dismiss a proposal as a local note. "
                "--enforce, remediation, and any WAN cut require an explicit human action."
            ),
            "results": {
                "claim": "measured results, not a production claim",
                "default_mode": "observation, dry_run: true",
                "contract_tests": "24/24 chaos scenarios pass",
                "pack_ipc_hmac_p50_ms": 0.0450,
                "pack_ipc_hmac_p99_ms": 0.1349,
                "pack_ipc_source": "docs/before_after.png, 16/12/2026",
                "core_t3_false_positives": "0.004325% (1/23119 human sessions, synthetic traffic)",
                "core_t3_detection": "81.667637% (35064/42935 attacker sessions, synthetic traffic)",
                "end_to_end_real_traffic_latency": "not measured",
                "production_qualification": "not qualified",
            },
        },
        "fr": {
            "a_quoi_ca_sert": (
                "Superviseur local de quatre outils de cyberdefense deja existants. "
                "Il sert a un operateur qui veut un seul endroit pour voir le plan, "
                "demarrer l'observation, garder un journal forensique, et laisser le "
                "confinement derriere une decision humaine. Ce n'est pas un bouclier "
                "de production."
            ),
            "comment_ca_marche": (
                "autopilot.py lit config.yaml, trouve les vrais points d'entree, "
                "et par defaut surveille les daemons locaux en observation "
                "(dry_run: true) et sert la page de suivi sur "
                "http://127.0.0.1:9955. Le retour local des systemes "
                "utilisateurs rafraichit des propositions d'adaptation "
                "consultatives. La console de suivi affiche le statut operateur, "
                "le journal local et la prochaine action sure. L'operateur peut "
                "accepter ou rejeter une proposition comme note locale. --enforce, "
                "la remediation et toute coupure WAN exigent une action humaine explicite."
            ),
            "resultats": {
                "claim": "resultats mesures, pas un claim de production",
                "mode_par_defaut": "observation, dry_run: true",
                "tests_de_contrat": "24/24 scenarios chaos reussis",
                "pack_ipc_hmac_p50_ms": 0.0450,
                "pack_ipc_hmac_p99_ms": 0.1349,
                "pack_ipc_source": "docs/before_after.png, 16/12/2026",
                "core_t3_faux_positifs": "0.004325% (1/23119 sessions humaines, trafic synthetique)",
                "core_t3_detection": "81.667637% (35064/42935 sessions attaquantes, trafic synthetique)",
                "latence_bout_en_bout_trafic_reel": "non mesuree",
                "qualification_production": "non qualifie",
            },
        },
    }


def repertoire_etat_defaut() -> Path:
    """Repertoire d'etat : variable d'env, sinon D: sous Windows, sinon /tmp."""
    surcharge = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if surcharge:
        return Path(surcharge)
    if IS_WINDOWS:
        return Path(r"D:\Temp\mammouth\autodefs\pack")
    return Path("/tmp/mammouth-pack")


STATE_DIR = repertoire_etat_defaut()
LOG_PATH = STATE_DIR / "autopilot.jsonl"
SECRET_PATH = STATE_DIR / "ipc_secret.key"

DEFAULT_CONFIG: dict[str, Any] = {
    "system": {
        "dry_run": True,
        "rolling_recalibration_hours": 24,
        "recalibration_window_hours": 24,
        "watchdog_interval_seconds": 2.0,
        "max_restarts_per_minute": 10,
        "state_dir": str(STATE_DIR),
        "soar_honeypot_port": 8898,
        "soar_actuator_port": 9944,
    },
    "repositories": {
        "enabled": False,
        "core": {
            "path": "D:/Code/isp-ai-swarm-defense",
            "url": "https://github.com/JirA44/isp-ai-swarm-defense",
        },
        "edge": {
            "path": "D:/Code/win-edge-soar",
            "url": "https://github.com/JirA44/win-edge-soar",
        },
        "audit": {
            "path": "D:/Code/win11-sec-audit",
            "url": "https://github.com/JirA44/win11-sec-audit",
        },
        "fuzzer": {
            "path": "D:/Code/swarm-redteam-fuzzer",
            "url": "https://github.com/JirA44/swarm-redteam-fuzzer",
        },
    },
    "network_protection": {
        "allowed_public_ports": [80, 443, 8080],
        "quarantine_ttl_seconds": 180,
        "nat_entropy_threshold": 1.2,
    },
    "containment_thresholds": {
        "escalation_window_seconds": 10.0,
        "max_outbound_mb_per_sec": 150,
        "enable_canary_tripwire": True,
        "trusted_processes": [],
        "trusted_folders": [],
    },
    "service_shedding": {
        "enabled": True,
        "protected_critical_services": [
            "EventLog",
            "BFE",
            "mpssvc",
            "RemoteRegistry",
            "W32Time",
        ],
    },
    "siem_telemetry": {
        "enabled": False,
        "syslog_host": "127.0.0.1",
        "syslog_port": 514,
        "environment_name": "prod-edge",
    },
    "dashboard": {
        "host": "127.0.0.1",
        "port": 9955,
        "state_dir": str(STATE_DIR),
        "open_browser": True,
    },
    "feedback_loop": {
        "enabled": True,
        "local_only": True,
        "upload": False,
        "advisory_only": True,
    },
}

SEUIL_RESTARTS_PAR_MINUTE = 10
TAILLE_SECRET = 32
NOMS_DEPOTS = ("core", "edge", "audit", "fuzzer")
ENV_CHEMINS_DEPOTS = {
    "core": "SWARM_PACK_CORE_PATH",
    "edge": "SWARM_PACK_EDGE_PATH",
    "audit": "SWARM_PACK_AUDIT_PATH",
    "fuzzer": "SWARM_PACK_FUZZER_PATH",
}


def _fusionProfonde(base: dict[str, Any], surcharge: dict[str, Any]) -> dict[str, Any]:
    resultat = dict(base)
    for cle, valeur in surcharge.items():
        if isinstance(valeur, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = _fusionProfonde(resultat[cle], valeur)
        else:
            resultat[cle] = valeur
    return resultat


def _valeur_yaml(valeur: str) -> Any:
    valeur = valeur.strip()
    if valeur.startswith("[") and valeur.endswith("]"):
        interieur = valeur[1:-1].strip()
        if not interieur:
            return []
        return [_valeur_yaml(item.strip()) for item in interieur.split(",")]
    if valeur.lower() in {"true", "yes"}:
        return True
    if valeur.lower() in {"false", "no"}:
        return False
    if valeur.lower() in {"null", "none", "~"}:
        return None
    if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in {'"', "'"}:
        return valeur[1:-1]
    try:
        return int(valeur)
    except ValueError:
        pass
    try:
        return float(valeur)
    except ValueError:
        pass
    return valeur


def _sans_comment(ligne: str) -> str:
    resultat: list[str] = []
    guillemet: str | None = None
    for index, caractere in enumerate(ligne):
        if caractere in {'"', "'"}:
            if guillemet is None:
                guillemet = caractere
            elif guillemet == caractere:
                guillemet = None
        if caractere == "#" and guillemet is None and (index == 0 or ligne[index - 1].isspace()):
            break
        resultat.append(caractere)
    return "".join(resultat).rstrip()


def _bloc_yaml(lignes: list[tuple[int, str]], index: int, indentation: int) -> tuple[Any, int]:
    if index >= len(lignes):
        return {}, index
    if lignes[index][1].startswith("- ") or lignes[index][1] == "-":
        elements: list[Any] = []
        while index < len(lignes):
            niveau, contenu = lignes[index]
            if niveau < indentation:
                break
            if niveau > indentation:
                break
            if not (contenu.startswith("- ") or contenu == "-"):
                break
            valeur = contenu[1:].strip()
            if not valeur:
                if index + 1 < len(lignes) and lignes[index + 1][0] > indentation:
                    element, index = _bloc_yaml(lignes, index + 1, lignes[index + 1][0])
                else:
                    element = None
                    index += 1
            elif ":" in valeur and not valeur.startswith(('"', "'")):
                cle, _, contenu_valeur = valeur.partition(":")
                element = {cle.strip(): _valeur_yaml(contenu_valeur)}
                index += 1
            else:
                element = _valeur_yaml(valeur)
                index += 1
            elements.append(element)
        return elements, index

    resultat: dict[str, Any] = {}
    while index < len(lignes):
        niveau, contenu = lignes[index]
        if niveau < indentation:
            break
        if niveau > indentation:
            break
        cle, separateur, valeur = contenu.partition(":")
        if not separateur:
            index += 1
            continue
        cle = cle.strip()
        valeur = valeur.strip()
        if valeur:
            resultat[cle] = _valeur_yaml(valeur)
            index += 1
            continue
        if index + 1 < len(lignes) and lignes[index + 1][0] > indentation:
            enfant, index = _bloc_yaml(lignes, index + 1, lignes[index + 1][0])
            resultat[cle] = enfant
        else:
            resultat[cle] = {}
            index += 1
    return resultat, index


def _yaml_simple(chemin: Path) -> dict[str, Any]:
    """Lecteur YAML minimal pour dictionnaires, listes et scalaires usuels."""
    lignes: list[tuple[int, str]] = []
    for ligne_brute in chemin.read_text(encoding="utf-8").splitlines():
        ligne = _sans_comment(ligne_brute)
        if not ligne.strip():
            continue
        indentation = len(ligne) - len(ligne.lstrip(" "))
        lignes.append((indentation, ligne.strip()))
    if not lignes:
        return {}
    charge, _ = _bloc_yaml(lignes, 0, lignes[0][0])
    return charge if isinstance(charge, dict) else {}


def _yaml_vers_dict(chemin: Path) -> dict[str, Any]:
    try:
        import yaml  # type: ignore

        with chemin.open("r", encoding="utf-8") as flux:
            charge = yaml.safe_load(flux) or {}
        return charge if isinstance(charge, dict) else {}
    except ImportError:
        return _yaml_simple(chemin)
    except OSError:
        return {}
    except (AttributeError, TypeError, ValueError):
        return _yaml_simple(chemin)


def _appliquer_surcharges_env(config: dict[str, Any]) -> dict[str, Any]:
    """Surcharge les chemins locaux via l'environnement, sans cloner de depot."""
    resultat = dict(config)
    depots = dict(resultat.get("repositories") or {})
    for nom, variable in ENV_CHEMINS_DEPOTS.items():
        valeur = os.environ.get(variable, "").strip()
        if not valeur:
            continue
        bloc = dict(depots.get(nom) or {})
        bloc["path"] = valeur
        depots[nom] = bloc
    resultat["repositories"] = depots
    etat = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if etat:
        systeme = dict(resultat.get("system") or {})
        systeme["state_dir"] = etat
        resultat["system"] = systeme
        dashboard = dict(resultat.get("dashboard") or {})
        dashboard["state_dir"] = etat
        resultat["dashboard"] = dashboard
    return resultat


def charger_config(chemin: Path | None = None) -> dict[str, Any]:
    """Charge config.yaml et le fusionne avec les valeurs par defaut."""
    cible = chemin or (BASE_DIR / "config.yaml")
    surcharge = _yaml_vers_dict(cible) if cible.exists() else {}
    return _appliquer_surcharges_env(_fusionProfonde(DEFAULT_CONFIG, surcharge))


def lire_journal_recent(chemin: Path | None = None, limite: int = 16) -> list[dict[str, Any]]:
    """Lit les dernieres lignes du journal superviseur. Aucune ecriture."""
    cible = chemin or LOG_PATH
    if not cible.is_file():
        return []
    try:
        lignes = cible.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    recentes: list[dict[str, Any]] = []
    for brut in lignes[-400:]:
        ligne = brut.strip()
        if not ligne:
            continue
        try:
            charge = json.loads(ligne)
        except json.JSONDecodeError:
            recentes.append({"ts": "", "message": ligne[:240]})
            continue
        if not isinstance(charge, dict):
            continue
        evenement = str(charge.get("event") or "event")
        details = []
        for cle in ("service", "depot", "note", "code", "proposal_status", "remark_count"):
            valeur = charge.get(cle)
            if valeur not in (None, ""):
                details.append(f"{cle}={valeur}")
        suffixe = " ".join(str(item) for item in details)
        message = evenement if not details else evenement + " " + suffixe
        recentes.append({"ts": str(charge.get("ts") or ""), "message": message[:240]})
    compactes: list[dict[str, Any]] = []
    for item in recentes:
        if compactes and compactes[-1].get("message") == item.get("message"):
            compactes[-1]["repeat"] = int(compactes[-1].get("repeat") or 1) + 1
            compactes[-1]["ts"] = item.get("ts") or compactes[-1].get("ts")
            compactes[-1]["message"] = str(item.get("message") or "")
            continue
        compactes.append(dict(item))
    for item in compactes:
        repetition = int(item.get("repeat") or 1)
        if repetition > 1:
            item["message"] = f"{item.get('message')} x{repetition}"[:240]
    return compactes[-max(1, int(limite)) :]


def ecrire_journal(evenement: str, **details: Any) -> None:
    """Ajoute une entree JSONL dans le journal du superviseur."""
    entree = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": evenement,
        **details,
    }
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as flux:
            flux.write(json.dumps(entree, ensure_ascii=False) + "\n")
    except OSError:
        pass


def secret_ipc() -> str:
    """Retourne le secret HMAC partage, en le creant au premier demarrage."""
    try:
        if SECRET_PATH.exists():
            contenu = SECRET_PATH.read_text(encoding="utf-8").strip()
            if contenu:
                return contenu
    except OSError:
        pass
    valeur = secrets.token_hex(TAILLE_SECRET)
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        SECRET_PATH.write_text(valeur, encoding="utf-8")
        os.chmod(SECRET_PATH, 0o600)
    except OSError:
        pass
    ecrire_journal("ipc_secret_created", path=str(SECRET_PATH))
    return valeur


def _appliquer_priorite_below_normal(pid: int) -> bool:
    """Reduit la priorite CPU d'un enfant et retourne le succes."""
    if os.name == "nt":
        try:
            import ctypes

            noyau = ctypes.windll.kernel32
            noyau.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            noyau.OpenProcess.restype = ctypes.c_void_p
            noyau.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            noyau.SetPriorityClass.restype = ctypes.c_int
            noyau.CloseHandle.argtypes = [ctypes.c_void_p]
            noyau.CloseHandle.restype = ctypes.c_int
            handle = noyau.OpenProcess(0x00000200 | 0x00001000, False, int(pid))
            if not handle:
                return False
            try:
                return bool(noyau.SetPriorityClass(handle, 0x00004000))
            finally:
                noyau.CloseHandle(handle)
        except (AttributeError, OSError, TypeError, ValueError):
            return False
    try:
        os.setpriority(os.PRIO_PROCESS, int(pid), 10)
        return True
    except (AttributeError, OSError, PermissionError):
        return False


class Superviseur:
    """Superviseur des boucliers : demarrage, surveillance, recalibration."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.processus: dict[str, subprocess.Popen[bytes]] = {}
        self.dernier_recalibrage = time.time()
        self.restarts: dict[str, list[float]] = {}
        self._verrou_recalibration = threading.Lock()
        self._signature_journal_feedback: tuple[Any, ...] | None = None

    def chemin_depot(self, nom: str) -> Path:
        bloc = (self.config.get("repositories", {}) or {}).get(nom, {}) or {}
        return Path(str(bloc.get("path", "")).strip()).expanduser()

    def bloc_depot(self, nom: str) -> dict[str, Any]:
        bloc = (self.config.get("repositories", {}) or {}).get(nom, {}) or {}
        return bloc if isinstance(bloc, dict) else {}

    def noms_depots_configures(self) -> list[str]:
        """Retourne les depots configures dans un ordre deterministe."""
        section = self.config.get("repositories", {}) or {}
        if not isinstance(section, dict):
            return []
        noms = [nom for nom in NOMS_DEPOTS if isinstance(section.get(nom), dict)]
        noms.extend(
            str(nom)
            for nom in section
            if str(nom) not in {"enabled", *NOMS_DEPOTS} and isinstance(section.get(nom), dict)
        )
        return noms

    def preparer_depots(self) -> dict[str, str]:
        """Prepare tous les depots configures sans action hors-ligne."""
        resultat: dict[str, str] = {}
        section = self.config.get("repositories", {}) or {}
        if not isinstance(section, dict):
            return resultat
        noms = self.noms_depots_configures()
        if not section.get("enabled", False):
            for nom in noms:
                resultat[nom] = "hors-ligne (repositories.enabled=false)"
            return resultat
        for nom in noms:
            bloc = self.bloc_depot(nom)
            chemin = Path(str(bloc.get("path", "")).strip()).expanduser()
            url = str(bloc.get("url", "")).strip()
            if not str(chemin) or str(chemin) == ".":
                resultat[nom] = "ignore (chemin vide)"
                continue
            if chemin.exists():
                resultat[nom] = "present (conserve tel quel, aucun pull automatique)"
                continue
            if not url.startswith("https://") and not url.startswith("git@"):
                resultat[nom] = "absent, clone impossible (url invalide)"
                ecrire_journal("depot_absent", depot=nom, path=str(chemin))
                continue
            try:
                code = subprocess.run(
                    ["git", "clone", "--depth", "1", url, str(chemin)],
                    capture_output=True,
                    text=True,
                    check=False,
                ).returncode
            except OSError as erreur:
                resultat[nom] = f"clone echoue ({erreur})"
                ecrire_journal("depot_clone", depot=nom, path=str(chemin), error=str(erreur))
                continue
            resultat[nom] = "clone" if code == 0 else f"clone echoue (code {code})"
            ecrire_journal("depot_clone", depot=nom, path=str(chemin), code=code)
        return resultat

    def _service(
        self,
        *,
        repository: str,
        nom: str,
        chemin: Path,
        commande: list[str],
        cwd: Path,
        continuous: bool,
        autostart: bool,
        requires_explicit: bool = False,
        module: str | None = None,
        repo_root: Path | None = None,
    ) -> dict[str, Any]:
        racine = repo_root if repo_root is not None else self.chemin_depot(repository)
        return {
            "name": nom,
            "repository": repository,
            "path": str(chemin),
            "present": chemin.is_file(),
            "command": commande,
            "cwd": str(cwd),
            "continuous": continuous,
            "autostart": autostart,
            "requires_explicit": requires_explicit,
            "module": module,
            "repo_root": str(racine),
        }

    def services_geres(self) -> dict[str, dict[str, Any]]:
        """Expose les points d'entree reels des quatre briques."""
        python = sys.executable
        lanceur = str(BASE_DIR / "pack_launcher.py")
        services: dict[str, dict[str, Any]] = {}
        console = BASE_DIR / "python_soar" / "local_web_dashboard.py"
        services["pack_dashboard"] = self._service(
            repository="pack",
            nom="pack_dashboard",
            chemin=console,
            commande=[python, str(console)],
            cwd=BASE_DIR,
            continuous=True,
            autostart=True,
            repo_root=BASE_DIR,
        )
        core = self.chemin_depot("core")
        entree_core = core / "swarm_defense" / "cli.py"
        services["core_engine"] = self._service(
            repository="core",
            nom="core_engine",
            chemin=entree_core,
            commande=[
                python,
                lanceur,
                "--sessions",
                "200",
                "--no-plots",
                "--out",
                str(STATE_DIR / "core-smoke"),
            ],
            cwd=core,
            continuous=False,
            autostart=False,
            module="swarm_defense.cli",
        )

        edge = self.chemin_depot("edge")
        entree_honeypot = edge / "python_soar" / "honeypot.py"
        services["edge_honeypot"] = self._service(
            repository="edge",
            nom="edge_honeypot",
            chemin=entree_honeypot,
            commande=[python, lanceur],
            cwd=edge,
            continuous=True,
            autostart=True,
            module="python_soar.honeypot",
        )
        entree_bridge = edge / "python_soar" / "soar_bridge.py"
        commande_bridge = [python, lanceur]
        if not self.config.get("system", {}).get("dry_run", True):
            commande_bridge.append("--enforce")
        services["edge_soar_bridge"] = self._service(
            repository="edge",
            nom="edge_soar_bridge",
            chemin=entree_bridge,
            commande=commande_bridge,
            cwd=edge,
            continuous=True,
            autostart=True,
            module="python_soar.soar_bridge",
        )
        if IS_WINDOWS:
            binaire = edge / "rust_agent" / "target" / "release" / "win_swarm_actuator.exe"
        else:
            binaire = edge / "rust_linux_agent" / "target" / "release" / "linux_swarm_actuator"
        services["edge_rust_actuator"] = self._service(
            repository="edge",
            nom="edge_rust_actuator",
            chemin=binaire,
            commande=[str(binaire), "actuator"],
            cwd=binaire.parent,
            continuous=True,
            autostart=True,
        )
        services["edge_canary_tripwire"] = self._service(
            repository="edge",
            nom="edge_canary_tripwire",
            chemin=binaire,
            commande=[str(binaire), "canary"],
            cwd=binaire.parent,
            continuous=True,
            autostart=False,
            requires_explicit=True,
        )

        audit = self.chemin_depot("audit")
        entree_audit = audit / "audit_win11.py"
        services["win11_audit"] = self._service(
            repository="audit",
            nom="win11_audit",
            chemin=entree_audit,
            commande=[python, str(entree_audit), "--json"],
            cwd=audit,
            continuous=False,
            autostart=False,
        )
        entree_remediation = audit / "scripts" / "setup_defense.ps1"
        services["win11_remediation"] = self._service(
            repository="audit",
            nom="win11_remediation",
            chemin=entree_remediation,
            commande=[
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(entree_remediation),
            ],
            cwd=audit,
            continuous=False,
            autostart=False,
            requires_explicit=True,
        )

        fuzzer = self.chemin_depot("fuzzer")
        entree_fuzzer = fuzzer / "swarm_redteam" / "fuzzer.py"
        services["redteam_fuzzer"] = self._service(
            repository="fuzzer",
            nom="redteam_fuzzer",
            chemin=entree_fuzzer,
            commande=[
                python,
                lanceur,
                "--sessions",
                "20000",
                "--out",
                str(STATE_DIR / "fuzzer"),
            ],
            cwd=fuzzer,
            continuous=False,
            autostart=False,
            module="swarm_redteam.fuzzer",
        )
        return services

    def environnement_enfant(self) -> dict[str, str]:
        env = os.environ.copy()
        systeme = self.config.get("system", {}) or {}
        reseau = self.config.get("network_protection", {}) or {}
        dry_run = bool(systeme.get("dry_run", True))
        env["SWARM_DEFENSE_CONFIG_JSON"] = json.dumps(self.config, ensure_ascii=False)
        env["SWARM_DRY_RUN"] = "1" if dry_run else "0"
        env["SOAR_DRY_RUN"] = "1" if dry_run else "0"
        env["SWARM_IPC_SECRET"] = secret_ipc()
        env["SWARM_IPC_SECRET_PATH"] = str(SECRET_PATH)
        env["SOAR_STATE_DIR"] = str(STATE_DIR / "soar")
        port_honeypot = systeme.get("soar_honeypot_port", reseau.get("honeypot_port"))
        if port_honeypot:
            env["SOAR_HONEYPOT_PORT"] = str(int(port_honeypot))
        port_actuator = systeme.get("soar_actuator_port", reseau.get("actuator_port"))
        if port_actuator:
            env["SOAR_ACTUATOR_PORT"] = str(int(port_actuator))
        return env

    def environnement_service(self, service: dict[str, Any]) -> dict[str, str]:
        """Adapte l'environnement du lanceur au depot et au module de la brique."""
        env = self.environnement_enfant()
        module = service.get("module")
        racine = str(service.get("repo_root") or "").strip()
        if module and racine:
            env["SWARM_PACK_REPO"] = racine
            env["SWARM_PACK_MODULE"] = str(module)
        if service.get("name") == "pack_dashboard":
            tableau = self.config.get("dashboard") or {}
            env["SWARM_PACK_STATE_DIR"] = str(STATE_DIR)
            env["SWARM_PACK_DASHBOARD_HOST"] = str(tableau.get("host") or "127.0.0.1")
            env["SWARM_PACK_DASHBOARD_PORT"] = str(int(tableau.get("port") or 9955))
        return env

    def url_console(self) -> str:
        """URL locale de la page de suivi. Toujours en boucle locale."""
        tableau = self.config.get("dashboard") or {}
        hote = str(tableau.get("host") or "127.0.0.1").strip() or "127.0.0.1"
        if hote not in {"127.0.0.1", "localhost", "::1"}:
            hote = "127.0.0.1"
        port = int(tableau.get("port") or 9955)
        return f"http://{hote}:{port}"

    def _autorise_restart(self, nom: str) -> bool:
        maintenant = time.time()
        historique = [t for t in self.restarts.get(nom, []) if maintenant - t < 60.0]
        seuil = int(
            self.config.get("system", {}).get(
                "max_restarts_per_minute", SEUIL_RESTARTS_PAR_MINUTE
            )
        )
        if len(historique) >= seuil:
            self.restarts[nom] = historique
            return False
        historique.append(maintenant)
        self.restarts[nom] = historique
        return True

    def cycle_watchdog(self) -> list[dict[str, Any]]:
        """Demarre les boucliers continus absents et relance ceux qui se sont arretes."""
        actions: list[dict[str, Any]] = []
        for nom, service in self.services_geres().items():
            if not service["continuous"]:
                actions.append(
                    {
                        "service": nom,
                        "action": "non_supervise",
                        "reason": "commande one-shot",
                    }
                )
                continue
            if not service["autostart"]:
                actions.append(
                    {
                        "service": nom,
                        "action": "non_supervise",
                        "reason": "activation explicite requise",
                    }
                )
                continue
            if not service["present"]:
                actions.append(
                    {
                        "service": nom,
                        "action": "absent",
                        "path": service["path"],
                    }
                )
                continue
            proc = self.processus.get(nom)
            if proc is not None and proc.poll() is None:
                continue
            code = None if proc is None else proc.returncode
            if not self._autorise_restart(nom):
                actions.append({"service": nom, "action": "restart_refuse", "reason": "rate_limit"})
                continue
            depart = time.perf_counter()
            try:
                proc = subprocess.Popen(
                    service["command"],
                    cwd=service["cwd"],
                    env=self.environnement_service(service),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.processus[nom] = proc
                priorite = _appliquer_priorite_below_normal(proc.pid)
                try:
                    code_immediat = proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    code_immediat = None
                latence_ms = (time.perf_counter() - depart) * 1000.0
            except OSError as erreur:
                actions.append({"service": nom, "action": "echec_demarrage", "error": str(erreur)})
                ecrire_journal("service_echec", service=nom, error=str(erreur))
                continue
            if code_immediat is not None:
                self.processus.pop(nom, None)
                actions.append(
                    {
                        "service": nom,
                        "action": "echec_demarrage_rapide",
                        "code": code_immediat,
                        "latence_ms": round(latence_ms, 2),
                    }
                )
                ecrire_journal(
                    "service_echec_demarrage_rapide",
                    service=nom,
                    code=code_immediat,
                    latence_ms=round(latence_ms, 2),
                )
                continue
            actions.append(
                {
                    "service": nom,
                    "action": "demarre" if code is None else "relance",
                    "code_precedent": code,
                    "latence_ms": round(latence_ms, 2),
                    "priorite_below_normal": priorite,
                }
            )
            ecrire_journal(
                "service_" + ("demarre" if code is None else "relance"),
                service=nom,
                code_precedent=code,
                latence_ms=round(latence_ms, 2),
                priorite_below_normal=priorite,
            )
        return actions

    def cycle_feedback_adaptation(self) -> dict[str, Any]:
        """Rafraichit la proposition locale. N'applique aucun confinement."""
        dry_run = bool((self.config.get("system") or {}).get("dry_run", True))
        instantane = snapshot_feedback_loop(STATE_DIR, dry_run=dry_run, write=True)
        revue = instantane.get("operator_review") or {}
        signature = (
            (instantane.get("summary") or {}).get("remark_count", 0),
            revue.get("proposal_status"),
            bool(revue.get("empty")),
            bool(revue.get("stale")),
            ((revue.get("last_decision") or {}).get("decision")),
        )
        if signature != self._signature_journal_feedback:
            ecrire_journal(
                "feedback_proposal_refreshed",
                advisory=True,
                applies_containment=False,
                changes_dry_run=False,
                remark_count=signature[0],
                proposal_status=signature[1],
                empty=signature[2],
                stale=signature[3],
                last_decision=signature[4],
            )
            self._signature_journal_feedback = signature
        return instantane

    def cycle_recalibration(self) -> dict[str, Any] | None:
        """Declenche au plus une recalibration par fenetre configuree."""
        with self._verrou_recalibration:
            systeme = self.config.get("system", {}) or {}
            heures = float(
                systeme.get(
                    "recalibration_window_hours",
                    systeme.get("rolling_recalibration_hours", 24),
                )
            )
            maintenant = time.time()
            if maintenant - self.dernier_recalibrage < heures * 3600.0:
                return None
            self.dernier_recalibrage = maintenant
            calibrateur = Path(self.etat_calibrateur()["calibrateur"])
            detail: dict[str, Any] = {
                "timestamp": self.dernier_recalibrage,
                "calibrateur": str(calibrateur),
                "fenetre_heures": heures,
            }
            if not calibrateur.is_file():
                detail["code"] = None
                detail["note"] = "calibrateur absent dans le depot core : degradation propre"
            else:
                try:
                    resultat = subprocess.run(
                        [sys.executable, str(calibrateur)],
                        capture_output=True,
                        text=True,
                        timeout=600,
                        check=False,
                    )
                    detail["code"] = resultat.returncode
                except (OSError, subprocess.SubprocessError) as erreur:
                    detail["code"] = None
                    detail["note"] = f"calibrateur indisponible : {erreur}"
            ecrire_journal("recalibration", **detail)
            return detail

    def etat_calibrateur(self) -> dict[str, Any]:
        """Presence du calibrateur core, sans l'executer."""
        calibrateur = self.chemin_depot("core") / "tools" / "recalibrate.py"
        return {
            "calibrateur": str(calibrateur),
            "present": calibrateur.is_file(),
        }

    def arreter(self) -> None:
        for nom, proc in self.processus.items():
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
                ecrire_journal("service_arrete", service=nom)
        self.processus.clear()

    def ouvrir_page_suivi(self) -> None:
        """Ouvre la console locale dans le navigateur, sauf CI ou refus explicite."""
        tableau = self.config.get("dashboard") or {}
        if not bool(tableau.get("open_browser", True)):
            return
        if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
            return
        if os.environ.get("SWARM_PACK_NO_BROWSER", "").strip() in {"1", "true", "yes"}:
            return
        url = self.url_console()
        print(f"[CONSOLE] Default tracking page: {url}")
        print(f"[CONSOLE] Page de suivi par defaut : {url}")
        try:
            webbrowser.open(url)
        except OSError as erreur:
            print(f"[CONSOLE] Browser not opened: {erreur}")
            print(f"[CONSOLE] Navigateur non ouvert : {erreur}")

    def tourner_forever(self) -> None:
        systeme = self.config.get("system", {}) or {}
        mode = "OBSERVATION (dry_run)" if systeme.get("dry_run", True) else "PROTECTION ACTIVE"
        horodatage = datetime.now(timezone.utc).isoformat(timespec="seconds")
        print(f"=== PACK AUTONOME DE CYBERDEFENSE [{mode}] | {horodatage} ===")
        print(json.dumps(self.preparer_depots(), ensure_ascii=False, indent=2))
        intervalle = float(systeme.get("watchdog_interval_seconds", 2.0))
        page_ouverte = False
        try:
            while True:
                for action in self.cycle_watchdog():
                    if action["action"] in {"demarre", "relance"}:
                        print(
                            f"[WATCHDOG] {action['service']} : {action['action']} "
                            f"({action['latence_ms']} ms)"
                        )
                    if (
                        not page_ouverte
                        and action.get("service") == "pack_dashboard"
                        and action.get("action") in {"demarre", "relance"}
                    ):
                        self.ouvrir_page_suivi()
                        page_ouverte = True
                self.cycle_feedback_adaptation()
                self.cycle_recalibration()
                time.sleep(intervalle)
        except KeyboardInterrupt:
            print("\n[AUTOPILOT] Clean stop of the shields.")
            print("[AUTOPILOT] Arret propre des boucliers.")
        finally:
            self.arreter()


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(
        description=(
            "Self-managed master supervisor of the cyberdefense pack. "
            "Superviseur maitre autogere du pack de cyberdefense."
        )
    )
    parseur.add_argument(
        "--config",
        type=Path,
        default=None,
        help="YAML configuration path. Chemin du fichier de configuration YAML.",
    )
    parseur.add_argument(
        "--bootstrap-only",
        action="store_true",
        help="Prepare repositories then quit. Prepare les depots puis quitte.",
    )
    parseur.add_argument(
        "--check-only",
        action="store_true",
        help=(
            "Print the JSON plan, including the opening presentation. "
            "Affiche le plan JSON, presentation d'ouverture comprise."
        ),
    )
    parseur.add_argument(
        "--once",
        action="store_true",
        help="Run one watchdog cycle then quit. Execute un seul cycle de watchdog puis quitte.",
    )
    parseur.add_argument(
        "--no-browser",
        action="store_true",
        help=(
            "Do not open the default tracking page in a browser. "
            "N'ouvre pas la page de suivi par defaut dans un navigateur."
        ),
    )
    mode = parseur.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Force observation mode for this launch. Force le mode observation pour ce lancement.",
    )
    mode.add_argument(
        "--enforce",
        action="store_true",
        help=(
            "Enable active child mode; reserved for validated test environments. "
            "Active le mode actif des enfants ; reserve aux environnements de test valides."
        ),
    )
    args = parseur.parse_args(argv)

    config = charger_config(args.config)
    if args.dry_run:
        config["system"]["dry_run"] = True
    if args.enforce:
        config["system"]["dry_run"] = False
    if args.no_browser:
        tableau = dict(config.get("dashboard") or {})
        tableau["open_browser"] = False
        config["dashboard"] = tableau

    superviseur = Superviseur(config)
    if args.bootstrap_only:
        print(json.dumps(superviseur.preparer_depots(), ensure_ascii=False, indent=2))
        return 0
    if args.check_only:
        section_repositories = config.get("repositories", {}) or {}
        plan = {
            "presentation": presentation_pack(),
            "pack": {
                "name": "autonomous-cyber-defense-pack",
                "version": version_pack(),
                "url": PACK_URL,
            },
            "mode": "observation" if config["system"].get("dry_run", True) else "actif",
            "repositories_enabled": bool(section_repositories.get("enabled", False)),
            "repositories": {
                nom: superviseur.bloc_depot(nom)
                for nom in superviseur.noms_depots_configures()
            },
            "depots": superviseur.preparer_depots(),
            "services": superviseur.services_geres(),
            "dashboard": {
                "url": superviseur.url_console(),
                "default_tracking_page": True,
                "open_browser": bool((config.get("dashboard") or {}).get("open_browser", True)),
                "bind": "127.0.0.1",
            },
            "watchdog_interval_seconds": float(
                config.get("system", {}).get("watchdog_interval_seconds", 2.0)
            ),
            "recalibration_window_hours": float(
                config.get("system", {}).get(
                    "recalibration_window_hours",
                    config.get("system", {}).get("rolling_recalibration_hours", 24),
                )
            ),
            "recalibration": superviseur.etat_calibrateur(),
            "feedback_loop": snapshot_feedback_loop(
                STATE_DIR,
                dry_run=bool(config["system"].get("dry_run", True)),
                write=False,
            ),
            "network_protection": config.get("network_protection", {}) or {},
            "secret_ipc_path": str(SECRET_PATH),
            "journal": str(LOG_PATH),
            "journal_tail": lire_journal_recent(LOG_PATH),
        }
        plan["next_safe_action"] = (
            (plan["feedback_loop"].get("operator_review") or {}).get("next_safe_action")
        )
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if args.once:
        try:
            actions = superviseur.cycle_watchdog()
            superviseur.cycle_feedback_adaptation()
            print(json.dumps(actions, ensure_ascii=False, indent=2))
        finally:
            superviseur.arreter()
        return 0
    superviseur.tourner_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
