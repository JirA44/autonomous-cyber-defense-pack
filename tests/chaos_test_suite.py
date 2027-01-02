"""Suite de scenarios adverses du pack autonomous-cyber-defense-pack.

Les tests n'arretent JAMAIS un service systeme reel : les appels systeme sont
simules. Chaque scenario verifie un comportement de securite contractuel.

Execution :
    python tests/chaos_test_suite.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch


def repertoire_tests_defaut() -> Path:
    """Repertoire temporaire des tests : env, sinon D: Windows, sinon /tmp."""
    surcharge = os.environ.get("SWARM_TEST_TMP", "").strip()
    if surcharge:
        return Path(surcharge)
    if os.name == "nt":
        return Path("D:/Temp/user-temp/mammouth")
    return Path("/tmp/mammouth-pack-tests")


RACINE = Path(__file__).resolve().parent.parent
TMP_PAR_DEFAUT = repertoire_tests_defaut()
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "python_soar"))

from endurance_guard import (  # noqa: E402
    MODE_HONEYPOT,
    MODE_KERNEL_DROP,
    QUARANTINE_TIERS_SECONDS,
    ContinuousSiegeEnduranceGuard,
    LongTermSignatureVault,
)
from feedback_reporter import DefenseFeedbackSystem  # noqa: E402
from forensic_chain import TamperEvidentLedger  # noqa: E402
from ipc_auth import IPCAuthenticator  # noqa: E402
from service_shedder import (  # noqa: E402
    IS_WINDOWS as SHEDDER_WINDOWS,
)
from service_shedder import AutonomousServiceShedder  # noqa: E402
from state_sync import StateSync  # noqa: E402
from system_feedback_loop import LocalFeedbackLoop  # noqa: E402

import autopilot  # noqa: E402

RESULTATS: list[tuple[str, bool, str]] = []
JOURNAL_OPERATEUR = Path(autopilot.LOG_PATH)


def console_suivi_ouverte() -> bool:
    """Vrai si la page de suivi 9955 accepte deja une connexion locale."""
    import socket

    sonde = socket.socket()
    try:
        sonde.settimeout(0.5)
        sonde.connect(("127.0.0.1", 9955))
        return True
    except OSError:
        return False
    finally:
        sonde.close()


def isoler_etat_tests() -> Path:
    """Redirige le journal superviseur hors du repertoire operateur."""
    dossier = TMP_PAR_DEFAUT / "swarm_tests_supervisor_state"
    dossier.mkdir(parents=True, exist_ok=True)
    autopilot.LOG_PATH = dossier / "autopilot.jsonl"
    autopilot.SECRET_PATH = dossier / "ipc_secret.key"
    return dossier


isoler_etat_tests()


def scenario(numero: int, titre: str):
    def enveloppe(fonction):
        def executeur():
            debut = time.perf_counter()
            try:
                fonction()
            except AssertionError as erreur:
                RESULTATS.append((f"{numero}. {titre}", False, str(erreur)))
                print(f"[FAIL] Scenario {numero} : {titre}\n       {erreur}")
                return False
            except Exception as erreur:  # noqa: BLE001
                RESULTATS.append((f"{numero}. {titre}", False, f"exception {erreur!r}"))
                print(f"[FAIL] Scenario {numero} : {titre}\n       {erreur!r}")
                return False
            duree = (time.perf_counter() - debut) * 1000.0
            RESULTATS.append((f"{numero}. {titre}", True, f"{duree:.1f} ms"))
            print(f"[PASS] Scenario {numero} : {titre} ({duree:.1f} ms)")
            return True

        executeur.__name__ = fonction.__name__
        return executeur

    return enveloppe


@scenario(1, "Ecriture atomique de l'etat : pas de fichier tronque pour un lecteur concurrent")
def test_01_state_sync_atomique(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_state"
    dossier.mkdir(parents=True, exist_ok=True)
    sync = StateSync(dossier / "runtime_state.json")
    sync.save({"level": 1, "events": [{"ts": time.time(), "message": "test"}]})
    relu = sync.load()
    assert relu["level"] == 1, "etat relu incorrect"
    assert relu["schema_version"] == 1
    sync.merge({"level": 3})
    assert sync.load()["level"] == 3, "merge non persistant"
    restants = list(dossier.glob("*.tmp"))
    assert not restants, f"fichiers temporaires laisses : {restants}"


@scenario(2, "Chaine forensique SHA-256 : toute alteration d'une ligne est detectee")
def test_02_forensic_chain(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_ledger"
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "forensic_ledger.jsonl"
    if fichier.exists():
        fichier.unlink()
    ledger = TamperEvidentLedger(fichier)
    for index in range(5):
        ledger.append_event(level=index, category="test", details={"i": index})
    assert ledger.verify_integrity(), "chaine intacte devrait etre valide"
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    charge = json.loads(lignes[2])
    charge["details"]["i"] = 999
    lignes[2] = json.dumps(charge, ensure_ascii=False)
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    ledger_tampered = TamperEvidentLedger(fichier)
    assert not ledger_tampered.verify_integrity(), "alteration non detectee"
    rupture = ledger_tampered.detect_first_break()
    assert rupture == 2, f"rupture detectee au mauvais index : {rupture}"


@scenario(3, "IPC HMAC : signature invalide et rejeu sont rejetes")
def test_03_ipc_hmac() -> None:
    authentificateur = IPCAuthenticator(secret="secret-de-test-0123456789")
    enveloppe = authentificateur.requete("CUT_WAN", cible="10.0.0.1")
    assert authentificateur.verifier(enveloppe), "enveloppe valide refusee"
    falsifie = dict(enveloppe)
    falsifie["cible"] = "10.0.0.2"
    assert not authentificateur.verifier(falsifie), "signature falsifiee acceptee"
    assert not authentificateur.verifier({"action": "CUT_WAN"}), "enveloppe sans signature acceptee"
    ancien = authentificateur.signer({"action": "TEST"})
    ancien["ts"] = time.time() - 4000
    assert not authentificateur.verifier(ancien), "message hors fenetre accepte"


@scenario(4, "Le delestage epargne les services proteges, meme au palier L4")
def test_04_service_shedding_whitelist(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_shedder"
    dossier.mkdir(parents=True, exist_ok=True)
    os.environ["SWARM_DEFENSE_CONFIG_JSON"] = json.dumps(
        {
            "service_shedding": {
                "enabled": True,
                "protected_critical_services": ["WireGuardTunnel$wg0", "postgresql-x64-16"],
            }
        }
    )
    try:
        shedder = AutonomousServiceShedder(dry_run=False)
        if SHEDDER_WINDOWS:
            secondaires = ("SSDPSRV", "WinRM", "LanmanServer")
            critiques = ("EventLog", "mpssvc")
        else:
            secondaires = ("avahi-daemon", "ssh", "smbd")
            critiques = ("systemd-journald", "dbus")
        en_fonction = {
            *secondaires,
            *critiques,
            "WireGuardTunnel$wg0",
            "postgresql-x64-16",
        }
        arretes: list[str] = []

        def faux_running(svc: str) -> bool:
            return svc in en_fonction

        def faux_run(cmd, **kwargs):
            ligne = " ".join(cmd) if isinstance(cmd, list) else str(cmd)
            for svc in tuple(en_fonction):
                if svc in ligne and ("Stop-Service" in ligne or " stop " in ligne):
                    arretes.append(svc)
                    en_fonction.discard(svc)

            class Resultat:
                returncode = 0
                stdout = "Running"
                stderr = ""

            return Resultat()

        with patch.object(shedder, "_is_service_running", side_effect=faux_running), patch(
            "service_shedder.subprocess.run", side_effect=faux_run
        ):
            shedder.apply_level_shedding(level=4)

        for critique in critiques:
            assert shedder._is_protected(critique), f"{critique} doit etre protege en dur"
            assert critique in en_fonction, f"service vital arrete : {critique}"
        assert shedder._is_protected("WireGuardTunnel$wg0"), "le VPN declare doit etre protege"
        assert "WireGuardTunnel$wg0" in en_fonction, "VPN admin arrete"
        assert "postgresql-x64-16" in en_fonction, "base critique arretee"
        for attendu in secondaires:
            assert attendu in arretes, f"service secondaire {attendu} non arrete"
        assert set(shedder.stopped_by_us) == set(arretes), "registre incoherent avec les arrets reels"
    finally:
        os.environ.pop("SWARM_DEFENSE_CONFIG_JSON", None)


@scenario(5, "Le feedback enregistre la remarque et applique l'exception locale")
def test_05_feedback_reporter(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_feedback"
    dossier.mkdir(parents=True, exist_ok=True)
    systeme = DefenseFeedbackSystem(dossier)
    systeme.submit_critique(
        category="FALSE_POSITIVE",
        system_context="Windows 11 + OneDrive",
        description="OneDrive lit le fichier canary et declenche une alerte",
        whitelisted_process="onedrive.exe",
        whitelisted_ip="192.168.1.50",
    )
    exceptions = systeme.exceptions()
    assert "onedrive.exe" in exceptions["whitelisted_processes"], "exception processus non appliquee"
    assert "192.168.1.50" in exceptions["whitelisted_ips"], "exception IP non appliquee"
    assert systeme.est_exception(processus="ONEDRIVE.EXE"), "recherche d'exception insensible a la casse"
    assert systeme.feedback_log.exists(), "journal de remarques absent"
    assert systeme.feedback_log.read_text(encoding="utf-8").strip(), "journal vide"


@scenario(6, "Console locale : un POST sans jeton CSRF est refuse")
def test_06_dashboard_csrf(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_dashboard"
    dossier.mkdir(parents=True, exist_ok=True)
    os.environ["SWARM_PACK_STATE_DIR"] = str(dossier)
    try:
        import importlib

        import local_web_dashboard

        importlib.reload(local_web_dashboard)
        serveur = local_web_dashboard.build_server(port=19955)
        import threading
        import urllib.error
        import urllib.request

        thread = threading.Thread(target=serveur.serve_forever, daemon=True)
        thread.start()
        try:
            requete = urllib.request.Request(
                "http://127.0.0.1:19955/api/action",
                data=json.dumps({"action": "CUT_WAN"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(requete, timeout=25)
                raise AssertionError("POST sans jeton CSRF accepte")
            except urllib.error.HTTPError as erreur:
                assert erreur.code == 403, f"code inattendu : {erreur.code}"

            requete = urllib.request.Request(
                "http://127.0.0.1:19955/api/action",
                data=json.dumps({"action": "CUT_WAN"}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-CSRF-Token": local_web_dashboard.JETON_CSRF,
                    "Host": "127.0.0.1:19955",
                },
                method="POST",
            )
            with urllib.request.urlopen(requete, timeout=25) as reponse:
                assert reponse.status == 200, f"POST valide refuse : {reponse.status}"
            assert (dossier / "manual_override.cmd").read_text(encoding="utf-8") == "CUT_WAN"
            with urllib.request.urlopen("http://127.0.0.1:19955/", timeout=25) as page:
                html = page.read().decode("utf-8")
            anglais = html.find("Autonomous Cyber Defense - Local Offline Console")
            francais = html.find("Console locale hors-ligne")
            assert anglais != -1 and francais != -1, "console sans titres de suivi"
            assert anglais < francais, "le francais precede l'anglais sur la console"
            assert "Default tracking page" in html, "page de suivi par defaut absente"
            assert "observation" in html.lower(), "mode observation absent de la page"
            assert "Operator status" in html, "statut operateur absent"
            assert "Statut operateur" in html, "statut operateur francais absent"
            assert "Save the remark locally" in html, "libelle honnete de remarque absent"
            assert "apply the exception" not in html, "libelle d'application encore present"
            assert "Waiting for telemetry" not in html, "journal encore presente comme telemetrie"
            requete_hote = urllib.request.Request(
                "http://127.0.0.1:19955/",
                headers={"Host": "evil.example:19955"},
            )
            try:
                urllib.request.urlopen(requete_hote, timeout=25)
                raise AssertionError("Host non local accepte")
            except urllib.error.HTTPError as erreur:
                assert erreur.code == 403, f"Host non local : {erreur.code}"
            try:
                local_web_dashboard.build_server(host="0.0.0.0", port=19956)
                raise AssertionError("ecoute hors boucle locale acceptee")
            except OSError:
                pass
            assert dossier == local_web_dashboard.STATE_DIR, "etat console hors SWARM_PACK_STATE_DIR"
            env_refuse = dict(os.environ)
            env_refuse["SWARM_PACK_STATE_DIR"] = str(dossier)
            env_refuse["SWARM_PACK_DASHBOARD_HOST"] = "0.0.0.0"
            refuse = subprocess.run(
                [sys.executable, str(RACINE / "python_soar" / "local_web_dashboard.py")],
                capture_output=True,
                text=True,
                env=env_refuse,
                timeout=25,
                check=False,
            )
            assert refuse.returncode != 0, "hote non local n'a pas ete refuse"
            import socket

            occupant = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            occupant.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            occupant.bind(("127.0.0.1", 19956))
            occupant.listen(1)
            try:
                env_occupe = dict(os.environ)
                env_occupe["SWARM_PACK_STATE_DIR"] = str(dossier)
                env_occupe["SWARM_PACK_DASHBOARD_HOST"] = "127.0.0.1"
                env_occupe["SWARM_PACK_DASHBOARD_PORT"] = "19956"
                occupe = subprocess.run(
                    [sys.executable, str(RACINE / "python_soar" / "local_web_dashboard.py")],
                    capture_output=True,
                    text=True,
                    env=env_occupe,
                    timeout=25,
                    check=False,
                )
                assert occupe.returncode != 0, "port occupe n'a pas fait echouer le demarrage"
                temoin = socket.create_connection(("127.0.0.1", 19956), timeout=2)
                temoin.close()
            finally:
                occupant.close()
        finally:
            serveur.shutdown()
            serveur.server_close()
    finally:
        os.environ.pop("SWARM_PACK_STATE_DIR", None)


@scenario(7, "Endurance siege continu : 200 000 IP sans fuite memoire, back-off et Kernel DROP")
def test_07_endurance_siege() -> None:
    plafond = 65536
    garde = ContinuousSiegeEnduranceGuard(max_entries=plafond, honeypot_max_conns=500)
    for index in range(200000):
        ip = f"10.{(index >> 16) & 255}.{(index >> 8) & 255}.{index & 255}"
        garde.register_quarantine(ip, active_honeypot_conns=100)
    assert len(garde.active_quarantines) == plafond, f"fuite memoire : {len(garde.active_quarantines)}"
    assert len(garde.offense_history) == plafond, f"historique non borne : {len(garde.offense_history)}"

    recidiviste = "198.51.100.42"
    premier = garde.register_quarantine(recidiviste, active_honeypot_conns=50)
    assert premier["ttl_seconds"] == QUARANTINE_TIERS_SECONDS[0], "premier palier de quarantaine incorrect"
    assert premier["mode"] == MODE_HONEYPOT, "premier passage en honeypot incorrect"
    second = garde.register_quarantine(recidiviste, active_honeypot_conns=50)
    assert second["ttl_seconds"] == QUARANTINE_TIERS_SECONDS[1], "second palier incorrect"
    assert second["mode"] == MODE_KERNEL_DROP, "bascule Kernel DROP absente a la recidive"
    troisieme = garde.register_quarantine(recidiviste, active_honeypot_conns=50)
    assert troisieme["ttl_seconds"] == QUARANTINE_TIERS_SECONDS[2], "troisieme palier incorrect"

    sous_charge = garde.register_quarantine("203.0.113.99", active_honeypot_conns=550)
    assert sous_charge["mode"] == MODE_KERNEL_DROP, "bascule Kernel DROP absente sous saturation honeypot"


@scenario(8, "Rehabilitation : seules les quarantaines expirees sont liberees")
def test_08_rehabilitation() -> None:
    garde = ContinuousSiegeEnduranceGuard(max_entries=1024, honeypot_max_conns=500)
    expiree = garde.register_quarantine("192.0.2.1")
    garde.active_quarantines["192.0.2.1"] = time.time() - 10
    garde.register_quarantine("192.0.2.2")
    liberees = garde.pop_expired_quarantines()
    assert liberees == ["192.0.2.1"], f"liberation incorrecte : {liberees}"
    assert "192.0.2.2" in garde.active_quarantines, "quarantaine valide prematurely liberee"
    assert expiree["ttl_seconds"] > 0


@scenario(9, "Double memoire : IP oubliee 24 h max, signature d'outil gardee 180 jours")
def test_09_double_memoire(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_signatures"
    dossier.mkdir(parents=True, exist_ok=True)
    coffre = LongTermSignatureVault(dossier / "permanent_signatures.json")
    assert QUARANTINE_TIERS_SECONDS[-1] == 86400, "la duree maximale d'IP doit rester 24 h"
    assert coffre.ban_attacker_signature("e7d705a3286e19ea42f587b344ee6865"), "signature refusee a tort"
    assert coffre.is_known_attacker_tool("e7d705a3286e19ea42f587b344ee6865"), "signature non reconnue"
    assert not coffre.ban_attacker_signature("t13d1500_chrome"), "signature navigateur generique acceptee"
    assert not coffre.is_known_attacker_tool("t13d1500_chrome"), "navigateur marque comme attaquant"
    recharge = LongTermSignatureVault(dossier / "permanent_signatures.json")
    assert recharge.is_known_attacker_tool("e7d705a3286e19ea42f587b344ee6865"), "signature perdue"


@scenario(10, "Rotation forensique : archives compressees et chaine continue")
def test_10_rotation_forensique(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_rotation"
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "forensic_ledger.jsonl"
    for ancien in dossier.glob("forensic_ledger*"):
        ancien.unlink()
    ledger = TamperEvidentLedger(fichier, max_bytes=2048, max_archives=3)
    for index in range(40):
        ledger.append_event(level=index % 4, category="siege", details={"i": index})
    archives = list(dossier.glob("forensic_ledger_*.jsonl.gz"))
    assert archives, "aucune archive creee"
    assert ledger.verify_integrity(), "chaine rompue apres rotation"
    assert len(archives) <= 3, f"archives non purgees : {len(archives)}"
    fichier.write_text(fichier.read_text(encoding="utf-8") + '{"entry_hash": "faux"}\n', encoding="utf-8")
    ledger_tampered = TamperEvidentLedger(fichier, max_bytes=2048, max_archives=3)
    assert not ledger_tampered.verify_integrity(), "alteration non detectee apres rotation"


@scenario(11, "Depots : les quatre briques sont enumeratees et le mode hors-ligne ne lance rien")
def test_11_repositories_hors_ligne(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_repositories"
    dossier.mkdir(parents=True, exist_ok=True)
    config = {
        "repositories": {
            "enabled": False,
            "core": {"path": str(dossier / "core"), "url": "https://example.invalid/core"},
            "edge": {"path": str(dossier / "edge"), "url": "https://example.invalid/edge"},
            "audit": {"path": str(dossier / "audit"), "url": "https://example.invalid/audit"},
            "fuzzer": {"path": str(dossier / "fuzzer"), "url": "https://example.invalid/fuzzer"},
        }
    }
    superviseur = autopilot.Superviseur(config)
    with patch.object(autopilot.subprocess, "run", side_effect=AssertionError("appel reseau interdit")):
        resultat = superviseur.preparer_depots()
    assert set(resultat) == {"core", "edge", "audit", "fuzzer"}, f"depots non exhaustifs : {resultat}"
    assert all("hors-ligne" in valeur for valeur in resultat.values()), f"mode hors-ligne : {resultat}"


@scenario(12, "Configuration : le repli YAML sans PyYAML preserve les dictionnaires et listes imbriques")
def test_12_yaml_simple(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_yaml"
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "config.yaml"
    fichier.write_text(
        "system:\n"
        "  dry_run: true\n"
        "repositories:\n"
        "  enabled: false\n"
        "  core:\n"
        "    path: D:/Code/core\n"
        "network_protection:\n"
        "  allowed_public_ports: [80, 443, 8080]\n"
        "service_shedding:\n"
        "  protected_critical_services:\n"
        "    - EventLog\n"
        "    - BFE\n",
        encoding="utf-8",
    )
    charge = autopilot._yaml_simple(fichier)
    assert charge["system"]["dry_run"] is True
    assert charge["repositories"]["core"]["path"] == "D:/Code/core"
    assert charge["network_protection"]["allowed_public_ports"] == [80, 443, 8080]
    assert charge["service_shedding"]["protected_critical_services"] == ["EventLog", "BFE"]


@scenario(13, "Services : les points d'entree reels des quatre briques sont exposes")
def test_13_points_entree_quatre_briques(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_services"
    chemins = {
        "core": dossier / "core",
        "edge": dossier / "edge",
        "audit": dossier / "audit",
        "fuzzer": dossier / "fuzzer",
    }
    entrees = {
        "core": chemins["core"] / "swarm_defense" / "cli.py",
        "edge_honeypot": chemins["edge"] / "python_soar" / "honeypot.py",
        "edge_soar_bridge": chemins["edge"] / "python_soar" / "soar_bridge.py",
        "audit": chemins["audit"] / "audit_win11.py",
        "fuzzer": chemins["fuzzer"] / "swarm_redteam" / "fuzzer.py",
    }
    for chemin in entrees.values():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text("# point d'entree\n", encoding="utf-8")
    superviseur = autopilot.Superviseur(
        {
            "repositories": {
                "enabled": False,
                "core": {"path": str(chemins["core"])},
                "edge": {"path": str(chemins["edge"])},
                "audit": {"path": str(chemins["audit"])},
                "fuzzer": {"path": str(chemins["fuzzer"])},
            }
        }
    )
    services = superviseur.services_geres()
    for nom in ("core_engine", "edge_honeypot", "edge_soar_bridge", "win11_audit", "redteam_fuzzer"):
        assert nom in services, f"point d'entree absent : {nom}"
        assert services[nom]["present"] is True, f"point d'entree non detecte : {nom}"
    assert services["core_engine"]["continuous"] is False
    assert services["win11_audit"]["continuous"] is False
    assert services["redteam_fuzzer"]["continuous"] is False
    console = services["pack_dashboard"]
    assert console["present"] is True, "console locale absente du pack"
    assert console["continuous"] is True, "console locale non continue"
    assert console["autostart"] is True, "console locale non demarree par defaut"
    assert console["command"][-1].endswith("local_web_dashboard.py"), "commande console incorrecte"
    env_console = superviseur.environnement_service(console)
    assert env_console.get("SWARM_PACK_STATE_DIR"), "etat console absent de l'environnement"
    script_console = str(RACINE / "python_soar" / "local_web_dashboard.py")
    sonde_import = subprocess.run(
        [
            sys.executable,
            "-c",
            "import runpy, sys; runpy.run_path(sys.argv[1], run_name='not_main')",
            script_console,
        ],
        cwd=str(RACINE),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert sonde_import.returncode == 0, (
        f"console non importable avec l'interpreteur isole : {sonde_import.stderr[-800:]}"
    )


@scenario(14, "Watchdog : les commandes one-shot ne sont pas supervisees et la priorite enfant est reduite")
def test_14_watchdog_priorite() -> None:
    import ctypes
    import subprocess

    if os.name == "nt":
        constante = 0x00004000
        noyau = ctypes.windll.kernel32
        noyau.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        noyau.OpenProcess.restype = ctypes.c_void_p
        noyau.GetPriorityClass.argtypes = [ctypes.c_void_p]
        noyau.GetPriorityClass.restype = ctypes.c_ulong
        noyau.CloseHandle.argtypes = [ctypes.c_void_p]
    else:
        constante = 10

    enfant = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        autopilot._appliquer_priorite_below_normal(enfant.pid)
        if os.name == "nt":
            handle = noyau.OpenProcess(0x1000, False, enfant.pid)
            assert handle, "handle du processus enfant indisponible"
            try:
                priorite = int(noyau.GetPriorityClass(handle))
            finally:
                noyau.CloseHandle(handle)
            assert priorite == constante, f"priorite Windows incorrecte : {priorite}"
        else:
            priorite = os.getpriority(os.PRIO_PROCESS, enfant.pid)
            assert priorite == constante, f"priorite POSIX incorrecte : {priorite}"
    finally:
        enfant.terminate()
        try:
            enfant.wait(timeout=3)
        except subprocess.TimeoutExpired:
            enfant.kill()
            enfant.wait(timeout=3)


@scenario(15, "Recalibration : un seul cycle par fenetre et degradation propre si l'outil est absent")
def test_15_recalibration_fenetre(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_recalibration"
    dossier.mkdir(parents=True, exist_ok=True)
    superviseur = autopilot.Superviseur(
        {
            "system": {"recalibration_window_hours": 24},
            "repositories": {
                "enabled": False,
                "core": {"path": str(dossier / "core")},
            },
        }
    )
    superviseur.dernier_recalibrage = 0.0
    premier = superviseur.cycle_recalibration()
    assert premier is not None, "cycle de recalibration non declenche"
    assert premier["code"] is None
    assert "absent" in str(premier.get("note", "")).lower()
    second = superviseur.cycle_recalibration()
    assert second is None, "deuxieme cycle declenche dans la meme fenetre"
    etat = superviseur.etat_calibrateur()
    assert etat["present"] is False, "calibrateur fantome detecte"
    deja_ouverte = console_suivi_ouverte()
    plan = subprocess.run(
        [sys.executable, str(RACINE / "autopilot.py"), "--check-only"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
    )
    assert plan.returncode == 0, plan.stderr
    charge = json.loads(plan.stdout)
    assert charge["pack"]["url"] == autopilot.PACK_URL
    assert charge["pack"]["version"] == autopilot.version_pack()
    assert "present" in charge["recalibration"]
    assert charge["mode"] == "observation"
    tableau = charge.get("dashboard") or {}
    assert tableau.get("url") == "http://127.0.0.1:9955", f"URL de suivi absente : {tableau}"
    assert tableau.get("default_tracking_page") is True, "page de suivi par defaut non annoncee"
    assert tableau.get("bind") == "127.0.0.1", "liaison console hors boucle locale"
    assert "pack_dashboard" in (charge.get("services") or {}), "pack_dashboard absent du plan"
    assert charge["services"]["pack_dashboard"]["autostart"] is True
    if not deja_ouverte:
        assert not console_suivi_ouverte(), "--check-only a demarre la console"
    readme = (RACINE / "README.md").read_text(encoding="utf-8")
    pos_en = readme.find("## English")
    pos_fr = readme.find("## Français")
    assert pos_en != -1 and pos_fr != -1, "README sans sections English/Francais"
    assert pos_en < pos_fr, "README: le francais precede l'anglais"
    assert "0.1.14" in readme
    assert "python pack_cli.py" in readme
    assert "http://127.0.0.1:9955" in readme
    assert "Autonomous Cyber Defense - Local Offline Console" in readme
    assert "Console locale hors-ligne" in readme
    sert = readme.find("### What it is for")
    marche = readme.find("### How it works")
    resultats = readme.find("### Results")
    assert 0 <= sert < marche < resultats < pos_fr, "presentation anglaise incomplete ou mal placee"
    sert_fr = readme.find("### À quoi ça sert")
    marche_fr = readme.find("### Comment ça marche")
    resultats_fr = readme.find("### Résultats")
    assert pos_fr < sert_fr < marche_fr < resultats_fr, "presentation francaise incomplete ou mal placee"
    presentation = charge.get("presentation") or {}
    assert presentation.get("language_order") == ["en", "fr"]
    assert "not a production shield" in presentation["en"]["what_it_is_for"]
    assert "dry_run: true" in presentation["en"]["how_it_works"]
    assert presentation["en"]["results"]["end_to_end_real_traffic_latency"] == "not measured"
    assert presentation["en"]["results"]["production_qualification"] == "not qualified"
    assert presentation["en"]["results"]["contract_tests"].startswith("27/27")
    assert "cli" in charge and "mcp" in charge and "ai_models" in charge
    runtime_plan = ((charge.get("ai_models") or {}).get("runtime") or {})
    assert "stale" in runtime_plan, "indicateur stale absent de l inventaire check-only"
    assert runtime_plan.get("inventory_source") in {"live", "last_good", "none"}
    assert (charge.get("mcp") or {}).get("allow_enforce") is False
    assert charge.get("next_safe_action"), "prochaine action sure absente du plan"
    assert (charge.get("next_safe_action") or {}).get("changes_dry_run") is False
    assert "journal_tail" in charge, "journal local absent du plan check-only"
    assert "journal_omitted_test_leftovers" in charge, "compte des restes de tests absent"
    assert all("fake_service" not in str(item.get("message") or "") for item in charge["journal_tail"])
    assert next(iter(charge.keys())) == "presentation"
    for relatif in (
        "docs/GUIDE_OPERATIONNEL.md",
        "docs/RUNBOOK.md",
        "docs/EXECUTIVE_SUMMARY.md",
        "GOVERNANCE.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "MAINTAINERS.md",
    ):
        texte = (RACINE / relatif).read_text(encoding="utf-8")
        debut_en = texte.find("## English")
        debut_fr = texte.find("## Français")
        assert debut_en != -1 and debut_fr != -1, f"{relatif} sans sections English/Francais"
        assert debut_en < debut_fr, f"{relatif}: le francais precede l'anglais"
    for relatif in (
        "docs/GUIDE_OPERATIONNEL.md",
        "docs/RUNBOOK.md",
        "docs/EXECUTIVE_SUMMARY.md",
    ):
        texte = (RACINE / relatif).read_text(encoding="utf-8")
        debut_en = texte.find("## English")
        debut_fr = texte.find("## Français")
        sert = texte.find("### What it is for")
        marche = texte.find("### How it works")
        resultats = texte.find("### Results")
        assert debut_en < sert < marche < resultats < debut_fr, f"{relatif}: presentation EN mal placee"
        sert_fr = texte.find("### À quoi ça sert")
        marche_fr = texte.find("### Comment ça marche")
        resultats_fr = texte.find("### Résultats")
        assert debut_fr < sert_fr < marche_fr < resultats_fr, f"{relatif}: presentation FR mal placee"
    dashboard = (RACINE / "python_soar" / "local_web_dashboard.py").read_text(encoding="utf-8")
    tui = (RACINE / "python_soar" / "tui_dashboard.py").read_text(encoding="utf-8")
    ordre_en = (
        dashboard.find("What it is for"),
        dashboard.find("How it works"),
        dashboard.find("Results"),
    )
    ordre_fr = (
        dashboard.find("À quoi ça sert"),
        dashboard.find("Comment ça marche"),
        dashboard.find("Résultats"),
    )
    assert ordre_en[0] < ordre_en[1] < ordre_en[2]
    assert ordre_fr[0] < ordre_fr[1] < ordre_fr[2]
    assert "What it is for" in tui and "A quoi ca sert" in tui
    assert "not measured" in tui and "non mesure" in tui


@scenario(16, "Fuzzing IPC : les mutations d'enveloppe sont rejetees sauf la signature originale")
def test_16_fuzzing_ipc() -> None:
    authentificateur = IPCAuthenticator(secret="secret-de-fuzzing-0123456789")
    originale = authentificateur.requete("ESCALATE", level=3, target_ip="203.0.113.10")
    assert authentificateur.verifier(originale)
    mutations = [
        {**originale, "level": 4},
        {**originale, "target_ip": "198.51.100.5"},
        {**originale, "nonce": "0" * 32},
        {**originale, "sig": "0" * 64},
    ]
    for mutation in mutations:
        assert not authentificateur.verifier(mutation), "mutation IPC acceptee"


@scenario(17, "NAT et canary : les seuils restent declares, jamais appliques implicitement")
def test_17_nat_canary(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_nat_canary"
    edge = dossier / "edge"
    if os.name == "nt":
        binaire = edge / "rust_agent" / "target" / "release" / "win_swarm_actuator.exe"
    else:
        binaire = edge / "rust_linux_agent" / "target" / "release" / "linux_swarm_actuator"
    binaire.parent.mkdir(parents=True, exist_ok=True)
    binaire.write_bytes(b"fake")
    superviseur = autopilot.Superviseur(
        {
            "network_protection": {"nat_entropy_threshold": 1.2},
            "repositories": {
                "enabled": False,
                "edge": {"path": str(edge)},
            },
        }
    )
    assert superviseur.config["network_protection"]["nat_entropy_threshold"] == 1.2
    services = superviseur.services_geres()
    assert services["edge_canary_tripwire"]["present"] is True
    assert services["edge_canary_tripwire"]["autostart"] is False
    assert services["edge_canary_tripwire"]["requires_explicit"] is True


@scenario(18, "Escalade L1-L4 : les quatre paliers existent et les services critiques restent proteges")
def test_18_escalade_l1_l4() -> None:
    from service_shedder import HARDCODED_CORE_PROTECTION, SHEDDING_POLICY

    assert set(SHEDDING_POLICY) == {1, 2, 3, 4}
    protections = {nom.lower() for nom in HARDCODED_CORE_PROTECTION}
    for critique in ("eventlog", "bfe", "mpssvc", "remote registry", "w32time"):
        assert critique in protections, f"service critique non protege : {critique}"


@scenario(19, "Watchdog : un enfant qui quitte immediatement est signale au lieu d'etre declare demarre")
def test_19_watchdog_echec_demarrage_rapide() -> None:
    class FauxProcess:
        pid = 424242
        returncode = 3

        def poll(self):
            return 3

        def wait(self, timeout=None):
            return 3

        def terminate(self):
            return None

        def kill(self):
            return None

    class SuperviseurTest(autopilot.Superviseur):
        def services_geres(self):
            return {
                "fake_service": {
                    "name": "fake_service",
                    "repository": "test",
                    "path": "fake",
                    "present": True,
                    "command": ["fake"],
                    "cwd": str(RACINE),
                    "continuous": True,
                    "autostart": True,
                    "requires_explicit": False,
                    "module": None,
                    "repo_root": str(RACINE),
                }
            }

    superviseur = SuperviseurTest({"repositories": {"enabled": False}})
    with patch.object(autopilot.subprocess, "Popen", return_value=FauxProcess()):
        actions = superviseur.cycle_watchdog()
    assert len(actions) == 1, f"action inattendue : {actions}"
    assert actions[0]["action"] == "echec_demarrage_rapide", f"echec non signale : {actions[0]}"
    assert actions[0]["code"] == 3, f"code de sortie absent : {actions[0]}"
    assert "fake_service" not in superviseur.processus, "enfant mort conserve dans le registre"


@scenario(20, "Lanceur : les modules des depots sont importables meme avec un interpreteur en mode isole")
def test_20_lanceur_import_module() -> None:
    env = dict(os.environ)
    env["SWARM_PACK_REPO"] = str(RACINE)
    env["SWARM_PACK_MODULE"] = "pack_selftest"
    resultat = subprocess.run(
        [sys.executable, str(RACINE / "pack_launcher.py")],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert resultat.returncode == 0, f"lanceur en echec : {resultat.stderr[-800:]}"
    assert "PACK_SELFTEST_OK" in resultat.stdout, "sortie du module absente"

    superviseur = autopilot.Superviseur(
        {"repositories": {"enabled": False}, "system": {"dry_run": True}}
    )
    services = superviseur.services_geres()
    for nom in ("core_engine", "edge_honeypot", "edge_soar_bridge", "redteam_fuzzer"):
        service = services[nom]
        assert service["module"], f"module absent pour {nom}"
        assert service["command"][1].endswith("pack_launcher.py"), f"lanceur absent pour {nom}"
        env_service = superviseur.environnement_service(service)
        assert env_service["SWARM_PACK_REPO"] == service["repo_root"]
        assert env_service["SWARM_PACK_MODULE"] == service["module"]
        assert env_service["SWARM_DRY_RUN"] == "1"


@scenario(21, "Smoke core : la commande one-shot configuree s'execute reellement sans erreur")
def test_21_smoke_core_executable() -> None:
    superviseur = autopilot.Superviseur(autopilot.charger_config())
    service = superviseur.services_geres()["core_engine"]
    if not service["present"]:
        raise AssertionError("depot core absent : commande non verifiable sur cette machine")
    env = superviseur.environnement_service(service)
    resultat = subprocess.run(
        service["command"],
        cwd=service["cwd"],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert resultat.returncode == 0, (
        f"smoke core en echec (code {resultat.returncode}) : {resultat.stderr[-800:]}"
    )


@scenario(22, "Retour local : persistance, proposition consultative, dry_run inchange")
def test_22_feedback_adaptation_loop(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_feedback_loop"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in (
        "feedback_audit.jsonl",
        "local_exceptions.json",
        "system_profile.json",
        "adaptation_proposal.json",
        "proposal_operator_notes.jsonl",
        "manual_override.cmd",
        "autopilot.jsonl",
    ):
        cible = dossier / nom
        if cible.exists():
            cible.unlink()
    config_avant = autopilot.charger_config()
    assert config_avant["system"]["dry_run"] is True, "le pack n'est plus en observation"
    assert (config_avant.get("siem_telemetry") or {}).get("enabled") is False
    systeme = DefenseFeedbackSystem(dossier)
    systeme.submit_critique(
        category="FALSE_POSITIVE",
        system_context="Windows 11 + OneDrive",
        description="OneDrive lit un fichier temoin pendant l'observation",
        whitelisted_process="onedrive.exe",
    )
    boucle = LocalFeedbackLoop(dossier, dry_run=True)
    premier = boucle.snapshot(write=False)
    assert premier["summary"]["remark_count"] >= 1, "remarque non relue"
    assert not (dossier / "adaptation_proposal.json").exists(), "snapshot lecture a ecrit"
    instantane = boucle.refresh()
    assert (dossier / "system_profile.json").is_file(), "profil systeme non persiste"
    assert (dossier / "adaptation_proposal.json").is_file(), "proposition non persistee"
    profil = json.loads((dossier / "system_profile.json").read_text(encoding="utf-8"))
    assert profil.get("machine_label"), "label machine absent"
    assert profil.get("secrets_collected") is False
    assert "hostname" not in profil
    proposition = instantane["proposal"]
    assert proposition["advisory"] is True
    assert proposition["applies_containment"] is False
    assert proposition["changes_dry_run"] is False
    assert proposition["enables_enforce"] is False
    assert proposition["production_tuning"] is False
    notes = " ".join(proposition.get("observation_notes") or [])
    assert "OneDrive" in notes or "onedrive" in notes.lower(), "proposition sans le contexte local"
    candidats = proposition.get("exception_candidates") or []
    assert any(item.get("value") == "onedrive.exe" for item in candidats), "candidat d'exception absent"
    superviseur = autopilot.Superviseur({"system": {"dry_run": True}})
    with patch.object(autopilot, "STATE_DIR", dossier), patch.object(
        autopilot, "LOG_PATH", dossier / "autopilot.jsonl"
    ):
        cycle = superviseur.cycle_feedback_adaptation()
        superviseur.cycle_feedback_adaptation()
        journal_cycle = (dossier / "autopilot.jsonl").read_text(encoding="utf-8")
        assert journal_cycle.count("feedback_proposal_refreshed") == 1, (
            "rafraichissement identique reecrit dans le journal"
        )
    assert cycle["applies_containment"] is False
    assert cycle["changes_dry_run"] is False
    assert superviseur.config["system"]["dry_run"] is True, "l'adaptation a quitte l'observation"
    assert not (dossier / "manual_override.cmd").exists(), "l'adaptation a ecrit une commande"
    config_apres = autopilot.charger_config()
    assert config_apres["system"]["dry_run"] is True, "config.yaml dry_run a change"
    env_plan = dict(os.environ)
    env_plan["SWARM_PACK_STATE_DIR"] = str(dossier)
    deja_ouverte = console_suivi_ouverte()
    plan = subprocess.run(
        [sys.executable, str(RACINE / "autopilot.py"), "--check-only"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env_plan,
    )
    assert plan.returncode == 0, plan.stderr
    charge = json.loads(plan.stdout)
    boucle_plan = charge.get("feedback_loop") or {}
    assert boucle_plan.get("advisory") is True, "plan sans boucle consultative"
    assert boucle_plan.get("local_only") is True
    assert boucle_plan.get("telemetry_upload") is False
    assert boucle_plan.get("changes_dry_run") is False
    assert (boucle_plan.get("summary") or {}).get("remark_count", 0) >= 1
    assert charge["mode"] == "observation"
    if not deja_ouverte:
        assert not console_suivi_ouverte(), "--check-only a demarre la console"


@scenario(23, "Revue operateur : proposition lisible, note locale, dry_run inchange")
def test_23_operator_proposal_review(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_proposal_review"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in (
        "feedback_audit.jsonl",
        "local_exceptions.json",
        "system_profile.json",
        "adaptation_proposal.json",
        "proposal_operator_notes.jsonl",
        "manual_override.cmd",
    ):
        cible = dossier / nom
        if cible.exists():
            cible.unlink()
    config_avant = autopilot.charger_config()
    assert config_avant["system"]["dry_run"] is True
    assert (config_avant.get("siem_telemetry") or {}).get("enabled") is False
    boucle = LocalFeedbackLoop(dossier, dry_run=True)
    vide = boucle.snapshot(write=False)
    revue_vide = vide.get("operator_review") or {}
    assert revue_vide.get("empty") is True, "proposition vide non explicite"
    assert revue_vide.get("proposal_status") == "empty"
    assert "Empty proposal" in str(revue_vide.get("status_en") or "")
    assert "Proposition vide" in str(revue_vide.get("status_fr") or "")
    assert (revue_vide.get("readable") or {}).get("language_order") == ["en", "fr"]
    systeme = DefenseFeedbackSystem(dossier)
    systeme.submit_critique(
        category="TUNING_IDEA",
        system_context="Windows 11 local observation host",
        description="Keep observation and review the advisory proposal.",
    )
    stale_proposal = {
        "generated_at": "2026-12-20T00:00:00+00:00",
        "advisory": True,
        "observation_notes": ["old"],
        "exception_candidates": [],
        "tuning_ideas": ["old"],
    }
    (dossier / "adaptation_proposal.json").write_text(
        json.dumps(stale_proposal), encoding="utf-8"
    )
    perime = boucle.snapshot(write=False)
    revue_perime = perime.get("operator_review") or {}
    assert revue_perime.get("stale") is True, "proposition perimee non explicite"
    assert revue_perime.get("proposal_status") == "stale"
    assert revue_perime.get("review_allowed") is False, "revue autorisee sur proposition perimee"
    assert "Stale proposal" in str(revue_perime.get("status_en") or "")
    assert "Proposition perimee" in str(revue_perime.get("status_fr") or "")
    try:
        boucle.record_operator_decision("accept", "must stay blocked while stale")
        raise AssertionError("acceptation acceptee sur proposition perimee")
    except ValueError:
        pass
    instantane = boucle.refresh()
    revue = instantane.get("operator_review") or {}
    lisible = revue.get("readable") or {}
    assert lisible.get("language_order") == ["en", "fr"]
    assert (lisible.get("en") or {}).get("observation_notes"), "notes anglaises absentes"
    assert (lisible.get("fr") or {}).get("observation_notes"), "notes francaises absentes"
    exceptions_avant = json.loads((dossier / "local_exceptions.json").read_text(encoding="utf-8"))
    apres_accept = boucle.record_operator_decision("accept", "local review only")
    notes = (dossier / "proposal_operator_notes.jsonl").read_text(encoding="utf-8")
    assert "accept" in notes, "acceptation non journalisee"
    assert apres_accept["changes_dry_run"] is False
    assert apres_accept["applies_containment"] is False
    revue_apres = apres_accept.get("operator_review") or {}
    assert revue_apres.get("last_decision", {}).get("decision") == "accept"
    assert revue_apres.get("decision_covers_current_remarks") is True
    suivante_apres = revue_apres.get("next_safe_action") or {}
    assert "Keep observation" in str(suivante_apres.get("en") or "")
    assert "already covers" in str(suivante_apres.get("en") or "")
    exceptions_apres = json.loads((dossier / "local_exceptions.json").read_text(encoding="utf-8"))
    assert exceptions_apres == exceptions_avant, "la revue a applique une exception"
    assert not (dossier / "manual_override.cmd").exists(), "la revue a ecrit une commande"
    try:
        boucle.record_operator_decision("enforce")
        raise AssertionError("decision d'enforcement acceptee")
    except ValueError:
        pass
    os.environ["SWARM_PACK_STATE_DIR"] = str(dossier)
    try:
        import importlib

        import local_web_dashboard

        importlib.reload(local_web_dashboard)
        serveur = local_web_dashboard.build_server(port=19957)
        import threading
        import urllib.error
        import urllib.request

        thread = threading.Thread(target=serveur.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen("http://127.0.0.1:19957/", timeout=25) as page:
                html = page.read().decode("utf-8")
            anglais = html.find("Record acceptance as a local note")
            francais = html.find("Enregistrer l'acceptation comme note locale")
            assert anglais != -1 and francais != -1, "revue console sans textes bilingues"
            assert anglais < francais, "le francais precede l'anglais sur la revue"
            assert "Dismiss as a local note" in html
            assert "Rejeter comme note locale" in html
            assert "Empty proposal" in html or "proposal_status_en" in html
            requete = urllib.request.Request(
                "http://127.0.0.1:19957/api/proposal-review",
                data=json.dumps({"decision": "dismiss"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(requete, timeout=25)
                raise AssertionError("revue sans jeton CSRF acceptee")
            except urllib.error.HTTPError as erreur:
                assert erreur.code == 403, f"code inattendu : {erreur.code}"
            requete = urllib.request.Request(
                "http://127.0.0.1:19957/api/proposal-review",
                data=json.dumps({"decision": "dismiss", "note": "console note"}).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-CSRF-Token": local_web_dashboard.JETON_CSRF,
                    "Host": "127.0.0.1:19957",
                },
                method="POST",
            )
            with urllib.request.urlopen(requete, timeout=25) as reponse:
                assert reponse.status == 200
                charge = json.loads(reponse.read().decode("utf-8"))
            assert charge.get("changes_dry_run") is False
            assert charge.get("applies_containment") is False
            with urllib.request.urlopen("http://127.0.0.1:19957/api/status", timeout=25) as statut:
                etat = json.loads(statut.read().decode("utf-8"))
            revue_http = (etat.get("feedback_loop") or {}).get("operator_review") or {}
            assert (revue_http.get("last_decision") or {}).get("decision") == "dismiss"
            assert etat.get("dry_run", True) is True
        finally:
            serveur.shutdown()
            serveur.server_close()
    finally:
        os.environ.pop("SWARM_PACK_STATE_DIR", None)
    superviseur = autopilot.Superviseur({"system": {"dry_run": True}})
    with patch.object(autopilot, "STATE_DIR", dossier), patch.object(
        autopilot, "LOG_PATH", dossier / "autopilot.jsonl"
    ):
        cycle = superviseur.cycle_feedback_adaptation()
    assert cycle["changes_dry_run"] is False
    assert (cycle.get("operator_review") or {}).get("proposal_status") in {
        "current",
        "stale",
        "empty",
    }
    config_apres = autopilot.charger_config()
    assert config_apres["system"]["dry_run"] is True, "config.yaml dry_run a change"


@scenario(24, "Console operateur : statut, journal local, prochaine action sure, dry_run inchange")
def test_24_operator_console_workflow(tmp: Path = TMP_PAR_DEFAUT) -> None:
    dossier = tmp / "swarm_tests_operator_console"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in (
        "feedback_audit.jsonl",
        "local_exceptions.json",
        "adaptation_proposal.json",
        "proposal_operator_notes.jsonl",
        "manual_override.cmd",
        "runtime_state.json",
        "autopilot.jsonl",
    ):
        cible = dossier / nom
        if cible.exists():
            cible.unlink()
    journal_avant = JOURNAL_OPERATEUR.read_bytes() if JOURNAL_OPERATEUR.is_file() else b""
    superviseur = autopilot.Superviseur(
        {
            "system": {"dry_run": True, "recalibration_window_hours": 24},
            "repositories": {"enabled": False, "core": {"path": str(dossier / "core")}},
        }
    )
    superviseur.dernier_recalibrage = 0.0
    detail = superviseur.cycle_recalibration()
    assert detail is not None, "cycle de recalibration de test non declenche"
    journal_apres = JOURNAL_OPERATEUR.read_bytes() if JOURNAL_OPERATEUR.is_file() else b""
    assert journal_apres == journal_avant, "les tests ont ecrit dans le journal operateur"
    assert autopilot.LOG_PATH != JOURNAL_OPERATEUR, "journal de test non isole"
    boucle = LocalFeedbackLoop(dossier, dry_run=True)
    stale = {
        "generated_at": "2026-12-20T00:00:00+00:00",
        "advisory": True,
        "observation_notes": ["old"],
        "exception_candidates": [],
        "tuning_ideas": ["old"],
    }
    systeme = DefenseFeedbackSystem(dossier)
    systeme.submit_critique(
        category="TUNING_IDEA",
        system_context="Windows 11 local observation host",
        description="Keep observation and show the next safe action.",
    )
    (dossier / "adaptation_proposal.json").write_text(json.dumps(stale), encoding="utf-8")
    instantane = boucle.snapshot(write=False)
    revue = instantane.get("operator_review") or {}
    suivante = revue.get("next_safe_action") or {}
    assert revue.get("proposal_status") == "stale"
    courant = boucle.refresh()
    revue_courante = courant.get("operator_review") or {}
    raisons_refresh = "; ".join(revue_courante.get("stale_reasons") or [])
    assert revue_courante.get("proposal_status") == "current", (
        "rafraichissement encore marque perime: "
        + str(revue_courante.get("proposal_status"))
        + " "
        + raisons_refresh
    )
    suivante_courante = revue_courante.get("next_safe_action") or {}
    assert "local note" in str(suivante_courante.get("en") or "")
    persistee = json.loads((dossier / "adaptation_proposal.json").read_text(encoding="utf-8"))
    remarques = [
        json.loads(ligne)
        for ligne in (dossier / "feedback_audit.jsonl").read_text(encoding="utf-8").splitlines()
        if ligne.strip()
    ]
    persistee["generated_at"] = time.strftime(
        "%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 3600)
    )
    (dossier / "adaptation_proposal.json").write_text(json.dumps(persistee), encoding="utf-8")
    revue_horloge = (boucle.snapshot(write=False).get("operator_review") or {})
    assert remarques, "remarque de test absente apres rafraichissement"
    assert persistee.get("source_remark_count") == len(remarques)
    assert revue_horloge.get("proposal_status") == "current", (
        "identite des remarques ignoree: "
        + str(revue_horloge.get("proposal_status"))
        + " "
        + "; ".join(revue_horloge.get("stale_reasons") or [])
    )
    (dossier / "adaptation_proposal.json").write_text(json.dumps(stale), encoding="utf-8")
    revue = (boucle.snapshot(write=False).get("operator_review") or {})
    suivante = revue.get("next_safe_action") or {}
    assert revue.get("proposal_status") == "stale"
    assert "python autopilot.py" in str(suivante.get("en") or "")
    assert "--enforce" in str(suivante.get("en") or "")
    assert suivante.get("changes_dry_run") is False
    assert suivante.get("applies_containment") is False
    os.environ["SWARM_PACK_STATE_DIR"] = str(dossier)
    try:
        import importlib

        import local_web_dashboard

        importlib.reload(local_web_dashboard)
        serveur = local_web_dashboard.build_server(port=19958)
        import threading
        import urllib.request

        thread = threading.Thread(target=serveur.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen("http://127.0.0.1:19958/", timeout=25) as page:
                html = page.read().decode("utf-8")
            anglais = html.find("Next safe action")
            francais = html.find("Prochaine action sure")
            assert anglais != -1 and francais != -1, "prochaine action sure absente"
            assert anglais < francais, "le francais precede l'anglais sur la prochaine action"
            assert "Save the remark locally" in html
            assert "Enregistrer la remarque localement" in html
            assert "Human-gated WAN request" in html
            assert "Demande WAN sous decision humaine" in html
            assert "python pack_cli.py mcp" in html
            assert "python pack_cli.py refresh" in html
            assert "Local models:" in html
            assert "const inventaire = ia.runtime" in html
            assert html.count("const runtime") == 1
            from journal_view import lire_journal_operateur

            journal_test = dossier / "autopilot.jsonl"
            journal_test.write_text(
                json.dumps(
                    {
                        "ts": "2026-12-31T00:00:00+00:00",
                        "event": "service_echec_demarrage_rapide",
                        "service": "fake_service",
                        "code": 3,
                    }
                )
                + "\n"
                + json.dumps(
                    {
                        "ts": "2026-12-31T00:00:01+00:00",
                        "event": "service_demarre",
                        "service": "pack_dashboard",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            vue = lire_journal_operateur(journal_test)
            assert vue.get("omitted_test_leftovers") == 1, "reste de test non compte"
            evenements = vue.get("events") or []
            assert all(
                "fake_service" not in str(item.get("message") or "") for item in evenements
            ), "fake_service encore visible dans l'extrait operateur"
            with urllib.request.urlopen("http://127.0.0.1:19958/api/status", timeout=25) as statut:
                etat = json.loads(statut.read().decode("utf-8"))
            assert etat.get("dry_run", True) is True
            assert etat.get("pack_version") == autopilot.version_pack()
            assert (etat.get("next_safe_action") or {}).get("en")
            assert isinstance(etat.get("journal"), list)
            assert (etat.get("mcp") or {}).get("allow_enforce") is False
            assert (etat.get("ai_models") or {}).get("advisory_only") is True
            requete = urllib.request.Request(
                "http://127.0.0.1:19958/api/feedback",
                data=json.dumps(
                    {
                        "category": "TUNING_IDEA",
                        "system_context": "console workflow",
                        "description": "practical console check",
                    }
                ).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "X-CSRF-Token": local_web_dashboard.JETON_CSRF,
                    "Host": "127.0.0.1:19958",
                },
                method="POST",
            )
            with urllib.request.urlopen(requete, timeout=25) as reponse:
                charge = json.loads(reponse.read().decode("utf-8"))
            derniere = charge.get("last_remark") or {}
            assert derniere.get("applies_containment") is False
            assert derniere.get("changes_dry_run") is False
            assert derniere.get("recorded_local_exception") is False
            assert not (dossier / "manual_override.cmd").exists()
        finally:
            serveur.shutdown()
            serveur.server_close()
    finally:
        os.environ.pop("SWARM_PACK_STATE_DIR", None)
    env_plan = dict(os.environ)
    env_plan["SWARM_PACK_STATE_DIR"] = str(dossier)
    plan = subprocess.run(
        [sys.executable, str(RACINE / "autopilot.py"), "--check-only"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env_plan,
    )
    assert plan.returncode == 0, plan.stderr
    charge_plan = json.loads(plan.stdout)
    assert charge_plan["mode"] == "observation"
    assert charge_plan["pack"]["version"] == "0.1.14"
    suivante_plan = charge_plan.get("next_safe_action") or {}
    assert suivante_plan.get("changes_dry_run") is False
    assert suivante_plan.get("enables_enforce") is False
    config_apres = autopilot.charger_config()
    assert config_apres["system"]["dry_run"] is True


@scenario(25, "CLI operateur observation")
def test_25_cli_operateur() -> None:
    env = dict(os.environ)
    env["SWARM_PACK_OLLAMA_TIMEOUT"] = "0.4"
    proc = subprocess.run(
        [sys.executable, str(RACINE / "pack_cli.py"), "doctor"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    charge = json.loads(proc.stdout)
    assert charge.get("dry_run") is True
    assert charge.get("enforces") is False
    assert charge.get("cli") is True
    aide = subprocess.run(
        [sys.executable, str(RACINE / "pack_cli.py"), "mcp-config"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env,
    )
    assert aide.returncode == 0, aide.stderr
    extrait = json.loads(aide.stdout)
    serveur = ((extrait.get("mcpServers") or {}).get("cyber-defense-pack") or {})
    assert "mcp" in (serveur.get("args") or [])


@scenario(26, "MCP stdio refuse le confinement")
def test_26_mcp_stdio() -> None:
    from pack_mcp import handle_rpc

    init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert init["result"]["serverInfo"]["version"] == autopilot.version_pack()
    liste = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    noms = [item["name"] for item in liste["result"]["tools"]]
    assert "pack_status" in noms and "pack_models" in noms and "pack_advise" in noms
    statut = handle_rpc(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "pack_status", "arguments": {}},
        }
    )
    texte = statut["result"]["content"][0]["text"]
    charge = json.loads(texte)
    assert charge.get("dry_run") is True
    assert charge.get("enables_enforce") is False
    suivante = charge.get("next_safe_action") or {}
    assert suivante.get("en")
    assert suivante.get("changes_dry_run") is False
    assert suivante.get("enables_enforce") is False
    if charge.get("proposal_status") == "stale":
        assert "python pack_cli.py refresh" in str(suivante.get("en") or "")
    refus = handle_rpc(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "cut_wan", "arguments": {}},
        }
    )
    assert refus["result"]["isError"] is True


@scenario(27, "modeles IA locaux consultatifs")
def test_27_modeles_ia() -> None:
    from ai_models import conseiller, snapshot_ia, url_ollama

    assert "127.0.0.1" in url_ollama() or "localhost" in url_ollama()
    os.environ["SWARM_PACK_OLLAMA_TIMEOUT"] = "0.4"
    os.environ["SWARM_PACK_STATE_DIR"] = str(TMP_PAR_DEFAUT / "chaos_ai_state")
    snap = snapshot_ia(generate=False, cache_seconds=0)
    assert snap.get("local_only") is True
    assert snap.get("pull") is False
    assert snap.get("advisory_only") is True
    conseil = conseiller(generate=False)
    assert conseil.get("changes_dry_run") is False
    assert conseil.get("enables_enforce") is False
    assert conseil.get("applies_containment") is False
    os.environ.pop("SWARM_PACK_OLLAMA_TIMEOUT", None)
    os.environ.pop("SWARM_PACK_STATE_DIR", None)
    from ai_models import _timeout, choisir_modele, est_modele_local

    assert est_modele_local("kimi-k2.7-code:cloud") is False
    assert choisir_modele(["glm-5.2:cloud", "llama3.2:1b"]) == "llama3.2:1b"
    assert _timeout() >= 8.0
    config = autopilot.charger_config()
    assert config["system"]["dry_run"] is True
    assert (config.get("ai_models") or {}).get("pull") is False
    assert float((config.get("ai_models") or {}).get("timeout_seconds") or 0) >= 8.0


def main() -> int:
    print("=" * 74)
    print("  SWARM DEFENSE - SUITE DE SCENARIOS ADVERSES")
    print("=" * 74)
    for numero in range(1, 28):
        globals()[f"test_{numero:02d}_" + _suffixe(numero)]()
    print("-" * 74)
    reussis = sum(1 for _, ok, _ in RESULTATS if ok)
    print(f"  RESULTAT : {reussis}/{len(RESULTATS)} scenarios PASS")
    for titre, ok, detail in RESULTATS:
        print(f"   {'PASS' if ok else 'FAIL'}  {titre}  ({detail})")
    print("=" * 74)
    return 0 if reussis == len(RESULTATS) else 1


def _suffixe(numero: int) -> str:
    noms = {
        1: "state_sync_atomique",
        2: "forensic_chain",
        3: "ipc_hmac",
        4: "service_shedding_whitelist",
        5: "feedback_reporter",
        6: "dashboard_csrf",
        7: "endurance_siege",
        8: "rehabilitation",
        9: "double_memoire",
        10: "rotation_forensique",
        11: "repositories_hors_ligne",
        12: "yaml_simple",
        13: "points_entree_quatre_briques",
        14: "watchdog_priorite",
        15: "recalibration_fenetre",
        16: "fuzzing_ipc",
        17: "nat_canary",
        18: "escalade_l1_l4",
        19: "watchdog_echec_demarrage_rapide",
        20: "lanceur_import_module",
        21: "smoke_core_executable",
        22: "feedback_adaptation_loop",
        23: "operator_proposal_review",
        24: "operator_console_workflow",
        25: "cli_operateur",
        26: "mcp_stdio",
        27: "modeles_ia",
    }
    return noms[numero]


if __name__ == "__main__":
    raise SystemExit(main())
