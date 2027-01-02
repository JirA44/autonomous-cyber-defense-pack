# Operational guide / Guide opérationnel

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### What it is for

This pack is a local supervisor for four existing cyberdefense tools. It is for an operator who wants one place to see the plan, start observation, keep a forensic journal, and keep containment behind a human decision. It is not a production shield and it does not replace those four tools.

### How it works

`autopilot.py` reads `config.yaml`, finds the real entry points of the four repositories, and by default watches local daemons in observation (`dry_run: true`) and serves the tracking page `Autonomous Cyber Defense - Local Offline Console` at `http://127.0.0.1:9955`. Local remarks feed an advisory adaptation proposal that the supervisor refreshes on each observation cycle. `python pack_cli.py` is the operator CLI. `python pack_cli.py mcp` is the MCP stdio server. `python pack_cli.py refresh` refreshes a stale advisory proposal without flipping `dry_run`. Local models stay advisory and are never downloaded. The inventory timeout defaults to 8 seconds, with one retry after a timeout. From `0.1.14` that retry still happens when a last-good listing already exists. The local console serves status on a thread so a slow model inventory does not freeze the page. Console inventory does not retry, so one timeout ends the wait. If both live attempts fail and a previous successful inventory exists, those names are shown as stale. No model name is invented. Cloud-tagged model names are skipped. No repository is cloned unless that is explicitly enabled. The local dashboard stays on `127.0.0.1`. Active mode (`--enforce`), remediation, and any WAN cut require an explicit human action.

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

### 1. Purpose and status

This guide describes local operation of `autonomous-cyber-defense-pack` version `0.1.14`. The pack is a **supervisor of external components** in observation mode. Alone, it is not a qualified production chain.

The four components remain independent repositories:

