# Security policy / Politique de sécurité

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

## English

### Supported versions

| Version | Status |
|---|---|
| `0.1.x` | main-branch version; security fixes according to team capacity |
| `< 0.1.0` | unsupported |

A `0.x` version remains an observation version. Support for a version does not mean it is qualified for production.

### Responsible disclosure

1. **Do not open a public issue** for an unfixed vulnerability.
2. Use the private `Security` → `Advisories` → `Report a vulnerability` feature of the concerned GitHub repository. This feature provides an encrypted private channel suited to a discovery.
3. For a question that contains no proof of a flaw, contact JirA44 through the repository private channel. Do not publish a secret, a token, or user data.
4. Include: component and version, environment, minimal steps, expected result, observed result, impact, and reproduction limits.

The report must concern the repository that contains the cause:

- pack: `autonomous-cyber-defense-pack`;
- detection: `isp-ai-swarm-defense`;
- edge actuation: `win-edge-soar`;
- audit: `win11-sec-audit`;
- fuzzing: `swarm-redteam-fuzzer`.

### Acknowledgement and coordination

- The maintainer confirms receipt and protects report confidentiality.
- Criticality, scope, and the fix are coordinated with the repository that owns the component.
- A published fix includes a reproduction, a non-regression test, a documentation update, and CI validation.
- Researcher credit is given unless anonymity is explicitly requested.

These goals are not a delay guarantee; team capacity and criticality determine priority.

### Scope and test safety

- Do not use a third party's real traffic.
- Use only explicitly authorized hosts, accounts, and datasets.
- Test containment in an isolated laboratory with a verified restoration procedure.
- Do not use `--enforce` on a production host to "test reporting".
- Do not introduce malware, a destructive payload, or persistence that is not required for reproduction.
- Never transmit a secret or a token, even in a screenshot.

### What the pack does not do

The pack does **not**:

- perform automatic updates;
- clone or pull repositories automatically by default;
- install dependencies automatically;
- elevate itself to administrator automatically;
- create a scheduled task, firewall rule, or systemd rule by default;
- run remediation without an explicit option;
- contain, cut the WAN, or restore the network without human validation;
- send SIEM telemetry by default;
- expose the dashboard outside `127.0.0.1`;
- guarantee production availability.

The HTTP console and the TTY console record an action request. The edge actuator remains responsible for execution. The HMAC IPC secret is local and outside the repository.

### Vulnerabilities forbidden in contributions

The following are refused:

- secrets, keys, tokens, or certificates;
- default enablement of a destructive action;
- bypass of CSRF, HMAC, `Host`, or `Origin` verification;
- silent removal or disablement of protected critical services;
- a shell command built by uncontrolled concatenation;
- exposure of a listener on all interfaces without a documented requirement;
- a fake benchmark, an invented value, or a result presented as production;
- an unnecessary dependency that removes offline operation.

### Safe harbor

Contributors who follow this policy, use authorized systems, avoid service degradation, and publish details after coordination are protected against good-faith claims related to their research activity. This protection does not limit applicable legal obligations and does not cover malicious exploitation.

---

## Français

### Versions supportées

| Version | Statut |
|---|---|
| `0.1.x` | version de la branche principale ; correctifs de sécurité selon la capacité de l'équipe |
| `< 0.1.0` | non supportée |

Une version `0.x` reste une version d'observation. Le support d'une version ne signifie pas qu'elle est qualifiée pour la production.

### Divulgation responsable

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

### Accusé et coordination

- Le mainteneur confirme réception et protège la confidentialité du rapport.
- La criticité, le périmètre et le correctif sont coordonnés avec le dépôt propriétaire de la brique.
- Un correctif publié comprend une reproduction, un test de non-régression, une mise à jour de documentation et la validation de la CI.
- Les crédits du chercheur sont accordés sauf demande explicite d'anonymat.

Ces objectifs ne constituent pas une garantie de délai ; la capacité de l'équipe et la criticité déterminent la priorité.

### Portée et sécurité des tests

- N'utilisez pas de trafic réel d'un tiers.
- N'utilisez que des hôtes, comptes et jeux de données explicitement autorisés.
- Testez le confinement sur un laboratoire isolé avec une procédure de restauration vérifiée.
- N'utilisez pas le mode `--enforce` sur un poste de production pour « tester le signalement ».
- N'introduisez pas de malware, de charge utile destructive ou de persistance non nécessaire à la reproduction.
- Ne transmettez jamais de secret ou de jeton, même dans une capture d'écran.

### Ce que le pack ne fait pas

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

### Vulnérabilités interdites dans les contributions

Sont refusés :

- secrets, clés, tokens ou certificats ;
- activation par défaut d'une action destructive ;
- bypass de la vérification CSRF, HMAC, `Host` ou `Origin` ;
- suppression ou désactivation silencieuse des services critiques protégés ;
- commande shell construite par concaténation non contrôlée ;
- exposition d'un listener sur toutes les interfaces sans exigence documentée ;
- faux benchmark, valeur inventée ou résultat présenté comme production ;
- dépendance non nécessaire qui retire le fonctionnement hors-ligne.

### Safe harbor

Les contributeurs qui respectent la présente politique, utilisent des systèmes autorisés, évitent la dégradation de service et publient les détails après coordination sont protégés contre les réclamations de bonne foi liées à leurs activités de recherche. Cette protection ne limite pas les obligations légales applicables et ne couvre pas une exploitation malveillante.
