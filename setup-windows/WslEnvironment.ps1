function ConvertFrom-WslInventory([string[]]$Lines) {
    foreach ($line in $Lines) {
        $clean = $line.Replace([string][char]0, '')
        if ($clean -match '^\s*\*?\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s+(.+?)\s+([12])\s*$') {
            [pscustomobject]@{ Name = $Matches[1]; State = $Matches[2]; Version = [int]$Matches[3] }
        }
    }
}

function Get-WslDistributions {
    $lines = & wsl.exe --list --verbose 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel consultar WSL. Use Instalar / ajustar WSL e verifique se o Windows solicita reinicializacao.' }
    @(ConvertFrom-WslInventory @($lines | ForEach-Object { "$_" }))
}

function Ensure-Wsl2([string]$Distribution, [switch]$AllowConversion) {
    $found = @(Get-WslDistributions | Where-Object Name -eq $Distribution)
    if ($found.Count -ne 1) { throw "Distribuicao $Distribution ausente. Instale Debian ou selecione o nome correto." }
    if ($found[0].Version -eq 1) {
        if (-not $AllowConversion) { throw "$Distribution usa WSL 1. Use Instalar / ajustar WSL ou Instalar componentes para converter automaticamente para WSL 2." }
        Write-Output "Convertendo $Distribution de WSL 1 para WSL 2. Aguarde; a conversao pode demorar."
        & wsl.exe --set-version $Distribution 2
        if ($LASTEXITCODE -ne 0) { throw 'Conversao falhou. Confira virtualizacao e requisitos do WSL 2 na mensagem acima. A instalacao foi interrompida.' }
        $verified = @(Get-WslDistributions | Where-Object Name -eq $Distribution)
        if ($verified.Count -ne 1 -or $verified[0].Version -ne 2) { throw 'WSL 2 nao confirmado depois da conversao.' }
    }
    Write-Output "$Distribution confirmado no WSL 2."
}
