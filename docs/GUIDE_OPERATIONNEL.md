# Guide opérationnel

## 1. Objet et statut

Ce guide décrit l'exploitation locale du pack `autonomous-cyber-defense-pack` version `0.1.2` ([dépôt public](https://github.com/JirA44/autonomous-cyber-defense-pack)). Le pack est un **superviseur de briques externes** en mode observation. Il ne constitue pas, à lui seul, une chaîne de production qualifiée.

Les quatre briques restent des dépôts indépendants :

- détection : [`isp-ai-swarm-defense`](https://github.com/JirA44/isp-ai-swarm-defense) ;
- actuation edge : [`win-edge-soar`](https://github.com/JirA44/win-edge-soar) ;
- audit posture : [`win11-sec-audit`](https://github.com/JirA44/win11-sec-audit) ;
- fuzzing : [`swarm-redteam-fuzzer`](https://github.com/JirA44/swarm-redteam-fuzzer).

## 2. Prérequis

- Python 3.11 ou plus récent. numpy 2.5+ exige Python 3.12 ; tant que la CI couvre 3.11, le plancher reste `numpy>=2.4.6`.
- Windows 11 pour l'audit de posture et l'actuateur Rust edge.
- Linux avec `systemd`, `nft`, `git` et Python pour l'installation Linux durcie.
- Droits administrateur uniquement lorsqu'une action explicite l'exige. Le pack ne force jamais l'élévation.

Les modules de `python_soar` fonctionnent sans dépendance externe obligatoire. `psutil` et `PyYAML` sont facultatifs : des replis sont fournis.

## 3. Démarrage sûr

### 3.1 Plan hors-ligne

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
```

La sortie JSON contient l'identité du pack (`pack.url`, `pack.version`), le mode, les quatre dépôts, les points d'entrée, l'intervalle du watchdog, la fenêtre de recalibration, la présence du calibrateur core et les chemins de l'état. Aucun daemon n'est lancé et le secret IPC n'est pas créé.

### 3.2 Cycle unique

```powershell
python autopilot.py --once
```

Les daemons edge présents sont démarrés avec `SWARM_DRY_RUN=1`, une priorité CPU `BELOW_NORMAL`, puis arrêtés. Les commandes one-shot du moteur, de l'audit et du fuzzer sont listées mais jamais relancées en boucle par le watchdog.

### 3.3 Observation continue

```powershell
python autopilot.py
```

Le watchdog conserve l'intervalle configuré, deux secondes par défaut. Chaque enfant est redémarré avec une limite de dix redémarrages par minute. La recalibration est limitée à un cycle par fenêtre de 24 heures.

### 3.4 Mode actif

```powershell
python autopilot.py --enforce
```

Ce mode est réservé au laboratoire et à une validation humaine documentée. Il ne libère pas automatiquement une coupure WAN L4 : l'actuateur edge exige toujours ses conditions de sécurité propres.

## 4. Installation Windows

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

## 5. Installation Linux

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

## 6. Interfaces locales

| Interface | Adresse | Usage |
|---|---|---|
| Dashboard pack | `http://127.0.0.1:9955` | état, journal, demande d'action protégée par CSRF |
| Honeypot edge | `127.0.0.1:8898` par défaut (`system.soar_honeypot_port`) | capture et tarpit T3 |
| Actuateur edge | `127.0.0.1:9944` par défaut (`system.soar_actuator_port`) | protocole JSON-lines local |
| Console TTY | locale | inspection et demandes `CUT_WAN` / `RESTORE` |

Le port 8899 est laissé au service local qui l'occupait déjà sur la machine hôte ; le port 8898
est celui du pack. Si un port reste occupé, le superviseur journalise `echec_demarrage_rapide`
et n'arrête aucun processus tiers.

Console du pack :

```powershell
python python_soar\local_web_dashboard.py
python python_soar\emergency_console.py
```

Sur les quatre dépôts externes, les briques sont lancées par `pack_launcher.py` : l'interpréteur
Windows de la machine est en mode isolé (`python311._pth`), donc `PYTHONPATH` et le répertoire
courant sont ignorés et `-m python_soar.honeypot` échouerait. `python pack_selftest.py` valide
ce contrat hors ligne.

La console HTTP n'exécute pas directement une coupure. Elle écrit une commande dans l'état ; l'actuateur reste responsable de son application.

## 7. Gestion de crise L0 à L4

### L0 — observation

- Signaux collectés, décision journalisée, aucune action de confinement.
- Réponse : vérifier la source, le contexte et les faux positifs connus.
- Décision humaine : aucune escalade automatique.

### L1 — déviation et rapport

- La règle edge signale un port public non autorisé ou dévie une session hostile vers le honeypot.
- Le filtre NAT reste une heuristique ; une forte diversité JA4 est un indice, pas une preuve.
- Décision humaine : confirmer le contexte avant de maintenir la règle.

### L2 — arrêt ciblé et quarantaine

- L'actuateur edge peut arrêter un processus et mettre en quarantaine un fichier ou une tâche selon ses règles de protection.
- Le delestage du pack épargne toujours `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry` et `W32Time`.
- Décision humaine : identifier le propriétaire du processus et conserver les preuves.

### L3 — gel de la zone exposée

- L'escalade edge peut geler la DMZ et bloquer l'egress après plusieurs signaux concordants.
- Examiner les processus, la tâche, l'adresse IP et la direction réseau avant de maintenir l'état.
- Décision humaine : autoriser la durée et la cible de chaque blocage.

### L4 — isolement du poste

- L'isolement complet coupe l'accès réseau du poste. La coupure WAN et la restauration ne sont jamais automatiques dans le pack.
- Avant action : conserver le canary, les journaux, l'état `runtime_state.json` et la chaîne forensique.
- La reprise edge repose sur `restore_network.ps1` de `win-edge-soar`, pas sur le dashboard du pack.
- Décision humaine : validation explicite obligatoire ; conserver un chemin de reprise hors de portée du ransomware.

## 8. Canary et faux positif

Le canary edge est un point d'entrée manuel. Son activation peut créer des fichiers témoins dans les profils utilisateur : elle n'est jamais lancée par le watchdog.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

Pour un faux positif, enregistrer le processus, le chemin et le contexte. Les exceptions locales sont conservées hors du dépôt par le module `feedback_reporter`.

## 9. Recalibration

Le calibrateur attendu est `tools/recalibrate.py` dans le dépôt core. Il est absent du clone consulté. Dans ce cas :

- le journal contient `calibrateur absent dans le depot core` ;
- aucun autre script n'est exécuté à sa place ;
- la fenêtre reste consommée afin d'empêcher une boucle de recalibration.

Une calibration shadow doit être produite à partir du trafic réel autorisé, avec séparation stricte des populations humaines et attaquantes.

## 10. Emplacement des preuves

Sur Windows, l'état par défaut est sous `D:\Temp\mammouth\autodefs\pack` :

- `autopilot.jsonl` : décisions du superviseur ;
- `runtime_state.json` : état partagé ;
- `ipc_secret.key` : secret HMAC local, jamais dans le dépôt ;
- `manual_override.cmd` : demande d'action humaine ;
- journaux forensiques et archives des briques selon leur configuration propre.

Ne jamais versionner ces fichiers. Ne pas transmettre de données d'atttaquant ou d'utilisateurs finaux sans anonymisation.

## 11. Tests de sortie de zone

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

La suite de chaos ne doit jamais arrêter un service réel. Elle couvre 21 scénarios, dont la
réhabilitation, le delestage sous contrainte, la chaîne forensique, l'authentification IPC, le
fuzzing d'enveloppe, le NAT, le canary, l'escalade L0 à L4, le contrat du lanceur et l'exécution
réelle du smoke core. Le scénario 4 vérifie les services secondaires de l'OS courant
(Windows : `SSDPSRV` / `WinRM` / `LanmanServer` ; Linux : `avahi-daemon` / `ssh` / `smbd`).
Le scénario 17 détecte `win_swarm_actuator.exe` sous Windows et `linux_swarm_actuator` sous Linux.
Le smoke core (scénario 21) exige que le dépôt core soit présent : en local via `config.yaml`,
en CI via `SWARM_PACK_CORE_PATH`. Le stress mesure 10 000 sessions en mémoire et produit
`docs/before_after.png`.

## 12. Critères de sortie de mode observation

Avant `--enforce`, documenter au minimum :

- taux de faux positifs et de faux négatifs sur trafic réel autorisé ;
- latence de bout en bout p50, p95, p99 et maximale ;
- comportement NAT en environnement partagé ;
- preuve de restauration réseau ;
- liste blanche des processus et services critiques ;
- procédure d'astreinte et décideur L4 ;
- validation que le canary, les journaux et la chaîne forensique sont protégés.

Sans ces preuves, le statut correct reste **observation**.
