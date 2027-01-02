"""Tests CLI, MCP et modeles IA du pack. Observation seulement."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "python_soar"))

from ai_models import _timeout, choisir_modele, est_modele_local, lister_modeles  # noqa: E402
from pack_mcp import handle_rpc  # noqa: E402


def test_cli_doctor_observation(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["SWARM_PACK_OLLAMA_TIMEOUT"] = "0.4"
    env["SWARM_PACK_STATE_DIR"] = str(tmp_path)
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
    assert charge["dry_run"] is True
    assert charge["enforces"] is False
    assert charge["cli"] is True
    assert charge["mcp"] is True
    assert (charge.get("next_safe_action") or {}).get("en")
    assert charge.get("proposal_status") in {"empty", "stale", "current"}
    assert "ai_stale" in charge
    assert charge.get("ai_inventory_source") in {"live", "last_good", "none"}


def test_mcp_refuse_enforce() -> None:
    init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert init["result"]["serverInfo"]["name"] == "autonomous-cyber-defense-pack"
    liste = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    noms = [item["name"] for item in liste["result"]["tools"]]
    assert "pack_status" in noms
    assert "pack_enforce" not in noms
    refus = handle_rpc(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "pack_enforce", "arguments": {}},
        }
    )
    assert refus["result"]["isError"] is True


def test_advise_never_flips_dry_run(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["SWARM_PACK_OLLAMA_TIMEOUT"] = "0.4"
    env["SWARM_PACK_STATE_DIR"] = str(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(RACINE / "pack_cli.py"), "advise"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    charge = json.loads(proc.stdout)
    assert charge["advisory"] is True
    assert charge["changes_dry_run"] is False
    assert charge["enables_enforce"] is False
    assert charge["applies_containment"] is False


def test_refresh_never_flips_dry_run(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["SWARM_PACK_STATE_DIR"] = str(tmp_path)
    env["SWARM_PACK_OLLAMA_TIMEOUT"] = "0.4"
    proc = subprocess.run(
        [sys.executable, str(RACINE / "pack_cli.py"), "refresh"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(RACINE),
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    charge = json.loads(proc.stdout)
    assert charge["changes_dry_run"] is False
    assert charge["enables_enforce"] is False
    assert charge["applies_containment"] is False
    assert charge["dry_run"] is True


def test_cloud_models_are_skipped() -> None:
    assert est_modele_local("qwen2.5-coder:1.5b") is True
    assert est_modele_local("kimi-k2.7-code:cloud") is False
    choisi = choisir_modele(["kimi-k2.7-code:cloud", "glm-5.2:cloud", "qwen2.5-coder:1.5b"])
    assert choisi == "qwen2.5-coder:1.5b"
    assert choisir_modele(["kimi-k2.7-code:cloud"]) is None


def test_timeout_default_allows_slow_local_runtime(monkeypatch) -> None:
    monkeypatch.delenv("SWARM_PACK_OLLAMA_TIMEOUT", raising=False)
    assert _timeout() >= 8.0


def test_last_good_inventory_is_stale_and_not_invented(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SWARM_PACK_STATE_DIR", str(tmp_path))
    import ai_models

    ai_models._ecrire_last_good(
        {
            "reachable": True,
            "url": "http://127.0.0.1:11434",
            "models": ["qwen2.5-coder:1.5b", "kimi-k2.7-code:cloud"],
            "skipped_nonlocal": ["kimi-k2.7-code:cloud"],
            "selected": "qwen2.5-coder:1.5b",
        }
    )
    monkeypatch.setattr(ai_models, "_port_ferme", lambda timeout=0.4: True)
    inventaire = lister_modeles(timeout=0.4, retry=False)
    assert inventaire["reachable"] is False
    assert inventaire["stale"] is True
    assert inventaire["inventory_source"] == "last_good"
    assert inventaire["models"] == ["qwen2.5-coder:1.5b"]
    assert "kimi-k2.7-code:cloud" not in inventaire["models"]
    assert inventaire["selected"] == "qwen2.5-coder:1.5b"


def test_retry_after_timeout_even_when_last_good_exists(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SWARM_PACK_STATE_DIR", str(tmp_path))
    import ai_models

    ai_models._ecrire_last_good(
        {
            "reachable": True,
            "url": "http://127.0.0.1:11434",
            "models": ["llama3.2:1b"],
            "skipped_nonlocal": [],
            "selected": "llama3.2:1b",
        }
    )
    monkeypatch.setattr(ai_models, "_port_ferme", lambda timeout=0.4: False)
    appels = {"n": 0}

    def _get_json(_chemin: str, _timeout: float):
        appels["n"] += 1
        if appels["n"] == 1:
            return None, "local model runtime timed out after 0.4s"
        return {"models": [{"name": "llama3.2:1b"}]}, None

    monkeypatch.setattr(ai_models, "_get_json", _get_json)
    inventaire = ai_models.lister_modeles(timeout=0.4, retry=True)
    assert appels["n"] == 2
    assert inventaire["attempts"] == 2
    assert inventaire["reachable"] is True
    assert inventaire["stale"] is False
    assert inventaire["inventory_source"] == "live"
    assert inventaire["models"] == ["llama3.2:1b"]


def test_console_retry_false_keeps_last_good_after_one_timeout(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SWARM_PACK_STATE_DIR", str(tmp_path))
    import ai_models

    ai_models._ecrire_last_good(
        {
            "reachable": True,
            "url": "http://127.0.0.1:11434",
            "models": ["llama3.2:1b"],
            "skipped_nonlocal": [],
            "selected": "llama3.2:1b",
        }
    )
    monkeypatch.setattr(ai_models, "_port_ferme", lambda timeout=0.4: False)
    appels = {"n": 0}

    def _get_json(_chemin: str, _timeout: float):
        appels["n"] += 1
        return None, "local model runtime timed out after 0.4s"

    monkeypatch.setattr(ai_models, "_get_json", _get_json)
    inventaire = ai_models.lister_modeles(timeout=0.4, retry=False)
    assert appels["n"] == 1
    assert inventaire["attempts"] == 1
    assert inventaire["reachable"] is False
    assert inventaire["stale"] is True
    assert inventaire["inventory_source"] == "last_good"
    assert inventaire["models"] == ["llama3.2:1b"]


def test_missing_last_good_stays_empty(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("SWARM_PACK_STATE_DIR", str(tmp_path))
    import ai_models

    monkeypatch.setattr(ai_models, "_port_ferme", lambda timeout=0.4: True)
    inventaire = lister_modeles(timeout=0.4, retry=False)
    assert inventaire["reachable"] is False
    assert inventaire["stale"] is False
    assert inventaire["models"] == []
    assert inventaire["inventory_source"] == "none"
