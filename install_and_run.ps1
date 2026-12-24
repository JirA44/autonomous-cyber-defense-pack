[CmdletBinding()]
param(
    [string]$ConfigPath = "",
    [string]$PythonExe = "python",
    [switch]$Clone,
    [switch]$ApplyRemediation,
    [switch]$Enforce,
    [switch]$InstallScheduledTask,
    [switch]$CheckOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($ConfigPath)) {
    $ConfigPath = Join-Path $PSScriptRoot 'config.yaml'
}
$AutopilotPath = Join-Path $PSScriptRoot 'autopilot.py'
$TaskName = 'AutonomousCyberDefensePack'

function Write-Stage {
    param(
        [Parameter(Mandatory = $true)][string]$English,
        [Parameter(Mandatory = $true)][string]$French
    )
    Write-Host "[INSTALL] $English"
    Write-Host "[INSTALL] $French"
}

function Get-DeploymentPlan {
    $output = & $PythonExe $AutopilotPath --config $ConfigPath --check-only 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Echec du plan JSON (code $LASTEXITCODE) : $($output -join ' ')"
    }
    return (($output -join [Environment]::NewLine) | ConvertFrom-Json)
}

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-RepositoryClone {
    param([Parameter(Mandatory = $true)]$Plan)
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw "git est requis uniquement pour -Clone ou repositories.enabled=true."
    }
    foreach ($property in $Plan.repositories.PSObject.Properties) {
        $name = $property.Name
        $repository = $property.Value
        $path = [string]$repository.path
        $url = [string]$repository.url
        if ([string]::IsNullOrWhiteSpace($path)) {
            Write-Warning "Depot $name ignore : chemin vide."
            continue
        }
        if (Test-Path -LiteralPath $path) {
            Write-Stage "Repository $name already present: no automatic update." "Depot $name deja present : aucune mise a jour automatique."
            continue
        }
        if ([string]::IsNullOrWhiteSpace($url)) {
            throw "Depot $name absent et URL absente : clone impossible."
        }
        $parent = Split-Path -Parent $path
        if (-not (Test-Path -LiteralPath $parent)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
        Write-Stage "Clone $name from $url" "Clone $name depuis $url"
        & git clone --depth 1 $url $path
        if ($LASTEXITCODE -ne 0) {
            throw "Clone du depot $name echoue (code $LASTEXITCODE)."
        }
    }
}

function Invoke-PostureAudit {
    param([Parameter(Mandatory = $true)]$Plan)
    $audit = $Plan.services.win11_audit
    if ($null -eq $audit -or -not [bool]$audit.present) {
        Write-Warning "win11-sec-audit absent : audit non lance."
        return
    }
    Write-Stage "win11-sec-audit audit in observation-only mode." "Audit win11-sec-audit en mode observation seule."
    & $PythonExe ([string]$audit.path) --json
    if ($LASTEXITCODE -ne 0) {
        throw "Audit win11-sec-audit echoue (code $LASTEXITCODE)."
    }
}

function Invoke-ExplicitRemediation {
    param([Parameter(Mandatory = $true)]$Plan)
    $remediation = $Plan.services.win11_remediation
    if ($null -eq $remediation -or -not [bool]$remediation.present) {
        throw "Remediation indisponible : scripts/setup_defense.ps1 est absent."
    }
    if (-not (Test-IsAdministrator)) {
        Write-Warning "Remediation demandee sans elevation : certains controles resteront incomplets ou echoueront."
    }
    Write-Warning "Remediation active demandee : les regles du depot win11-sec-audit peuvent modifier le poste."
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File ([string]$remediation.path)
    if ($LASTEXITCODE -ne 0) {
        throw "Remediation echouee (code $LASTEXITCODE)."
    }
}

function Install-PackScheduledTask {
    param([Parameter(Mandatory = $true)][string]$SelectedConfig)
    if (-not (Test-IsAdministrator)) {
        throw "L'installation d'une tache planifiee exige des droits administrateur ; aucune elevation automatique n'est tentee."
    }
    $arguments = '"{0}" --config "{1}"' -f $AutopilotPath, $SelectedConfig
    $action = New-ScheduledTaskAction -Execute $PythonExe -Argument $arguments
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 0) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
    Write-Warning "Tache planifiee $TaskName installee et lancee au demarrage avec le mode configure."
}

try {
    if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
        throw "Configuration introuvable : $ConfigPath"
    }
    if (-not (Test-Path -LiteralPath $AutopilotPath -PathType Leaf)) {
        throw "autopilot.py introuvable : $AutopilotPath"
    }
    if (-not (Get-Command $PythonExe -ErrorAction SilentlyContinue)) {
        throw "Executable Python introuvable : $PythonExe"
    }

    Write-Stage "Generating the offline JSON plan." "Generation du plan JSON hors-ligne."
    $plan = Get-DeploymentPlan
    Write-Output ($plan | ConvertTo-Json -Depth 12)

    if ($CheckOnly) {
        Write-Stage "Plan mode: no clone, no audit, no remediation, no autopilot." "Mode plan : aucun clone, aucun audit, aucune remediation, aucun autopilot."
        exit 0
    }

    if ($Clone -or [bool]$plan.repositories_enabled) {
        Invoke-RepositoryClone -Plan $plan
    }
    else {
        Write-Stage "No clone: repositories.enabled=false and -Clone absent." "Aucun clone : repositories.enabled=false et -Clone absent."
    }

    Invoke-PostureAudit -Plan $plan

    if ($ApplyRemediation) {
        Invoke-ExplicitRemediation -Plan $plan
    }
    else {
        Write-Stage "Remediation not applied: -ApplyRemediation absent." "Remediation non appliquee : -ApplyRemediation absent."
    }

    if ($InstallScheduledTask) {
        Install-PackScheduledTask -SelectedConfig $ConfigPath
    }
    else {
        Write-Stage "No scheduled task installed: -InstallScheduledTask absent." "Aucune tache planifiee installee : -InstallScheduledTask absent."
    }

    if ($Enforce) {
        Write-Warning "Mode actif demande : a reserver a un laboratoire et a une validation humaine prealable."
        Write-Stage "Starting autopilot.py with --enforce." "Demarrage de autopilot.py avec --enforce."
        & $PythonExe $AutopilotPath --config $ConfigPath --enforce
    }
    else {
        Write-Stage "Starting autopilot.py in observation mode (dry_run)." "Demarrage de autopilot.py en mode observation (dry_run)."
        & $PythonExe $AutopilotPath --config $ConfigPath
    }
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        throw "autopilot.py a termine avec le code $exitCode."
    }
    exit 0
}
catch {
    Write-Error $_
    exit 1
}
