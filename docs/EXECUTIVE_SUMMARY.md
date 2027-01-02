# Executive Summary — Autonomous Cyber Defense Pack

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### What it is for

This pack is a local supervisor for four existing cyberdefense tools. It is for an operator who wants one place to see the plan, start observation, keep a forensic journal, and keep containment behind a human decision. It is not a production shield and it does not replace those four tools.

### How it works

`autopilot.py` reads `config.yaml`, finds the real entry points of the four repositories, and by default watches local daemons in observation (`dry_run: true`) and serves the tracking page `Autonomous Cyber Defense - Local Offline Console` at `http://127.0.0.1:9955`. Local user-system feedback refreshes an advisory adaptation proposal. `python pack_cli.py` is the operator CLI. `python pack_cli.py mcp` is the MCP stdio server. Local models stay advisory. Inventory waits up to 8 seconds, retries once after a timeout, and skips cloud-tagged names. From `0.1.13`, a failed live listing can reuse the last successful local inventory, labelled stale. From `0.1.14`, that retry still happens when last-good names already exist. The console still does not retry. A stale proposal can be refreshed with `python pack_cli.py refresh`. No repository is cloned unless that is explicitly enabled. The local dashboard stays on `127.0.0.1`. Active mode (`--enforce`), remediation, and any WAN cut require an explicit human action.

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

**Version 0.1.14 — Observation / Shadow Mode — 2 January 2027**

## Decision requested

Approve continued use of the pack as a **local, reversible observation and orchestration layer** for four existing JirA44 components. Do not approve active containment or production deployment until an authorized traffic qualification, an L4 recovery rehearsal, and a human incident-approval procedure are evidenced.

## Context

The four components solve complementary problems but were operated as separate repositories:

- `isp-ai-swarm-defense` detects coordinated traffic and simulates graduated response and rehabilitation;
- `win-edge-soar` acts on Windows, observes JA4, manages canaries, sheds services, exposes local consoles and provides a cognitive tarpit;
- `win11-sec-audit` measures host posture and proposes remediation;
- `swarm-redteam-fuzzer` adversarially mutates traffic to find detector weaknesses.

The pack adds one configuration and one supervisor without replacing those algorithms. It defaults to no repository access, no telemetry, no remediation and no active containment.

## Architecture and operating model

`autopilot.py` loads four repository definitions, detects their real entry points, starts continuous edge daemons and the pack console, records each decision, restarts failed children with bounded frequency and reduced CPU priority, and limits recalibration to one cycle per configured window. The IPC secret remains HMAC-protected outside the repository. Continuous start serves the default tracking page `http://127.0.0.1:9955`. Each observation cycle refreshes a local advisory adaptation proposal from operator remarks, false-positive exceptions, and a minimal host profile. `--check-only` announces that URL, includes the feedback snapshot, and starts nothing.

Because the reference Windows interpreter runs in isolated mode (`python311._pth`), bricks are started through `pack_launcher.py`, which inserts the target repository root into `sys.path` explicitly instead of relying on `PYTHONPATH`. A child that exits immediately is reported as `echec_demarrage_rapide` instead of being counted as started.

| Automated in real time | Human-governed |
|---|---|
| observation, scoring, logging, health checks, state updates, bounded restart, reports, local advisory adaptation proposals | threshold approval, `--enforce`, remediation, firewall or scheduled-task creation, L4 isolation, restoration, expiry of every block |

The local dashboard is the default tracking page, bound to `127.0.0.1:9955`. The edge honeypot (`127.0.0.1:8898`) and Rust actuator (`127.0.0.1:9944`) stay on loopback, on ports owned by the pack configuration. Child processes receive `BELOW_NORMAL` priority on Windows and nice value 10 on POSIX.

## Evidence available today

Reference measurements from the external repositories are measured on synthetic traffic, not production:

- core T3 false-positive rate: `0.004325%`, one human session in 23 119 (`isp-ai-swarm-defense/results/results.json`);
- core T3 detection across attackers: `81.667637%`, 35 064 of 42 935 sessions (`isp-ai-swarm-defense/results/results.json`);
- hardened-swarm detection falls from `98.208687%` under identity mutation to `4.836543%` under `shuffle_order` (`swarm-redteam-fuzzer/results/redteam_results.json`).

The pack's own stress test measures 10 000 in-memory sessions without subprocesses and writes the observed latency comparison to `docs/before_after.png`. End-to-end pack latency, real-traffic false-positive rate, production throughput and recovery time are **not measured**.

Pack-owned evidence gathered on the reference host:

