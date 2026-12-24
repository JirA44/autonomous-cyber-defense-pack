#!/usr/bin/env bash
set -Eeuo pipefail

PACK_ROOT="${PACK_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
CONFIG_PATH="${CONFIG_PATH:-${PACK_ROOT}/config.yaml}"
STATE_DIR="${STATE_DIR:-/var/lib/autonomous-cyber-defense}"
SERVICE_USER="${SERVICE_USER:-swarm-defense}"
FIREWALL_UNIT="${FIREWALL_UNIT:-/etc/systemd/system/autonomous-cyber-defense-firewall.service}"
PACK_UNIT="${PACK_UNIT:-/etc/systemd/system/autonomous-cyber-defense.service}"
NFT_FILE="${NFT_FILE:-/etc/nftables.d/autonomous-cyber-defense.nft}"
APPLY=false
CLONE=false
ENFORCE=false

usage() {
    cat <<'EOF'
Usage: install_and_run.sh [--apply] [--clone] [--enforce]

  --apply    install and enable systemd + nftables; if absent, only the plan is printed
             installe et active systemd + nftables ; absent, seul le plan est affiche
  --clone    allow clone of missing repositories; requires --apply
             autorise le clone des depots absents ; exige --apply
  --enforce  start autopilot in active mode; requires --apply and human validation
             lance autopilot en mode actif ; exige --apply et une validation humaine
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --apply)
            APPLY=true
            shift
            ;;
        --clone)
            CLONE=true
            shift
            ;;
        --enforce)
            ENFORCE=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            printf 'ERREUR: option inconnue: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ "$ENFORCE" == true && "$APPLY" != true ]]; then
    printf 'ERREUR: --enforce exige --apply.\n' >&2
    exit 2
fi
if [[ "$CLONE" == true && "$APPLY" != true ]]; then
    printf 'ERREUR: --clone exige --apply.\n' >&2
    exit 2
fi
if [[ ! -f "$CONFIG_PATH" ]]; then
    printf 'ERREUR: configuration introuvable: %s\n' "$CONFIG_PATH" >&2
    exit 2
fi
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    printf 'ERREUR: executable Python introuvable: %s\n' "$PYTHON_BIN" >&2
    exit 2
fi

PLAN_JSON="$($PYTHON_BIN "$PACK_ROOT/autopilot.py" --config "$CONFIG_PATH" --check-only)"
REPOSITORIES_ENABLED="$(printf '%s' "$PLAN_JSON" | "$PYTHON_BIN" -c 'import json,sys; print(str(bool(json.load(sys.stdin).get("repositories_enabled"))).lower())')"
ALLOWED_PORTS="$(printf '%s' "$PLAN_JSON" | "$PYTHON_BIN" -c 'import json,sys; print(",".join(str(p) for p in json.load(sys.stdin).get("network_protection",{}).get("allowed_public_ports",[80,443,8080])))')"

nft_content() {
    cat <<EOF
table inet autonomous_cyber_defense {
    chain input {
        type filter hook input priority filter; policy drop;
        iif lo accept
        ct state established,related accept
        tcp dport {${ALLOWED_PORTS}} accept
    }
    chain output {
        type filter hook output priority filter; policy accept;
    }
}
EOF
}

pack_unit_content() {
    local mode="--dry-run"
    if [[ "$ENFORCE" == true ]]; then
        mode="--enforce"
    fi
    cat <<EOF
[Unit]
Description=Autonomous Cyber Defense Pack supervisor
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
Group=${SERVICE_USER}
WorkingDirectory=${PACK_ROOT}
Environment=SWARM_PACK_STATE_DIR=${STATE_DIR}
ExecStart=${PYTHON_BIN} ${PACK_ROOT}/autopilot.py --config ${CONFIG_PATH} ${mode}
Restart=on-failure
RestartSec=2
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
ProtectClock=true
ProtectHostname=true
RestrictRealtime=true
RestrictSUIDSGID=true
LockPersonality=true
MemoryDenyWriteExecute=true
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
ReadWritePaths=${STATE_DIR}

[Install]
WantedBy=multi-user.target
EOF
}

firewall_unit_content() {
    cat <<EOF
[Unit]
Description=Autonomous Cyber Defense Pack nftables policy
Before=autonomous-cyber-defense.service
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f ${NFT_FILE}
ExecStop=-/usr/sbin/nft delete table inet autonomous_cyber_defense

[Install]
WantedBy=multi-user.target
EOF
}

repository_rows() {
    printf '%s' "$PLAN_JSON" | "$PYTHON_BIN" -c '
import json, sys
plan = json.load(sys.stdin)
for name, repo in plan.get("repositories", {}).items():
    path = repo.get("path", "")
    url = repo.get("url", "")
    print(name + "\t" + str(path) + "\t" + str(url))
'
}

