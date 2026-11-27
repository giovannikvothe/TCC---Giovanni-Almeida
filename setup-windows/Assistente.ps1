param([switch]$CheckOnly, [string]$PreviewPath, [ValidateSet('inventory','components','status','check','detect-ap')][string]$SmokeAction)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$script:backend = Join-Path $PSScriptRoot 'backend.py'
$script:job = $null
$script:buttons = @()
. (Join-Path $PSScriptRoot 'ProcessRunner.ps1')
. (Join-Path $PSScriptRoot 'KeepAlive.ps1')
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Wi-Fi Token | Instalacao e operacao'
$form.Size = New-Object System.Drawing.Size(1000, 800)
$form.MinimumSize = New-Object System.Drawing.Size(850, 650)
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)
$layout = New-Object System.Windows.Forms.TableLayoutPanel
$layout.Dock = 'Fill'; $layout.ColumnCount = 1; $layout.RowCount = 4
$layout.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Absolute', 80))) | Out-Null
$layout.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Absolute', 55))) | Out-Null
$layout.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Absolute', 450))) | Out-Null
$layout.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Percent', 100))) | Out-Null
$form.Controls.Add($layout)
$heading = New-Object System.Windows.Forms.Label
$heading.Text = "Assistente do servidor Wi-Fi Token`r`nUse uma distribuicao Debian dedicada ao laboratorio. O painel nao configura automaticamente o roteador ou o Android."
$heading.Dock = 'Fill'; $heading.Padding = New-Object System.Windows.Forms.Padding(12)
$layout.Controls.Add($heading, 0, 0)
$settings = New-Object System.Windows.Forms.FlowLayoutPanel
$settings.Dock = 'Fill'; $settings.Padding = New-Object System.Windows.Forms.Padding(10)
$layout.Controls.Add($settings, 0, 1)
foreach ($caption in @('Distribuicao WSL:', 'IPv4 do AP:')) {
    $label = New-Object System.Windows.Forms.Label
    $label.Text = $caption; $label.AutoSize = $true; $label.Margin = New-Object System.Windows.Forms.Padding(3, 7, 3, 3)
    $settings.Controls.Add($label)
    $field = New-Object System.Windows.Forms.TextBox
    $field.Width = 180; $settings.Controls.Add($field)
    if ($caption -like 'Distribuicao*') { $script:distro = $field; $field.Text = 'Debian' } else { $script:ap = $field }
}
$detectButton = New-Object System.Windows.Forms.Button
$detectButton.Text = 'Detectar AP'; $detectButton.Width = 120; $detectButton.Height = 28
$detectButton.Add_Click({ try { Start-Action 'detect-ap' } catch { [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Deteccao do AP') } })
$settings.Controls.Add($detectButton)
$script:buttons += $detectButton
$steps = New-Object System.Windows.Forms.TableLayoutPanel
$steps.Dock = 'Fill'; $steps.ColumnCount = 2; $steps.AutoScroll = $true
$steps.ColumnStyles.Add((New-Object System.Windows.Forms.ColumnStyle('Percent', 100))) | Out-Null
$steps.ColumnStyles.Add((New-Object System.Windows.Forms.ColumnStyle('Absolute', 215))) | Out-Null
$layout.Controls.Add($steps, 0, 2)
$script:output = New-Object System.Windows.Forms.TextBox
$output.Multiline = $true; $output.ReadOnly = $true; $output.ScrollBars = 'Both'; $output.WordWrap = $false
$output.Dock = 'Fill'; $output.Font = New-Object System.Drawing.Font('Consolas', 9)
$layout.Controls.Add($output, 0, 3)

function Start-Action([string]$Action) {
    if ($script:job) { return }
    $distribution = $distro.Text.Trim()
    if ($Action -ne 'detect-ap' -and $distribution -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') { throw 'Nome de distribuicao invalido.' }
    $guideDirectory = Join-Path $env:LOCALAPPDATA ('WiFiTokenAssistant\' + $distribution)
    if ($Action -eq 'guide') {
        $guide = Join-Path $guideDirectory 'Continuar.html'
        if (-not (Test-Path -LiteralPath $guide)) { throw 'Execute Preparar conexao primeiro para gerar o guia correspondente ao seu ambiente.' }
        Start-Process -FilePath $guide
        return
    }
    if ($Action -in @('dependencies','setup','tests','physical','install')) {
        $messages = @{
            install = 'Instalar Debian se ausente ou converter Debian de WSL 1 para WSL 2 se necessario? A conversao pode demorar e interromper o uso da distribuicao. O Windows pode pedir reinicializacao; ela nao sera automatica.'
            dependencies = 'Instalar pacotes na distribuicao selecionada? Se estiver no WSL 1, ela sera convertida para WSL 2 primeiro. A conversao pode demorar e interromper seu uso. Pacotes podem iniciar servicos padrao. Use uma distribuicao dedicada.'
            setup = 'Preparar/atualizar o laboratorio? Se necessario, converte a distribuicao para WSL 2, interrompendo seu uso. O script desativa FreeRADIUS padrao, inicia MariaDB e configura wifi_token_lab. Pare antes qualquer FreeRADIUS ativo.'
            physical = 'Preparar uma configuracao para o AP informado? O proximo inicio do servidor usara essa configuracao. Firewall, roteador e Android exigem as etapas do guia.'
            tests = 'Executar testes de laboratorio? Eles interrompem MariaDB e alteram/restauram permissoes e credenciais de teste. Pare o servidor e desconecte clientes antes de continuar.'
        }
        if ([System.Windows.Forms.MessageBox]::Show($messages[$Action], 'Confirmar operacao', 'YesNo', 'Warning') -ne 'Yes') { return }
    }
    if ($Action -eq 'network') {
        $ipValue = $null
        if (-not [Net.IPAddress]::TryParse($ap.Text.Trim(), [ref]$ipValue) -or $ipValue.AddressFamily -ne 'InterNetwork') { throw 'Informe ou detecte o IPv4 do AP.' }
        $networkPath = Join-Path $PSScriptRoot 'NetworkSetup.ps1'
        $networkBody = "& '" + $networkPath.Replace("'", "''") + "' -Distribution '" + $distribution + "' -ApAddress '" + $ipValue.ToString() + "' -OutputDirectory '" + $guideDirectory.Replace("'", "''") + "'"
        $encodedNetwork = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($networkBody))
        $body = @'
try {
    $startedAt = Get-Date
    $task = Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','NETWORK64') -PassThru
    $handle = $task.Handle
    $task.WaitForExit()
    $resultPath = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('STATE64'))
    if (Test-Path -LiteralPath $resultPath) {
        $report = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
        if ([DateTime]$report.time -lt $startedAt.AddSeconds(-2)) { throw 'Nenhum resultado novo foi gerado. Confira o ambiente e tente novamente.' }
        $report.completed | Write-Output
        Write-Output ('Proxima etapa: ' + $report.stage)
        Write-Output $report.message
        Write-Output 'Clique em Abrir guia para continuar a partir desta etapa.'
        if ($report.ready) { exit 0 } else { exit 1 }
    }
    throw 'A preparacao nao gerou um resultado. Tente novamente e aceite a elevacao do Windows.'
} catch { Write-Output $_.Exception.Message; exit 1 }
'@
        $body = $body.Replace('NETWORK64', $encodedNetwork).Replace('STATE64', [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((Join-Path $guideDirectory 'network-state.json'))))
    } elseif ($Action -eq 'detect-ap') {
        $body = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'DetectAp.ps1')) + @'

try {
    $candidates = @(Get-NetworkGatewayCandidates | Sort-Object Interface, Gateway -Unique)
    ConvertTo-Json -InputObject $candidates -Compress
    exit 0
} catch { Write-Output ('Nao foi possivel consultar as conexoes Ethernet/Wi-Fi: ' + $_.Exception.Message); exit 1 }
'@
    } elseif ($Action -eq 'install') {
        if ($distribution -ne 'Debian') { throw 'A instalacao guiada instala Debian. Use Debian neste campo.' }
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($identity)
        if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'Para instalar WSL, abra Iniciar.cmd como administrador e repita esta etapa.'
        }
        $body = @'
try {
    $installed = @(Get-WslDistributions | Where-Object Name -eq 'Debian')
} catch { $installed = @() }
try {
    if (-not $installed.Count) {
        & wsl.exe --install --distribution Debian --no-launch
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    Ensure-Wsl2 'Debian' -AllowConversion
    exit 0
} catch { Write-Output $_.Exception.Message; exit 1 }
'@
    } elseif ($Action -eq 'inventory') {
        $body = @'
try {
    $items = @(Get-WslDistributions)
    $items | Format-Table Name, State, Version -AutoSize
    $selected = @($items | Where-Object Name -eq 'DISTRO')
    if (-not $selected.Count) { Write-Output 'Distribuicao selecionada ausente. Instale Debian ou ajuste o campo Distribuicao WSL.' }
    elseif ($selected[0].Version -eq 1) { Write-Output 'WSL 1 detectado. A preparacao convertera esta distribuicao para WSL 2 automaticamente.' }
    else { Write-Output 'WSL 2 detectado. Nenhuma conversao necessaria; prossiga com Verificar configuracao se o projeto ja estiver instalado.' }
    exit 0
} catch { Write-Output $_.Exception.Message; exit 1 }
'@
        $body = $body.Replace('DISTRO', $distribution)
    } else {
        # Values are encoded, never interpolated into a Linux shell command.
        $actionPath = $script:backend
        if ($Action -eq 'components') { $actionPath = Join-Path $PSScriptRoot 'check-components.sh' }
        $encodedPath = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($actionPath))
        $apValue = $ap.Text.Trim()
        if ($Action -eq 'physical') {
            $ipValue = $null
            if (-not [Net.IPAddress]::TryParse($apValue, [ref]$ipValue) -or $ipValue.AddressFamily -ne 'InterNetwork') { throw 'Informe um IPv4 valido para o AP.' }
        } else { $apValue = '' }
        $body = @'
$ErrorActionPreference = 'Stop'
try {
    if ('ACTION' -in @('dependencies','setup')) { Ensure-Wsl2 'DISTRO' -AllowConversion }
    elseif ('ACTION' -eq 'components') {
        $found = @(Get-WslDistributions | Where-Object Name -eq 'DISTRO')
        if ($found.Count -ne 1) { throw 'Distribuicao ausente. Instale Debian ou ajuste o nome selecionado.' }
        Write-Output ('Distribuicao: DISTRO | WSL ' + $found[0].Version)
        if ($found[0].Version -eq 1) { Write-Output 'WSL 1 detectado. A instalacao exigira conversao para WSL 2.' }
    } else { Ensure-Wsl2 'DISTRO' }
    $source = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('PATH64'))
    $linuxPath = & wsl.exe -d 'DISTRO' -u root -- wslpath -a -u $source
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel localizar o projeto no WSL.' }
    if ('ACTION' -eq 'components') {
        & wsl.exe -d 'DISTRO' -u root -- sh $linuxPath.Trim()
        exit $LASTEXITCODE
    }
    $arguments = @('-d', 'DISTRO', '-u', 'root', '--', 'python3', '-u', $linuxPath.Trim(), 'ACTION')
    if ('APVALUE') { $arguments += @('--ap-ip', 'APVALUE') }
    & wsl.exe @arguments
    exit $LASTEXITCODE
} catch { Write-Output $_.Exception.Message; exit 1 }
'@
        $body = $body.Replace('PATH64', $encodedPath).Replace('DISTRO', $distribution).Replace('ACTION', $Action).Replace('APVALUE', $apValue)
    }
    $body = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'WslEnvironment.ps1')) + "`r`n" + $body
    $script:job = Start-CapturedCommand $body
    $script:job.Action = $Action
    Set-Health busy 'OPERACAO EM ANDAMENTO' 'Aguarde a conclusao. O resultado detalhado aparecera no console.'
    $output.Text = "Executando: $Action...`r`n"
    foreach ($button in $script:buttons) { $button.Enabled = $false }
    $distro.Enabled = $false; $ap.Enabled = $false
}

