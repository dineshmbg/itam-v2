<#
.SYNOPSIS
  "Has the monitoring portal gone silent?" - an INDEPENDENT check that runs on a machine OTHER than the portal VM and its database server.

.DESCRIPTION
  The portal and its database share one physical host. If that host dies, the portal cannot tell anybody - so this script, running somewhere else,
  asks the portal's pulse address every few minutes and e-mails you when there is no answer, or the answer says monitoring has stopped
  (collector silent, alert engine silent, database unreachable). It sends ONE alert when things go wrong, a reminder every few hours, and ONE message
  when they recover. It only reads one address and sends e-mail; it changes nothing on the portal.

  NOT run automatically by anything. Review it, then schedule it yourself (see the example at the bottom).
  No password is stored in this file. If your mail relay needs a login, save the credential once with Export-Clixml (protected for the Windows
  account that will run the task) and pass -SmtpCredentialFile.

.PARAMETER PortalUrl         Address of the portal, e.g. https://10.205.64.25   (the script adds /api/mon/pulse)
.PARAMETER SmtpServer        Your internal mail relay.
.PARAMETER To / From         Recipients (comma separated) and the sender address.
.PARAMETER CertThumbprint    The portal uses a self-signed certificate: give its SHA-1 thumbprint and ONLY that certificate is accepted (nothing else is trusted).
.PARAMETER StateFile         Where the script remembers whether it has already alerted. Default: next to the script.
.PARAMETER FailuresBeforeAlert  Consecutive bad checks before the first e-mail (default 2, so one blip does not wake anyone).
.PARAMETER RemindHours       Repeat the alert this often while it stays bad (default 6).
.PARAMETER DryRun            Print the e-mail instead of sending it. Use this to test.

.EXAMPLE
  .\Check-MonitoringPulse.ps1 -PortalUrl https://10.205.64.25 -CertThumbprint 1A2B... -SmtpServer mail.company.local -To ops@company.com -From pulse@company.com -DryRun

.EXAMPLE
  # every 5 minutes, as the account that can reach the relay (run once from an elevated PowerShell on THE OTHER MACHINE):
  # schtasks /Create /TN "Monitoring pulse check" /SC MINUTE /MO 5 /RU SYSTEM /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Tools\Check-MonitoringPulse.ps1 -PortalUrl https://10.205.64.25 -CertThumbprint 1A2B... -SmtpServer mail.company.local -To ops@company.com -From pulse@company.com"
