# Executive Summary — Autonomous Cyber Defense Pack

**Version 0.1.2 — Observation / Shadow Mode — 24 December 2026**

Public repository: https://github.com/JirA44/autonomous-cyber-defense-pack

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

`autopilot.py` loads four repository definitions, detects their real entry points, starts only continuous edge daemons, records each decision, restarts failed children with bounded frequency and reduced CPU priority, and limits recalibration to one cycle per configured window. The IPC secret remains HMAC-protected outside the repository.

Because the reference Windows interpreter runs in isolated mode (`python311._pth`), bricks are started through `pack_launcher.py`, which inserts the target repository root into `sys.path` explicitly instead of relying on `PYTHONPATH`. A child that exits immediately is reported as `echec_demarrage_rapide` instead of being counted as started.

| Automated in real time | Human-governed |
|---|---|
| observation, scoring, logging, health checks, state updates, bounded restart, reports | threshold approval, `--enforce`, remediation, firewall or scheduled-task creation, L4 isolation, restoration, expiry of every block |

The local dashboard is bound to `127.0.0.1:9955`. The edge honeypot (`127.0.0.1:8898`) and Rust actuator (`127.0.0.1:9944`) stay on loopback, on ports owned by the pack configuration. Child processes receive `BELOW_NORMAL` priority on Windows and nice value 10 on POSIX.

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
- `python autopilot.py --check-only` returns the offline plan, exit code 0, no daemon and no secret created. From `0.1.2` the plan includes the public pack URL and whether the core calibrator file is present.
- `python autopilot.py --once` starts the three continuous edge daemons in observation mode and stops them cleanly, with the journal recording each start and stop.
- The adversarial suite passes 21 of 21 scenarios, including an executable core smoke run.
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
