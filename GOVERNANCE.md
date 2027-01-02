# Governance and continuity / Gouvernance et continuité

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### 1. Scope

This document governs `autonomous-cyber-defense-pack` version `0.1.13`. The pack is a local orchestrator in observation mode. It does not replace the governance, license, roadmap, or security process of its external components.

The four components remain independent repositories, under their own license and governance:

- `isp-ai-swarm-defense`;
- `win-edge-soar`;
- `win11-sec-audit`;
- `swarm-redteam-fuzzer`.

No change to those repositories is required to fix the pack. A functional divergence must be fixed in the owning repository, then confirmed by a component version or commit before it is integrated into the pack.

### 2. Principles

1. **Observation by default.** `dry_run: true` and `repositories.enabled: false` are publication invariants.
2. **Measurable evidence.** A published metric must come from a result file, a reproducible command, or an explicitly described qualification.
3. **Human gates.** Remediation, scheduling, system rules, active enablement, and network restoration require an explicit human decision.
4. **No proprietary control dependency.** The pack must remain usable offline from a fork.
5. **Verifiable compatibility.** State, journal, and command formats are documented and versioned.
6. **No implicit promise.** A `0.x` version is not a production-availability statement.
7. **Public language order.** Operator-facing text is English first, then French underneath.
8. **Advisory operator surfaces.** The CLI `python pack_cli.py`, MCP stdio `python pack_cli.py mcp`, and local models stay observation-only. They never enable `--enforce`, never cut the WAN, and never download a model.

### 3. Versioning

The canonical version lives in `VERSION` and follows SemVer.

| Increment | Use |
|---|---|
| PATCH | fix without break, hardening, documentation, or dependency |
| MINOR | new backward-compatible capability, entry point, or option |
| MAJOR | break of configuration, state schema, CLI, or protocol |

Publication rules:

- `VERSION` and the documentation are updated in the same change;
- automated tests and practical verification pass on Windows and Linux;
- new dependencies are justified and dependency-free fallbacks remain functional;
- a security or containment change requires review by a co-maintainer as soon as a co-maintainer is available;
- a version tag is created only after review and CI validation;
- the main branch accepts no regression of the `dry_run`, CSRF, HMAC, public-port, or protected-service contracts.

### 4. Responsibilities

| Domain | Initial owner |
|---|---|
| Pack architecture and integration | JirA44 |
| Detection algorithms | `isp-ai-swarm-defense` repository team |
| Edge actuation and restoration | `win-edge-soar` repository team |
| Windows 11 audit and remediation | `win11-sec-audit` repository team |
| Fuzzing and detector limits | `swarm-redteam-fuzzer` repository team |
| Pack publication | JirA44 and co-maintainers according to `MAINTAINERS.md` |

Offering roles do not automatically transfer ownership or governance of an external repository.

### 5. Bus factor and continuity

The initial bus factor is **1**: JirA44 is the primary maintainer. The following protocol reduces that risk without claiming that succession is already acquired.

1. Governance artifacts, versions, documentation, and tests are public in the repository.
2. No secret is required to build, test, or produce a release from a fork.
3. Exceptions and runtime state stay outside the repository and are backed up by the operator.
4. Co-maintainers are selected according to `MAINTAINERS.md` and have review rights on security changes.
5. After 90 days of inactivity on a security alert or a priority fix request, active maintainers open a public continuity procedure.
6. Active maintainers may name a successor or transfer the repository to an open-source entity after explicit consent of the primary maintainer or an applicable succession procedure.
7. A transfer must preserve the MIT license, provenance URLs, benchmarks, reproduction scripts, disclosure policy, and journal compatibility.

Fork continuity does not mean acquired governance. It requires a human decision and traceable responsibilities.

### 6. Transfer tracks

OpenSSF, OWASP Foundation, and Eclipse Foundation Europe are **transfer tracks** for a later phase. The project does not claim to adhere to their programs, to have been audited by them, or to have received their governance.

