function Get-NetworkGatewayCandidates {
    $adapters = @(Get-NetAdapter -ErrorAction Stop | Where-Object {
        $_.Status -eq 'Up' -and $_.HardwareInterface -eq $true -and -not $_.Virtual -and
        ($_.InterfaceType -in @(6, 71) -or $_.NdisPhysicalMedium -in @(1, 9, 14))
    })
    foreach ($adapter in $adapters) {
        $configuration = Get-NetIPConfiguration -InterfaceIndex $adapter.ifIndex -ErrorAction Stop
        foreach ($gateway in @($configuration.IPv4DefaultGateway)) {
            if (-not $gateway.NextHop) { continue }
            $address = $null
            if ([Net.IPAddress]::TryParse($gateway.NextHop, [ref]$address) -and
                $address.AddressFamily -eq 'InterNetwork' -and
                -not [Net.IPAddress]::IsLoopback($address) -and $gateway.NextHop -ne '0.0.0.0') {
                $kind = if ($adapter.InterfaceType -eq 71 -or $adapter.NdisPhysicalMedium -in @(1, 9)) { 'Wi-Fi' } else { 'Ethernet' }
                [pscustomobject]@{ Interface = $adapter.Name; Type = $kind; Gateway = $gateway.NextHop }
            }
        }
    }
}