- detection: [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense);
- edge actuation: [`win-edge-soar`](https://github.com/JirA44/win-edge-soar);
- posture audit: [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit);
- fuzzing: [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer).

### 2. Prerequisites

- Python 3.11 or newer. numpy 2.5+ requires Python 3.12; while CI covers 3.11, the floor stays `numpy>=2.4.6`.
- Windows 11 for posture audit and the edge Rust actuator.
- Linux with `systemd`, `nft`, `git`, and Python for hardened Linux installation.
- Administrator rights only when an explicit action requires them. The pack never forces elevation.

`python_soar` modules work without a mandatory external dependency. `psutil` and `PyYAML` are optional: fallbacks are provided.

### 3. Safe start

#### 3.1 Offline plan

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
```

The JSON output contains the pack identity (`pack.url`, `pack.version`), the mode, the four repositories, the entry points, the watchdog interval, the recalibration window, whether the core calibrator is present, the state paths, the default tracking page `http://127.0.0.1:9955`, the local feedback snapshot, the CLI, the MCP stdio command, and the local model inventory. No daemon is started, the console is not served, no browser is opened, and the IPC secret is not created.

```powershell
python pack_cli.py doctor
python pack_cli.py models
python pack_cli.py mcp-config
```

#### 3.2 Single cycle

```powershell
python autopilot.py --once
```

Present edge daemons and the pack console start with `SWARM_DRY_RUN=1` and `BELOW_NORMAL` CPU priority, then stop. One-shot commands for the engine, the audit, and the fuzzer are listed and never relaunched in a loop by the watchdog.

#### 3.3 Continuous observation

```powershell
python autopilot.py
```

The watchdog keeps the configured interval, two seconds by default. Each child restarts with a limit of ten restarts per minute. Recalibration is limited to one cycle per 24-hour window. Each observation cycle also refreshes the local advisory adaptation proposal. Continuous start serves the default tracking page at `http://127.0.0.1:9955` and opens the browser unless `--no-browser`, `dashboard.open_browser: false`, or CI is set.

#### 3.4 Active mode

```powershell
python autopilot.py --enforce
```

This mode is reserved for the laboratory and documented human validation. It does not automatically release an L4 WAN cut: the edge actuator still requires its own safety conditions.

### 4. Windows installation

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

By default, the script:

1. produces the JSON plan;
2. clones nothing;
3. runs `win11-sec-audit` in observation-only mode if the repository is present;
4. applies no remediation;
5. creates no scheduled task;
6. starts `autopilot.py` in observation.

Explicit options:

| Option | Effect |
|---|---|
| `-Clone` | clones configured repositories that are absent; no pull of existing clones |
| `-ApplyRemediation` | runs `scripts/setup_defense.ps1` from the audit repository |
| `-Enforce` | passes `--enforce` to the autopilot |
| `-InstallScheduledTask` | creates the `AutonomousCyberDefensePack` task; requires administrator rights |
| `-CheckOnly` | stops the script after the plan and the audit |

The script never calls `Start-Process -Verb RunAs`. If a step requires administration, the failure is explicit.

### 5. Linux installation

Plan only, no modification:

```bash
bash install_and_run.sh
```

Application:

```bash
sudo bash install_and_run.sh --apply
```

`--apply` installs:

- `autonomous-cyber-defense.service` with `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, emptied capabilities, and write space limited to state;
- `autonomous-cyber-defense-firewall.service` with a dedicated `nft` table;
- an input policy that allows loopback, established connections, and ports `80`, `443`, `8080`.

`--clone` requires `--apply`. `--enforce` also requires `--apply` and must never be enabled without a risk review.

### 6. Local interfaces

| Interface | Address | Use |
|---|---|---|
| Pack dashboard | `http://127.0.0.1:9955` | default tracking page: state, journal, CSRF-protected action request |
| Edge honeypot | `127.0.0.1:8898` by default (`system.soar_honeypot_port`) | capture and T3 tarpit |
| Edge actuator | `127.0.0.1:9944` by default (`system.soar_actuator_port`) | local JSON-lines protocol |
| TTY console | local | inspection and `CUT_WAN` / `RESTORE` requests |

Port 8899 is left to the local service that already owned it on the host; port 8898 belongs to the pack. If a port stays busy, the supervisor logs `echec_demarrage_rapide` and stops no third-party process.

Pack console:

```powershell
python python_soar\local_web_dashboard.py
python python_soar\emergency_console.py
```

On the four external repositories, components start through `pack_launcher.py`: the Windows interpreter on the reference machine is in isolated mode (`python311._pth`), so `PYTHONPATH` and the current directory are ignored and `-m python_soar.honeypot` would fail. `python pack_selftest.py` validates this contract offline.

The HTTP console does not execute a cut directly. It writes a command into state; the actuator remains responsible for applying it.

Operator-facing console text is English first, then French underneath.

### 7. Crisis handling L0 to L4

#### L0 — observation

- Signals collected, decision logged, no containment action.
- Response: verify the source, the context, and known false positives.
- Human decision: no automatic escalation.

#### L1 — diversion and report

- The edge rule reports an unauthorized public port or diverts a hostile session to the honeypot.
- The NAT filter remains a heuristic; high JA4 diversity is a clue, not proof.
- Human decision: confirm the context before keeping the rule.

#### L2 — targeted stop and quarantine

- The edge actuator may stop a process and quarantine a file or a task according to its protection rules.
- Pack shedding always spares `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, and `W32Time`.
- Human decision: identify the process owner and preserve evidence.

#### L3 — freeze of the exposed zone

- Edge escalation may freeze the DMZ and block egress after several corroborating signals.
- Review processes, the task, the IP address, and network direction before keeping the state.
- Human decision: authorize the duration and target of each block.

#### L4 — host isolation

- Full isolation cuts the host network access. WAN cut and restoration are never automatic in the pack.
- Before action: preserve the canary, logs, `runtime_state.json`, and the forensic chain.
- Edge recovery relies on `restore_network.ps1` from `win-edge-soar`, not on the pack dashboard.
- Human decision: explicit validation is mandatory; keep a recovery path out of ransomware reach.

### 8. Canary and false positive

The edge canary is a manual entry point. Enabling it may create witness files in user profiles: the watchdog never starts it.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

For a false positive, record the process, path, and context. Local exceptions are kept outside the repository by `feedback_reporter`.

### 8.1 Local feedback and advisory adaptation

The pack collects operator remarks, false-positive exceptions, and a minimal host profile (OS, hashed machine label, software contexts already typed in remarks). It stores them in the pack state directory. It does not collect secrets, tokens, or raw user files, and it does not upload telemetry.

The local loop writes `system_profile.json` and `adaptation_proposal.json`. The proposal lists observation notes, exception candidates, and tuning ideas. It is advisory: it does not change containment thresholds, does not flip `dry_run`, and does not activate `--enforce`, WAN cut, or remediation. Human approval remains required. These proposals are not production tuning.

The tracking console shows operator status, the persisted proposal timestamp, the local supervisor journal, the next safe action, and the latest summary and proposal in English then French. MCP `pack_status` uses that same next safe action. An empty or stale proposal is marked explicitly. Saving a remark records a local note; a typed process or IP is stored only as a local exception file and does not apply containment. The operator can accept or dismiss the proposal as a local note only when the proposal is current. That note does not change `dry_run`, does not apply exception candidates, and does not activate protection. If a local note already covers the current remarks, the next safe action is to keep observation. `--check-only` includes the same snapshot, the next safe action, a journal tail, and the omitted leftover-test count, without starting daemons.

### 9. Recalibration

The expected calibrator is `tools/recalibrate.py` in the core repository. It is absent from the inspected clone. In that case:

- the journal contains `calibrateur absent dans le depot core`;
- no other script is executed in its place;
- the window stays consumed so a recalibration loop cannot start.

A shadow calibration must be produced from authorized real traffic, with a strict separation of human and attacker populations.

### 10. Evidence locations

On Windows, default state lives under `D:\Temp\mammouth\autodefs\pack`:

- `autopilot.jsonl`: supervisor decisions;
- `runtime_state.json`: shared state;
- `ipc_secret.key`: local HMAC secret, never in the repository;
- `manual_override.cmd`: human action request;
- `feedback_audit.jsonl` and `local_exceptions.json`: operator remarks and local exceptions;
- `system_profile.json` and `adaptation_proposal.json`: local host profile and advisory proposal;
- `proposal_operator_notes.jsonl`: local accept or dismiss notes; they do not change `dry_run`;
- forensic logs and component archives according to their own configuration.

Never version these files. Do not transmit attacker or end-user data without anonymization.

### 11. Exit tests

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

The chaos suite must never stop a real service. It covers 27 scenarios, including rehabilitation, shedding under constraint, the forensic chain, IPC authentication, envelope fuzzing, NAT, canary, L0 to L4 escalation, the launcher contract, a real core smoke run, the local advisory feedback loop, operator proposal review, the operator console workflow, the operator CLI, MCP stdio, and local advisory models. Scenario 4 checks secondary services of the current OS (Windows: `SSDPSRV` / `WinRM` / `LanmanServer`; Linux: `avahi-daemon` / `ssh` / `smbd`). Scenario 17 detects `win_swarm_actuator.exe` on Windows and `linux_swarm_actuator` on Linux. The core smoke (scenario 21) requires the core repository: locally through `config.yaml`, in CI through `SWARM_PACK_CORE_PATH`. Scenario 22 checks persistence, proposal generation, and that adaptation never flips `dry_run` or applies containment. Scenario 23 checks bilingual operator review, explicit empty or stale status, refusal of accept or dismiss while the proposal is not current, and that a covering local note changes the next safe action to keep observation. Scenario 24 checks operator status, the local journal, the next safe action, honest remark wording, and that chaos tests do not write the operator journal. Stress measures 10,000 in-memory sessions and produces `docs/before_after.png`.

### 12. Criteria for leaving observation mode

Before `--enforce`, document at least:

- false-positive and false-negative rates on authorized real traffic;
- end-to-end latency p50, p95, p99, and maximum;
- NAT behavior in a shared environment;
- network restoration proof;
- allowlist of critical processes and services;
- on-call procedure and L4 decision owner;
- validation that the canary, logs, and forensic chain are protected.

Without this evidence, the correct status remains **observation**.

---

## Français

### À quoi ça sert

Ce pack est un superviseur local de quatre outils de cyberdéfense déjà existants. Il sert à un opérateur qui veut un seul endroit pour voir le plan, démarrer l'observation, garder un journal forensique, et laisser le confinement derrière une décision humaine. Ce n'est pas un bouclier de production et il ne remplace pas ces quatre outils.

### Comment ça marche

`autopilot.py` lit `config.yaml`, trouve les vrais points d'entrée des quatre dépôts, et par défaut surveille les daemons locaux en observation (`dry_run: true`) et sert la page de suivi `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` sur `http://127.0.0.1:9955`. Les remarques locales alimentent une proposition d'adaptation consultative que le superviseur rafraîchit à chaque cycle d'observation. `python pack_cli.py` est le CLI opérateur. `python pack_cli.py mcp` est le serveur MCP stdio. `python pack_cli.py refresh` rafraîchit une proposition consultative périmée sans basculer `dry_run`. Les modèles locaux restent consultatifs et ne sont jamais téléchargés. Le délai d'inventaire vaut 8 secondes par défaut, avec un nouvel essai après timeout. Depuis `0.1.14`, ce nouvel essai a encore lieu lorsqu'un listing last-good existe déjà. La console locale sert le statut sur un fil pour qu'un inventaire de modèles lent ne fige pas la page. L'inventaire console ne réessaie pas, donc un seul délai termine l'attente. Si les deux tentatives live échouent et qu'un inventaire réussi précédent existe, ces noms sont affichés comme périmés. Aucun nom de modèle n'est inventé. Les noms de modèles étiquetés cloud sont ignorés. Aucun dépôt n'est cloné sauf activation explicite. Le dashboard local reste sur `127.0.0.1`. Le mode actif (`--enforce`), la remédiation et toute coupure WAN exigent une action humaine explicite.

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

### 1. Objet et statut

Ce guide décrit l'exploitation locale du pack `autonomous-cyber-defense-pack` version `0.1.14` ([dépôt public](https://github.com/JirA44/autonomous-cyber-defense-pack)). Le pack est un **superviseur de briques externes** en mode observation. Il ne constitue pas, à lui seul, une chaîne de production qualifiée.

Les quatre briques restent des dépôts indépendants :

- détection : [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense) ;
- actuation edge : [`win-edge-soar`](https://github.com/JirA44/win-edge-soar) ;
- audit posture : [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit) ;
- fuzzing : [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer).

### 2. Prérequis

- Python 3.11 ou plus récent. numpy 2.5+ exige Python 3.12 ; tant que la CI couvre 3.11, le plancher reste `numpy>=2.4.6`.
- Windows 11 pour l'audit de posture et l'actuateur Rust edge.
- Linux avec `systemd`, `nft`, `git` et Python pour l'installation Linux durcie.
- Droits administrateur uniquement lorsqu'une action explicite l'exige. Le pack ne force jamais l'élévation.

Les modules de `python_soar` fonctionnent sans dépendance externe obligatoire. `psutil` et `PyYAML` sont facultatifs : des replis sont fournis.

### 3. Démarrage sûr

#### 3.1 Plan hors-ligne

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
```

La sortie JSON contient l'identité du pack (`pack.url`, `pack.version`), le mode, les quatre dépôts, les points d'entrée, l'intervalle du watchdog, la fenêtre de recalibration, la présence du calibrateur core, les chemins de l'état, la page de suivi par défaut `http://127.0.0.1:9955` et l'instantané de retour local. Aucun daemon n'est lancé, la console n'est pas servie, aucun navigateur n'est ouvert et le secret IPC n'est pas créé.

#### 3.2 Cycle unique

```powershell
python autopilot.py --once
```

Les daemons edge présents et la console du pack sont démarrés avec `SWARM_DRY_RUN=1`, une priorité CPU `BELOW_NORMAL`, puis arrêtés. Les commandes one-shot du moteur, de l'audit et du fuzzer sont listées mais jamais relancées en boucle par le watchdog.

#### 3.3 Observation continue

```powershell
python autopilot.py
```

Le watchdog conserve l'intervalle configuré, deux secondes par défaut. Chaque enfant est redémarré avec une limite de dix redémarrages par minute. La recalibration est limitée à un cycle par fenêtre de 24 heures. Chaque cycle d'observation rafraîchit aussi la proposition d'adaptation consultative locale. Le démarrage continu sert la page de suivi par défaut sur `http://127.0.0.1:9955` et ouvre le navigateur sauf `--no-browser`, `dashboard.open_browser: false`, ou CI.

#### 3.4 Mode actif

```powershell
python autopilot.py --enforce
```

Ce mode est réservé au laboratoire et à une validation humaine documentée. Il ne libère pas automatiquement une coupure WAN L4 : l'actuateur edge exige toujours ses conditions de sécurité propres.

### 4. Installation Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Par défaut, le script :

1. produit le plan JSON ;
2. ne clone rien ;
3. lance `win11-sec-audit` en observation seule si le dépôt est présent ;
4. n'applique aucune remédiation ;
5. ne crée aucune tâche planifiée ;
6. démarre `autopilot.py` en observation.

Options explicites :

| Option | Effet |
|---|---|
| `-Clone` | clone les dépôts configurés absents ; aucun pull des clones présents |
| `-ApplyRemediation` | lance `scripts/setup_defense.ps1` du dépôt d'audit |
| `-Enforce` | transmet `--enforce` à l'autopilot |
| `-InstallScheduledTask` | crée la tâche `AutonomousCyberDefensePack` ; exige des droits administrateur |
| `-CheckOnly` | arrête le script après le plan et l'audit |

Le script n'appelle jamais `Start-Process -Verb RunAs`. Si une étape exige l'administration, l'échec est explicite.

### 5. Installation Linux

Plan uniquement, aucune modification :

```bash
bash install_and_run.sh
```

Application :

```bash
sudo bash install_and_run.sh --apply
```

Le mode `--apply` installe :

- `autonomous-cyber-defense.service` avec `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, capacités vidées et espace d'écriture limité à l'état ;
- `autonomous-cyber-defense-firewall.service` avec une table `nft` dédiée ;
- une politique d'entrée qui autorise la boucle locale, les connexions établies et les ports `80`, `443`, `8080`.

`--clone` exige `--apply`. `--enforce` exige également `--apply` et ne doit jamais être activé sans revue du risque.

### 6. Interfaces locales

| Interface | Adresse | Usage |
|---|---|---|
| Dashboard pack | `http://127.0.0.1:9955` | page de suivi par défaut : état, journal, demande d'action protégée par CSRF |
| Honeypot edge | `127.0.0.1:8898` par défaut (`system.soar_honeypot_port`) | capture et tarpit T3 |
| Actuateur edge | `127.0.0.1:9944` par défaut (`system.soar_actuator_port`) | protocole JSON-lines local |
| Console TTY | locale | inspection et demandes `CUT_WAN` / `RESTORE` |

Le port 8899 est laissé au service local qui l'occupait déjà sur la machine hôte ; le port 8898 est celui du pack. Si un port reste occupé, le superviseur journalise `echec_demarrage_rapide` et n'arrête aucun processus tiers.

Console du pack :

```powershell
python python_soar\local_web_dashboard.py
python python_soar\emergency_console.py
```

Sur les quatre dépôts externes, les briques sont lancées par `pack_launcher.py` : l'interpréteur Windows de la machine est en mode isolé (`python311._pth`), donc `PYTHONPATH` et le répertoire courant sont ignorés et `-m python_soar.honeypot` échouerait. `python pack_selftest.py` valide ce contrat hors ligne.

La console HTTP n'exécute pas directement une coupure. Elle écrit une commande dans l'état ; l'actuateur reste responsable de son application.

Le texte opérateur de la console est en anglais d'abord, puis en français en dessous.

### 7. Gestion de crise L0 à L4

#### L0 — observation

- Signaux collectés, décision journalisée, aucune action de confinement.
- Réponse : vérifier la source, le contexte et les faux positifs connus.
- Décision humaine : aucune escalade automatique.

#### L1 — déviation et rapport

- La règle edge signale un port public non autorisé ou dévie une session hostile vers le honeypot.
- Le filtre NAT reste une heuristique ; une forte diversité JA4 est un indice, pas une preuve.
- Décision humaine : confirmer le contexte avant de maintenir la règle.

#### L2 — arrêt ciblé et quarantaine

- L'actuateur edge peut arrêter un processus et mettre en quarantaine un fichier ou une tâche selon ses règles de protection.
- Le delestage du pack épargne toujours `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry` et `W32Time`.
- Décision humaine : identifier le propriétaire du processus et conserver les preuves.

#### L3 — gel de la zone exposée

- L'escalade edge peut geler la DMZ et bloquer l'egress après plusieurs signaux concordants.
- Examiner les processus, la tâche, l'adresse IP et la direction réseau avant de maintenir l'état.
- Décision humaine : autoriser la durée et la cible de chaque blocage.

#### L4 — isolement du poste

- L'isolement complet coupe l'accès réseau du poste. La coupure WAN et la restauration ne sont jamais automatiques dans le pack.
- Avant action : conserver le canary, les journaux, l'état `runtime_state.json` et la chaîne forensique.
- La reprise edge repose sur `restore_network.ps1` de `win-edge-soar`, pas sur le dashboard du pack.
- Décision humaine : validation explicite obligatoire ; conserver un chemin de reprise hors de portée du ransomware.

### 8. Canary et faux positif

Le canary edge est un point d'entrée manuel. Son activation peut créer des fichiers témoins dans les profils utilisateur : elle n'est jamais lancée par le watchdog.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

Pour un faux positif, enregistrer le processus, le chemin et le contexte. Les exceptions locales sont conservées hors du dépôt par le module `feedback_reporter`.

### 8.1 Retour local et adaptation consultative

Le pack collecte les remarques opérateur, les exceptions de faux positifs et un profil d'hôte minimal (OS, label machine haché, contextes logiciels déjà saisis). Il les stocke dans le répertoire d'état du pack. Il ne collecte ni secrets, ni jetons, ni fichiers utilisateur bruts, et il ne téléverse aucune télémétrie.

La boucle locale écrit `system_profile.json` et `adaptation_proposal.json`. La proposition liste des notes d'observation, des candidats d'exception et des idées de réglage. Elle est consultative : elle ne change pas les seuils de confinement, ne bascule pas `dry_run`, et n'active ni `--enforce`, ni coupure WAN, ni remédiation. La validation humaine reste obligatoire. Ces propositions ne sont pas un réglage de production.

La console de suivi affiche le statut opérateur, l'horodatage de la proposition persistée, le journal local du superviseur, la prochaine action sûre, ainsi que le dernier résumé et la proposition en anglais puis en français. Le MCP `pack_status` utilise cette même prochaine action sûre. Une proposition vide ou périmée est signalée explicitement. Enregistrer une remarque stocke une note locale ; un processus ou une IP saisis sont seulement écrits comme fichier d'exceptions locales et n'appliquent pas le confinement. L'opérateur peut accepter ou rejeter la proposition comme note locale seulement lorsque la proposition est à jour. Cette note ne change pas `dry_run`, n'applique pas les candidats d'exception et n'active pas la protection. Si une note locale couvre déjà les remarques courantes, la prochaine action sûre est de garder l'observation. `--check-only` inclut le même instantané, la prochaine action sûre, un extrait du journal et le nombre de restes de tests omis, sans démarrer de daemon.

### 9. Recalibration

Le calibrateur attendu est `tools/recalibrate.py` dans le dépôt core. Il est absent du clone consulté. Dans ce cas :

- le journal contient `calibrateur absent dans le depot core` ;
- aucun autre script n'est exécuté à sa place ;
- la fenêtre reste consommée afin d'empêcher une boucle de recalibration.

Une calibration shadow doit être produite à partir du trafic réel autorisé, avec séparation stricte des populations humaines et attaquantes.

### 10. Emplacement des preuves

Sur Windows, l'état par défaut est sous `D:\Temp\mammouth\autodefs\pack` :

- `autopilot.jsonl` : décisions du superviseur ;
- `runtime_state.json` : état partagé ;
- `ipc_secret.key` : secret HMAC local, jamais dans le dépôt ;
- `manual_override.cmd` : demande d'action humaine ;
- `feedback_audit.jsonl` et `local_exceptions.json` : remarques opérateur et exceptions locales ;
- `system_profile.json` et `adaptation_proposal.json` : profil d'hôte local et proposition consultative ;
- `proposal_operator_notes.jsonl` : notes locales d'acceptation ou de rejet ; elles ne changent pas `dry_run` ;
- journaux forensiques et archives des briques selon leur configuration propre.

Ne jamais versionner ces fichiers. Ne pas transmettre de données d'attaquant ou d'utilisateurs finaux sans anonymisation.

### 11. Tests de sortie de zone

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

La suite de chaos ne doit jamais arrêter un service réel. Elle couvre 27 scénarios, dont la réhabilitation, le delestage sous contrainte, la chaîne forensique, l'authentification IPC, le fuzzing d'enveloppe, le NAT, le canary, l'escalade L0 à L4, le contrat du lanceur, l'exécution réelle du smoke core, la boucle de retour consultative locale, la revue opérateur de proposition, le flux console opérateur, le CLI, le MCP stdio et les modèles locaux consultatifs. Le scénario 4 vérifie les services secondaires de l'OS courant (Windows : `SSDPSRV` / `WinRM` / `LanmanServer` ; Linux : `avahi-daemon` / `ssh` / `smbd`). Le scénario 17 détecte `win_swarm_actuator.exe` sous Windows et `linux_swarm_actuator` sous Linux. Le smoke core (scénario 21) exige que le dépôt core soit présent : en local via `config.yaml`, en CI via `SWARM_PACK_CORE_PATH`. Le scénario 22 vérifie la persistance, la génération de proposition, et que l'adaptation ne bascule jamais `dry_run` et n'applique aucun confinement. Le scénario 23 vérifie la revue bilingue, le statut vide ou périmé explicite, le refus d'accepter ou de rejeter tant que la proposition n'est pas à jour, et qu'une note locale couvrante change la prochaine action sûre pour garder l'observation. Le scénario 24 vérifie le statut opérateur, le journal local, la prochaine action sûre, le libellé honnête des remarques, et que les tests de chaos n'écrivent pas le journal opérateur. Le stress mesure 10 000 sessions en mémoire et produit `docs/before_after.png`.

### 12. Critères de sortie de mode observation

Avant `--enforce`, documenter au minimum :

- taux de faux positifs et de faux négatifs sur trafic réel autorisé ;
- latence de bout en bout p50, p95, p99 et maximale ;
- comportement NAT en environnement partagé ;
- preuve de restauration réseau ;
- liste blanche des processus et services critiques ;
- procédure d'astreinte et décideur L4 ;
- validation que le canary, les journaux et la chaîne forensique sont protégés.

Sans ces preuves, le statut correct reste **observation**.