- 16 December 2026: `--check-only`, `--once`, chaos 21/21, audit-only, ruff, installer plans.
- 23 December 2026: chaos 21/21 revalidated locally after the CI portability changes of `0.1.1`.
- GitHub CI for `0.1.0` failed because the runners lacked the core repository and two scenarios assumed Windows paths; `0.1.1` checks out the four public companions at pinned SHAs.
- 23 December 2026: pytest requirement raised to `>=9.2.0` after green CI on Python 3.11 and 3.12. numpy 2.5.5 was not merged: it requires Python 3.12 and the 3.11 jobs failed. numpy floor then raised to `>=2.4.6` after green CI on Python 3.11 and 3.12. Dependabot ignores numpy `>=2.5.0` and no longer watches cargo.
- `python autopilot.py --check-only` returns the offline plan, exit code 0, no daemon and no secret created. From `0.1.2` the plan includes the public pack URL and whether the core calibrator file is present. From `0.1.3` public operator text is English first, then French underneath. From `0.1.4` the README opens with what the pack is for, how it works, and the measured results. From `0.1.5` the same opening is in `--check-only`, the guide, the runbook, the executive summary, and the local consoles. From `0.1.6` `python autopilot.py` starts the default tracking page `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` at `http://127.0.0.1:9955`. `--check-only` announces that URL and does not start the console. From `0.1.7` the pack keeps a local user-system feedback loop: remarks, exceptions, and a minimal host profile persist in the state directory, and the supervisor refreshes an advisory proposal on each observation cycle. The proposal does not change `dry_run` and does not apply containment. From `0.1.8` the tracking console shows that proposal in English then French, marks an empty or stale proposal explicitly, and lets the operator accept or dismiss it as a local note. The note does not change `dry_run` and does not apply containment. From `0.1.9` the console also shows operator status, the local supervisor journal, and the next safe action. Saving a remark no longer claims that containment was applied. `--check-only` stays JSON-only and includes the next safe action and a journal tail. From `0.1.10` a refreshed proposal stays current when it already includes the latest local remark. New remarks use the same UTC clock as the proposal. The supervisor journal records a refresh only when the advisory status changes, and the console collapses identical consecutive journal lines. From `0.1.11` a local accept or dismiss note is refused unless the proposal is current. If that note already covers the current remarks, the next safe action is to keep observation. The operator journal tail omits leftover chaos-test events and reports how many were omitted; the forensic file is unchanged. From `0.1.12` the pack ships an operator CLI (`python pack_cli.py`), a local MCP stdio server (`python pack_cli.py mcp`), and a local-model inventory. These stay advisory: they never enable `--enforce`, never cut the WAN, and never download a model. From `0.1.13` a failed live listing can reuse the last successful local inventory, labelled stale. No model name is invented. From `0.1.14` `--check-only`, the CLI, and MCP retry once after a timeout even when last-good names exist. The console still does not retry. If both attempts fail, last-good names stay labelled stale.
- `python autopilot.py --once` starts the three continuous edge daemons and the pack console in observation mode and stops them cleanly, with the journal recording each start and stop.
- The adversarial suite passes 27 of 27 scenarios, including an executable core smoke run, the local advisory feedback loop, operator proposal review, the operator console workflow, the CLI, MCP stdio, and local advisory models.
- `win11-sec-audit` runs in audit-only mode with exit code 0.
- `python -m ruff check .` reports no finding.
- The Windows and Linux installers both produce their plan without applying anything.

## Principal benefits

1. One safe-by-default control plane for four public components.
2. Reproducible local evidence, HMAC IPC and bounded supervision.
3. Fast installation planning on Windows and hardened Linux without applying policy by default.
4. Explicit separation between observation and destructive action.
5. Honest resilience testing, including known detector blind spots and the missing core recalibration tool.

## Principal risks

- The detector thresholds are calibrated on synthetic traffic and require shadow calibration on authorized real traffic.
- L4 isolation can remove the host's network access; restoration depends on the edge repository's separate procedure.
- NAT heuristics can misclassify shared egress.
- The local dashboard and logs may contain sensitive operational data.
- The external repositories are independently licensed and maintained; this pack does not transfer their governance.
- The pack version remains `0.x`: it is not evidence of production qualification.

## Required next steps

1. Run the pack in shadow mode against consented, authorized local traffic.
2. Measure end-to-end p50/p95/p99 latency, false positives, detection rates, NAT behavior, CPU, RAM and log growth.
3. Rehearse L4 isolation and restoration in an isolated lab.
4. Approve a named L4 decision owner, target allowlists and restoration procedure.
5. Publish the measured artifacts with provenance before any claim of production use.
6. Keep `system.dry_run: true` and `repositories.enabled: false` until that evidence is reviewed.