clone_repositories() {
    if ! command -v git >/dev/null 2>&1; then
        printf 'ERREUR: git est requis pour le clone.\n' >&2
        return 1
    fi
    while IFS=$'\t' read -r name path url; do
        if [[ -z "$path" || "$path" == "." ]]; then
            printf 'AVERTISSEMENT: depot %s ignore, chemin vide.\n' "$name" >&2
            continue
        fi
        if [[ -d "$path" ]]; then
            printf '[CLONE] %s deja present, aucune mise a jour automatique.\n' "$name"
            continue
        fi
        if [[ -z "$url" ]]; then
            printf 'ERREUR: depot %s absent et URL absente.\n' "$name" >&2
            return 1
        fi
        mkdir -p -- "$(dirname -- "$path")"
        printf '[CLONE] %s depuis %s\n' "$name" "$url"
        git clone --depth 1 "$url" "$path"
    done < <(repository_rows)
}

dry_run() {
    printf '%s\n' '=== AUTONOMOUS CYBER DEFENSE PLAN (NO CHANGE APPLIED) ==='
    printf '%s\n' '=== PLAN AUTONOMOUS CYBER DEFENSE (AUCUNE MODIFICATION APPLIQUEE) ==='
    printf '%s\n' "$PLAN_JSON"
    printf '%s\n' '--- DEPOTS PREVUS ---'
    repository_rows | while IFS=$'\t' read -r name path url; do
        printf 'repository %s: path=%s url=%s action=%s\n' "$name" "$path" "$url" "$([[ -d "$path" ]] && printf present || printf clone-if-enabled)"
    done
    printf '%s\n' '--- UNITTE SYSTEMD PACK ---'
    pack_unit_content
    printf '%s\n' '--- UNITTE SYSTEMD NFTABLES ---'
    firewall_unit_content
    printf '%s\n' '--- REGLE NFTABLES ---'
    nft_content
    printf '%s\n' '=== END OF PLAN: use --apply to install ==='
    printf '%s\n' '=== FIN DU PLAN : utiliser --apply pour installer ==='
}

apply_installation() {
    if [[ "${EUID}" -ne 0 ]]; then
        printf 'ERREUR: --apply exige les privileges root ; aucune elevation automatique n est tentee.\n' >&2
        return 1
    fi
    if ! id "$SERVICE_USER" >/dev/null 2>&1; then
        printf 'ERREUR: utilisateur systeme absent: %s\n' "$SERVICE_USER" >&2
        return 1
    fi
    if ! command -v systemctl >/dev/null 2>&1; then
        printf 'ERREUR: systemctl est requis.\n' >&2
        return 1
    fi
    if ! command -v nft >/dev/null 2>&1; then
        printf 'ERREUR: nft est requis pour --apply.\n' >&2
        return 1
    fi

    if [[ "$REPOSITORIES_ENABLED" == true || "$CLONE" == true ]]; then
        clone_repositories
    else
        printf '[INSTALL] No clone: repositories.enabled=false and --clone absent.\n'
        printf '[INSTALL] Aucun clone : repositories.enabled=false et --clone absent.\n'
    fi

    install -d -m 0750 -o "$SERVICE_USER" -g "$SERVICE_USER" "$STATE_DIR"
    install -d -m 0755 "$(dirname -- "$NFT_FILE")"
    printf '%s\n' "$NFT_FILE" >/dev/null
    nft_content | install -m 0644 /dev/stdin "$NFT_FILE"
    pack_unit_content | install -m 0644 /dev/stdin "$PACK_UNIT"
    firewall_unit_content | install -m 0644 /dev/stdin "$FIREWALL_UNIT"

    nft -c -f "$NFT_FILE"
    if command -v systemd-analyze >/dev/null 2>&1; then
        systemd-analyze verify "$PACK_UNIT" "$FIREWALL_UNIT"
    fi

    systemctl daemon-reload
    systemctl enable --now autonomous-cyber-defense-firewall.service
    systemctl enable --now autonomous-cyber-defense.service
    printf '[INSTALL] Pack service: autonomous-cyber-defense.service\n'
    printf '[INSTALL] Service pack: autonomous-cyber-defense.service\n'
    printf '[INSTALL] Firewall service: autonomous-cyber-defense-firewall.service\n'
    printf '[INSTALL] Service pare-feu: autonomous-cyber-defense-firewall.service\n'
    printf '[INSTALL] Journal: journalctl -u autonomous-cyber-defense.service\n'
}

if [[ "$APPLY" == true ]]; then
    apply_installation
    exit $?
fi

dry_run