Before any transfer request:

- have at least two active co-maintainers and a tested succession procedure;
- publish qualification results, including limits and failures;
- clarify ownership of the brand, domains, and publication artifacts;
- keep MIT and the external components' own licenses;
- obtain agreement of active maintainers and document the decision.

### 7. Security change process

1. Reproduce the faulty behavior without an irreversible action.
2. Add a non-regression test.
3. Define impact, recovery mode, and guardrails.
4. Change the owning component if the defect belongs to it.
5. Have security, scripts, and documentation reviewed.
6. Run CI, the chaos suite, and practical qualification.
7. Publish a PATCH or MINOR version with provenance and limits.

### 8. Confidentiality and data

- Do not publish real IP addresses, client logs, usernames, or secrets.
- Use synthetic or explicitly authorized datasets.
- Local exceptions and runtime state are never versioned.
- The IPC secret is a local operational secret; it must never appear in an issue, a report, or a CI artifact.

### 9. Governance review

This governance is reviewed at least once a year or after a security incident, a transfer, the addition of an external component, or a change of the publication model. Governance changes are reviewed as security changes.

---

## Français

### 1. Portée

Ce document gouverne `autonomous-cyber-defense-pack` version `0.1.13`. Le pack est un orchestrateur local en mode observation. Il ne remplace pas la gouvernance, la licence, la feuille de route ou le processus de sécurité de ses composants externes.

Les quatre briques suivantes restent des dépôts indépendants, sous leur licence et leur gouvernance propres :

- `isp-ai-swarm-defense` ;
- `win-edge-soar` ;
- `win11-sec-audit` ;
- `swarm-redteam-fuzzer`.

Aucune modification de ces dépôts n'est requise pour corriger le pack. Une divergence fonctionnelle doit être corrigée dans le dépôt propriétaire, puis confirmée par une version ou un commit de brique avant d'être intégrée dans le pack.

### 2. Principes

1. **Observation par défaut.** `dry_run: true` et `repositories.enabled: false` sont des invariants de publication.
2. **Preuves mesurables.** Une métrique publiée doit provenir d'un fichier de résultat, d'une commande reproductible ou d'une qualification explicitement décrite.
3. **Human gates.** Remédiation, planification, règles système, activation active et restauration réseau exigent une décision humaine explicite.
4. **Pas de dépendance de contrôle propriétaire.** Le pack doit rester utilisable hors-ligne à partir d'un fork.
5. **Compatibilité vérifiable.** Les formats d'état, de journal et de commande sont documentés et versionnés.
6. **Pas de promesse implicite.** Une version `0.x` n'est pas une déclaration de disponibilité en production.
7. **Ordre des langues publiques.** Le texte opérateur est en anglais d'abord, puis en français en dessous.
8. **Surfaces opérateur consultatives.** Le CLI `python pack_cli.py`, le MCP stdio `python pack_cli.py mcp` et les modèles locaux restent en observation seulement. Ils n'activent jamais `--enforce`, ne coupent jamais le WAN et ne téléchargent aucun modèle.

### 3. Versionnement

La version canonique se trouve dans `VERSION` et suit SemVer.

| Incrément | Usage |
|---|---|
| PATCH | correction sans rupture, durcissement, documentation ou dépendance |
| MINOR | nouvelle capacité rétrocompatible, nouveau point d'entrée ou nouvelle option |
| MAJOR | rupture de configuration, de schéma d'état, de CLI ou de protocole |

Règles de publication :

- `VERSION` et la documentation sont mis à jour dans le même changement ;
- les tests automatisés et la vérification pratique passent sur Windows et Linux ;
- les nouvelles dépendances sont justifiées et les replis sans dépendance restent fonctionnels ;
- une modification de sécurité ou de confinement exige une revue par un co-mainteneur dès qu'un co-mainteneur est disponible ;
- une version taguée est créée uniquement après revue et validation de la CI ;
- la branche principale n'accepte aucune régression des contrats `dry_run`, CSRF, HMAC, ports publics ou services protégés.