$rows = @(
    @('1. Identificar WSL e distribuicoes instaladas', 'Verificar Windows', 'inventory'),
    @('1. Instalar Debian ou ajustar sua versao para WSL 2', 'Instalar / ajustar WSL', 'install'),
    @('2. Conferir pacotes, versoes, servicos e ambiente Python', 'Verificar componentes', 'components'),
    @('2. Instalar MariaDB, FreeRADIUS, Python e ferramentas', 'Instalar componentes', 'dependencies'),
    @('3. Conferir configuracao, certificado, banco e indice anti-replay', 'Verificar configuracao', 'check'),
    @('3. Preparar banco, validador e certificados de laboratorio', 'Configurar projeto', 'setup'),
    @('4. Preparar RADIUS para o IPv4 do AP informado', 'Preparar Wi-Fi fisico', 'physical'),
    @('5. Preparar firewall, exportar CA e iniciar RADIUS (administrador)', 'Preparar conexao', 'network'),
    @('5. Continuar da etapa que precisa de intervencao', 'Abrir guia', 'guide'),
    @('5. Iniciar o servidor do projeto', 'Iniciar servidor', 'start'),
    @('Operacao: parar somente o RADIUS iniciado pelo painel', 'Parar servidor', 'stop'),
    @('Operacao: consultar servicos e configuracoes existentes', 'Verificar estado', 'status'),
    @('Laboratorio: testes integrados com interrupcao de servicos', 'Executar testes', 'tests')
)
foreach ($row in $rows) {
    $label = New-Object System.Windows.Forms.Label
    $label.Text = $row[0]; $label.Dock = 'Fill'; $label.TextAlign = 'MiddleLeft'
    $label.Padding = New-Object System.Windows.Forms.Padding(10, 0, 0, 0)
    $button = New-Object System.Windows.Forms.Button
    $button.Text = $row[1]; $button.Tag = $row[2]; $button.Dock = 'Fill'
    $button.Add_Click({ try { Start-Action $this.Tag } catch { [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Nao foi possivel executar') } })
    $index = $steps.RowCount; $steps.RowCount++
    $steps.RowStyles.Add((New-Object System.Windows.Forms.RowStyle('Absolute', 33))) | Out-Null
    $steps.Controls.Add($label, 0, $index); $steps.Controls.Add($button, 1, $index)
    $script:buttons += $button
}
. (Join-Path $PSScriptRoot 'ModernUi.ps1')
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 500
function Update-Operation {
    if (-not $script:job) { return }
    $current = $script:job
    $text = "Executando: $($current.Action)...`r`n"
    $text += 'Aguarde. O resultado completo sera exibido ao terminar.'
    $output.Text = $text
    if ($current.Process.HasExited) {
        $result = Complete-CapturedCommand $current
        $code = $result.ExitCode
        $script:lastExitCode = $code
        $displayText = $result.Stdout + $result.Stderr
        if ($current.Action -eq 'start' -and $code -eq 0) {
            try {
                Start-RadiusKeepAlive $distro.Text.Trim()
                $displayText += "`r`nSessao WSL mantida enquanto o servidor estiver ativo. Parar servidor encerra essa sessao.`r`n"
            } catch {
                $code = 1
                $script:lastExitCode = 1
                $displayText += "`r`nFalha ao manter WSL ativo: $($_.Exception.Message)`r`n"
            }
        }
        if ($current.Action -eq 'detect-ap' -and $code -eq 0) {
            $parsedCandidates = ConvertFrom-Json -InputObject $result.Stdout
            $candidates = @($parsedCandidates | Where-Object { $_ -and $_.Gateway })
            if ($candidates.Count -eq 0) {
                $displayText = 'Nenhuma conexao Ethernet ou Wi-Fi ativa com gateway IPv4 encontrada. Conecte o Windows ao roteador por cabo ou Wi-Fi, ou preencha o IP manualmente. O campo foi preservado.'
            } else {
                $displayText = "Gateways encontrados (sugestoes, nao identificacao confirmada do AP):`r`n"
                foreach ($candidate in $candidates) { $displayText += "$($candidate.Interface) [$($candidate.Type)]: $($candidate.Gateway)`r`n" }
                if ($candidates.Count -eq 1) {
                    $candidate = $candidates[0]
                    $question = "Gateway da conexao $($candidate.Interface): $($candidate.Gateway).`r`nEm redes domesticas, normalmente e o roteador/AP. Em outras redes, pode ser outro equipamento.`r`nUsar este endereco no campo IPv4 do AP?"
                    if (-not $SmokeAction -and [System.Windows.Forms.MessageBox]::Show($question, 'Sugestao de endereco do AP', 'YesNo', 'Question') -eq 'Yes') {
                        $ap.Text = $candidate.Gateway
                        $displayText += 'Endereco preenchido. Confirme se corresponde ao AP do laboratorio.'
                    } else { $displayText += 'Campo preservado; voce pode preencher o endereco manualmente.' }
                } else {
                    $displayText += 'Ha mais de uma possibilidade. Confira a interface do laboratorio e preencha seu gateway no campo IPv4 do AP. Nenhum endereco foi escolhido automaticamente.'
                }
            }
        }
        $displayText = $displayText -replace '\r\n|\r|\n', "`r`n"
        $output.Text = "Operacao: $($current.Action)`r`n" + $displayText
        $output.AppendText("`r`n" + $(if ($code -eq 0) { 'Concluido.' } elseif ($code -eq 3010) { 'Reinicializacao necessaria. Salve seu trabalho e reinicie o Windows.' } else { "Falha (codigo $code). Confira a mensagem acima." }))
        $script:job = $null
        $script:lastHealth = [DateTime]::MinValue
        if ($code -eq 0) { Set-Health busy 'OPERACAO CONCLUIDA / CONFERINDO ESTADO' 'Aguarde a verificacao do servidor antes de tentar conectar.' }
        else { Set-Health error 'ESTA ETAPA PRECISA DE ATENCAO' 'Confira o motivo no console abaixo. A operacao nao foi concluida com sucesso.' }
        foreach ($button in $script:buttons) { $button.Enabled = $true }
        $distro.Enabled = $true; $ap.Enabled = $true
    }
}
$timer.Add_Tick({ Update-Operation; Update-Health })
$form.Add_FormClosing({ if ($script:job) { $_.Cancel = $true; [System.Windows.Forms.MessageBox]::Show('Aguarde a operacao terminar antes de fechar.', 'Operacao em andamento') } })
if ($PreviewPath) {
    $output.Text = 'CONSOLE DE OPERACOES' + "`r`n" + 'Os detalhes de cada verificacao e comando aparecem aqui.'
    Update-Health
    while ($script:healthJob) { Update-Health; Start-Sleep -Milliseconds 100 }
    $form.Show(); [Windows.Forms.Application]::DoEvents()
    $bitmap = New-Object Drawing.Bitmap($form.Width, $form.Height)
    $form.DrawToBitmap($bitmap, (New-Object Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
    $bitmap.Save($PreviewPath); $bitmap.Dispose()
    $form.Close(); $form.Dispose(); $timer.Dispose(); exit 0
}
if ($CheckOnly) { $form.Dispose(); $timer.Dispose(); Write-Output 'Interface construida com sucesso.'; exit 0 }
if ($SmokeAction) {
    Start-Action $SmokeAction
    while ($script:job) { Update-Operation; Start-Sleep -Milliseconds 100 }
    Write-Output $output.Text
    $form.Dispose(); $timer.Dispose()
    exit $script:lastExitCode
}
$output.Text = "Comece em Verificar Windows. Leia o LEIA-ME.md para configurar a rede fisica.`r`nNenhuma instalacao e executada ao abrir este painel."
$timer.Start()
[System.Windows.Forms.Application]::Run($form)
$timer.Dispose()
