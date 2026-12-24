# Maintainers / Mainteneurs

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### Primary maintainer

**JirA44** — @JirA44

Initial scope:

- architecture and publication of the `autonomous-cyber-defense-pack` pack;
- integration with `isp-ai-swarm-defense`;
- integration with `win-edge-soar`;
- integration with `win11-sec-audit`;
- integration with `swarm-redteam-fuzzer`;
- security rules, governance, versioning, and publications.

Algorithmic responsibility for each external component remains in its own repository.

### Co-maintainers

The seat is open. As of today, no other person is declared a co-maintainer in this file.

#### Becoming a co-maintainer

An application is filed through a discussion or an issue marked `[MAINTAINER]`. It must include:

1. at least three accepted significant technical contributions;
2. an operational understanding of observation mode, human validation points, and the four components;
3. the ability to review security changes, PowerShell/Bash scripts, state formats, and tests;
4. the commitment to respect the MIT license, confidentiality, metric honesty, and governance;
5. no undeclared conflict of interest for security or publication decisions.

Write access is granted by decision of the primary maintainer and may be revoked with documented justification.

### Co-maintainer responsibilities

- review containment, secret, network, and persistence changes;
- verify that `dry_run: true` and `repositories.enabled: false` remain the default values;
- run or have Windows and Linux tests run;
- verify the provenance of every published measurement;
- take part in continuity, emergency exercises, and publication preparation;
- not modify the four external repositories without their owning team.

### Decisions

- Security decisions may be taken by JirA44; they must be documented in the pull request or the ticket.
- Containment, allowlist, logging, or restoration changes require two opinions when two co-maintainers are available.
- In case of disagreement, the most conservative mode is kept until resolution.
- A publication decision cannot declare production without the qualification evidence required by `docs/RUNBOOK.md`.

### Continuity and succession

If the primary maintainer is inactive for a prolonged period, the `GOVERNANCE.md` procedure applies. A successor may be proposed by co-maintainers or by the community and must be accepted by a traceable human decision.

Maintainers commit to:

- maintain versions, CI, and the security policy;
- keep evidence artifacts and documented limits;
- not unilaterally change the license without a succession procedure;
- facilitate takeover by an open-source organization if the community so decides.

### Contact

Use the private mechanisms of the concerned repository for a maintenance proposal or a governance question. Do not publish a personal address, a secret, or an exploitable detail in a public issue.

---

## Français

### Mainteneur principal

**JirA44** — @JirA44

Périmètre initial :

- architecture et publication du pack `autonomous-cyber-defense-pack` ;
- intégration avec `isp-ai-swarm-defense` ;
- intégration avec `win-edge-soar` ;
- intégration avec `win11-sec-audit` ;
- intégration avec `swarm-redteam-fuzzer` ;
- règles de sécurité, gouvernance, versionnement et publications.

La responsabilité algorithmique de chaque brique externe demeure dans son dépôt respectif.

### Co-maintaineurs

Le poste est ouvert. À ce jour, aucune autre personne n'est déclarée co-mainteneur dans ce fichier.

#### Devenir co-mainteneur

Une candidature est déposée via une discussion ou une issue marquée `[MAINTAINER]`. Elle doit inclure :

1. au moins trois contributions techniques significatives acceptées ;
2. une compréhension opérationnelle du mode observation, des points de validation humaine et des quatre briques ;
3. la capacité à relire les changements de sécurité, les scripts PowerShell/Bash, les formats d'état et les tests ;
4. l'engagement de respecter la licence MIT, la confidentialité, l'honnêteté des métriques et la gouvernance ;
5. aucun conflit d'intérêt non déclaré pour les décisions de sécurité ou de publication.

L'accès en écriture est accordé par décision du mainteneur principal et peut être révoqué avec justification documentée.

### Responsabilités des co-maintaineurs

- relire les changements de confinement, de secrets, de réseau et de persistance ;
- vérifier que `dry_run: true` et `repositories.enabled: false` restent les valeurs par défaut ;
- exécuter ou faire exécuter les tests Windows et Linux ;
- vérifier la provenance de toute mesure publiée ;
- participer à la continuité, aux exercices d'urgence et à la préparation des publications ;
- ne pas modifier les quatre dépôts externes sans leur équipe propriétaire.

### Décisions

- Les décisions de sécurité peuvent être prises par JirA44 ; elles doivent être documentées dans la pull request ou le ticket.
- Les changements de confinement, de liste blanche, de journalisation ou de restauration requièrent deux avis quand deux co-maintaineurs sont disponibles.
- En cas de désaccord, le mode le plus conservateur est retenu jusqu'à résolution.
- Une décision de publication ne peut déclarer la production sans les preuves de qualification exigées par `docs/RUNBOOK.md`.

### Continuité et succession

En cas d'inactivité prolongée du mainteneur principal, la procédure de `GOVERNANCE.md` s'applique. Un successeur peut être proposé par les co-maintaineurs ou par la communauté et doit être accepté par une décision humaine traçable.

Les mainteneurs s'engagent à :

- maintenir les versions, la CI et la politique de sécurité ;
- conserver les artefacts de preuve et les limites documentées ;
- ne pas modifier unilatéralement la licence sans procédure de succession ;
- faciliter la reprise par une organisation open source si la communauté le décide.

### Contact

Utiliser les mécanismes privés du dépôt concerné pour une proposition de maintenance ou une question de gouvernance. Ne pas publier d'adresse personnelle, de secret ou de détail exploitable dans une issue publique.