### 4. Responsabilités

| Domaine | Responsable initial |
|---|---|
| Architecture et intégration du pack | JirA44 |
| Algorithmes de détection | équipe du dépôt `isp-ai-swarm-defense` |
| Actuation edge et restauration | équipe du dépôt `win-edge-soar` |
| Audit et remédiation Windows 11 | équipe du dépôt `win11-sec-audit` |
| Fuzzing et limites du détecteur | équipe du dépôt `swarm-redteam-fuzzer` |
| Publication du pack | JirA44 et co-maintaineurs selon `MAINTAINERS.md` |

Les rôles offreurs ne transfèrent pas automatiquement la propriété ou la gouvernance d'un dépôt externe.

### 5. Bus Factor et continuité

Le Bus Factor initial est **1** : JirA44 est le mainteneur principal. Le protocole suivant réduit ce risque sans prétendre que la succession est déjà acquise.

1. Les artefacts de gouvernance, versions, documentation et tests sont publics dans le dépôt.
2. Aucun secret n'est nécessaire pour compiler, tester ou produire une release depuis un fork.
3. Les exceptions et l'état d'exécution restent hors du dépôt et sont sauvegardés par l'exploitant.
4. Les co-maintaineurs sont sélectionnés selon la procédure de `MAINTAINERS.md` et disposent d'un droit de revue sur les changements de sécurité.
5. Après 90 jours d'inactivité sur une alerte de sécurité ou une demande de correction prioritaire, les mainteneurs actifs ouvrent une procédure publique de continuité.
6. Les mainteneurs actifs peuvent nommer un successeur ou transférer le dépôt vers une entité open source après consentement explicite du mainteneur principal ou procédure successorale applicable.
7. Le transfert doit préserver la licence MIT, les URL de provenance, les benchmarks, les scripts de reproduction, la politique de divulgation et la compatibilité des journaux.

La continuité d'un fork ne signifie pas que la gouvernance est acquise. Elle exige une décision humaine et une traçabilité des responsabilités.

### 6. Pistes de transfert

OpenSSF, OWASP Foundation et Eclipse Foundation Europe sont des **pistes de transfert** pour une phase ultérieure. Le projet ne prétend pas adhérer à leurs programmes, ni avoir été audité par elles, ni avoir reçu leur gouvernance.

Avant toute demande de transfert :

- avoir au moins deux co-maintaineurs actifs et une procédure de succession testée ;
- publier les résultats de qualification, y compris les limites et les échecs ;
- clarifier la propriété de la marque, des domaines et des artefacts de publication ;
- conserver la MIT et les licences propres des briques externes ;
- obtenir l'accord des mainteneurs actifs et documenter la décision.

### 7. Processus de changement de sécurité

1. Reproduire le comportement fautif sans action irréversible.
2. Ajouter un test de non-régression.
3. Définir l'impact, le mode de récupération et les garde-fous.
4. Modifier le composant propriétaire si le défaut lui appartient.
5. Faire relire la sécurité, les scripts et la documentation.
6. Exécuter la CI, la suite de chaos et la qualification pratique.
7. Publier une version PATCH ou MINOR avec provenance et limites.

### 8. Confidentialité et données

- Ne pas publier d'adresses IP réelles, de journaux clients, de noms d'utilisateurs ou de secrets.
- Utiliser des jeux de données synthétiques ou explicitement autorisés.
- Les exceptions locales et l'état d'exécution ne sont jamais versionnés.
- Le secret IPC est un secret opérationnel local ; il ne doit jamais apparaître dans une issue, un rapport ou un artefact CI.

### 9. Révision de la gouvernance

Cette gouvernance est révisée au moins une fois par an ou après un incident de sécurité, un transfert, l'ajout d'une brique externe ou un changement du modèle de publication. Les modifications de gouvernance sont revues comme des changements de sécurité.
