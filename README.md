# autonomous-cyber-defense-pack

Public repository: [`https://github.com/JirA44/autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack)

## English

### What it is for

This pack is a local supervisor for four existing cyberdefense tools. It is for an operator who wants one place to see the plan, start observation, keep a forensic journal, and keep containment behind a human decision. It is not a production shield and it does not replace those four tools.

### How it works

`autopilot.py` reads `config.yaml`, finds the real entry points of the four repositories, and by default watches local daemons in observation (`dry_run: true`) and serves the tracking page `Autonomous Cyber Defense - Local Offline Console` at `http://127.0.0.1:9955`. Local user-system remarks, false-positive exceptions, and a minimal host profile feed an advisory adaptation proposal. The supervisor refreshes that proposal on each observation cycle. The tracking console shows operator status, the local journal, the next safe action, the proposal, CLI, MCP, and local model status. `python pack_cli.py` is the operator CLI. `python pack_cli.py mcp` is the local MCP stdio server. Local models are listed if a loopback runtime answers within the configured timeout (8 seconds by default, with one retry after a timeout, because a local `/api/tags` call can take several seconds under load). From `0.1.14` that retry still happens when a last-good listing already exists. The console still does not retry, so one timeout ends the page wait. If both live attempts fail and a previous successful listing exists, those names are shown as stale. They are not presented as a live measurement, and no model name is invented. Cloud-tagged models are skipped. Nothing is downloaded. The operator can accept or dismiss a proposal as a local note only when the proposal is current. If a local note already covers the current remarks, the next safe action is to keep observation. No repository is cloned unless that is explicitly enabled. The local dashboard stays on `127.0.0.1`. Active mode (`--enforce`), remediation, and any WAN cut require an explicit human action.

### Results

These are measured results, not a production claim.

| Result | Value | Source |
|---|---|---|
| Default mode | observation, `dry_run: true` | `config.yaml`, `python autopilot.py --check-only` |
| Contract tests | 27/27 chaos scenarios pass | `python tests\chaos_test_suite.py` |
| Pack IPC latency, HMAC | p50 `0.0450 ms`, p99 `0.1349 ms` | `docs/before_after.png`, 16/12/2026 |
| Core T3 false positives, synthetic traffic | `0.004325%` (`1/23,119` human sessions) | `isp-ai-swarm-defense/results/results.json` |
| Core T3 detection, synthetic traffic | `81.667637%` (`35,064/42,935` attacker sessions) | `isp-ai-swarm-defense/results/results.json` |
| End-to-end pack latency on real traffic | not measured | `docs/RUNBOOK.md` |
| Production qualification | not qualified | observation only |

> **Compress defense response to milliseconds. Dilate attacker time into hours.**

Version **0.1.14** — local orchestration, observation mode by default.

This pack assembles four public JirA44 components without merging them into a monolith:

1. [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense) — behavioral detection C1/C2, family D, and P4 rehabilitation simulation;
2. [`win-edge-soar`](https://github.com/JirA44/win-edge-soar) — Windows actuation, JA4 TLS/QUIC, canary, service shedding, local console, and cognitive tarpit;
3. [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit) — Windows 11 posture audit and optional remediation;
4. [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer) — adversarial fuzzing of the detector.

The pack orchestrates the components, centralizes configuration, keeps state and the forensic chain, applies reduced CPU priority to children, and watches local daemons. It does not reimplement their algorithms.

### Start in three commands

Prerequisite: Python 3.11 or newer. `python_soar` modules require no mandatory external dependency. `requirements.txt` requires `numpy>=2.4.6`, compatible with Python 3.11. numpy 2.5 and later require Python 3.12. Dependabot therefore ignores `numpy` `>=2.5.0` while CI still tests 3.11, and it does not watch a cargo ecosystem (there is no `Cargo.toml`).

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python pack_cli.py doctor
python pack_cli.py mcp-config
python autopilot.py --once
python autopilot.py
```

- `--check-only` prints only the JSON plan; no repository, process, or secret is created. The plan opens with what the pack is for, how it works, and the measured results, then the public pack URL, whether `tools/recalibrate.py` is present in the core repository, the default tracking page `http://127.0.0.1:9955`, the local feedback summary with the latest advisory proposal, the next safe action, a journal tail, and the count of leftover test events omitted from that tail. It does not start the console or open a browser.
- `--once` starts the local daemons that are present in observation mode, then stops them cleanly.
- with no option, `autopilot.py` stays in observation (`dry_run: true`) and opens the default tracking page `http://127.0.0.1:9955`. Use `--no-browser` to serve the page without opening a browser.

#### Isolated interpreter: why an explicit launcher

The Windows interpreter on the reference machine is built in isolated mode (`python311._pth`): `PYTHONPATH` and the current directory are ignored, so `python -m python_soar.honeypot` fails with `ModuleNotFoundError`. The pack ships `pack_launcher.py`, which inserts the target repository root into `sys.path` and then runs the requested module:

```bash
set SWARM_PACK_REPO=D:\Code\win-edge-soar
set SWARM_PACK_MODULE=python_soar.honeypot
python pack_launcher.py
```

`python pack_selftest.py` checks this contract offline (it prints `PACK_SELFTEST_OK`).

Guided Windows installation:

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Linux, plan only by default:

```bash
bash install_and_run.sh
```

### Automated in real time / Human-governed

| Automated in real time | Human-governed |
|---|---|
| Signal collection, level calculation, continuous observation, logging, quarantine state, operator feedback, local advisory adaptation proposals, and canary detection in explicit mode | Threshold approval, `--enforce` activation, L4 WAN cut, network restoration, Win11 remediation, scheduled-task or rule creation, final containment decision |

Active mode is never enabled silently. `--enforce` requires an explicit action and must be used only after a documented observation phase on real traffic.

### Command registry

| Command | Effect |
|---|---|
| `python autopilot.py --check-only` | Offline JSON plan; opens with purpose, operation, and measured results |
| `python pack_cli.py doctor` | CLI, MCP, and local-model doctor; observation only |
| `python pack_cli.py models` | Lists already-present local models; never downloads |
| `python pack_cli.py mcp` | MCP stdio server for local AI clients |
| `python pack_cli.py mcp-config` | Prints the Cursor MCP snippet, no secret |
| `python pack_cli.py mcp-install` | Merges the pack MCP server into Cursor `mcp.json` after a local backup |
| `python pack_cli.py refresh` | Refreshes the local advisory proposal; never flips `dry_run` |
| `python autopilot.py --once` | One watchdog cycle; children stop cleanly |
| `python autopilot.py` | Supervision loop, `dry_run: true` by default |
| `python autopilot.py --enforce` | Active mode; laboratory and human validation only |
| `python pack_selftest.py` | Checks the launcher contract (repository import) |
| `python tests\chaos_test_suite.py` | 27 contractual adversarial scenarios, no real system action |
| `python tests\stress_and_visual_report.py` | 10,000 in-memory sessions and a measured PNG |
| `python -m ruff check .` | Pack lint (`ruff.toml` included) |

By default, `python autopilot.py` starts the pack dashboard and opens `http://127.0.0.1:9955`. The page title is `Autonomous Cyber Defense - Local Offline Console`, with `Console locale hors-ligne` underneath. `--check-only` only announces that URL. The edge honeypot and the Rust actuator stay on `127.0.0.1`, on ports driven by `system.soar_honeypot_port` (8898 by default, because 8899 is occupied by another local service on the host) and `system.soar_actuator_port` (9944). A busy port is reported by the supervisor (`echec_demarrage_rapide`) and no third-party process is stopped.

Public operator text is English first, then French underneath. Machine tokens such as `echec_demarrage_rapide` stay unchanged.

### Before / After

The pack has not been qualified on a production network. The values below separate reference measurements from the external repositories from measurements produced by the pack stress script.

| Criterion | Before | After | Measurable source |
|---|---|---|---|
| Component control | Four repositories launched separately | Configuration, entry points, and watchdog centralized; no performance gain claimed | `autopilot.py`, `config.yaml` |
| Engine T3 false positives | Core repository reference, outside the pack | `0.004325%` on `1/23,119` human sessions in a synthetic test | `isp-ai-swarm-defense/results/results.json` |
| Engine T3 detection | Core repository reference, outside the pack | `81.667637%` on `35,064/42,935` attacker sessions in a synthetic test | `isp-ai-swarm-defense/results/results.json` |
| Reordering robustness | `98.208687%` T3 for `AI_HARDENED_SWARM`, identity mutation | `4.836543%` T3 for the same class, `shuffle_order` mutation | `swarm-redteam-fuzzer/results/redteam_results.json` |
| Pack local IPC cost | Memory record only, p50 `0.0008 ms` | HMAC signature and verification, p50 `0.0450 ms`, p99 `0.1349 ms` | `docs/before_after.png`, run of 16/12/2026 |
| Pack end-to-end latency | To be measured (`source: docs/RUNBOOK.md`, Qualification section) | To be measured on real traffic (`source: docs/RUNBOOK.md`, Qualification section) | Not measured |

The three rows from the external repositories describe **simulated traffic**, not production performance. They validate neither the full pack nor its thresholds on a real infrastructure.

![Measured latency before/after](docs/before_after.png)

### Safe configuration

`config.yaml` applies these invariants:

- `system.dry_run: true`;
- `repositories.enabled: false`: no automatic clone or pull;
- `allowed_public_ports: [80, 443, 8080]`;
- protected critical services: `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, `W32Time`;
- dashboard limited to `127.0.0.1:9955`;
- `siem_telemetry.enabled: false`;
- `feedback_loop.local_only: true` and `feedback_loop.upload: false`;
- HMAC IPC secret outside the repository, under `D:\Temp\mammouth\autodefs\pack` on Windows.

`config.yaml` also drives `system.soar_honeypot_port` (8898) and `system.soar_actuator_port` (9944): both edge services stay on loopback and touch no public port.

`D:/Code/...` paths are local defaults. Each component GitHub URL is used for clone only when `repositories.enabled` is turned on or the install script receives an explicit clone option.

GitHub CI clones the four public components into `companions/` (pinned SHAs) and exports `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH`, and `SWARM_PACK_FUZZER_PATH` to `$GITHUB_ENV`. `SWARM_PACK_STATE_DIR` and `SWARM_TEST_TMP` point to `$RUNNER_TEMP`. The matrix remains Windows and Linux, Python 3.11 and 3.12. These variables do not change the defaults `dry_run: true` and `repositories.enabled: false`.

### Pack files

| File | Role |
|---|---|
| `autopilot.py` | Master supervisor: plan, watchdog, recalibration, journal |
| `pack_cli.py` | Operator CLI: doctor, status, models, advise, MCP, check |
| `pack_launcher.py` | Explicit component entry point (forced sys.path) |
| `pack_selftest.py` | Launcher self-test, runnable offline |
| `config.yaml` | Security invariants and component parameters |
| `install_and_run.ps1` / `install_and_run.sh` | Guided Windows / Linux installation |
| `ruff.toml` | Lint rules shared by CI and contributors |
| `tests/chaos_test_suite.py` | 27 adversarial scenarios (including NAT, canary, escalation, IPC fuzzing, local feedback, operator review, console workflow, CLI, MCP, local models) |
| `tests/stress_and_visual_report.py` | Latency measurement and before/after PNG |
| `docs/` | Operational guide, runbook, executive summary, measured image |

### Local modules

| Module | Role |
|---|---|
| `python_soar/state_sync.py` | shared state, atomic write, locks |
| `python_soar/forensic_chain.py` | SHA-256 chain, compressed archive rotation |
| `python_soar/ipc_auth.py` | HMAC authentication of IPC messages |
| `python_soar/service_shedder.py` | service shedding under constraint |
| `python_soar/feedback_reporter.py` | operator remarks, local exceptions |
| `python_soar/system_feedback_loop.py` | local host profile, advisory proposal, and operator review notes |
| `python_soar/trust_and_av_bridge.py` | trust bridge to EDR / antivirus |
| `python_soar/endurance_guard.py` | capped LRU, progressive quarantine, Kernel DROP |
| `python_soar/cognitive_tarpit.py` | T3 cognitive tarpit, unbeatable Pong, infinite maze |
| `python_soar/journal_view.py` | operator journal tail; leftover test events stay on disk but are omitted from the tail |
| `python_soar/ai_models.py` | local model inventory and advisory notes; no pull, no WAN |
| `python_soar/pack_mcp.py` | MCP stdio server; refuses enforce and containment tools |
| `python_soar/local_web_dashboard.py` | local console with mandatory CSRF token |
| `python_soar/emergency_console.py` | emergency commands |
| `python_soar/tui_dashboard.py` | terminal view |

### Local user-system feedback

The pack keeps a local return path from the operator's system. It stores operator remarks, false-positive exceptions, and a minimal host profile: OS, hashed machine label, and software contexts already typed in remarks. It does not collect secrets, tokens, or raw user files. Nothing is uploaded. `siem_telemetry` stays disabled by default.

From that local record the pack writes an advisory proposal: observation notes, exception candidates, and tuning ideas. Continuous means the supervisor refreshes the proposal on its observation cycle. It does not auto-apply enforcement. A human still approves thresholds and any active mode. The proposal is not production tuning.

The tracking console at `http://127.0.0.1:9955` shows operator status, the persisted proposal timestamp, the local supervisor journal, the next safe action, and the latest proposal in English then French. An empty or stale proposal is marked explicitly. MCP `pack_status` uses that same next safe action. Saving a remark records a local note; a typed process or IP is stored only in the local exceptions file and does not apply containment. The operator can accept or dismiss the proposal as a local note in `proposal_operator_notes.jsonl`. That note does not change `dry_run`, does not apply exception candidates, and does not activate protection. Accept or dismiss is refused unless the proposal is current. If a local note already covers the current remarks, the next safe action is to keep observation. `python autopilot.py --check-only` includes the same snapshot, the next safe action, a journal tail, and the omitted leftover-test count, and starts no daemon.

### Honest limits

- **Shadow Mode by default.** `0.1.14` does not claim to be a production-qualified version.
- MCP, the CLI, and local models stay advisory. They never enable `--enforce`, never cut the WAN, and never download a model. A stale last-good inventory is labelled stale. `--check-only`, the CLI, and MCP retry once after a timeout even when last-good names exist. The console does not retry.
- A closed local model port fails fast. A TCP timeout still tries HTTP, because the host can be slow under load.
- Local feedback proposals are not production tuning. They do not change containment thresholds and do not activate protection.
- Engine thresholds are calibrated on synthetic traffic. Shadow calibration on the operator's traffic is mandatory before any activation.
- `isp-ai-swarm-defense/tools/recalibrate.py` is absent from the inspected clone. If the calibrator stays absent, the supervisor logs a clean degradation and launches no substitute recalibrator.
- The pack performs no automatic update, no automatic download by default, no dependency installation, and no administrator elevation.
- The pack does not contain or restore the network without explicit validation. The local console records a request; the actuator remains responsible for execution.
- `win11-sec-audit` is Windows-specific. `swarm-redteam-fuzzer` is a heavy one-shot command and is not relaunched by the watchdog.
- Linux hardening (`systemd` and `nftables`) is only planned by default. Installation requires `--apply` and root privileges; no automatic elevation is attempted.
- The dashboard is local. Logs and state contain operational data and must not be published without anonymization.
- End-to-end cost, real-traffic false-positive rate, and load behavior remain **to be measured**.

### Documentation

- [Operational guide](docs/GUIDE_OPERATIONNEL.md) — installation, L0 to L4 crisis, recovery. English, then French.
- [Operational runbook](docs/RUNBOOK.md) — qualification, incident playbook, validation. English, then French.
- [Executive summary](docs/EXECUTIVE_SUMMARY.md) — one-page view for a security lead. English, then French.
- [Governance](GOVERNANCE.md), [maintainers](MAINTAINERS.md), [security](SECURITY.md), [contributing](CONTRIBUTING.md). English, then French.

### License

MIT — see [`LICENSE`](LICENSE). The four external repositories keep their own license and governance.

---

## Français

### À quoi ça sert

Ce pack est un superviseur local de quatre outils de cyberdéfense déjà existants. Il sert à un opérateur qui veut un seul endroit pour voir le plan, démarrer l'observation, garder un journal forensique, et laisser le confinement derrière une décision humaine. Ce n'est pas un bouclier de production et il ne remplace pas ces quatre outils.

### Comment ça marche

`autopilot.py` lit `config.yaml`, trouve les vrais points d'entrée des quatre dépôts, et par défaut surveille les daemons locaux en observation (`dry_run: true`) et sert la page de suivi `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` sur `http://127.0.0.1:9955`. Les remarques locales, les exceptions de faux positifs et un profil d'hôte minimal alimentent une proposition d'adaptation consultative. Le superviseur rafraîchit cette proposition à chaque cycle d'observation. La console de suivi affiche le statut opérateur, le journal local, la prochaine action sûre, la proposition, le CLI, le MCP et les modèles locaux. `python pack_cli.py` est le CLI opérateur. `python pack_cli.py mcp` est le serveur MCP stdio local. Les modèles locaux sont listés si un runtime en boucle locale répond dans le délai configuré (8 secondes par défaut, avec un nouvel essai après timeout, car un appel local `/api/tags` peut prendre plusieurs secondes sous charge). Depuis `0.1.14`, ce nouvel essai a encore lieu lorsqu'un listing last-good existe déjà. La console ne réessaie toujours pas, donc un seul délai termine l'attente de la page. Si les deux tentatives live échouent et qu'un listing réussi précédent existe, ces noms sont affichés comme périmés. Ils ne sont pas présentés comme une mesure live, et aucun nom de modèle n'est inventé. Les modèles étiquetés cloud sont ignorés. Rien n'est téléchargé. L'opérateur peut accepter ou rejeter une proposition comme note locale seulement lorsque la proposition est à jour. Si une note locale couvre déjà les remarques courantes, la prochaine action sûre est de garder l'observation. Aucun dépôt n'est cloné sauf activation explicite. Le dashboard local reste sur `127.0.0.1`. Le mode actif (`--enforce`), la remédiation et toute coupure WAN exigent une action humaine explicite.

### Résultats

Ce sont des résultats mesurés, pas un claim de production.

| Résultat | Valeur | Source |
|---|---|---|
| Mode par défaut | observation, `dry_run: true` | `config.yaml`, `python autopilot.py --check-only` |
| Tests de contrat | 27/27 scénarios chaos réussis | `python tests\chaos_test_suite.py` |
| Latence IPC du pack, HMAC | p50 `0,0450 ms`, p99 `0,1349 ms` | `docs/before_after.png`, 16/12/2026 |
| Faux positifs T3 du core, trafic synthétique | `0,004325 %` (`1/23 119` sessions humaines) | `isp-ai-swarm-defense/results/results.json` |
| Détection T3 du core, trafic synthétique | `81,667637 %` (`35 064/42 935` sessions attaquantes) | `isp-ai-swarm-defense/results/results.json` |
| Latence de bout en bout du pack sur trafic réel | non mesurée | `docs/RUNBOOK.md` |
| Qualification production | non qualifié | observation seulement |

> **Comprimer le temps de defense en millisecondes. Dilater le temps d'attaque en heures.**

Version **0.1.14** — orchestration locale, mode observation par défaut.

Dépôt public : [`https://github.com/JirA44/autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack)

Ce pack assemble quatre briques publiques de JirA44 sans les fusionner en un monolithe :

1. [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense) — détection comportementale C1/C2, famille D et simulation de réhabilitation P4 ;
2. [`win-edge-soar`](https://github.com/JirA44/win-edge-soar) — actuation Windows, JA4 TLS/QUIC, canary, delestage, console locale et piege cognitif ;
3. [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit) — audit de posture Windows 11 et remédiation optionnelle ;
4. [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer) — fuzzing adversarial du détecteur.

Le pack orchestre les briques, centralise la configuration, conserve l'état et la chaîne forensique, applique une priorité CPU réduite aux enfants et surveille les daemons locaux. Il ne réimplémente pas leurs algorithmes.

### Démarrage en trois commandes

Prérequis : Python 3.11 ou plus récent. Les modules `python_soar` n'exigent aucune dépendance externe obligatoire. `requirements.txt` exige `numpy>=2.4.6`, compatible Python 3.11. numpy 2.5 et plus exige Python 3.12. Dependabot ignore donc `numpy` `>=2.5.0` tant que la CI teste 3.11, et ne surveille pas d'écosystème cargo (aucun `Cargo.toml`).

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python pack_cli.py doctor
python pack_cli.py mcp-config
python autopilot.py --once
python autopilot.py
```

- `--check-only` affiche uniquement le plan JSON ; aucun dépôt, processus ou secret n'est créé. Le plan s'ouvre sur l'utilité, le fonctionnement et les résultats mesurés, puis l'URL publique du pack, indique si `tools/recalibrate.py` est présent dans le dépôt core, annonce la page de suivi par défaut `http://127.0.0.1:9955`, et inclut le résumé de retour local, la dernière proposition consultative, la prochaine action sûre, un extrait du journal et le nombre de restes de tests omis de cet extrait. Il ne démarre pas la console et n'ouvre pas de navigateur.
- `--once` démarre les daemons locaux présents en mode observation, puis les arrête proprement.
- sans option, `autopilot.py` reste en observation (`dry_run: true`) et ouvre la page de suivi par défaut `http://127.0.0.1:9955`. `--no-browser` sert la page sans ouvrir de navigateur.

#### Interpréteur isolé : pourquoi un lanceur explicite

L'interpréteur Windows de la machine est compilé en mode isolé (`python311._pth`) : `PYTHONPATH` et le répertoire courant y sont ignorés, donc `python -m python_soar.honeypot` échoue avec `ModuleNotFoundError`. Le pack embarque `pack_launcher.py`, qui insère explicitement la racine du dépôt cible dans `sys.path` puis exécute le module demandé :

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

### Autogéré en temps réel / Cogéré par l'humain

| Autogéré en temps réel | Cogéré par l'humain |
|---|---|
| Collecte des signaux, calcul du niveau, observation continue, journalisation, état de quarantaine, retours opérateur, propositions d'adaptation consultatives et détection de canary en mode explicite | Validation du seuil, activation de `--enforce`, coupe WAN L4, restauration réseau, application de la remédiation Win11, création d'une règle ou d'une tâche planifiée, décision finale de confinement |

Le mode actif n'est jamais activé silencieusement. `--enforce` demande une action explicite et ne doit être utilisé qu'après une phase d'observation documentée sur le trafic réel.

### Registre d'exécution

| Commande | Effet |
|---|---|
| `python autopilot.py --check-only` | Plan JSON hors-ligne ; s'ouvre sur l'utilité, le fonctionnement et les résultats mesurés |
| `python pack_cli.py doctor` | Diagnostic CLI, MCP et modèles locaux ; observation seulement |
| `python pack_cli.py models` | Liste les modèles locaux déjà présents ; aucun téléchargement |
| `python pack_cli.py mcp` | Serveur MCP stdio pour les clients IA locaux |
| `python pack_cli.py mcp-config` | Affiche l'extrait MCP Cursor, sans secret |
| `python pack_cli.py mcp-install` | Fusionne le serveur MCP du pack dans `mcp.json` Cursor après sauvegarde locale |
| `python pack_cli.py refresh` | Rafraîchit la proposition consultative locale ; ne bascule jamais `dry_run` |
| `python autopilot.py --once` | Un cycle de watchdog ; arrêt propre des enfants |
| `python autopilot.py` | Boucle de supervision, `dry_run: true` par défaut |
| `python autopilot.py --enforce` | Mode actif ; laboratoire et validation humaine uniquement |
| `python pack_selftest.py` | Vérifie le contrat du lanceur (import d'un dépôt) |
| `python tests\chaos_test_suite.py` | 27 scénarios adverses contractuels, sans action système réelle |
| `python tests\stress_and_visual_report.py` | 10 000 sessions en mémoire et PNG mesuré |
| `python -m ruff check .` | Lint du pack (`ruff.toml` inclus) |

Par défaut, `python autopilot.py` démarre le dashboard du pack et ouvre `http://127.0.0.1:9955`. Le titre de la page est `Autonomous Cyber Defense - Local Offline Console`, avec `Console locale hors-ligne` en dessous. `--check-only` annonce seulement cette URL. Le honeypot edge et l'actuateur Rust restent sur `127.0.0.1`, ports pilotés par `system.soar_honeypot_port` (8898 par défaut, car 8899 est occupé par un autre service local sur la machine hôte) et `system.soar_actuator_port` (9944). Un port déjà occupé est signalé par le superviseur (`echec_demarrage_rapide`) sans qu'aucun processus tiers ne soit arrêté.

Le texte opérateur public est en anglais d'abord, puis en français en dessous. Les jetons machine tels que `echec_demarrage_rapide` restent inchangés.

### Avant / Après

Le pack n'a pas été qualifié sur un réseau de production. Les valeurs ci-dessous distinguent les mesures de référence des dépôts externes des mesures réalisées par le script de stress du pack.

| Critère | Avant | Après | Source mesurable |
|---|---|---|---|
| Pilotage des briques | Quatre dépôts lancés séparément | Configuration, points d'entrée et watchdog centralisés ; aucun gain de performance revendiqué | `autopilot.py`, `config.yaml` |
| Faux positifs T3 du moteur | Référence du dépôt core, hors pack | `0,004325 %` sur `1/23 119` sessions humaines en test synthétique | `isp-ai-swarm-defense/results/results.json` |
| Détection T3 du moteur | Référence du dépôt core, hors pack | `81,667637 %` sur `35 064/42 935` sessions attaquantes en test synthétique | `isp-ai-swarm-defense/results/results.json` |
| Robustesse au réordonnancement | `98,208687 %` T3 pour `AI_HARDENED_SWARM`, mutation identité | `4,836543 %` T3 pour la même classe, mutation `shuffle_order` | `swarm-redteam-fuzzer/results/redteam_results.json` |
| Coût local IPC du pack | Enregistrement mémoire seul, p50 `0,0008 ms` | Signature et vérification HMAC, p50 `0,0450 ms`, p99 `0,1349 ms` | `docs/before_after.png`, exécution du 16/12/2026 |
| Latence de bout en bout du pack | À mesurer (`source: docs/RUNBOOK.md`, section Qualification) | À mesurer sur trafic réel (`source: docs/RUNBOOK.md`, section Qualification) | Non mesuré |

Les trois lignes issues des dépôts externes décrivent du **trafic simulé**, pas une performance de production. Elles ne valident ni le pack complet ni ses seuils sur une infrastructure réelle.

![Latence mesurée avant/après](docs/before_after.png)

### Configuration sûre

`config.yaml` applique les invariants suivants :

- `system.dry_run: true` ;
- `repositories.enabled: false` : aucun clone ni pull automatique ;
- `allowed_public_ports: [80, 443, 8080]` ;
- services critiques protégés : `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, `W32Time` ;
- dashboard limité à `127.0.0.1:9955` ;
- `siem_telemetry.enabled: false` ;
- `feedback_loop.local_only: true` et `feedback_loop.upload: false` ;
- secret HMAC IPC hors du dépôt, sous `D:\Temp\mammouth\autodefs\pack` sur Windows.

`config.yaml` pilote aussi `system.soar_honeypot_port` (8898) et `system.soar_actuator_port` (9944) : les deux services edge restent sur la boucle locale et ne touchent à aucun port public.

Les chemins `D:/Code/...` sont des défauts locaux. L'URL GitHub de chaque brique sert au clone uniquement lorsque `repositories.enabled` est activé ou que le script d'installation reçoit une option de clone explicite.

La CI GitHub clone les quatre briques publiques dans `companions/` (SHA épinglés) puis exporte `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH` et `SWARM_PACK_FUZZER_PATH` vers `$GITHUB_ENV`. `SWARM_PACK_STATE_DIR` et `SWARM_TEST_TMP` pointent vers `$RUNNER_TEMP`. La matrice reste Windows et Linux, Python 3.11 et 3.12. Ces variables ne changent pas les défauts `dry_run: true` et `repositories.enabled: false`.

### Fichiers du pack

| Fichier | Rôle |
|---|---|
| `autopilot.py` | Superviseur maître : plan, watchdog, recalibration, journal |
| `pack_cli.py` | CLI opérateur : doctor, status, models, advise, MCP, check |
| `pack_launcher.py` | Point d'entrée explicite des briques (sys.path forcé) |
| `pack_selftest.py` | Auto-test du lanceur, exécutable hors ligne |
| `config.yaml` | Invariants de sécurité et paramètres des briques |
| `install_and_run.ps1` / `install_and_run.sh` | Installation guidée Windows / Linux |
| `ruff.toml` | Règles de lint partagées par la CI et les contributeurs |
| `tests/chaos_test_suite.py` | 27 scénarios adverses (dont NAT, canary, escalade, fuzzing IPC, retour local, revue opérateur, flux console, CLI, MCP, modèles locaux) |
| `tests/stress_and_visual_report.py` | Mesure de latence et PNG avant/après |
| `docs/` | Guide opérationnel, runbook, synthèse RSSI, image mesurée |

### Modules locaux

| Module | Rôle |
|---|---|
| `python_soar/state_sync.py` | état partagé, écriture atomique, verrous |
| `python_soar/forensic_chain.py` | chaîne SHA-256, rotation d'archives compressée |
| `python_soar/ipc_auth.py` | authentification HMAC des messages IPC |
| `python_soar/service_shedder.py` | delestage de services sous contrainte |
| `python_soar/feedback_reporter.py` | remarques opérateur, exceptions locales |
| `python_soar/system_feedback_loop.py` | profil d'hôte local, proposition consultative et notes de revue opérateur |
| `python_soar/trust_and_av_bridge.py` | pont de confiance vers l'EDR / l'antivirus |
| `python_soar/endurance_guard.py` | LRU plafonné, quarantaine progressive, Kernel DROP |
| `python_soar/cognitive_tarpit.py` | piege cognitif T3, Pong invincible, labyrinthe infini |
| `python_soar/journal_view.py` | extrait de journal opérateur ; les restes de tests restent sur disque mais sont omis de l'extrait |
| `python_soar/ai_models.py` | inventaire des modèles locaux et notes consultatives ; aucun pull, aucun WAN |
| `python_soar/pack_mcp.py` | serveur MCP stdio ; refuse enforce et les outils de confinement |
| `python_soar/local_web_dashboard.py` | console locale avec jeton CSRF obligatoire |
| `python_soar/emergency_console.py` | commandes d'urgence |
| `python_soar/tui_dashboard.py` | vue terminal |

### Retour local des systèmes utilisateurs

Le pack conserve un retour local depuis le système de l'opérateur. Il enregistre les remarques, les exceptions de faux positifs et un profil d'hôte minimal : OS, label machine haché, et contextes logiciels déjà saisis dans les remarques. Il ne collecte ni secrets, ni jetons, ni fichiers utilisateur bruts. Rien n'est téléversé. `siem_telemetry` reste désactivé par défaut.

À partir de cet enregistrement local, le pack écrit une proposition consultative : notes d'observation, candidats d'exception et idées de réglage. Continu signifie que le superviseur rafraîchit la proposition à chaque cycle d'observation. Il n'applique pas l'enforcement tout seul. Un humain valide encore les seuils et tout mode actif. La proposition n'est pas un réglage de production.

La console de suivi sur `http://127.0.0.1:9955` affiche le statut opérateur, l'horodatage de la proposition persistée, le journal local du superviseur, la prochaine action sûre et la dernière proposition en anglais puis en français. Le MCP `pack_status` utilise cette même prochaine action sûre. Une proposition vide ou périmée est signalée explicitement. Enregistrer une remarque stocke une note locale ; un processus ou une IP saisis sont seulement écrits dans le fichier d'exceptions locales et n'appliquent pas le confinement. L'opérateur peut accepter ou rejeter la proposition comme note locale dans `proposal_operator_notes.jsonl` seulement lorsque la proposition est à jour. Cette note ne change pas `dry_run`, n'applique pas les candidats d'exception et n'active pas la protection. Si une note locale couvre déjà les remarques courantes, la prochaine action sûre est de garder l'observation. `python autopilot.py --check-only` inclut le même instantané, la prochaine action sûre, un extrait du journal et le nombre de restes de tests omis, et ne démarre aucun daemon.

### Limites honnêtes

- **Shadow Mode par défaut.** `0.1.14` ne prétend pas être une version qualifiée pour la production.
- Le MCP, le CLI et les modèles locaux restent consultatifs. Ils n'activent jamais `--enforce`, ne coupent jamais le WAN et ne téléchargent aucun modèle. Un inventaire last-good périmé est étiqueté périmé. `--check-only`, le CLI et le MCP réessaient une fois après timeout même si des noms last-good existent. La console ne réessaie pas.
- Un port de modèles local fermé échoue vite. Un timeout TCP tente encore HTTP, car l'hôte peut être lent sous charge.
- Les propositions de retour local ne sont pas un réglage de production. Elles ne changent pas les seuils de confinement et n'activent pas la protection.
- Les seuils du moteur sont calibrés sur trafic synthétique. Une calibration shadow sur le trafic de l'exploitant est obligatoire avant toute activation.
- `isp-ai-swarm-defense/tools/recalibrate.py` est absent du clone consulté. Si le calibrateur reste absent, le superviseur journalise une dégradation propre et ne lance aucun recalibrateur.
- Le pack n'effectue ni mise à jour automatique, ni téléchargement automatique par défaut, ni installation de dépendances, ni élévation administrateur.
- Le pack ne confine pas et ne restaure pas le réseau sans une validation explicite. La console locale enregistre une demande ; l'actuateur reste responsable de l'exécution.
- `win11-sec-audit` est spécifique à Windows. `swarm-redteam-fuzzer` est une commande one-shot lourde et n'est pas relancée par le watchdog.
- Le hardening Linux (`systemd` et `nftables`) est seulement planifié par défaut. Son installation exige `--apply` et les privilèges root ; aucune élévation automatique n'est tentée.
- Le dashboard est local. Les journaux et l'état contiennent des données opérationnelles et ne doivent pas être publiés sans anonymisation.
- Le coût de bout en bout, le taux de faux positifs sur trafic réel et la tenue en charge restent **à mesurer**.

### Documentation

- [Guide opérationnel](docs/GUIDE_OPERATIONNEL.md) — installation, crise L0 à L4, reprise. Anglais, puis français.
- [Runbook opérationnel](docs/RUNBOOK.md) — qualification, playbook d'incident, validation. Anglais, puis français.
- [Synthèse exécutive](docs/EXECUTIVE_SUMMARY.md) — vue RSSI en une page. Anglais, puis français.
- [Gouvernance](GOVERNANCE.md), [mainteneurs](MAINTAINERS.md), [sécurité](SECURITY.md), [contribution](CONTRIBUTING.md). Anglais, puis français.

### Licence

MIT — voir [`LICENSE`](LICENSE). Les quatre dépôts externes restent sous leur propre licence et leur propre gouvernance.
