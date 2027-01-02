"""Modeles IA locaux du pack. Consultatif seulement, hors-ligne par defaut.

Le module interroge uniquement une boucle locale (Ollama sur 127.0.0.1).
Il ne telecharge aucun modele, n'envoie rien vers le WAN, ne bascule jamais
dry_run et n'applique aucun confinement. Si le runtime local est absent ou
trop lent, le conseil reste deterministe et honnete. Un inventaire precedent
peut etre reaffiche comme perime, jamais comme une mesure live.
"""

from __future__ import annotations

import http.client
import json
import os
import socket
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

__all__ = [
    "HOTES_LOCAUX",
    "TIMEOUT_DEFAUT",
    "choisir_modele",
    "conseil_deterministe",
    "conseiller",
    "est_modele_local",
    "lister_modeles",
    "snapshot_ia",
    "url_ollama",
]

HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}
URL_DEFAUT = "http://127.0.0.1:11434"
TIMEOUT_DEFAUT = 8.0
SONDE_PORT_S = 0.4
NOM_LAST_GOOD = "last_good_ai_inventory.json"
MODELES_PREFERES = (
    "qwen2.5-coder:1.5b",
    "llama3.2:1b",
    "llama3.2:3b",
    "qwen3.5:2b",
    "supa-code",
    "supa-local-fast:qwen35",
)
RAM_MIN_MO = 1536
_CACHE: dict[str, Any] = {"ts": 0.0, "valeur": None}


def url_ollama() -> str:
    """URL Ollama locale. Toute adresse hors boucle est refusee."""
    brut = os.environ.get("SWARM_PACK_OLLAMA_URL", URL_DEFAUT).strip() or URL_DEFAUT
    parse = urlparse(brut)
    hote = (parse.hostname or "").strip().lower()
    if parse.scheme not in {"http", "https"} or hote not in HOTES_LOCAUX:
        return URL_DEFAUT
    return brut.rstrip("/")


def repertoire_etat() -> Path:
    """Repertoire d'etat local. Hors depot, jamais versionne."""
    surcharge = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if surcharge:
        return Path(surcharge)
    if os.name == "nt":
        return Path(r"D:\Temp\mammouth\autodefs\pack")
    return Path("/tmp/mammouth-pack")


def _timeout_config() -> float | None:
    """Lit timeout_seconds dans config.yaml sans dependre de PyYAML."""
    chemin = Path(__file__).resolve().parent.parent / "config.yaml"
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError:
        return None
    dans_bloc = False
    for ligne in texte.splitlines():
        brut = ligne.split("#", 1)[0].rstrip()
        if not brut.strip():
            continue
        if brut.startswith("ai_models:"):
            dans_bloc = True
            continue
        if dans_bloc:
            if brut[0] not in {" ", "\t"}:
                break
            if "timeout_seconds:" in brut:
                try:
                    return float(brut.split(":", 1)[1].strip())
                except ValueError:
                    return None
    return None


def _borner_timeout(valeur: float) -> float:
    return min(12.0, max(0.3, valeur))


def _timeout() -> float:
    brut_env = os.environ.get("SWARM_PACK_OLLAMA_TIMEOUT", "").strip()
    if brut_env:
        try:
            return _borner_timeout(float(brut_env))
        except ValueError:
            return TIMEOUT_DEFAUT
    configure = _timeout_config()
    if configure is not None:
        return _borner_timeout(configure)
    return TIMEOUT_DEFAUT


def est_modele_local(nom: str) -> bool:
    """Refuse les etiquettes cloud. Aucun appel WAN depuis le pack."""
    n = str(nom or "").strip().lower()
    if not n:
        return False
    return ":cloud" not in n and not n.endswith("-cloud")


def _ram_libre_mo() -> float | None:
    try:
        import psutil
    except ImportError:
        return None
    try:
        return float(psutil.virtual_memory().available) / (1024.0 * 1024.0)
    except (AttributeError, OSError, ValueError):
        return None


def _connexion(timeout: float) -> http.client.HTTPConnection | None:
    parse = urlparse(url_ollama())
    hote = parse.hostname or "127.0.0.1"
    port = int(parse.port or 80)
    try:
        return http.client.HTTPConnection(hote, port, timeout=timeout)
    except (OSError, ValueError):
        return None


