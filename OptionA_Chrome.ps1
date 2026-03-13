<#
Option A - Windows Chrome check

Flow:
1) Check if Chrome is installed
2) If missing, install with winget
3) Send ticket to IT API


FULL GPT conversion from the python script.
#>

$ErrorActionPreference = "Stop"

$ApiTimeoutSeconds = 30

$ItApiBaseUrl = if ($env:IT_API_BASE_URL) { $env:IT_API_BASE_URL } else { "https://api.ticketing.wave.com" }
$ItApiToken = if ($env:IT_API_TOKEN) { $env:IT_API_TOKEN } else { "" }
$TicketsEndpoint = if ($env:IT_TICKETS_ENDPOINT) { $env:IT_TICKETS_ENDPOINT } else { "/v1/tickets" }

$ProgramDataPath = if ($env:PROGRAMDATA) { $env:PROGRAMDATA } else { "C:\ProgramData" }
$LogDir = Join-Path $ProgramDataPath "MDM_Logs"
$LogFile = Join-Path $LogDir "chrome_remediation.log"

function Write-Log {
    param(
        [Parameter(Mandatory = $true)][string]$Level,
        [Parameter(Mandatory = $true)][string]$Message
    )

    if (-not (Test-Path -Path $LogDir)) {
        New-Item -Path $LogDir -ItemType Directory -Force | Out-Null
    }

    $line = "{0} | {1} | {2}" -f ([DateTime]::UtcNow.ToString("o")), $Level.ToUpper(), $Message
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Output $line
}

function Get-DeviceFacts {
    return @{
        hostname       = $env:COMPUTERNAME
        os             = [System.Environment]::OSVersion.VersionString
        timestamp_utc  = [DateTime]::UtcNow.ToString("o")
    }
}

function Test-ChromeInstalled {
    $paths = @(
        "C:\Program Files\Google\Chrome\Application\chrome.exe",
        "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    )

    if ($env:LOCALAPPDATA) {
        $paths += (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe")
    }

    foreach ($path in $paths) {
        if (Test-Path -Path $path) {
            return $true
        }
    }
    return $false
}

function Install-Chrome {
    $wingetArgs = @(
        "install",
        "--id", "Google.Chrome",
        "--exact",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements"
    )

    $output = & winget @wingetArgs 2>&1
    $exitCode = $LASTEXITCODE

    if ($exitCode -eq 0) {
        return @{ ok = $true; message = ($output -join "`n") }
    }
    return @{ ok = $false; message = ("winget exit={0}`n{1}" -f $exitCode, ($output -join "`n")) }
}

function Send-Ticket {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Payload
    )

    if ([string]::IsNullOrWhiteSpace($ItApiToken)) {
        return @{ ok = $false; message = "IT_API_TOKEN is not set." }
    }

    $url = "{0}{1}" -f $ItApiBaseUrl.TrimEnd('/'), $TicketsEndpoint
    $headers = @{
        Authorization = "Bearer $ItApiToken"
        "Content-Type" = "application/json"
        Accept = "application/json"
    }

    try {
        $jsonBody = $Payload | ConvertTo-Json -Depth 10
        $resp = Invoke-RestMethod -Method Post -Uri $url -Headers $headers -Body $jsonBody -TimeoutSec $ApiTimeoutSeconds
        return @{ ok = $true; message = ("Ticket API success: {0}" -f ($resp | ConvertTo-Json -Depth 5 -Compress)) }
    }
    catch {
        return @{ ok = $false; message = ("Ticket API failed: {0}" -f $_.Exception.Message) }
    }
}

function Submit-AuditTicket {
    param(
        [Parameter(Mandatory = $true)][string]$Title,
        [Parameter(Mandatory = $true)][string]$Status,
        [Parameter(Mandatory = $true)][hashtable]$Details,
        [bool]$ManualIntervention = $false
    )

    $payload = @{
        title               = $Title
        status              = $Status
        manual_intervention = $ManualIntervention
        category            = "Endpoint Compliance"
        source              = "MDM fix Script"
        details             = $Details
    }

    $result = Send-Ticket -Payload $payload
    if ($result.ok) {
        Write-Log -Level "info" -Message $result.message
    }
    else {
        Write-Log -Level "error" -Message $result.message
    }
}

function New-TicketDetails {
    param(
        [Parameter(Mandatory = $true)][hashtable]$Facts,
        [hashtable]$Extra
    )

    $details = @{}
    $Facts.GetEnumerator() | ForEach-Object { $details[$_.Key] = $_.Value }

    if ($Extra) {
        $Extra.GetEnumerator() | ForEach-Object { $details[$_.Key] = $_.Value }
    }

    return $details
}

function Main {
    Write-Log -Level "info" -Message ("Starting PowerShell Script")

    $facts = Get-DeviceFacts
    $start = Get-Date

    try {
        if (Test-ChromeInstalled) {
            Write-Log -Level "info" -Message "Chrome already installed."
            $details = New-TicketDetails -Facts $facts -Extra @{
                chrome_installed = $true
                action           = "none"
            }

            Submit-AuditTicket -Title "Chrome compliance check passed" -Status "resolved" -Details $details
            exit 0
        }

        Write-Log -Level "warn" -Message "Chrome not found. Starting winget fix."
        $install = Install-Chrome
        $installedAfter = Test-ChromeInstalled
        $elapsedSec = [math]::Round(((Get-Date) - $start).TotalSeconds, 2)

        if ($install.ok -and $installedAfter) {
            $details = New-TicketDetails -Facts $facts -Extra @{
                chrome_installed   = $true
                action             = "winget_install"
                remediation_result = $install.message
                duration_seconds   = $elapsedSec
            }

            Submit-AuditTicket -Title "Chrome installed successfully" -Status "resolved" -Details $details
            exit 0
        }

        $failureReason = if ($install.ok -and -not $installedAfter) { "winget reported success but Chrome is still missing." } else { $install.message }

        Write-Log -Level "error" -Message ("Chrome remediation failed: {0}" -f $failureReason)
        $failDetails = New-TicketDetails -Facts $facts -Extra @{
            chrome_installed = $installedAfter
            action           = "winget_install"
            failure_reason   = $failureReason
            duration_seconds = $elapsedSec
        }

        Submit-AuditTicket -Title "Manual intervention required: Chrome install failed" `
            -Status "open" `
            -Details $failDetails `
            -ManualIntervention $true
        exit 1
    }
    catch {
        $message = $_.Exception.Message
        Write-Log -Level "error" -Message ("Unhandled script error: {0}" -f $message)

        $errorDetails = New-TicketDetails -Facts $facts -Extra @{ error = $message }

        Submit-AuditTicket -Title "Manual intervention required: script error" `
            -Status "open" `
            -Details $errorDetails `
            -ManualIntervention $true
        exit 1
    }
}

Main
