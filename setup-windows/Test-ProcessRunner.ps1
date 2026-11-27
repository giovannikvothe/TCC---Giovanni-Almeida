$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ProcessRunner.ps1')
foreach ($code in @(0, 7)) {
    $operation = Start-CapturedCommand ("[Console]::WriteLine('inicio'); [Console]::Error.WriteLine('diagnostico'); [Console]::WriteLine('fim'); exit " + $code)
    $result = Complete-CapturedCommand $operation
    if ($result.ExitCode -ne $code) { throw "ExitCode incorreto: $($result.ExitCode)" }
    if ($result.Stdout -notmatch 'inicio\s+fim' -or $result.Stderr -notmatch 'diagnostico') { throw 'Saida incompleta.' }
}
$operation = Start-CapturedCommand '[Console]::WriteLine([char]0x00e7); exit 0'
$result = Complete-CapturedCommand $operation
if ($result.Stdout.Trim() -ne [string][char]0x00e7 -or $result.Stdout.Contains([string][char]0)) { throw 'UTF-8 incorreto.' }
$operation = Start-CapturedCommand '1..10000 | ForEach-Object { [Console]::WriteLine("saida $_"); [Console]::Error.WriteLine("erro $_") }; exit 0'
$result = Complete-CapturedCommand $operation
if ($result.Stdout -notmatch 'saida 10000' -or $result.Stderr -notmatch 'erro 10000') { throw 'Streams truncados.' }
Write-Output 'OK: sucesso, falha, UTF-8 e streams simultaneos.'
