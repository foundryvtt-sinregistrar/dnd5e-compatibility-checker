param(
    [Parameter(Mandatory = $true)]
    [string] $Config,
    [string] $Python = (Get-Command python.exe).Source,
    [switch] $Run
)

$ErrorActionPreference = 'Stop'
$Config = (Resolve-Path -LiteralPath $Config).Path
$settings = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
$scriptPath = Join-Path $PSScriptRoot 'run-cycle.py'

if ($Run) {
    $log = Join-Path $settings.workRoot 'worker.log'
    if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1MB) {
        Move-Item -LiteralPath $log -Destination "$log.previous" -Force
    }
    "[{0:O}] QA" -f (Get-Date) | Out-File -LiteralPath $log -Append -Encoding Unicode
    $pythonPath = (Get-Command -Name $Python -CommandType Application).Source
    # Windows PowerShell convierte la salida de stderr de un comando nativo en errores.
    $ErrorActionPreference = 'Continue'
    & $pythonPath -u $scriptPath --config $Config *>> $log
    exit $LASTEXITCODE
}

$taskName = 'FoundryQA-Compatibility'
$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$arguments = '-NoLogo -NoProfile -NonInteractive -WindowStyle Hidden -File "{0}" -Config "{1}" -Python "{2}" -Run' -f
    $PSCommandPath, $Config, $Python
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
$taskSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName $taskName -Description 'Consume las solicitudes de QA de Foundry publicadas por el checker.' `
    -Action $action -Trigger $trigger -Settings $taskSettings -Principal $principal -Force
