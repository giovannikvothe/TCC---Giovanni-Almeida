$ErrorActionPreference = 'Stop'
$rule = 'TCC-RADIUS-AP-20261121'
$log = 'C:\Users\Giova\OneDrive\Documents\TCC Final\tccproj\tcccc\docs\evidencias\2026-11-21\physical\firewall-result.json'
try {
 if (Get-NetFirewallHyperVRule -Name $rule -ErrorAction SilentlyContinue) { throw 'Rule already exists; refusing to replace.' }
 New-NetFirewallHyperVRule -Name $rule -DisplayName 'TCC temporary RADIUS from modem only' -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol UDP -LocalPorts 1812 -RemoteAddresses 192.168.0.1 -Action Allow | Out-Null
 @{success=$true;rule=$rule;remote='192.168.0.1';protocol='UDP';localPort=1812;utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $log
} catch { @{success=$false;error=$_.Exception.Message} | ConvertTo-Json | Set-Content -LiteralPath $log }
