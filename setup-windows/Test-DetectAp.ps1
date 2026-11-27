$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'DetectAp.ps1')
$script:adapters = @()
$script:gateway = '192.168.0.1'
function Get-NetAdapter { $script:adapters }
function Get-NetIPConfiguration { param($InterfaceIndex) [pscustomobject]@{ IPv4DefaultGateway = @([pscustomobject]@{ NextHop = $script:gateway }) } }
if (@(Get-NetworkGatewayCandidates).Count -ne 0) { throw 'Detectou Wi-Fi inexistente.' }
$script:adapters = @([pscustomobject]@{ Status='Up'; HardwareInterface=$true; Virtual=$false; InterfaceType=6; NdisPhysicalMedium=14; ifIndex=1; Name='Ethernet' })
if (@(Get-NetworkGatewayCandidates).Count -ne 1) { throw 'Ethernet nao identificado.' }
$script:adapters += [pscustomobject]@{ Status='Up'; HardwareInterface=$true; Virtual=$false; InterfaceType=71; NdisPhysicalMedium=9; ifIndex=2; Name='Wi-Fi' }
$result = @(Get-NetworkGatewayCandidates)
if ($result.Count -ne 2 -or $result[0].Gateway -ne '192.168.0.1') { throw 'Gateway nao identificado.' }
$script:gateway = ''
if (@(Get-NetworkGatewayCandidates).Count -ne 0) { throw 'Aceitou gateway ausente.' }
$script:gateway = '192.168.0.1'
$script:adapters += [pscustomobject]@{ Status='Up'; HardwareInterface=$true; Virtual=$false; InterfaceType=71; NdisPhysicalMedium=9; ifIndex=3; Name='Wi-Fi 2' }
if (@(Get-NetworkGatewayCandidates).Count -ne 3) { throw 'Omitiu segunda interface.' }
Write-Output 'OK: sem rede, Ethernet, Wi-Fi, gateway ausente e multiplas interfaces.'