## Recommendation

Maintain the current status: **observation only, not production-ready**. The project provides a coherent and publishable foundation, but the missing qualification evidence is a gating decision, not a documentation detail.

## Governance and licensing

JirA44 is the primary maintainer. The project uses MIT for the pack and preserves the independent licenses of the four external repositories. OpenSSF, OWASP and Eclipse Foundation Europe are future transfer candidates only; no transfer or foundation governance has been acquired. Responsible disclosure instructions are in `SECURITY.md`.

**Decision owner:** ____________________  **Date:** __________  **Decision:** Observation / Pilot / Hold

---

## Français

### À quoi ça sert

Ce pack est un superviseur local de quatre outils de cyberdéfense déjà existants. Il sert à un opérateur qui veut un seul endroit pour voir le plan, démarrer l'observation, garder un journal forensique, et laisser le confinement derrière une décision humaine. Ce n'est pas un bouclier de production et il ne remplace pas ces quatre outils.

### Comment ça marche

`autopilot.py` lit `config.yaml`, trouve les vrais points d'entrée des quatre dépôts, et par défaut surveille les daemons locaux en observation (`dry_run: true`) et sert la page de suivi `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` sur `http://127.0.0.1:9955`. Le retour local des systèmes utilisateurs rafraîchit une proposition d'adaptation consultative. `python pack_cli.py` est le CLI opérateur. `python pack_cli.py mcp` est le serveur MCP stdio. Les modèles locaux restent consultatifs. L'inventaire attend jusqu'à 8 secondes, réessaie une fois après timeout, et ignore les noms étiquetés cloud. Depuis `0.1.13`, un listing live en échec peut réutiliser le dernier inventaire local réussi, marqué périmé. Depuis `0.1.14`, ce nouvel essai a encore lieu lorsque des noms last-good existent déjà. La console ne réessaie toujours pas. Une proposition périmée se rafraîchit avec `python pack_cli.py refresh`. Aucun dépôt n'est cloné sauf activation explicite. Le dashboard local reste sur `127.0.0.1`. Le mode actif (`--enforce`), la remédiation et toute coupure WAN exigent une action humaine explicite.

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

**Version 0.1.14 — Observation / Shadow Mode — 2 janvier 2027**

Dépôt public : https://github.com/JirA44/autonomous-cyber-defense-pack

### Décision demandée

Approuver la poursuite d'usage du pack comme **couche locale, réversible, d'observation et d'orchestration** pour quatre composants JirA44 existants. Ne pas approuver le confinement actif ni un déploiement de production tant qu'une qualification sur trafic autorisé, une répétition de reprise L4 et une procédure humaine d'approbation d'incident ne sont pas prouvées.

### Contexte

Les quatre composants résolvent des problèmes complémentaires mais étaient exploités comme dépôts séparés :

- `isp-ai-swarm-defense` détecte le trafic coordonné et simule une réponse graduée et une réhabilitation ;
- `win-edge-soar` agit sous Windows, observe JA4, gère les canaries, deleste des services, expose des consoles locales et fournit un tarpit cognitif ;
- `win11-sec-audit` mesure la posture de l'hôte et propose une remédiation ;
- `swarm-redteam-fuzzer` mute le trafic de façon adversariale pour trouver les faiblesses du détecteur.

Le pack ajoute une configuration et un superviseur sans remplacer ces algorithmes. Il démarre sans accès aux dépôts, sans télémétrie, sans remédiation et sans confinement actif.

### Architecture et modèle d'exploitation

`autopilot.py` charge quatre définitions de dépôt, détecte leurs vrais points d'entrée, démarre les daemons edge continus et la console du pack, enregistre chaque décision, redémarre les enfants en échec avec une fréquence bornée et une priorité CPU réduite, et limite la recalibration à un cycle par fenêtre configurée. Le secret IPC reste protégé par HMAC hors du dépôt. Le démarrage continu sert la page de suivi par défaut `http://127.0.0.1:9955`. Chaque cycle d'observation rafraîchit une proposition d'adaptation consultative locale à partir des remarques opérateur, des exceptions de faux positifs et d'un profil d'hôte minimal. `--check-only` annonce cette URL, inclut l'instantané de retour, et ne démarre rien.

