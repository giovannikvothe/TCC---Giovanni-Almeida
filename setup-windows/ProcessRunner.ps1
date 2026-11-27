# Keep a live process handle and drain both streams concurrently. Start-Process
# redirection can lose the exit status of short-lived processes on Windows PS 5.1.
function Start-CapturedCommand([string]$Body) {
    $prefix = @'
$env:WSL_UTF8 = '1'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
'@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prefix + "`r`n" + $Body))
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = Join-Path $PSHOME 'powershell.exe'
    $info.Arguments = '-NoProfile -NonInteractive -OutputFormat Text -EncodedCommand ' + $encoded
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $info.StandardErrorEncoding = New-Object System.Text.UTF8Encoding($false)
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $info
    try {
        [void]$process.Start()
        return @{
            Process = $process
            OutTask = $process.StandardOutput.ReadToEndAsync()
            ErrTask = $process.StandardError.ReadToEndAsync()
        }
    } catch { $process.Dispose(); throw }
}

function Complete-CapturedCommand($Operation) {
    $Operation.Process.WaitForExit()
    try {
        return @{
            ExitCode = $Operation.Process.ExitCode
            Stdout = $Operation.OutTask.GetAwaiter().GetResult()
            Stderr = $Operation.ErrTask.GetAwaiter().GetResult()
        }
    } finally { $Operation.Process.Dispose() }
}
