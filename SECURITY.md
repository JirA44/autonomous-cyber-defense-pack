# Politique de sécurité

## Versions supportées

| Version | Statut |
|---|---|
| `0.1.x` | version de la branche principale ; correctifs de sécurité selon la capacité de l'équipe |
| `< 0.1.0` | non supportée |

Une version `0.x` reste une version d'observation. Le support d'une version ne signifie pas qu'elle est qualifiée pour la production.

## Divulgation responsable

1. **N'ouvrez pas d'issue publique** pour une vulnérabilité non corrigée.
2. Utilisez la fonctionnalité privée `Security` → `Advisories` → `Report a vulnerability` du dépôt GitHub concerné. Cette fonctionnalité fournit un canal privé chiffré adapté à une découverte.
3. Pour une question ne contenant aucune preuve de faille, contactez JirA44 via le canal privé du dépôt. Ne publiez pas de secret, de token ou de données d'utilisateur.
4. Incluez : composant et version, environnement, étapes minimales, résultat attendu, résultat observé, impact et limites de la reproduction.

Le signalement doit concerner le dépôt qui contient la cause :

- pack : `autonomous-cyber-defense-pack` ;
- détection : `isp-ai-swarm-defense` ;
- actuation edge : `win-edge-soar` ;
- audit : `win11-sec-audit` ;
- fuzzing : `swarm-redteam-fuzzer`.

## Accusé et coordination

- Le mainteneur confirme réception et protège la confidentialité du rapport.
- La criticité, le périmètre et le correctif sont coordonnés avec le dépôt propriétaire de la brique.
- Un correctif_publié comprend une reproduction, un test de non-régression, une mise à jour de documentation et la validation de la CI.
- Les crédits du chercheur sont accordés sauf demande explicite d'anonymat.

Ces objectifs ne constituent pas une garantie de délai ; la capacité de l'équipe et la criticité déterminent la priorité.

## Portée et sécurité des tests

- N'utilisez pas de trafic réel d'un tiers.
- N'utilisez que des hôtes, comptes et jeux de données explicitement autorisés.
- Testez le confinement sur un laboratoire isolé avec une procédure de restauration vérifiée.
- N'utilisez pas le mode `--enforce` sur un poste de production pour « tester le signalement ».
- N'introduisez pas de malware, de charge utile destructive ou de persistance non nécessaire à la reproduction.
- Ne transmettez jamais de secret ou de jeton, même dans une capture d'écran.

## Ce que le pack ne fait pas

Le pack **ne** :

- n'effectue pas de mise à jour automatique ;
- ne clone et ne tire pas automatiquement les dépôts par défaut ;
- n'installe pas de dépendance automatiquement ;
- ne s'élève pas automatiquement en administrateur ;
- ne crée pas de tâche planifiée, de règle pare-feu ou de règle systemd par défaut ;
- n'exécute pas de remédiation sans option explicite ;
- ne confine pas, ne coupe pas le WAN et ne restaure pas le réseau sans validation humaine ;
- n'envoie pas de télémétrie SIEM par défaut ;
- n'expose pas le dashboard hors de `127.0.0.1` ;
- ne garantit pas la disponibilité en production.

La console HTTP et la console TTY enregistrent une demande d'action. L'actuateur edge reste responsable de l'exécution. Le secret IPC HMAC est local et hors du dépôt.

## Vulnérabilités interdises dans les contributions

Sont refusés :

- secrets, clés, tokens ou certificats ;
- activation par défaut d'une action destructive ;
- bypass de la vérification CSRF, HMAC, `Host` ou `Origin` ;
- suppression ou désactivation silencieuse des services critiques protégés ;
- commande shell construite par concaténation non contrôlée ;
- exposition d'un listener sur toutes les interfaces sans exigence documentée ;
- faux benchmark, valeur inventée ou résultat présenté comme production ;
- dépendance non nécessaire qui retire le fonctionnement hors-ligne.

## Safe harbor

Les contributeurs qui respectent la présente politique, utilisent des systèmes autorisés, évitent la dégradation de service et publient les détails après coordination sont protégés contre les réclamations de bonne foi liées à leurs activités de recherche. Cette protection ne limite pas les obligations légales applicables et ne couvre pas une exploitation malveillante.