Comme l'interpréteur Windows de référence tourne en mode isolé (`python311._pth`), les briques démarrent via `pack_launcher.py`, qui insère explicitement la racine du dépôt cible dans `sys.path` au lieu de s'appuyer sur `PYTHONPATH`. Un enfant qui quitte immédiatement est signalé `echec_demarrage_rapide` au lieu d'être compté comme démarré.

| Automatisé en temps réel | Gouverné par l'humain |
|---|---|
| observation, scoring, journalisation, contrôles de santé, mises à jour d'état, redémarrage borné, rapports, propositions d'adaptation consultatives locales | approbation de seuil, `--enforce`, remédiation, création de pare-feu ou de tâche planifiée, isolement L4, restauration, expiration de chaque blocage |

Le dashboard local est la page de suivi par défaut, liée à `127.0.0.1:9955`. Le honeypot edge (`127.0.0.1:8898`) et l'actuateur Rust (`127.0.0.1:9944`) restent sur la boucle locale, sur des ports appartenant à la configuration du pack. Les processus enfants reçoivent la priorité `BELOW_NORMAL` sous Windows et la valeur nice 10 sous POSIX.

### Preuves disponibles aujourd'hui

Les mesures de référence des dépôts externes sont mesurées sur trafic synthétique, pas en production :

- taux de faux positifs T3 du core : `0,004325 %`, une session humaine sur 23 119 (`isp-ai-swarm-defense/results/results.json`) ;
- détection T3 du core sur les attaquants : `81,667637 %`, 35 064 sessions sur 42 935 (`isp-ai-swarm-defense/results/results.json`) ;
- la détection hardened-swarm passe de `98,208687 %` sous mutation identité à `4,836543 %` sous `shuffle_order` (`swarm-redteam-fuzzer/results/redteam_results.json`).

Le test de stress du pack mesure 10 000 sessions en mémoire sans sous-processus et écrit la comparaison de latence observée dans `docs/before_after.png`. La latence de bout en bout du pack, le taux de faux positifs sur trafic réel, le débit de production et le temps de reprise sont **non mesurés**.

Preuves appartenant au pack, recueillies sur l'hôte de référence :

- 16 décembre 2026 : `--check-only`, `--once`, chaos 21/21, audit seul, ruff, plans d'installation.
- 23 décembre 2026 : chaos 21/21 revalidé localement après les changements de portabilité CI de `0.1.1`.
- La CI GitHub de `0.1.0` a échoué parce que les runners n'avaient pas le dépôt core et que deux scénarios supposaient des chemins Windows ; `0.1.1` clone les quatre compagnons publics à des SHA épinglés.
- 23 décembre 2026 : exigence pytest portée à `>=9.2.0` après CI verte sous Python 3.11 et 3.12. numpy 2.5.5 n'a pas été fusionné : il exige Python 3.12 et les jobs 3.11 ont échoué. Le plancher numpy a ensuite été porté à `>=2.4.6` après CI verte sous Python 3.11 et 3.12. Dependabot ignore numpy `>=2.5.0` et ne surveille plus cargo.
- `python autopilot.py --check-only` renvoie le plan hors-ligne, code 0, aucun daemon et aucun secret créé. Depuis `0.1.2`, le plan contient l'URL publique du pack et indique si le fichier calibrateur core est présent. Depuis `0.1.3`, le texte opérateur public est en anglais d'abord, puis en français en dessous. Depuis `0.1.4`, le README s'ouvre sur l'utilité du pack, son fonctionnement et les résultats mesurés. Depuis `0.1.5`, la même ouverture est dans `--check-only`, le guide, le runbook, la synthèse et les consoles locales. Depuis `0.1.6`, `python autopilot.py` démarre la page de suivi par défaut `Autonomous Cyber Defense - Local Offline Console` / `Console locale hors-ligne` sur `http://127.0.0.1:9955`. `--check-only` annonce cette URL et ne démarre pas la console. Depuis `0.1.7`, le pack conserve une boucle locale de retour système-utilisateur : remarques, exceptions et profil d'hôte minimal persistent dans le répertoire d'état, et le superviseur rafraîchit une proposition consultative à chaque cycle d'observation. La proposition ne change pas `dry_run` et n'applique aucun confinement. Depuis `0.1.8`, la console de suivi affiche cette proposition en anglais puis en français, signale explicitement une proposition vide ou périmée, et permet à l'opérateur de l'accepter ou de la rejeter comme note locale. La note ne change pas `dry_run` et n'applique aucun confinement. Depuis `0.1.9`, la console affiche aussi le statut opérateur, le journal local du superviseur et la prochaine action sûre. Enregistrer une remarque ne prétend plus que le confinement a été appliqué. `--check-only` reste JSON seulement et inclut la prochaine action sûre et un extrait du journal. Depuis `0.1.10`, une proposition rafraîchie reste à jour lorsqu'elle contient déjà la dernière remarque locale. Les nouvelles remarques utilisent la même horloge UTC que la proposition. Le journal du superviseur n'enregistre un rafraîchissement que si le statut consultatif change, et la console regroupe les lignes identiques consécutives. Depuis `0.1.11`, une note locale d'acceptation ou de rejet est refusée tant que la proposition n'est pas à jour. Si cette note couvre déjà les remarques courantes, la prochaine action sûre est de garder l'observation. L'extrait de journal opérateur omet les restes de tests chaos et indique combien d'événements ont été omis ; le fichier forensique est inchangé. Depuis `0.1.12`, le pack fournit un CLI opérateur (`python pack_cli.py`), un serveur MCP stdio local (`python pack_cli.py mcp`) et un inventaire de modèles locaux. Ces éléments restent consultatifs : ils n'activent jamais `--enforce`, ne coupent jamais le WAN et ne téléchargent aucun modèle. Depuis `0.1.13`, un listing live en échec peut réutiliser le dernier inventaire local réussi, marqué périmé. Aucun nom de modèle n'est inventé. Depuis `0.1.14`, `--check-only`, le CLI et le MCP réessaient une fois après timeout même si des noms last-good existent. La console ne réessaie toujours pas. Si les deux tentatives échouent, les noms last-good restent marqués périmés.
- `python autopilot.py --once` démarre les trois daemons edge continus et la console du pack en mode observation et les arrête proprement, le journal enregistrant chaque démarrage et arrêt.
- La suite adversariale passe 27 scénarios sur 27, y compris un smoke core exécutable, la boucle de retour consultative locale, la revue opérateur de proposition, le flux console opérateur, le CLI, le MCP stdio et les modèles locaux consultatifs.
- `win11-sec-audit` tourne en mode audit seul avec le code 0.
- `python -m ruff check .` ne signale aucun finding.
- Les installeurs Windows et Linux produisent tous deux leur plan sans rien appliquer.

