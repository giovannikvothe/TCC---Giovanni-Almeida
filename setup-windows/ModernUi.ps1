# Presentation only: reuse the existing action handlers and controls.
$form.Text = 'Wi-Fi Token | Central do laboratorio'
$form.Size = New-Object Drawing.Size(1120, 920)
$form.MinimumSize = New-Object Drawing.Size(940, 780)
$form.BackColor = [Drawing.ColorTranslator]::FromHtml('#F2F5FA')
$form.ForeColor = [Drawing.ColorTranslator]::FromHtml('#182B49')
$layout.Padding = New-Object Windows.Forms.Padding(20)
$layout.RowCount = 5
$layout.RowStyles.Clear()
foreach ($height in @(65, 92, 55)) { [void]$layout.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute', $height))) }
[void]$layout.RowStyles.Add((New-Object Windows.Forms.RowStyle('Percent', 58)))
[void]$layout.RowStyles.Add((New-Object Windows.Forms.RowStyle('Percent', 42)))
$layout.SetRow($settings, 2)
$layout.SetRow($steps, 3)
$layout.SetRow($output, 4)
$heading.Text = "Wi-Fi Token    /    Central do laboratorio`r`nPrepare o ambiente, acompanhe o servidor e conecte seu dispositivo."
$heading.Font = New-Object Drawing.Font('Segoe UI', 12)
$heading.Padding = New-Object Windows.Forms.Padding(0, 4, 0, 0)
$script:health = New-Object Windows.Forms.Label
$health.Dock = 'Fill'; $health.Padding = New-Object Windows.Forms.Padding(18, 12, 12, 8)
$health.Font = New-Object Drawing.Font('Segoe UI', 11)
$health.Margin = New-Object Windows.Forms.Padding(0, 4, 0, 10)
$layout.Controls.Add($health, 0, 1)
function Set-Health([string]$Kind, [string]$Title, [string]$Detail) {
    $colors = @{ pending = @('#FFF2D8','#79520C'); ready = @('#DCF5E8','#165C3B'); busy = @('#E0ECFF','#204F91'); error = @('#FDE4E5','#8B2734') }
    $palette = $colors[$Kind]
    $health.BackColor = [Drawing.ColorTranslator]::FromHtml($palette[0])
    $health.ForeColor = [Drawing.ColorTranslator]::FromHtml($palette[1])
    $health.Text = $Title + "`r`n" + $Detail
}
Set-Health pending 'ESTADO AINDA NAO VERIFICADO' 'Aguarde a consulta automatica. O console abaixo mantem os detalhes de cada operacao.'
$settings.Padding = New-Object Windows.Forms.Padding(0, 8, 0, 0)
$distro.Width = 140; $ap.Width = 155
$tabs = New-Object Windows.Forms.TabControl
$tabs.Dock = 'Fill'; $tabs.Font = New-Object Drawing.Font('Segoe UI', 10)
$tabs.Margin = New-Object Windows.Forms.Padding(0, 4, 0, 12)
$groups = @{}
foreach ($title in @('01  Ambiente', '02  Rede e conexao', '03  Operacao e testes')) {
    $page = New-Object Windows.Forms.TabPage
    $page.Text = $title; $page.BackColor = [Drawing.Color]::White; $page.Padding = New-Object Windows.Forms.Padding(10)
    $table = New-Object Windows.Forms.TableLayoutPanel
    $table.Dock = 'Fill'; $table.AutoScroll = $true; $table.ColumnCount = 2
    [void]$table.ColumnStyles.Add((New-Object Windows.Forms.ColumnStyle('Percent', 100)))
    [void]$table.ColumnStyles.Add((New-Object Windows.Forms.ColumnStyle('Absolute', 215)))
    $page.Controls.Add($table); $tabs.TabPages.Add($page); $groups[$title] = $table
}
$oldControls = @($steps.Controls)
foreach ($row in $rows) {
    $button = $oldControls | Where-Object { $_ -is [Windows.Forms.Button] -and $_.Tag -eq $row[2] } | Select-Object -First 1
    $label = $oldControls | Where-Object { $_ -is [Windows.Forms.Label] -and $_.Text -eq $row[0] } | Select-Object -First 1
    $group = if ($row[2] -in @('inventory','install','components','dependencies','check','setup')) { '01  Ambiente' } elseif ($row[2] -in @('physical','network','guide')) { '02  Rede e conexao' } else { '03  Operacao e testes' }
    $table = $groups[$group]
    $index = $table.RowCount; $table.RowCount++
    [void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute', 43)))
    $label.Padding = New-Object Windows.Forms.Padding(8, 0, 8, 0)
    $table.Controls.Add($label, 0, $index); $table.Controls.Add($button, 1, $index)
}
foreach ($table in $groups.Values) {
    $table.RowCount++
    [void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Percent', 100)))
}
$layout.Controls.Remove($steps); $steps.Dispose()
$layout.Controls.Add($tabs, 0, 3)
foreach ($button in $script:buttons) {
    $button.FlatStyle = 'Flat'; $button.FlatAppearance.BorderSize = 0
    $button.BackColor = [Drawing.ColorTranslator]::FromHtml('#EAF0F9')
    $button.ForeColor = [Drawing.ColorTranslator]::FromHtml('#244B7D')
    $button.Cursor = [Windows.Forms.Cursors]::Hand
    $button.Margin = New-Object Windows.Forms.Padding(5)
    if ($button.Tag -in @('start','network')) {
        $button.BackColor = [Drawing.ColorTranslator]::FromHtml('#2463C6'); $button.ForeColor = [Drawing.Color]::White
    }
}
$output.BackColor = [Drawing.ColorTranslator]::FromHtml('#122035')
$output.ForeColor = [Drawing.ColorTranslator]::FromHtml('#DDE8F7')
$output.BorderStyle = 'None'; $output.Margin = New-Object Windows.Forms.Padding(0, 12, 0, 0)
$output.WordWrap = $true; $output.ScrollBars = 'Vertical'
$output.AccessibleName = 'Console de operacoes'
$script:healthJob = $null
$script:lastHealth = [DateTime]::MinValue
function Update-Health {
    if ($script:job) { return }
    if ($script:healthJob) {
        if (-not $script:healthJob.Process.HasExited) { return }
        try {
            $result = Complete-CapturedCommand $script:healthJob
            if ($result.ExitCode -ne 0) { throw 'Nao foi possivel consultar o Debian. Verifique o Windows e a distribuicao selecionada.' }
            $report = ConvertFrom-Json $result.Stdout
            if ($distro.Text.Trim() -ne $script:healthDistribution) { throw 'Distribuicao alterada durante a consulta. Aguarde uma nova verificacao.' }
            $savedPath = Join-Path $env:LOCALAPPDATA ('WiFiTokenAssistant\' + $script:healthDistribution + '\network-state.json')
            $networkReady = $false
            if (Test-Path -LiteralPath $savedPath) {
                $saved = Get-Content -LiteralPath $savedPath -Raw | ConvertFrom-Json
                $currentIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | ForEach-Object IPAddress)
                $networkReady = $saved.ready -and $saved.ap -eq $report.ap -and $saved.server -in $currentIps -and
                    (-not $ap.Text.Trim() -or $ap.Text.Trim() -eq $report.ap)
                if ($networkReady) {
                    $ruleName = 'WiFiToken-Assistant-' + $script:healthDistribution + '-' + $report.ap.Replace('.','-')
                    $windowsRule = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
                    $hyperVRule = Get-NetFirewallHyperVRule -Name $ruleName -ErrorAction SilentlyContinue
                    $networkReady = $windowsRule.Enabled -eq 'True' -and $windowsRule.Action -eq 'Allow' -and $hyperVRule.Action -eq 'Allow'
                }
            }
            if ($report.local_ready -and $networkReady) {
                Set-Health ready 'SERVIDOR PRONTO PARA UMA TENTATIVA' 'Se roteador e Android seguem o guia, pode conectar. A chave RADIUS e o token ainda serao validados na tentativa.'
            } elseif ($report.issues.Count) {
                Set-Health pending 'AJUSTES NECESSARIOS ANTES DE CONECTAR' ($report.issues -join ' | ')
            } else {
                Set-Health pending 'SERVIDOR ATIVO / REDE A CONFERIR' 'Execute Preparar conexao e siga o guia do roteador e Android.'
            }
        } catch { Set-Health error 'NAO FOI POSSIVEL CONFIRMAR O ESTADO' $_.Exception.Message }
        $script:healthJob = $null; $script:lastHealth = Get-Date
        return
    }
    if (((Get-Date) - $script:lastHealth).TotalSeconds -lt 20) { return }
    $distribution = $distro.Text.Trim()
    if ($distribution -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') { return }
    $script:healthDistribution = $distribution
    $encodedPath = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script:backend))
    $body = @'
$path = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('PATH64'))
$linux = & wsl.exe -d 'DISTRO' -u root -- wslpath -a -u $path
if ($LASTEXITCODE -ne 0) { exit 1 }
& wsl.exe -d 'DISTRO' -u root -- python3 $linux.Trim() readiness
exit $LASTEXITCODE
'@
    $script:healthJob = Start-CapturedCommand ($body.Replace('PATH64', $encodedPath).Replace('DISTRO', $distribution))
}
$distro.Add_TextChanged({ $script:lastHealth = [DateTime]::MinValue; Set-Health pending 'DISTRIBUICAO ALTERADA' 'Aguarde a verificacao do ambiente selecionado.' })
$ap.Add_TextChanged({ $script:lastHealth = [DateTime]::MinValue; Set-Health pending 'ENDERECO DO AP ALTERADO' 'Aguarde a verificacao e confira se corresponde ao roteador preparado.' })