def _port_ferme(timeout: float = SONDE_PORT_S) -> bool:
    """Vrai seulement si le port refuse. Un timeout TCP laisse tenter HTTP."""
    parse = urlparse(url_ollama())
    hote = parse.hostname or "127.0.0.1"
    port = int(parse.port or 80)
    try:
        with socket.create_connection((hote, port), timeout=timeout):
            return False
    except TimeoutError:
        return False
    except OSError as exc:
        return "timed out" not in str(exc).lower()


def _lire_json(connexion: http.client.HTTPConnection) -> dict[str, Any] | None:
    try:
        reponse = connexion.getresponse()
        brut = reponse.read().decode("utf-8")
    except TimeoutError:
        raise
    except OSError as exc:
        if "timed out" in str(exc).lower():
            raise TimeoutError(str(exc)) from exc
        return None
    except (http.client.HTTPException, UnicodeDecodeError):
        return None
    if reponse.status >= 400:
        return None
    try:
        charge = json.loads(brut)
    except json.JSONDecodeError:
        return None
    return charge if isinstance(charge, dict) else None


def _erreur_reseau(exc: BaseException, timeout: float) -> str:
    nom = type(exc).__name__
    texte = str(exc).lower()
    if isinstance(exc, TimeoutError) or "timed out" in texte or nom == "timeout":
        return f"local model runtime timed out after {timeout:.1f}s"
    return "local model runtime unreachable"


def _get_json(chemin: str, timeout: float) -> tuple[dict[str, Any] | None, str | None]:
    connexion = _connexion(timeout)
    if connexion is None:
        return None, "local model runtime unreachable"
    try:
        connexion.request("GET", chemin)
        charge = _lire_json(connexion)
        if charge is None:
            return None, "local model runtime returned an unreadable response"
        return charge, None
    except (OSError, TimeoutError, http.client.HTTPException, ValueError) as exc:
        return None, _erreur_reseau(exc, timeout)
    finally:
        connexion.close()


def _post_json(chemin: str, corps: dict[str, Any], timeout: float) -> dict[str, Any] | None:
    connexion = _connexion(timeout)
    if connexion is None:
        return None
    data = json.dumps(corps).encode("utf-8")
    try:
        connexion.request(
            "POST",
            chemin,
            body=data,
            headers={"Content-Type": "application/json"},
        )
        return _lire_json(connexion)
    except (OSError, TimeoutError, http.client.HTTPException, ValueError):
        return None
    finally:
        connexion.close()


def _chemin_last_good() -> Path:
    return repertoire_etat() / NOM_LAST_GOOD