### Bénéfices principaux

1. Un plan de contrôle sûr par défaut pour quatre composants publics.
2. Des preuves locales reproductibles, un IPC HMAC et une supervision bornée.
3. Une planification d'installation rapide sous Windows et Linux durci sans appliquer de politique par défaut.
4. Une séparation explicite entre observation et action destructive.
5. Des tests de résilience honnêtes, y compris les angles morts connus du détecteur et l'outil de recalibration core manquant.

### Risques principaux

- Les seuils du détecteur sont calibrés sur trafic synthétique et exigent une calibration shadow sur trafic réel autorisé.
- L'isolement L4 peut retirer l'accès réseau de l'hôte ; la restauration dépend de la procédure séparée du dépôt edge.
- Les heuristiques NAT peuvent mal classer un egress partagé.
- Le dashboard local et les journaux peuvent contenir des données opérationnelles sensibles.
- Les dépôts externes sont licenciés et maintenus indépendamment ; ce pack ne transfère pas leur gouvernance.
- La version du pack reste `0.x` : ce n'est pas une preuve de qualification production.

### Prochaines étapes requises

1. Faire tourner le pack en mode shadow sur du trafic local consenti et autorisé.
2. Mesurer la latence de bout en bout p50/p95/p99, les faux positifs, les taux de détection, le comportement NAT, le CPU, la RAM et la croissance des journaux.
3. Répéter l'isolement L4 et la restauration dans un laboratoire isolé.
4. Approuver un décideur L4 nommé, des listes blanches de cibles et une procédure de restauration.
5. Publier les artefacts mesurés avec leur provenance avant tout claim d'usage production.
6. Garder `system.dry_run: true` et `repositories.enabled: false` jusqu'à relecture de ces preuves.

### Recommandation

Maintenir le statut actuel : **observation seulement, pas prêt pour la production**. Le projet fournit une fondation cohérente et publiable, mais les preuves de qualification manquantes sont une décision bloquante, pas un détail de documentation.

### Gouvernance et licence

JirA44 est le mainteneur principal. Le projet utilise MIT pour le pack et préserve les licences indépendantes des quatre dépôts externes. OpenSSF, OWASP et Eclipse Foundation Europe ne sont que des candidats de transfert futurs ; aucun transfert ni gouvernance de fondation n'a été acquis. Les instructions de divulgation responsable sont dans `SECURITY.md`.

**Décideur :** ____________________  **Date :** __________  **Décision :** Observation / Pilote / Hold

