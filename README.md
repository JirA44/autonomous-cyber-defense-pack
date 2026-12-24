# autonomous-cyber-defense-pack

> **Comprimer le temps de defense en millisecondes. Dilater le temps d'attaque en heures.**
> *Compress defense response to milliseconds. Dilate attacker time into hours.*

Version **0.1.2** — orchestration locale, mode observation par défaut.

Dépôt public : [`https://github.com/JirA44/autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack)

Ce pack assemble quatre briques publiques de JirA44 sans les fusionner en un monolithe :

1. [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense) — détection comportementale C1/C2, famille D et simulation de réhabilitation P4 ;
2. [`win-edge-soar`](https://github.com/JirA44/win-edge-soar) — actuation Windows, JA4 TLS/QUIC, canary, delestage, console locale et piege cognitif ;
3. [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit) — audit de posture Windows 11 et remédiation optionnelle ;
4. [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer) — fuzzing adversarial du détecteur.

Le pack orchestre les briques, centralise la configuration, conserve l'état et la chaîne forensique, applique une priorité CPU réduite aux enfants et surveille les daemons locaux. Il ne réimplémente pas leurs algorithmes.

## Démarrage en trois commandes

Prérequis : Python 3.11 ou plus récent. Les modules `python_soar` n'exigent aucune dépendance externe obligatoire. `requirements.txt` exige `numpy>=2.4.6`, compatible Python 3.11. numpy 2.5 et plus exige Python 3.12. Dependabot ignore donc `numpy` `>=2.5.0` tant que la CI teste 3.11, et ne surveille pas d'écosystème cargo (aucun `Cargo.toml`).

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python autopilot.py --once
python autopilot.py
```

- `--check-only` affiche uniquement le plan JSON ; aucun dépôt, processus ou secret n'est créé. Le plan contient l'URL publique du pack et indique si `tools/recalibrate.py` est présent dans le dépôt core.
- `--once` démarre les daemons locaux présents en mode observation, puis les arrête proprement.
- sans option, `autopilot.py` reste en observation (`dry_run: true`).

### Interpréteur isolé : pourquoi un lanceur explicite

L'interpréteur Windows de la machine est compilé en mode isolé (`python311._pth`) : `PYTHONPATH`
et le répertoire courant y sont ignorés, donc `python -m python_soar.honeypot` échoue avec
`ModuleNotFoundError`. Le pack embarque `pack_launcher.py`, qui insère explicitement la racine
du dépôt cible dans `sys.path` puis exécute le module demandé :

```bash
set SWARM_PACK_REPO=D:\Code\win-edge-soar
set SWARM_PACK_MODULE=python_soar.honeypot
python pack_launcher.py
```

`python pack_selftest.py` vérifie ce contrat hors ligne (il affiche `PACK_SELFTEST_OK`).

Installation guidée Windows :

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Linux, plan uniquement par défaut :

```bash
bash install_and_run.sh
```

## Autogéré en temps réel / Cogéré par l'humain

| Autogéré en temps réel | Cogéré par l'humain |
|---|---|
| Collecte des signaux, calcul du niveau, observation continue, journalisation, état de quarantaine, retours opérateur et détection de canary en mode explicite | Validation du seuil, activation de `--enforce`, coupe WAN L4, restauration réseau, application de la remédiation Win11, création d'une règle ou d'une tâche planifiée, décision finale de confinement |

Le mode actif n'est jamais activé silencieusement. `--enforce` demande une action explicite et ne doit être utilisé qu'après une phase d'observation documentée sur le trafic réel.

## Registre d'exécution

| Commande | Effet |
|---|---|
| `python autopilot.py --check-only` | Plan JSON hors-ligne ; aucun lancement |
| `python autopilot.py --once` | Un cycle de watchdog ; arrêt propre des enfants |
| `python autopilot.py` | Boucle de supervision, `dry_run: true` par défaut |
| `python autopilot.py --enforce` | Mode actif ; laboratoire et validation humaine uniquement |
| `python pack_selftest.py` | Vérifie le contrat du lanceur (import d'un dépôt) |
| `python tests\chaos_test_suite.py` | 21 scénarios adverses contractuels, sans action système réelle |
| `python tests\stress_and_visual_report.py` | 10 000 sessions en mémoire et PNG mesuré |
| `python -m ruff check .` | Lint du pack (`ruff.toml` inclus) |

Le dashboard du pack écoute sur `http://127.0.0.1:9955`. Le honeypot edge et l'actuateur Rust
restent sur `127.0.0.1`, ports pilotés par `system.soar_honeypot_port` (8898 par défaut, car
8899 est occupé par un autre service local sur la machine hôte) et `system.soar_actuator_port`
(9944). Un port déjà occupé est signalé par le superviseur (`echec_demarrage_rapide`) sans
qu'aucun processus tiers ne soit arrêté.

## Avant / Après

Le pack n'a pas été qualifié sur un réseau de production. Les valeurs ci-dessous distinguent les mesures de référence des dépôts externes des mesures réalisées par le script de stress du pack.

| Critère | Avant | Après | Source mesurable |
|---|---|---|---|
| Pilotage des briques | Quatre dépôts lancés séparément | Configuration, points d'entrée et watchdog centralisés ; aucun gain de performance revendiqué | `autopilot.py`, `config.yaml` |
| Faux positifs T3 du moteur | Référence du dépôt core, hors pack | `0,004325 %` sur `1/23 119` sessions humaines en test synthétique | `isp-ai-swarm-defense/results/results.json` |
| Détection T3 du moteur | Référence du dépôt core, hors pack | `81,667637 %` sur `35 064/42 935` sessions attaquantes en test synthétique | `isp-ai-swarm-defense/results/results.json` |
| Robustesse au réordonnancement | `98,208687 %` T3 pour `AI_HARDENED_SWARM`, mutation identité | `4,836543 %` T3 pour la même classe, mutation `shuffle_order` | `swarm-redteam-fuzzer/results/redteam_results.json` |
| Coût local IPC du pack | Enregistrement mémoire seul, p50 `0,0008 ms` | Signature et vérification HMAC, p50 `0,0450 ms`, p99 `0,1349 ms` | `docs/before_after.png`, exécution du 16/12/2026 |
| Latence de bout en bout du pack | À mesurer (`source: docs/RUNBOOK.md`, section Qualification) | À mesurer sur trafic réel (`source: docs/RUNBOOK.md`, section Qualification) | Non mesuré |

Les trois lignes issues des dépôts externes décrivent des **trafic simulé**, pas une performance de production. Elles ne-valident ni le pack complet ni ses seuils sur une infrastructure réelle.

![Latence mesurée avant/après](docs/before_after.png)

## Configuration sûre

`config.yaml` applique les invariants suivants :

- `system.dry_run: true` ;
- `repositories.enabled: false` : aucun clone ni pull automatique ;
- `allowed_public_ports: [80, 443, 8080]` ;
- services critiques protégés : `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, `W32Time` ;
- dashboard limité à `127.0.0.1:9955` ;
- `siem_telemetry.enabled: false` ;
- secret HMAC IPC hors du dépôt, sous `D:\Temp\mammouth\autodefs\pack` sur Windows.

`config.yaml` pilote aussi `system.soar_honeypot_port` (8898) et `system.soar_actuator_port`
(9944) : les deux services edge restent sur la boucle locale et ne touchent à aucun port public.

Les chemins `D:/Code/...` sont des défauts locaux. L'URL GitHub de chaque brique sert au clone uniquement lorsque `repositories.enabled` est activé ou que le script d'installation reçoit une option de clone explicite.

La CI GitHub clone les quatre briques publiques dans `companions/` (SHA épinglés) puis exporte `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH` et `SWARM_PACK_FUZZER_PATH` vers `$GITHUB_ENV`. `SWARM_PACK_STATE_DIR` et `SWARM_TEST_TMP` pointent vers `$RUNNER_TEMP`. La matrice reste Windows et Linux, Python 3.11 et 3.12. Ces variables ne changent pas les défauts `dry_run: true` et `repositories.enabled: false`.

## Fichiers du pack

| Fichier | Rôle |
|---|---|
| `autopilot.py` | Superviseur maître : plan, watchdog, recalibration, journal |
| `pack_launcher.py` | Point d'entrée explicite des briques (sys.path forcé) |
| `pack_selftest.py` | Auto-test du lanceur, exécutable hors ligne |
| `config.yaml` | Invariants de sécurité et paramètres des briques |
| `install_and_run.ps1` / `install_and_run.sh` | Installation guidée Windows / Linux |
| `ruff.toml` | Règles de lint partagées par la CI et les contributeurs |
| `tests/chaos_test_suite.py` | 21 scénarios adverses (dont NAT, canary, escalade, fuzzing IPC) |
| `tests/stress_and_visual_report.py` | Mesure de latence et PNG avant/après |
| `docs/` | Guide FR, runbook EN, synthèse RSSI, image mesurée |

## Modules locaux

| Module | Rôle |
|---|---|
| `python_soar/state_sync.py` | état partagé, écriture atomique, verrous |
| `python_soar/forensic_chain.py` | chaîne SHA-256, rotation d'archives compressée |
| `python_soar/ipc_auth.py` | authentification HMAC des messages IPC |
| `python_soar/service_shedder.py` | delestage de services sous contrainte |
| `python_soar/feedback_reporter.py` | remarques opérateur, exceptions locales |
| `python_soar/trust_and_av_bridge.py` | pont de confiance vers l'EDR / l'antivirus |
| `python_soar/endurance_guard.py` | LRU plafonné, quarantaine progressive, Kernel DROP |
| `python_soar/cognitive_tarpit.py` | piege cognitif T3, Pong invincible, labyrinthe infini |
| `python_soar/local_web_dashboard.py` | console locale avec jeton CSRF obligatoire |
| `python_soar/emergency_console.py` | commandes d'urgence |
| `python_soar/tui_dashboard.py` | vue terminal |

## Limites honnêtes

- **Shadow Mode par défaut.** `0.1.2` ne prétend pas être une version qualifiée pour la production.
- Les seuils du moteur sont calibrés sur trafic synthétique. Une calibration shadow sur le trafic de l'exploitant est obligatoire avant toute activation.
- `isp-ai-swarm-defense/tools/recalibrate.py` est absent du clone consulté. Si le calibrateur reste absent, le superviseur journalise une dégradation propre et ne lance aucun recalibrateur.
- Le pack n'effectue ni mise à jour automatique, ni téléchargement automatique par défaut, ni installation de dépendances, ni élévation administrateur.
- Le pack ne confine pas et ne restaure pas le réseau sans une validation explicite. La console locale enregistre une demande ; l'actuateur reste responsable de l'exécution.
- `win11-sec-audit` est spécifique à Windows. `swarm-redteam-fuzzer` est une commande one-shot lourde et n'est pas relance par le watchdog.
- Le hardening Linux (`systemd` et `nftables`) est seulement planifié par défaut. Son installation exige `--apply` et les privilèges root ; aucune élévation automatique n'est tentée.
- Le dashboard est local. Les journaux et l'état contiennent des données opérationnelles et ne doivent pas être publiés sans anonymisation.
- Le coût de bout en bout, le taux de faux positifs sur trafic réel et la tenue en charge restent **à mesurer**.

## Documentation

- [Guide opérationnel FR](docs/GUIDE_OPERATIONNEL.md) — installation, crise L0 à L4, reprise.
- [Operational runbook EN](docs/RUNBOOK.md) — qualification, incident playbook, validation.
- [Executive summary](docs/EXECUTIVE_SUMMARY.md) — vue RSSI en une page.
- [Gouvernance](GOVERNANCE.md), [mainteneurs](MAINTAINERS.md), [sécurité](SECURITY.md), [contribution](CONTRIBUTING.md).

## Licence

MIT — voir [`LICENSE`](LICENSE). Les quatre dépôts externes restent sous leur propre licence et leur propre gouvernance.
