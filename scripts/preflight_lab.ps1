param(
    [Parameter(Mandatory = $true)][string]$OutputFile
)
# Read-only inventory; never changes firewall, modem, device or WSL configuration.
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $OutputFile) { throw 'Output exists; choose a new evidence path.' }
$destination = [IO.Path]::GetFullPath($OutputFile)
New-Item -ItemType Directory -Force (Split-Path $destination -Parent) | Out-Null
$report = [ordered]@{
    recordedUtc = [DateTime]::UtcNow.ToString('o')
    hypervisorPresent = (Get-CimInstance Win32_ComputerSystem).HypervisorPresent
    virtualizationFirmwareEnabled = @((Get-CimInstance Win32_Processor).VirtualizationFirmwareEnabled)
    lastBoot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
    ethernetIPv4 = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object InterfaceAlias -EQ 'Ethernet' | Select-Object IPAddress,PrefixLength)
    defaultGateway = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Select-Object NextHop,InterfaceAlias)
}
$config = Join-Path $env:USERPROFILE '.wslconfig'
$report.wslConfigExists = Test-Path -LiteralPath $config
$report.configuredNetworkingMode = 'not explicitly configured'
if ($report.wslConfigExists) {
    $match = Select-String -LiteralPath $config -Pattern '^\s*networkingMode\s*=\s*(\w+)'
    if ($match) { $report.configuredNetworkingMode = $match.Matches[0].Groups[1].Value }
}
$adb = Join-Path $env:LOCALAPPDATA 'TCC-Tools\platform-tools\adb.exe'
$report.adbAvailable = Test-Path -LiteralPath $adb
if ($report.adbAvailable) {
    # Export only states, not USB serials or device names.
    $report.adbDeviceStates = @(& $adb devices | Select-Object -Skip 1 | Where-Object { $_ -match '\S+\s+(device|unauthorized|offline)' } | ForEach-Object { $Matches[1] })
}
$report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $destination -Encoding utf8
Write-Output "Read-only inventory saved to $destination"
