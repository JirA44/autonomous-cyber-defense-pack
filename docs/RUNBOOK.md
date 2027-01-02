# Operational Runbook

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### What it is for

This pack is a local supervisor for four existing cyberdefense tools. It is for an operator who wants one place to see the plan, start observation, keep a forensic journal, and keep containment behind a human decision. It is not a production shield and it does not replace those four tools.

### How it works

`autopilot.py` reads `config.yaml`, finds the real entry points of the four repositories, and by default watches local daemons in observation (`dry_run: true`) and serves the tracking page `Autonomous Cyber Defense - Local Offline Console` at `http://127.0.0.1:9955`. Local remarks feed an advisory adaptation proposal refreshed on each observation cycle. `python pack_cli.py` is the operator CLI. `python pack_cli.py mcp` is the MCP stdio server. Local models stay advisory. No repository is cloned unless that is explicitly enabled. The local dashboard stays on `127.0.0.1`. Active mode (`--enforce`), remediation, and any WAN cut require an explicit human action.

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

## 1. Scope and status

This runbook operates version `0.1.14` of [`autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack). The pack is a local orchestrator for four independent public components:

- detection and calibration: `isp-ai-swarm-defense` ;
- Windows edge actuation: `win-edge-soar` ;
- Windows 11 posture audit: `win11-sec-audit` ;
- adversarial fuzzing: `swarm-redteam-fuzzer`.

Default state is **Shadow Mode / observation**. The pack has not been qualified as a production service. `--enforce` is a laboratory and explicit-approval control, not a deployment recommendation.

## 2. Operator quick reference

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python pack_cli.py doctor
python pack_cli.py mcp-config
python autopilot.py --once
python autopilot.py
```

Expected outcomes:

| Command | Expected outcome |
|---|---|
| `--check-only` | JSON plan only; includes pack URL, whether core `tools/recalibrate.py` is present, tracking URL `http://127.0.0.1:9955`, the local feedback snapshot, the next safe action, a journal tail, the omitted leftover-test count, CLI, MCP, and local models; no daemon, no console, no browser, no IPC secret |
| `python pack_cli.py doctor` | CLI / MCP / local-model doctor; observation only. Retries once after a timeout even when last-good names exist. A stale last-good inventory is labelled stale |
| `python pack_cli.py mcp` | MCP stdio; refuses enforce and containment |
| `python pack_cli.py refresh` | Refresh a stale advisory proposal; never flips `dry_run` |
| `--once` | one watchdog cycle; present daemons and the pack console started in observation and stopped cleanly |
| no option | continuous observation with the configured two-second watchdog interval; serves the default tracking page and opens the browser except CI, `--no-browser`, or `dashboard.open_browser: false` |
| `--enforce` | active child mode; explicit operator action only |

Run the contract tests before a release candidate:

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

The chaos suite runs 27 scenarios and must never stop a real service. The stress script measures 10 000 in-memory sessions and writes `docs/before_after.png`. It does not create subprocesses, use multiprocessing, sleep, or estimate missing values.

The Windows interpreter on the reference host is compiled in isolated mode (`python311._pth`), so
`PYTHONPATH` and the current directory are ignored. External bricks are therefore started through
`pack_launcher.py`, which inserts the target repository root into `sys.path` explicitly.
`pack_selftest.py` verifies that contract offline.

## 3. Configuration controls

GitHub CI checks out the four public companion repositories at pinned SHAs under `companions/` and overrides paths with `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH` and `SWARM_PACK_FUZZER_PATH`. Runner state uses `SWARM_PACK_STATE_DIR` and `SWARM_TEST_TMP`. These overrides do not enable repository cloning at runtime and do not disable `dry_run`.

The shipped `config.yaml` must retain:

```yaml
system:
  dry_run: true
  soar_honeypot_port: 8898
  soar_actuator_port: 9944
repositories:
  enabled: false
network_protection:
  allowed_public_ports: [80, 443, 8080]
siem_telemetry:
  enabled: false
dashboard:
  host: "127.0.0.1"
  port: 9955
  open_browser: true
```

Port 8899 is left to the local service that already owns it on the reference host; the pack uses
8898. Both edge services stay on loopback. The pack console binds only on loopback and refuses a
non-local host. If a port is busy, the supervisor journals `echec_demarrage_rapide` and never
terminates a third-party process.

Protected critical services are `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, and `W32Time`.

Repository paths are local defaults. A missing path is cloned from its configured GitHub URL only when repository management is explicitly enabled. Existing local clones are never pulled by the supervisor.

## 4. Service inventory

| Service | Repository | Type | Automatic start |
|---|---|---|---|
| `pack_dashboard` | pack | default tracking page | yes, observation mode |
| `core_engine` | core | one-shot benchmark CLI | no |
| `edge_honeypot` | edge | daemon | yes, observation mode |
| `edge_soar_bridge` | edge | daemon | yes, observation mode |
| `edge_rust_actuator` | edge | daemon | yes, observation mode |
| `edge_canary_tripwire` | edge | explicit daemon | no |
| `win11_audit` | audit | one-shot | no |
| `win11_remediation` | audit | explicit one-shot | no |
| `redteam_fuzzer` | fuzzer | heavy one-shot | no |

Continuous children receive `BELOW_NORMAL` CPU priority on Windows (`SetPriorityClass`) and POSIX nice value `10` (`setpriority`). The watchdog uses the configured interval and restart rate.

## 5. Incident playbook

### 5.1 Initial triage

1. Record the alert time, source host, operator and current level.
2. Run `python autopilot.py --check-only` to confirm the intended configuration.
3. Inspect the default tracking page at `http://127.0.0.1:9955` (`Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne`).
4. Review `D:\Temp\mammouth\autodefs\pack\autopilot.jsonl` and `runtime_state.json`.
5. Correlate the edge decision log and the forensic chain from the edge repository.
6. Check whether the signal is a known NAT, bulk transfer, trusted updater or local false positive.

Do not restart the host or clear evidence before the local state and forensic artifacts are captured.

### 5.2 Level matrix

| Level | Automated activity | Human gate |
|---|---|---|
| L0 | collect, score, journal | confirm signal quality |
| L1 | report public ports, honeypot diversion under edge rules | validate target and duration |
| L2 | targeted process stop, file quarantine or task disable under edge rules | validate business impact and preserve evidence |
| L3 | DMZ freeze and egress block after corroborating signals | approve scope and expiry |
| L4 | full isolation / WAN cut through the edge actuator | explicit human approval; no automatic restoration |

The pack's service shedder has L1-L4 policies of its own. It must never stop the five protected critical services listed above.

### 5.3 L4 procedure

1. Confirm the evidence is independent and current.
2. Confirm a tested restoration path is available outside the potentially compromised host.
3. Record the approver and the reason in the incident log.
4. Request the edge actuator's L4 action through its supported local interface.
5. Verify reachability loss and monitor local console/log availability.
6. Keep the host isolated until forensic collection and business-owner approval.
7. Restore only with the edge repository's `restore_network.ps1` procedure, then validate routing and critical services.

The pack dashboard and TTY only record a command. They are not a replacement for the edge restoration procedure.

## 6. NAT and false positives

The NAT entropy threshold is a heuristic. A high JA4 diversity can reflect a corporate or mobile NAT and is not proof of an attack. Record the affected egress, compare with known shared egresses, and prefer report-only handling until the context is known.

For a false positive, record the process, path, context and expected behavior. `python_soar/feedback_reporter.py` stores local exceptions outside version control. Review exceptions before reusing them on another host.

The local feedback loop then builds an advisory proposal from accumulated remarks, recorded exceptions, and a minimal host profile. The supervisor refreshes that proposal on each observation cycle. The tracking console shows operator status, the persisted proposal timestamp, the local supervisor journal, the next safe action, and the proposal in English then French, marks an empty or stale proposal explicitly, and records accept or dismiss as a local note only when the proposal is current. If that note already covers the current remarks, the next safe action is to keep observation. The operator journal tail omits leftover chaos-test events. The proposal stays on disk in the pack state directory. It does not upload, does not change containment thresholds, and does not activate protection. Human approval remains required. The proposal is not production tuning.

## 7. Canary handling

The Rust canary tripwire is an explicit service. It may create witness files under user profiles and is therefore excluded from automatic startup.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

A canary alteration is an L4-class signal, not an automatic instruction to cut the WAN. Validate file identity, process lineage and independent evidence first.

## 8. Evidence locations

Default Windows state root:

```text
D:\Temp\mammouth\autodefs\pack
```

Expected artifacts include:

- `autopilot.jsonl` — supervisor decisions;
- `runtime_state.json` — shared operational state;
- `ipc_secret.key` — local HMAC secret, never committed;
- `manual_override.cmd` — requested human action;
- edge decision, capture and forensic logs under their own state directories.

Do not publish raw logs. Redact user identifiers, internal addresses, tokens and attacker payloads according to local policy.

## 9. Recalibration fallback

The expected core entry point is `tools/recalibrate.py`. It is absent from the inspected clone. The supervisor must report the missing calibrator, execute nothing in its place, and consume the configured window so it cannot create a retry loop.

A real calibration procedure must use authorized local traffic, keep human training and validation splits separate, and exclude attacker data from threshold fitting. Record dataset provenance and reproduce the command before using any threshold.

## 10. Qualification plan

The pack does not currently provide end-to-end production performance. Before changing `dry_run` to `false`, measure and publish:

| Metric | Method | Acceptance evidence |
|---|---|---|
| end-to-end decision latency | production-like authorized traffic | p50, p95, p99 and maximum distributions |
| false-positive rate | held-out legitimate traffic | count, denominator and window |
| detection rate | authorized attack replay | count, denominator and mutation set |
| NAT behavior | shared-egress test | false-positive and exemption rates |
| recovery time | L4 rehearsal | measured restore time and service checks |
| resource use | 24-hour observation | CPU, RAM, log growth and child restarts |
| forensic integrity | tamper test | detection of modified, missing and reordered records |

A metric without a source file is marked **not measured**. Do not turn a simulator result into a production claim.

## 11. Windows and Linux installation controls

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Linux default is plan-only:

```bash
bash install_and_run.sh
```

Linux application requires `--apply` and root. It installs hardened systemd units and a dedicated nftables table. The installer never elevates itself. Windows remediation and scheduled-task creation require their own explicit switches.

## 12. Troubleshooting

| Symptom | Check | Safe response |
|---|---|---|
| daemon reported absent | repository path and entry file | correct the local path; do not clone unless explicitly enabled |
| child restarts repeatedly | return code, logs, dependency import | keep restart rate limit enabled; fix the dependency |
| no recalibration | `tools/recalibrate.py` presence | keep degraded mode; do not substitute an unverified script |
| dashboard unavailable | port `127.0.0.1:9955` and local state permissions | stop duplicate instance; keep binding local |
| NAT false positive | shared egress and JA4 distribution | add an operator-reviewed exception; do not weaken proof globally |
| L4 cannot be restored | edge `restore_network.ps1` and offline copy | preserve isolation; use the tested edge procedure |

## 13. Release gate

A release is acceptable only when CI passes on Windows and Linux for Python 3.11 and 3.12, the chaos suite exits with code 0, the stress report exits with code 0 and produces a valid PNG, secrets are absent, `dry_run` and repository management remain disabled by default, and the documentation matches the shipped commands. Keep `numpy>=2.4.6` while Python 3.11 remains in the matrix; numpy 2.5+ requires Python 3.12. Dependabot ignores `numpy` versions `>=2.5.0` for that reason and does not watch cargo, because the pack has no `Cargo.toml`.

No release note may claim production readiness without the qualification evidence listed in this runbook.

---

## Français

### À quoi ça sert

Ce pack est un superviseur local de quatre outils de cyberdéfense déjà existants. Il sert à un opérateur qui veut un seul endroit pour voir le plan, démarrer l'observation, garder un journal forensique, et laisser le confinement derrière une décision humaine. Ce n'est pas un bouclier de production et il ne remplace pas ces quatre outils.

### Comment ça marche

`autopilot.py` lit `config.yaml`, trouve les vrais points d'entrée des quatre dépôts, et par défaut surveille les daemons locaux en observation (`dry_run: true`) et sert la page de suivi `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` sur `http://127.0.0.1:9955`. Les remarques locales alimentent une proposition d'adaptation consultative rafraîchie à chaque cycle d'observation. `python pack_cli.py` est le CLI opérateur. `python pack_cli.py mcp` est le serveur MCP stdio. Les modèles locaux restent consultatifs. Aucun dépôt n'est cloné sauf activation explicite. Le dashboard local reste sur `127.0.0.1`. Le mode actif (`--enforce`), la remédiation et toute coupure WAN exigent une action humaine explicite.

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

# Runbook opérationnel

## 1. Portée et statut

Ce runbook exploite la version `0.1.14` de [`autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack). Le pack est un orchestrateur local de quatre composants publics indépendants :

- détection et calibration : `isp-ai-swarm-defense` ;
- actuation edge Windows : `win-edge-soar` ;
- audit de posture Windows 11 : `win11-sec-audit` ;
- fuzzing adversarial : `swarm-redteam-fuzzer`.

L'état par défaut est **Shadow Mode / observation**. Le pack n'a pas été qualifié comme service de production. `--enforce` est un contrôle de laboratoire et d'approbation explicite, pas une recommandation de déploiement.

## 2. Référence opérateur

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python pack_cli.py doctor
python pack_cli.py mcp-config
python autopilot.py --once
python autopilot.py
```

Résultats attendus :

| Commande | Résultat attendu |
|---|---|
| `--check-only` | plan JSON seulement ; contient l'URL du pack, indique si `tools/recalibrate.py` du core est présent, annonce `http://127.0.0.1:9955`, et inclut l'instantané de retour local, la prochaine action sûre, un extrait du journal, le nombre de restes de tests omis, le CLI, le MCP et les modèles locaux ; aucun daemon, aucune console, aucun navigateur et aucun secret IPC |
| `python pack_cli.py doctor` | diagnostic CLI / MCP / modèles locaux ; observation seulement. Réessaie une fois après timeout même si des noms last-good existent. Un inventaire last-good périmé est étiqueté périmé |
| `python pack_cli.py mcp` | MCP stdio ; refuse enforce et le confinement |
| `python pack_cli.py refresh` | Rafraîchit une proposition consultative périmée ; ne bascule jamais `dry_run` |
| `--once` | un cycle de watchdog ; les daemons présents et la console du pack démarrent en observation puis s'arrêtent proprement |
| sans option | observation continue avec l'intervalle watchdog de deux secondes ; sert la page de suivi par défaut et ouvre le navigateur sauf CI, `--no-browser`, ou `dashboard.open_browser: false` |
| `--enforce` | mode actif des enfants ; action opérateur explicite uniquement |

Lancer les tests de contrat avant une release candidate :

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

La suite de chaos exécute 27 scénarios et ne doit jamais arrêter un service réel. Le script de stress mesure 10 000 sessions en mémoire et écrit `docs/before_after.png`. Il ne crée pas de sous-processus, n'utilise pas le multiprocessing, ne dort pas et n'estime pas de valeur manquante.

L'interpréteur Windows de l'hôte de référence est compilé en mode isolé (`python311._pth`), donc `PYTHONPATH` et le répertoire courant sont ignorés. Les briques externes démarrent donc via `pack_launcher.py`, qui insère explicitement la racine du dépôt cible dans `sys.path`. `pack_selftest.py` vérifie ce contrat hors ligne.

## 3. Contrôles de configuration

La CI GitHub clone les quatre dépôts compagnons publics à des SHA épinglés sous `companions/` et surcharge les chemins avec `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH` et `SWARM_PACK_FUZZER_PATH`. L'état du runner utilise `SWARM_PACK_STATE_DIR` et `SWARM_TEST_TMP`. Ces surcharges n'activent pas le clone à l'exécution et ne désactivent pas `dry_run`.

Le `config.yaml` livré doit conserver :

```yaml
system:
  dry_run: true
  soar_honeypot_port: 8898
  soar_actuator_port: 9944
repositories:
  enabled: false
network_protection:
  allowed_public_ports: [80, 443, 8080]
siem_telemetry:
  enabled: false
dashboard:
  host: "127.0.0.1"
  port: 9955
  open_browser: true
```

Le port 8899 est laissé au service local qui l'occupe déjà sur l'hôte de référence ; le pack utilise 8898. Les deux services edge restent sur la boucle locale. La console du pack écoute uniquement sur la boucle locale et refuse un hôte non local. Si un port est occupé, le superviseur journalise `echec_demarrage_rapide` et n'arrête jamais un processus tiers.

Les services critiques protégés sont `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry` et `W32Time`.

Les chemins de dépôt sont des défauts locaux. Un chemin manquant n'est cloné depuis son URL GitHub que lorsque la gestion des dépôts est explicitement activée. Les clones locaux existants ne sont jamais tirés par le superviseur.

## 4. Inventaire des services

| Service | Dépôt | Type | Démarrage automatique |
|---|---|---|---|
| `pack_dashboard` | pack | page de suivi par défaut | oui, mode observation |
| `core_engine` | core | CLI de benchmark one-shot | non |
| `edge_honeypot` | edge | daemon | oui, mode observation |
| `edge_soar_bridge` | edge | daemon | oui, mode observation |
| `edge_rust_actuator` | edge | daemon | oui, mode observation |
| `edge_canary_tripwire` | edge | daemon explicite | non |
| `win11_audit` | audit | one-shot | non |
| `win11_remediation` | audit | one-shot explicite | non |
| `redteam_fuzzer` | fuzzer | one-shot lourd | non |

Les enfants continus reçoivent la priorité CPU `BELOW_NORMAL` sous Windows (`SetPriorityClass`) et la valeur nice POSIX `10` (`setpriority`). Le watchdog utilise l'intervalle et le taux de redémarrage configurés.

## 5. Playbook d'incident

### 5.1 Triage initial

1. Noter l'heure d'alerte, l'hôte source, l'opérateur et le niveau courant.
2. Lancer `python autopilot.py --check-only` pour confirmer la configuration prévue.
3. Inspecter la page de suivi par défaut sur `http://127.0.0.1:9955` (`Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne`).
4. Relire `D:\Temp\mammouth\autodefs\pack\autopilot.jsonl` et `runtime_state.json`.
5. Corréler le journal de décision edge et la chaîne forensique du dépôt edge.
6. Vérifier si le signal est un NAT connu, un transfert massif, un updater de confiance ou un faux positif local.

Ne pas redémarrer l'hôte ni effacer les preuves avant d'avoir capturé l'état local et les artefacts forensiques.

### 5.2 Matrice des niveaux

| Niveau | Activité automatique | Porte humaine |
|---|---|---|
| L0 | collecter, scorer, journaliser | confirmer la qualité du signal |
| L1 | signaler les ports publics, dévier vers le honeypot selon les règles edge | valider la cible et la durée |
| L2 | arrêt ciblé de processus, quarantaine de fichier ou désactivation de tâche selon les règles edge | valider l'impact métier et conserver les preuves |
| L3 | gel DMZ et blocage d'egress après signaux concordants | approuver le périmètre et l'expiration |
| L4 | isolement complet / coupure WAN via l'actuateur edge | approbation humaine explicite ; aucune restauration automatique |

Le delesteur de services du pack a ses propres politiques L1-L4. Il ne doit jamais arrêter les cinq services critiques protégés listés plus haut.

### 5.3 Procédure L4

1. Confirmer que les preuves sont indépendantes et actuelles.
2. Confirmer qu'un chemin de restauration testé existe hors de l'hôte potentiellement compromis.
3. Noter l'approbateur et la raison dans le journal d'incident.
4. Demander l'action L4 de l'actuateur edge via son interface locale supportée.
5. Vérifier la perte d'accessibilité et surveiller la disponibilité de la console et des journaux locaux.
6. Garder l'hôte isolé jusqu'à la collecte forensique et l'approbation du propriétaire métier.
7. Restaurer uniquement avec la procédure `restore_network.ps1` du dépôt edge, puis valider le routage et les services critiques.

Le dashboard et le TTY du pack enregistrent seulement une commande. Ils ne remplacent pas la procédure de restauration edge.

## 6. NAT et faux positifs

Le seuil d'entropie NAT est une heuristique. Une forte diversité JA4 peut refléter un NAT d'entreprise ou mobile et n'est pas une preuve d'attaque. Noter l'egress concerné, comparer avec les egress partagés connus, et préférer un traitement en rapport seul tant que le contexte est inconnu.

Pour un faux positif, noter le processus, le chemin, le contexte et le comportement attendu. `python_soar/feedback_reporter.py` stocke les exceptions locales hors du contrôle de version. Relire les exceptions avant de les réutiliser sur un autre hôte.

La boucle de retour locale construit ensuite une proposition consultative à partir des remarques accumulées, des exceptions enregistrées et d'un profil d'hôte minimal. Le superviseur rafraîchit cette proposition à chaque cycle d'observation. La console de suivi affiche le statut opérateur, l'horodatage de la proposition persistée, le journal local du superviseur, la prochaine action sûre et la proposition en anglais puis en français, signale explicitement une proposition vide ou périmée, et enregistre l'acceptation ou le rejet comme note locale seulement lorsque la proposition est à jour. Si cette note couvre déjà les remarques courantes, la prochaine action sûre est de garder l'observation. L'extrait de journal opérateur omet les restes de tests chaos. La proposition reste sur disque dans le répertoire d'état du pack. Elle ne téléverse rien, ne change pas les seuils de confinement et n'active pas la protection. La validation humaine reste obligatoire. La proposition n'est pas un réglage de production.

## 7. Traitement du canary

Le canary Rust est un service explicite. Il peut créer des fichiers témoins sous les profils utilisateur et est donc exclu du démarrage automatique.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

Une altération de canary est un signal de classe L4, pas une instruction automatique de couper le WAN. Valider d'abord l'identité du fichier, la lignée du processus et des preuves indépendantes.

## 8. Emplacement des preuves

Racine d'état Windows par défaut :

```text
D:\Temp\mammouth\autodefs\pack
```

Artefacts attendus :

- `autopilot.jsonl` — décisions du superviseur ;
- `runtime_state.json` — état opérationnel partagé ;
- `ipc_secret.key` — secret HMAC local, jamais commité ;
- `manual_override.cmd` — action humaine demandée ;
- journaux de décision, de capture et forensiques edge dans leurs propres répertoires d'état.

Ne pas publier de journaux bruts. Masquer identifiants utilisateur, adresses internes, jetons et charges attaquant selon la politique locale.

## 9. Repli de recalibration

Le point d'entrée core attendu est `tools/recalibrate.py`. Il est absent du clone inspecté. Le superviseur doit signaler le calibrateur manquant, n'exécuter aucun substitut, et consommer la fenêtre configurée afin de ne pas créer de boucle de retry.

Une vraie procédure de calibration doit utiliser du trafic local autorisé, séparer les jeux humains d'entraînement et de validation, et exclure les données attaquant de l'ajustement de seuil. Noter la provenance du jeu et reproduire la commande avant d'utiliser un seuil.

## 10. Plan de qualification

Le pack ne fournit pas aujourd'hui de performance de production de bout en bout. Avant de passer `dry_run` à `false`, mesurer et publier :

| Métrique | Méthode | Preuve d'acceptation |
|---|---|---|
| latence de décision de bout en bout | trafic autorisé proche de la production | distributions p50, p95, p99 et maximum |
| taux de faux positifs | trafic légitime hors échantillon | compte, dénominateur et fenêtre |
| taux de détection | rejeu d'attaque autorisé | compte, dénominateur et jeu de mutations |
| comportement NAT | test d'egress partagé | taux de faux positifs et d'exemption |
| temps de reprise | répétition L4 | temps de restauration mesuré et contrôles de service |
| usage des ressources | observation 24 h | CPU, RAM, croissance des journaux et redémarrages enfants |
| intégrité forensique | test d'altération | détection des enregistrements modifiés, manquants et réordonnés |

Une métrique sans fichier source est marquée **non mesurée**. Ne pas transformer un résultat de simulateur en claim de production.

## 11. Contrôles d'installation Windows et Linux

Windows :

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Linux par défaut : plan seulement :

```bash
bash install_and_run.sh
```

L'application Linux exige `--apply` et root. Elle installe des unités systemd durcies et une table nftables dédiée. L'installeur ne s'élève jamais lui-même. La remédiation Windows et la création de tâche planifiée exigent leurs propres interrupteurs explicites.

## 12. Dépannage

| Symptôme | Contrôle | Réponse sûre |
|---|---|---|
| daemon signalé absent | chemin du dépôt et fichier d'entrée | corriger le chemin local ; ne pas cloner sauf activation explicite |
| l'enfant redémarre en boucle | code de retour, journaux, import de dépendance | garder la limite de redémarrage ; corriger la dépendance |
| pas de recalibration | présence de `tools/recalibrate.py` | garder le mode dégradé ; ne pas substituer un script non vérifié |
| dashboard indisponible | port `127.0.0.1:9955` et droits de l'état local | arrêter l'instance en double ; garder la liaison locale |
| faux positif NAT | egress partagé et distribution JA4 | ajouter une exception relue par l'opérateur ; ne pas affaiblir la preuve globalement |
| L4 non restaurable | `restore_network.ps1` edge et copie hors ligne | conserver l'isolement ; utiliser la procédure edge testée |

## 13. Porte de release

Une release n'est acceptable que si la CI passe sous Windows et Linux pour Python 3.11 et 3.12, si la suite de chaos sort avec le code 0, si le rapport de stress sort avec le code 0 et produit un PNG valide, si les secrets sont absents, si `dry_run` et la gestion des dépôts restent désactivés par défaut, et si la documentation correspond aux commandes livrées. Garder `numpy>=2.4.6` tant que Python 3.11 reste dans la matrice ; numpy 2.5+ exige Python 3.12. Dependabot ignore donc `numpy` `>=2.5.0` et ne surveille pas cargo, car le pack n'a pas de `Cargo.toml`.

Aucune note de release ne peut revendiquer une aptitude production sans les preuves de qualification listées dans ce runbook. Le texte opérateur public est en anglais d'abord, puis en français en dessous.

