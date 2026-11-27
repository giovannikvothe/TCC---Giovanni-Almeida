$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'WslEnvironment.ps1')
$items = @(ConvertFrom-WslInventory @(' NAME STATE VERSION', '* Debian Running 2', ' Ubuntu Parado 1'))
if ($items.Count -ne 2 -or $items[0].Version -ne 2 -or $items[1].Version -ne 1) { throw 'Falha ao interpretar inventario misto.' }
$script:version = 2
$script:conversions = 0
$script:failConversion = $false
function wsl.exe {
    if ($args[0] -eq '--list') {
        $global:LASTEXITCODE = 0
        "* Debian Stopped $script:version"
    } elseif ($args[0] -eq '--set-version') {
        if ($args[1] -ne 'Debian' -or $args[2] -ne 2) { throw 'Destino incorreto.' }
        $script:conversions++
        if ($script:failConversion) { $global:LASTEXITCODE = 1 }
        else { $script:version = 2; $global:LASTEXITCODE = 0 }
    } else { throw 'Comando inesperado.' }
}
Ensure-Wsl2 Debian -AllowConversion | Out-Null
if ($conversions -ne 0) { throw 'Converteu WSL 2 sem necessidade.' }
$script:version = 1
try { Ensure-Wsl2 Debian | Out-Null; throw 'Aceitou WSL 1 na verificacao.' } catch { if ($_.Exception.Message -notlike '*usa WSL 1*') { throw } }
if ($conversions -ne 0) { throw 'Consulta alterou distribuicao.' }
Ensure-Wsl2 Debian -AllowConversion | Out-Null
if ($conversions -ne 1 -or $version -ne 2) { throw 'Nao converteu WSL 1.' }
$script:version = 1; $script:failConversion = $true
try { Ensure-Wsl2 Debian -AllowConversion | Out-Null; throw 'Ignorou erro de conversao.' } catch { if ($_.Exception.Message -notlike '*Conversao falhou*') { throw } }
try { Ensure-Wsl2 Ausente | Out-Null; throw 'Aceitou distribuicao ausente.' } catch { if ($_.Exception.Message -notlike '*ausente*') { throw } }
Write-Output 'OK: inventario misto, WSL 2, WSL 1, conversao, falha e distribuicao ausente (simulados).'