def _lire_last_good() -> dict[str, Any] | None:
    """Lit le dernier inventaire live reussi. N'invente aucun modele."""
    try:
        brut = json.loads(_chemin_last_good().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(brut, dict):
        return None
    noms = [str(nom).strip() for nom in (brut.get("models") or []) if est_modele_local(str(nom))]
    if not noms:
        return None
    ignores = [str(nom).strip() for nom in (brut.get("skipped_nonlocal") or []) if str(nom).strip()]
    try:
        sauve = float(brut.get("saved_at") or 0.0)
    except (TypeError, ValueError):
        sauve = 0.0
    return {
        "models": noms,
        "skipped_nonlocal": ignores,
        "selected": choisir_modele(noms),
        "saved_at": sauve,
    }


def _ecrire_last_good(inventaire: dict[str, Any]) -> None:
    """Persiste uniquement un inventaire live reussi."""
    if not inventaire.get("reachable"):
        return
    noms = [str(nom).strip() for nom in (inventaire.get("models") or []) if est_modele_local(str(nom))]
    charge = {
        "saved_at": time.time(),
        "url": inventaire.get("url"),
        "models": noms,
        "skipped_nonlocal": inventaire.get("skipped_nonlocal") or [],
        "selected": inventaire.get("selected"),
        "source": "live",
    }
    try:
        chemin = _chemin_last_good()
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(charge, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        return


def _echec_inventaire(
    *,
    delai: float,
    latence: float,
    tentatives: int,
    erreur: str,
) -> dict[str, Any]:
    """Echec live. Reprend le dernier inventaire connu, marque perime."""
    resultat: dict[str, Any] = {
        "reachable": False,
        "url": url_ollama(),
        "models": [],
        "skipped_nonlocal": [],
        "selected": None,
        "timeout_seconds": delai,
        "latency_ms": latence,
        "attempts": tentatives,
        "error": erreur,
        "stale": False,
        "inventory_source": "none",
        "last_good_age_seconds": None,
    }
    dernier = _lire_last_good()
    if dernier is None:
        return resultat
    resultat["models"] = dernier["models"]
    resultat["skipped_nonlocal"] = dernier["skipped_nonlocal"]
    resultat["selected"] = dernier["selected"]
    resultat["stale"] = True
    resultat["inventory_source"] = "last_good"
    age = max(0.0, time.time() - float(dernier.get("saved_at") or 0.0))
    resultat["last_good_age_seconds"] = round(age, 1)
    return resultat


def lister_modeles(timeout: float | None = None, *, retry: bool = True) -> dict[str, Any]:
    """Liste les modeles Ollama locaux. Echec = last-good perime ou liste vide."""
    delai = _timeout() if timeout is None else timeout
    debut = time.time()
    if _port_ferme():
        latence = round((time.time() - debut) * 1000.0, 1)
        return _echec_inventaire(
            delai=delai,
            latence=latence,
            tentatives=1,
            erreur="local model runtime unreachable",
        )
    charge, erreur = _get_json("/api/tags", delai)
    tentatives = 1
    # Retry once after a timeout even when a last-good listing exists.
    # Console callers pass retry=False so one timeout ends the wait.
    if retry and charge is None and erreur and "timed out" in erreur:
        charge, erreur = _get_json("/api/tags", delai)
        tentatives = 2
    latence = round((time.time() - debut) * 1000.0, 1)
    if charge is None:
        return _echec_inventaire(
            delai=delai,
            latence=latence,
            tentatives=tentatives,
            erreur=erreur or "local model runtime unreachable or timed out",
        )
    noms: list[str] = []
    ignores: list[str] = []
    for item in charge.get("models") or []:
        if isinstance(item, dict):
            nom = str(item.get("name") or "").strip()
            if not nom:
                continue
            if est_modele_local(nom):
                noms.append(nom)
            else:
                ignores.append(nom)
    choisi = choisir_modele(noms)
    inventaire = {
        "reachable": True,
        "url": url_ollama(),
        "models": noms,
        "skipped_nonlocal": ignores,
        "selected": choisi,
        "timeout_seconds": delai,
        "latency_ms": latence,
        "attempts": tentatives,
        "error": None,
        "stale": False,
        "inventory_source": "live",
        "last_good_age_seconds": None,
    }
    _ecrire_last_good(inventaire)
    return inventaire


def choisir_modele(noms: list[str]) -> str | None:
    """Choisit un modele deja present et local. Aucun pull."""
    locaux = [nom for nom in noms if est_modele_local(nom)]
    presents = set(locaux)
    for candidat in MODELES_PREFERES:
        if candidat in presents:
            return candidat
        for nom in locaux:
            if nom.startswith(candidat):
                return nom
    return locaux[0] if locaux else None


def conseil_deterministe(raison: str) -> dict[str, Any]:
    """Conseil local sans modele. Toujours consultatif."""
    return {
        "advisory": True,
        "source": "deterministic",
        "model": None,
        "generated": False,
        "applies_containment": False,
        "changes_dry_run": False,
        "enables_enforce": False,
        "en": (
            "Keep observation. Do not use --enforce. "
            f"Local AI advisory unavailable: {raison}."
        ),
        "fr": (
            "Garder l observation. Ne pas utiliser --enforce. "
            f"Conseil IA local indisponible : {raison}."
        ),
        "reason": raison,
    }


def _conseil_inventaire(inventaire: dict[str, Any], *, generate: bool) -> dict[str, Any]:
    if inventaire.get("stale") and inventaire.get("models"):
        modele = inventaire.get("selected")
        conseil = conseil_deterministe(
            "runtime local trop lent; inventaire precedent conserve, marque perime"
        )
        conseil["source"] = "last_good"
        conseil["model"] = modele
        conseil["stale"] = True
        noms = ", ".join(inventaire.get("models") or [])
        conseil["en"] = (
            "Keep observation. Do not use --enforce. "
            f"Live inventory timed out. Last known local models: {noms}. "
            "These names are stale, not a live measurement."
        )
        conseil["fr"] = (
            "Garder l observation. Ne pas utiliser --enforce. "
            "L inventaire live a expire. Derniers modeles locaux connus : "
            f"{', '.join(inventaire.get('models') or [])}. "
            "Ces noms sont perimes, pas une mesure live."
        )
        return conseil
    if not inventaire.get("reachable"):
        return conseil_deterministe("runtime local injoignable ou trop lent")
    modele = inventaire.get("selected")
    if not modele:
        return conseil_deterministe("aucun modele local present")
    if not est_modele_local(str(modele)):
        return conseil_deterministe("modele cloud refuse, observation locale seulement")
    if not generate:
        conseil = conseil_deterministe("generation non demandee")
        conseil["source"] = "inventory"
        conseil["model"] = modele
        conseil["en"] = (
            f"Keep observation. Local model available: {modele}. "
            "Ask the CLI or MCP advise command for a generated note. Do not use --enforce."
        )
        conseil["fr"] = (
            f"Garder l observation. Modele local disponible : {modele}. "
            "Demander la commande CLI ou MCP advise pour une note generee. "
            "Ne pas utiliser --enforce."
        )
        return conseil
    return conseil_deterministe("generation non demandee")


def conseiller(
    contexte: dict[str, Any] | None = None,
    *,
    generate: bool = True,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Produit un conseil consultatif. Generation seulement si RAM et runtime OK."""
    inventaire = lister_modeles(timeout=timeout)
    if inventaire.get("stale") or not inventaire.get("reachable"):
        return _conseil_inventaire(inventaire, generate=False)
    modele = inventaire.get("selected")
    if not modele:
        return conseil_deterministe("aucun modele local present")
    if not est_modele_local(str(modele)):
        return conseil_deterministe("modele cloud refuse, observation locale seulement")
    if not generate:
        return _conseil_inventaire(inventaire, generate=False)
    ram = _ram_libre_mo()
    if ram is not None and ram < RAM_MIN_MO:
        conseil = conseil_deterministe(f"RAM libre {ram:.0f} Mo sous {RAM_MIN_MO} Mo")
        conseil["model"] = modele
        conseil["ram_free_mb"] = round(ram, 1)
        return conseil
    delai = 12.0 if timeout is None else max(timeout, 4.0)
    mode = "observation"
    if isinstance(contexte, dict):
        mode = str(contexte.get("mode") or mode)
    prompt = (
        "You advise a local cyberdefense supervisor. Stay advisory. "
        "Never recommend --enforce, WAN cut, or containment. "
        f"Current mode: {mode}. Reply in two short sentences, English then French."
    )
    charge = _post_json(
        "/api/generate",
        {
            "model": modele,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 80, "temperature": 0.1},
        },
        delai,
    )
    texte = str((charge or {}).get("response") or "").strip()
    if not texte:
        conseil = conseil_deterministe("generation locale vide ou en timeout")
        conseil["model"] = modele
        return conseil
    return {
        "advisory": True,
        "source": "ollama",
        "model": modele,
        "generated": True,
        "applies_containment": False,
        "changes_dry_run": False,
        "enables_enforce": False,
        "en": texte[:800],
        "fr": "Conseil genere localement. Relire avant toute decision humaine.",
        "reason": None,
    }


def snapshot_ia(
    *,
    generate: bool = False,
    cache_seconds: float = 30.0,
    retry: bool = True,
) -> dict[str, Any]:
    """Instantane modeles + conseil. Cache court pour la console."""
    maintenant = time.time()
    valeur_cache = _CACHE.get("valeur")
    ttl = cache_seconds
    runtime_cache = (valeur_cache or {}).get("runtime") if isinstance(valeur_cache, dict) else None
    if isinstance(runtime_cache, dict) and not runtime_cache.get("reachable"):
        ttl = min(cache_seconds, 8.0)
    if (
        not generate
        and valeur_cache is not None
        and (maintenant - float(_CACHE.get("ts") or 0.0)) < ttl
    ):
        return dict(valeur_cache)
    inventaire = lister_modeles(retry=retry)
    if generate and inventaire.get("reachable") and not inventaire.get("stale"):
        conseil = conseiller(generate=True)
    else:
        conseil = _conseil_inventaire(inventaire, generate=False)
    valeur = {
        "enabled": True,
        "local_only": True,
        "pull": False,
        "upload": False,
        "advisory_only": True,
        "runtime": inventaire,
        "advice": conseil,
        "cli": "python pack_cli.py models",
    }
    if not generate:
        _CACHE["ts"] = maintenant
        _CACHE["valeur"] = dict(valeur)
    return valeur


def ecrire_instantane(chemin: Path, charge: dict[str, Any]) -> None:
    """Ecrit un instantane local. Ignore les erreurs disque."""
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(charge, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        return
