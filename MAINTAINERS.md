# Mainteneurs

## Mainteneur principal

**JirA44** — @JirA44

Périmètre initial :

- architecture et publication du pack `autonomous-cyber-defense-pack` ;
- intégration avec `isp-ai-swarm-defense` ;
- intégration avec `win-edge-soar` ;
- intégration avec `win11-sec-audit` ;
- intégration avec `swarm-redteam-fuzzer` ;
- règles de sécurité, gouvernance, versionnement et publications.

La responsabilité algorithmique de chaque brique externe demeure dans son dépôt respectif.

## Co-maintaineurs

Le poste est ouvert. À ce jour, aucune autre personne n'est déclarée co-mainteneur dans ce fichier.

### Devenir co-mainteneur

Une candidature est déposée via une discussion ou une issue marquée `[MAINTAINER]`. Elle doit inclure :

1. au moins trois contributions techniques significatives acceptées ;
2. une compréhension opérationnelle du mode observation, des points de validation humaine et des quatre briques ;
3. la capacité à relire les changements de sécurité, les scripts PowerShell/Bash, les formats d'état et les tests ;
4. l'engagement de respecter la licence MIT, la confidentialité, l'honnêteté des métriques et la gouvernance ;
5. aucun conflit d'intérêt non déclaré pour les décisions de sécurité ou de publication.

L'accès en écriture est accordé par décision du mainteneur principal et peut être révoqué avec justification documentée.

## Responsabilités des co-maintaineurs

- relire les changements de confinement, de secrets, de réseau et de persistance ;
- vérifier que `dry_run: true` et `repositories.enabled: false` restent les valeurs par défaut ;
- exécuter ou faire exécuter les tests Windows et Linux ;
- vérifier la provenance de toute mesure publiée ;
- participer à la continuité, aux exercises d'urgence et à la préparation des publications ;
- ne pas modifier les quatre dépôts externes sans leur équipe propriétaire.

## Décisions

- Les décisions de sécurité peuvent être prises par JirA44 ; elles doivent être documentées dans la pull request ou le ticket.
- Les changements de confinement, de liste blanche, de journalisation ou de restauration requièrent deux avis quand deux co-maintaineurs sont disponibles.
- En cas de désaccord, le mode le plus conservateur est retenu jusqu'à résolution.
- Une décision de publication ne peut déclarer la production sans les preuves de qualification exigées par `docs/RUNBOOK.md`.

## Continuité et succession

En cas d'inactivité prolongée du mainteneur principal, la procédure de `GOVERNANCE.md` s'applique. Un successeur peut être proposé par les co-maintaineurs ou par la communauté et doit être accepté par une décision humaine traçable.

Les mainteneurs s'engagent à :

- maintenir les versions, la CI et la politique de sécurité ;
- conserver les artefacts de preuve et les limites documentées ;
- ne pas modifier unilatéralement la licence sans procédure de succession ;
- faciliter la reprise par une organisation open source si la communauté le décide.

## Contact

Utiliser les mécanismes privés du dépôt concerné pour une proposition de maintenance ou une question de gouvernance. Ne pas publier d'adresse personnelle, de secret ou de détail exploitable dans une issue publique.