#>
param(
  [Parameter(Mandatory = $true)][string]$PortalUrl,
  [Parameter(Mandatory = $true)][string]$SmtpServer,
  [Parameter(Mandatory = $true)][string]$To,
  [Parameter(Mandatory = $true)][string]$From,
  [string]$CertThumbprint = '',
  [int]$SmtpPort = 25,
  [switch]$SmtpUseSsl,
  [string]$SmtpCredentialFile = '',
  [string]$StateFile = '',
  [int]$FailuresBeforeAlert = 2,
  [int]$RemindHours = 6,
  [int]$TimeoutSeconds = 15,
  [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
if (-not $StateFile) { $StateFile = Join-Path $PSScriptRoot 'pulse-state.json' }

function Get-Pulse {
  # -> @{ ok = $true/$false; detail = 'text' }. Any failure to get a clean "ok" answer counts as NOT ok.
  $url = $PortalUrl.TrimEnd('/') + '/api/mon/pulse'
  if ($CertThumbprint) {
    # A compiled callback (a PowerShell script block cannot be used here on every PowerShell version). ONLY the certificate with this thumbprint is accepted.
    if (-not ([System.Management.Automation.PSTypeName]'PulsePin').Type) {
      Add-Type -TypeDefinition @'
using System;
using System.Net.Security;
using System.Security.Cryptography.X509Certificates;
public static class PulsePin {
  public static string Thumb;
  public static RemoteCertificateValidationCallback Callback() {
    return delegate (object s, X509Certificate c, X509Chain ch, SslPolicyErrors e) {
      return c != null && new X509Certificate2(c).Thumbprint.Equals(Thumb, StringComparison.OrdinalIgnoreCase);
    };
  }
}
'@
    }
    [PulsePin]::Thumb = $CertThumbprint.Replace(' ', '')
    [System.Net.ServicePointManager]::ServerCertificateValidationCallback = [PulsePin]::Callback()
  }
  try {
    $req = [System.Net.HttpWebRequest]::Create($url)
    $req.Timeout = $TimeoutSeconds * 1000
    $req.UserAgent = 'monitoring-pulse-check'
    $resp = $req.GetResponse()
    $body = (New-Object System.IO.StreamReader($resp.GetResponseStream())).ReadToEnd()
    $resp.Close()
    try { $j = $body | ConvertFrom-Json } catch { return @{ ok = $false; detail = 'The portal answered, but not in the expected format.' } }
    if ($j.ok -eq $true) { return @{ ok = $true; detail = 'Monitoring is alive.' } }
    return @{ ok = $false; detail = 'The portal answered but says monitoring is not working.' }
  } catch [System.Net.WebException] {
    $r = $_.Exception.Response
    if ($r -ne $null) {
      $text = ''
      try { $text = (New-Object System.IO.StreamReader($r.GetResponseStream())).ReadToEnd() } catch { }
      $problems = ''
      try { $problems = (($text | ConvertFrom-Json).problems -join ' ') } catch { }
      if (-not $problems) { $problems = $text.Substring(0, [Math]::Min(200, $text.Length)) }
      return @{ ok = $false; detail = "The portal answered HTTP $([int]$r.StatusCode): $problems" }
    }
    return @{ ok = $false; detail = "The portal did not answer: $($_.Exception.Message)" }
  } catch {
    return @{ ok = $false; detail = "The check itself failed: $($_.Exception.Message)" }
  }
}

function Send-Alert([string]$Subject, [string]$Text) {
  if ($DryRun) { Write-Host "[DRY RUN] would e-mail $To :: $Subject`n$Text"; return }
  $mail = New-Object System.Net.Mail.MailMessage
  $mail.From = $From
  foreach ($a in ($To -split '[,;]')) { if ($a.Trim()) { $mail.To.Add($a.Trim()) } }
  $mail.Subject = $Subject
  $mail.Body = $Text
  $smtp = New-Object System.Net.Mail.SmtpClient($SmtpServer, $SmtpPort)
  $smtp.EnableSsl = [bool]$SmtpUseSsl
  $smtp.Timeout = 20000
  if ($SmtpCredentialFile) { $smtp.Credentials = Import-Clixml -Path $SmtpCredentialFile }
  $smtp.Send($mail)
}

$state = @{ failures = 0; alerted_at = $null; bad_since = $null }
if (Test-Path $StateFile) { try { $s = Get-Content $StateFile -Raw | ConvertFrom-Json; $state = @{ failures = [int]$s.failures; alerted_at = $s.alerted_at; bad_since = $s.bad_since } } catch { } }

$r = Get-Pulse
$now = Get-Date
if ($r.ok) {
  if ($state.alerted_at) {
    Send-Alert "[RECOVERED] Monitoring portal is working again" "The portal answered normally at $($now.ToString('yyyy-MM-dd HH:mm')). It had been failing since $($state.bad_since).`nPortal: $PortalUrl"
  }
  $state = @{ failures = 0; alerted_at = $null; bad_since = $null }
  Write-Host "OK  $($r.detail)"
} else {
  $state.failures = [int]$state.failures + 1
  if (-not $state.bad_since) { $state.bad_since = $now.ToString('yyyy-MM-dd HH:mm') }
  Write-Host "BAD ($($state.failures) in a row)  $($r.detail)"
  $due = $false
  if ($state.failures -ge $FailuresBeforeAlert) {
    if (-not $state.alerted_at) { $due = $true }
    elseif (($now - [datetime]$state.alerted_at).TotalHours -ge $RemindHours) { $due = $true }
  }
  if ($due) {
    Send-Alert "[ALERT] The monitoring portal has gone silent" "$($r.detail)`n`nFailing since $($state.bad_since) ($($state.failures) checks in a row).`nPortal: $PortalUrl`n`nWhile this is true, NO monitoring alert can reach you. Check the portal VM, its host server and the database server first.`n(Sent by Check-MonitoringPulse.ps1 from $env:COMPUTERNAME, which is deliberately not the portal's own machine.)"
    $state.alerted_at = $now.ToString('o')
  }
}
($state | ConvertTo-Json) | Set-Content -Path $StateFile -Encoding UTF8
if (-not $r.ok) { exit 2 }
