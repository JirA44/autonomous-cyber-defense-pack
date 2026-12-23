# Guide de contribution

## Priorités

Les contributions qui réduisent les faux positifs, améliorent la robustesse, renforcent les garde-fous et facilitent la qualification sur trafic autorisé sont prioritaires.

## Invariants

1. `system.dry_run: true` reste le défaut.
2. `repositories.enabled: false` reste le défaut.
3. Aucune action système ou réseau n'est appliquée par une installation, un test ou une CI.
4. Aucun secret n'est commité, journalisé ou injecté dans une CI.
5. Les performances publiées citent une source mesurable.
6. Les quatre dépôts externes restent sous leur licence et leur gouvernance propres.
7. Le pack ne prétend pas être production-ready sans preuve de qualification.

## Environnement

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Les modules `python_soar` et les scripts de test doivent rester utilisables sans dépendance externe obligatoire. `psutil` et `PyYAML` sont facultatifs et doivent conserver un repli. `numpy` reste `>=1.26`. Un plancher `numpy>=2.5` n'est acceptable qu'après retrait explicite de Python 3.11, car numpy 2.5+ exige Python 3.12.

La CI clone les quatre briques publiques dans `companions/` et exporte `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH`, `SWARM_PACK_FUZZER_PATH`, `SWARM_PACK_STATE_DIR` et `SWARM_TEST_TMP`. En local, les chemins `config.yaml` restent les défauts.

## Qualité

Les outils utilisés par la contribution et la CI comprennent :

```bash
python -m ruff check .
python -m pytest -q
python pack_selftest.py
python tests/chaos_test_suite.py
python tests/stress_and_visual_report.py
```

Les règles de lint sont versionnées dans `ruff.toml` : la CI et les contributeurs utilisent donc
exactement le même jeu de règles. Si aucun fichier `tests/test_*.py` n'est présent, `pytest` n'est
pas requis par la CI. Les deux scripts de test doivent rester exécutables directement, sortir avec
le code 0 en cas de succès et ne jamais arrêter un service réel.

### Style Python

- `from __future__ import annotations` ;
- annotations de type sur les fonctions publiques ;
- docstrings en français, identifiants sans accents ;
- noms explicites, fonctions courtes et responsabilité claire ;
- pas de dépendance ajoutée sans justification ;
- aucune modification de `python_soar` sans test de non-régression ;
- les briques externes se lancent via `pack_launcher.py` : ne pas réintroduire `python -m <module>`
  dans `autopilot.py`, l'interpréteur de référence étant en mode isolé.

### Scripts PowerShell et Bash

- PowerShell : `Set-StrictMode -Version Latest` et `$ErrorActionPreference = 'Stop'` ;
- Bash : `set -Eeuo pipefail`, chemins quotés et cleanup fiable ;
- toute opération système est placée derrière une option explicite ;
- le mode plan doit afficher les commandes sans les exécuter ;
- aucune élévation automatique.

## Processus de changement

1. Ouvrir une issue ou une pull request décrivant le problème, le risque et le critère d'acceptation.
2. Écrire un test qui échoue avant la correction.
3. Implémenter le changement minimal.
4. Exécuter lint, tests et vérifications pratiques.
5. Vérifier le mode par défaut, l'absence de secret et la réversibilité.
6. Mettre à jour code, tests et documentation dans le même changement.
7. Faire relire les changements de sécurité ou de confinement.

Aucune modification des quatre dépôts externes n'est effectuée dans le cadre d'une contribution au pack. Le défaut doit être corrigé dans le dépôt propriétaire, puis testé par le pack.

## Documentation

Toute nouvelle option doit mettre à jour :

- `README.md` ;
- le guide opérationnel ou le runbook ;
- `config.yaml` si elle modifie un invariant ;
- la sécurité et la gouvernance si elle change une frontière de confiance.

Les commandes documentées doivent être exécutables telles quelles. Les ports, chemins, codes de retour et noms de fichiers sont vérifiés contre le code.

## Mesures et images

- Une valeur non mesurée est écrite `non mesuré` ou `à mesurer`, avec la source à produire.
- Un benchmark synthétique est identifié comme tel.
- `docs/before_after.png` est versionné et généré par `tests/stress_and_visual_report.py` avec la bibliothèque standard.
- Ne pas ajouter de capture contenant une donnée réelle, un secret ou une interface interne confidentielle.

## Checklist avant pull request

- [ ] `dry_run` et `repositories.enabled: false` sont toujours les valeurs par défaut.
- [ ] Aucun service, pare-feu, tâche, registre ou paramètre système n'est modifié par défaut.
- [ ] Aucun secret n'est présent dans le diff, les logs ou les fixtures.
- [ ] Les tests automatisés et pratiques passent.
- [ ] La CI Windows et Linux passe pour Python 3.11 et 3.12.
- [ ] La documentation et les examples sont synchronisés avec le code.
- [ ] Les quatre briques externes et leurs licences sont respectées.
- [ ] Les limites et les échecs connus sont honnêtes.
