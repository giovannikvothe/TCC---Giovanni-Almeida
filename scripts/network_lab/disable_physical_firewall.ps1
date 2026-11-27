$ErrorActionPreference = 'Stop'
# Reverts only the temporary firewall rule created for this physical test.
$rule = Get-NetFirewallHyperVRule -Name 'TCC-RADIUS-AP-20261121' -ErrorAction SilentlyContinue
if ($rule) { $rule | Remove-NetFirewallHyperVRule }
