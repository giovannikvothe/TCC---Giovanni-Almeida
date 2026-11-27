function Start-RadiusKeepAlive([string]$Distribution) {
    if ($Distribution -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') { throw 'Distribuicao invalida.' }
    $path = & wsl.exe -d $Distribution -u root -- wslpath -a -u (Join-Path $PSScriptRoot 'keep-radius-alive.sh')
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel iniciar a sessao persistente WSL.' }
    $linuxPath = ($path -join '').Trim()
    if ($linuxPath.Contains('"')) { throw 'Caminho do projeto contem aspas nao suportadas.' }
    Start-Process -FilePath wsl.exe -ArgumentList @('-d', $Distribution, '-u', 'root', '--', 'sh', ('"' + $linuxPath + '"')) -WindowStyle Hidden | Out-Null
}
