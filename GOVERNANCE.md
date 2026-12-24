# Gouvernance et continuité

## 1. Portée

Ce document governe `autonomous-cyber-defense-pack` version `0.1.2`. Le pack est un orchestrateur local en mode observation. Il ne remplace pas la gouvernance, la licence, la feuille de route ou le processus de sécurité de ses composants externes.

Les quatre briques suivantes restent des dépôts indépendants, sous leur licence et leur gouvernance propres :

- `isp-ai-swarm-defense` ;
- `win-edge-soar` ;
- `win11-sec-audit` ;
- `swarm-redteam-fuzzer`.

Aucune modification de ces dépôts n'est requise pour corriger le pack. Une divergence fonctionnelle doit être corrigée dans le dépôt propriétaire, puis confirmée par une version ou un commit de brique avant d'être intégrée dans le pack.

## 2. Principes

1. **Observation par défaut.** `dry_run: true` et `repositories.enabled: false` sont des invariants de publication.
2. **Preuves mesurables.** Une métrique publiée doit provenir d'un fichier de résultat, d'une commande reproductible ou d'une qualification explicitement décrite.
3. **Human gates.** Remédiation, planification, règles système, activation active et restauration réseau exigent une décision humaine explicite.
4. **Pas de dépendance de contrôle propriétaire.** Le pack doit rester utilisable hors-ligne à partir d'un fork.
5. **Compatibilité vérifiable.** Les formats d'état, de journal et de commande sont documentés et versionnés.
6. **Pas de promesse implicite.** Une version `0.x` n'est pas une déclaration de disponibilité en production.

## 3. Versionnement

La version canonique se trouve dans `VERSION` et suit SemVer.

| Incrément | Usage |
|---|---|
| PATCH | correction sans rupture, durcissement, documentation ou dépendance |
| MINOR | nouvelle capacité rétrocompatible, nouveau point d'entrée ou nouvelle option |
| MAJOR | rupture de configuration, de schéma d'état, de CLI ou de protocole |

Règles de publication :

- `VERSION`, le changelog et la documentation sont mis à jour dans le même changement ;
- les tests automatisés et la vérification pratique passent sur Windows et Linux ;
- les nouvelles dépendances sont justifiées et les replis sans dépendance restent fonctionnels ;
- une modification de sécurité ou de confinement exige une revue par un co-mainteneur dès qu'un co-mainteneur est disponible ;
- une version tags est créée uniquement après revue et validation de la CI ;
- la branche principale n'accepte aucune régression des contrats `dry_run`, CSRF, HMAC, ports publics ou services protégés.

## 4. Responsabilités

| Domaine | Responsable initial |
|---|---|
| Architecture et intégration du pack | JirA44 |
| Algorithmes de détection | équipe du dépôt `isp-ai-swarm-defense` |
| Actuation edge et restauration | équipe du dépôt `win-edge-soar` |
| Audit et remédiation Windows 11 | équipe du dépôt `win11-sec-audit` |
| Fuzzing et limites du détecteur | équipe du dépôt `swarm-redteam-fuzzer` |
| Publication du pack | JirA44 et co-maintaineurs selon `MAINTAINERS.md` |

Les rôles offreurs ne transfèrent pas automatiquement la propriété ou la gouvernance d'un dépôt externe.

## 5. Bus Factor et continuité

Le Bus Factor initial est **1** : JirA44 est le mainteneur principal. Le protocole suivant réduit ce risque sans prétendre que la succession est déjà acquise.

1. Les artefacts de gouvernance, versions, documentation et tests sont publics dans le dépôt.
2. Aucun secret n'est nécessaire pour compiler, tester ou produire une release depuis un fork.
3. Les exceptions et l'état d'exécution restent hors du dépôt et sont sauvegardés par l'exploitant.
4. Les co-maintaineurs sont sélectionnés selon la procédure de `MAINTAINERS.md` et disposent d'un droit de revue sur les changements de sécurité.
5. Après 90 jours d'inactivité sur une alerte de sécurité ou une demande de correction prioritaire, les mainteneurs actifs ouvrent une procédure publique de continuité.
6. Les mainteneurs actifs peuvent nommer un successeur ou transférer le dépôt vers une entité open source après consentement explicite du mainteneur principal ou procédure successorale applicable.
7. Le transfert doit préserver la licence MIT, les URL de provenance, les benchmarks, les scripts de reproduction, la politique de divulgation et la compatibilité des journaux.

La continuité d'un fork ne signifie pas que la gouvernance acquise. Elle exige une décision humaine et une traçabilité des responsabilités.

## 6. Pistes de transfert

OpenSSF, OWASP Foundation et Eclipse Foundation Europe sont des **pistes de transfert** pour une phase ultérieure. Le projet ne prétend pas adhérer à leurs programmes, ne pas être audité par elles et ne pas avoir reçu leur gouvernance.

Avant toute demande de transfert :

- avoir au moins deux co-maintaineurs actifs et une procédure de succession testée ;
- publier les résultats de qualification, y compris les limites et les échecs ;
- clarifier la propriété de la marque, des domaines et des artefacts de publication ;
- conserver la MIT et les licences propres des briques externes ;
- obtenir l'accord des mainteneurs actifs et documenter la décision.

## 7. Processus de changement de sécurité

1. Reproduire le comportement fautif sans action irréversible.
2. Ajouter un test de non-régression.
3. Définir l'impact, le mode de récupération et les garde-fous.
4. Modifier le composant propriétaire si le défaut lui appartient.
5. Faire relire la sécurité, les scripts et la documentation.
6. Exécuter la CI, la suite de chaos et la qualification pratique.
7. Publier une version PATCH ou MINOR avec provenance et limites.

## 8. Confidentialité et données

- Ne pas publier d'adresses IP réelles, de journaux clients, de noms d'utilisateurs ou de secrets.
- Utiliser des jeux de données synthétiques ou explicitement autorisés.
- Les exceptions locales et l'état d'exécution ne sont jamais versionnés.
- Le secret IPC est un secret opérationnel local ; il ne doit jamais apparaître dans une issue, un rapport ou un artefact CI.

## 9. Révision de la gouvernance

Cette gouvernance est révisée au moins une fois par an ou après un incident de sécurité, un transfert, l'ajout d'une brique externe ou un changement du modèle de publication. Les modifications de gouvernance sont revues comme des changements de sécurité.
