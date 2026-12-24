# Operational Runbook

## 1. Scope and status

This runbook operates version `0.1.2` of [`autonomous-cyber-defense-pack`](https://github.com/JirA44/autonomous-cyber-defense-pack). The pack is a local orchestrator for four independent public components:

- detection and calibration: `isp-ai-swarm-defense` ;
- Windows edge actuation: `win-edge-soar` ;
- Windows 11 posture audit: `win11-sec-audit` ;
- adversarial fuzzing: `swarm-redteam-fuzzer`.

Default state is **Shadow Mode / observation**. The pack has not been qualified as a production service. `--enforce` is a laboratory and explicit-approval control, not a deployment recommendation.

## 2. Operator quick reference

```powershell
cd D:\Code\autonomous-cyber-defense-pack
python autopilot.py --check-only
python autopilot.py --once
python autopilot.py
```

Expected outcomes:

| Command | Expected outcome |
|---|---|
| `--check-only` | JSON plan only; includes pack URL and whether core `tools/recalibrate.py` is present; no daemon and no IPC secret creation |
| `--once` | one watchdog cycle; present daemons started in observation and stopped cleanly |
| no option | continuous observation with the configured two-second watchdog interval |
| `--enforce` | active child mode; explicit operator action only |

Run the contract tests before a release candidate:

```powershell
python pack_selftest.py
python tests\chaos_test_suite.py
python tests\stress_and_visual_report.py
python -m ruff check .
```

The chaos suite runs 21 scenarios and must never stop a real service. The stress script measures 10 000 in-memory sessions and writes `docs/before_after.png`. It does not create subprocesses, use multiprocessing, sleep, or estimate missing values.

The Windows interpreter on the reference host is compiled in isolated mode (`python311._pth`), so
`PYTHONPATH` and the current directory are ignored. External bricks are therefore started through
`pack_launcher.py`, which inserts the target repository root into `sys.path` explicitly.
`pack_selftest.py` verifies that contract offline.

## 3. Configuration controls

GitHub CI checks out the four public companion repositories at pinned SHAs under `companions/` and overrides paths with `SWARM_PACK_CORE_PATH`, `SWARM_PACK_EDGE_PATH`, `SWARM_PACK_AUDIT_PATH` and `SWARM_PACK_FUZZER_PATH`. Runner state uses `SWARM_PACK_STATE_DIR` and `SWARM_TEST_TMP`. These overrides do not enable repository cloning at runtime and do not disable `dry_run`.

The shipped `config.yaml` must retain:

```yaml
system:
  dry_run: true
  soar_honeypot_port: 8898
  soar_actuator_port: 9944
repositories:
  enabled: false
network_protection:
  allowed_public_ports: [80, 443, 8080]
siem_telemetry:
  enabled: false
dashboard:
  host: "127.0.0.1"
  port: 9955
```

Port 8899 is left to the local service that already owns it on the reference host; the pack uses
8898. Both edge services stay on loopback. If a port is busy, the supervisor journals
`echec_demarrage_rapide` and never terminates a third-party process.

Protected critical services are `EventLog`, `BFE`, `mpssvc`, `RemoteRegistry`, and `W32Time`.

Repository paths are local defaults. A missing path is cloned from its configured GitHub URL only when repository management is explicitly enabled. Existing local clones are never pulled by the supervisor.

## 4. Service inventory

| Service | Repository | Type | Automatic start |
|---|---|---|---|
| `core_engine` | core | one-shot benchmark CLI | no |
| `edge_honeypot` | edge | daemon | yes, observation mode |
| `edge_soar_bridge` | edge | daemon | yes, observation mode |
| `edge_rust_actuator` | edge | daemon | yes, observation mode |
| `edge_canary_tripwire` | edge | explicit daemon | no |
| `win11_audit` | audit | one-shot | no |
| `win11_remediation` | audit | explicit one-shot | no |
| `redteam_fuzzer` | fuzzer | heavy one-shot | no |

Continuous children receive `BELOW_NORMAL` CPU priority on Windows (`SetPriorityClass`) and POSIX nice value `10` (`setpriority`). The watchdog uses the configured interval and restart rate.

## 5. Incident playbook

### 5.1 Initial triage

1. Record the alert time, source host, operator and current level.
2. Run `python autopilot.py --check-only` to confirm the intended configuration.
3. Inspect the local dashboard at `http://127.0.0.1:9955`.
4. Review `D:\Temp\mammouth\autodefs\pack\autopilot.jsonl` and `runtime_state.json`.
5. Correlate the edge decision log and the forensic chain from the edge repository.
6. Check whether the signal is a known NAT, bulk transfer, trusted updater or local false positive.

Do not restart the host or clear evidence before the local state and forensic artifacts are captured.

### 5.2 Level matrix

| Level | Automated activity | Human gate |
|---|---|---|
| L0 | collect, score, journal | confirm signal quality |
| L1 | report public ports, honeypot diversion under edge rules | validate target and duration |
| L2 | targeted process stop, file quarantine or task disable under edge rules | validate business impact and preserve evidence |
| L3 | DMZ freeze and egress block after corroborating signals | approve scope and expiry |
| L4 | full isolation / WAN cut through the edge actuator | explicit human approval; no automatic restoration |

The pack's service shedder has L1-L4 policies of its own. It must never stop the five protected critical services listed above.

### 5.3 L4 procedure

1. Confirm the evidence is independent and current.
2. Confirm a tested restoration path is available outside the potentially compromised host.
3. Record the approver and the reason in the incident log.
4. Request the edge actuator's L4 action through its supported local interface.
5. Verify reachability loss and monitor local console/log availability.
6. Keep the host isolated until forensic collection and business-owner approval.
7. Restore only with the edge repository's `restore_network.ps1` procedure, then validate routing and critical services.

The pack dashboard and TTY only record a command. They are not a replacement for the edge restoration procedure.

## 6. NAT and false positives

The NAT entropy threshold is a heuristic. A high JA4 diversity can reflect a corporate or mobile NAT and is not proof of an attack. Record the affected egress, compare with known shared egresses, and prefer report-only handling until the context is known.

For a false positive, record the process, path, context and expected behavior. `python_soar/feedback_reporter.py` stores local exceptions outside version control. Review exceptions before reusing them on another host.

## 7. Canary handling

The Rust canary tripwire is an explicit service. It may create witness files under user profiles and is therefore excluded from automatic startup.

```powershell
cd D:\Code\win-edge-soar
.\rust_agent\target\release\win_swarm_actuator.exe canary
```

A canary alteration is an L4-class signal, not an automatic instruction to cut the WAN. Validate file identity, process lineage and independent evidence first.

## 8. Evidence locations

Default Windows state root:

```text
D:\Temp\mammouth\autodefs\pack
```

Expected artifacts include:

- `autopilot.jsonl` — supervisor decisions;
- `runtime_state.json` — shared operational state;
- `ipc_secret.key` — local HMAC secret, never committed;
- `manual_override.cmd` — requested human action;
- edge decision, capture and forensic logs under their own state directories.

Do not publish raw logs. Redact user identifiers, internal addresses, tokens and attacker payloads according to local policy.

## 9. Recalibration fallback

The expected core entry point is `tools/recalibrate.py`. It is absent from the inspected clone. The supervisor must report the missing calibrator, execute nothing in its place, and consume the configured window so it cannot create a retry loop.

A real calibration procedure must use authorized local traffic, keep human training and validation splits separate, and exclude attacker data from threshold fitting. Record dataset provenance and reproduce the command before using any threshold.

## 10. Qualification plan

The pack does not currently provide end-to-end production performance. Before changing `dry_run` to `false`, measure and publish:

| Metric | Method | Acceptance evidence |
|---|---|---|
| end-to-end decision latency | production-like authorized traffic | p50, p95, p99 and maximum distributions |
| false-positive rate | held-out legitimate traffic | count, denominator and window |
| detection rate | authorized attack replay | count, denominator and mutation set |
| NAT behavior | shared-egress test | false-positive and exemption rates |
| recovery time | L4 rehearsal | measured restore time and service checks |
| resource use | 24-hour observation | CPU, RAM, log growth and child restarts |
| forensic integrity | tamper test | detection of modified, missing and reordered records |

A metric without a source file is marked **not measured**. Do not turn a simulator result into a production claim.

## 11. Windows and Linux installation controls

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\install_and_run.ps1
```

Linux default is plan-only:

```bash
bash install_and_run.sh
```

Linux application requires `--apply` and root. It installs hardened systemd units and a dedicated nftables table. The installer never elevates itself. Windows remediation and scheduled-task creation require their own explicit switches.

## 12. Troubleshooting

| Symptom | Check | Safe response |
|---|---|---|
| daemon reported absent | repository path and entry file | correct the local path; do not clone unless explicitly enabled |
| child restarts repeatedly | return code, logs, dependency import | keep restart rate limit enabled; fix the dependency |
| no recalibration | `tools/recalibrate.py` presence | keep degraded mode; do not substitute an unverified script |
| dashboard unavailable | port `127.0.0.1:9955` and local state permissions | stop duplicate instance; keep binding local |
| NAT false positive | shared egress and JA4 distribution | add an operator-reviewed exception; do not weaken proof globally |
| L4 cannot be restored | edge `restore_network.ps1` and offline copy | preserve isolation; use the tested edge procedure |

## 13. Release gate

A release is acceptable only when CI passes on Windows and Linux for Python 3.11 and 3.12, the chaos suite exits with code 0, the stress report exits with code 0 and produces a valid PNG, secrets are absent, `dry_run` and repository management remain disabled by default, and the documentation matches the shipped commands. Keep `numpy>=2.4.6` while Python 3.11 remains in the matrix; numpy 2.5+ requires Python 3.12. Dependabot ignores `numpy` versions `>=2.5.0` for that reason and does not watch cargo, because the pack has no `Cargo.toml`.

No release note may claim production readiness without the qualification evidence listed in this runbook.
