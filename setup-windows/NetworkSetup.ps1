param(
    [Parameter(Mandatory=$true)][string]$Distribution,
    [Parameter(Mandatory=$true)][string]$ApAddress,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [switch]$InspectOnly,
    [switch]$RefreshGuide
)
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8 = '1'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$state = [ordered]@{ time = (Get-Date -Format o); distribution = $Distribution; ap = $ApAddress; server = ''; mode = ''; stage = 'Verificar ambiente'; completed = @(); message = ''; ready = $false }
function Invoke-Linux([string[]]$Arguments) {
    $value = & wsl.exe -d $Distribution -u root -- @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Falha na etapa '$($state.stage)'. Confira o ambiente Linux e tente novamente." }
    return ($value -join "`n")
}
function Save-Guide {
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    $state | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputDirectory 'network-state.json') -Encoding UTF8
    $encode = { param($value) [Net.WebUtility]::HtmlEncode([string]$value) }
    $done = ($state.completed | ForEach-Object { '<li>' + (& $encode $_) + '</li>' }) -join ''
    $stage = & $encode $state.stage; $message = & $encode $state.message
    $server = & $encode $state.server; $ap = & $encode $state.ap; $dist = & $encode $Distribution
    $html = @"
<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Continuar configuracao Wi-Fi Token</title>
<style>body{font:17px/1.6 Segoe UI,sans-serif;max-width:850px;margin:40px auto;padding:0 25px;color:#17324d}h1,h2{line-height:1.2}code{background:#eef2f6;padding:3px;overflow-wrap:anywhere}.note{padding:18px;background:#eef6ff;border-left:4px solid #2769c7}table{border-collapse:collapse;width:100%}th,td{text-align:left;border:1px solid #ccd6e0;padding:10px}li{margin:8px 0}summary{cursor:pointer;font-weight:600}</style>
<h1>Continuar configuracao Wi-Fi Token</h1><p>Verificacao: $($state.time). Distribuicao: $dist.</p>
<div class="note"><b>Proxima etapa: $stage</b><p>$message</p></div>
<h2>Etapas ja confirmadas</h2><ul>$done</ul>
"@
    if ($state.ready) {
        $html += @"
<h2>1. Configurar o roteador/AP</h2>
<p>Roteiro baseado no <b>KAON CG3000 / Claro, software 1.00.43</b>, inspecionado no laboratorio em 19/11/2026. Os nomes podem variar em outro firmware. Se o painel for diferente, procure as opcoes equivalentes; nao altere campos que nao reconhece.</p>
<h3>1.1 Entrar na tela correta</h3>
<ol><li>No computador conectado ao roteador, abra <a href="http://$ap">http://$ap</a> ou o endereco administrativo que voce ja utiliza. Entre com a credencial administrativa do equipamento (nao a matricula ou o token do app).</li>
<li>Localize a area de configuracao de <b>Wi-Fi</b> e a opcao <b>Rede Convidados / IoT</b>. Essa e a rede separada usada no laboratorio. Evite modificar <b>Wi-Fi Principal</b>, pois isso afetaria os demais dispositivos.</li>
<li>Abra o formulario para ativar a rede Convidados/IoT. No painel inspecionado, essa rede usa <b>2,4 GHz</b> e o nome e derivado da rede principal, com sufixo <b>IoT</b>. Anote o nome (SSID) exibido: sera a rede selecionada no Android.</li>
<li>No campo de seguranca/encriptacao dessa rede, selecione <b>WPA2-Enterprise</b>. Devem aparecer os campos de servidor, porta e chave RADIUS. Ainda nao clique em Aplicar Ajustes.</li></ol>
<h3>1.2 Preencher o formulario de cima para baixo</h3>
<p>Siga esta sequencia de preenchimento, conforme o formulario do laboratorio:</p>
<table><tr><th>Campo no painel</th><th>Valor a preencher</th><th>O que significa</th></tr>
<tr><td>Ativar REDE CONVIDADOS / IoT</td><td>Ativado</td><td>Habilita a rede separada do laboratorio.</td></tr>
<tr><td>Nome da rede Wi-Fi</td><td>Mantenha e anote o nome exibido com sufixo IoT.</td><td>Selecione esse mesmo nome no Android.</td></tr>
<tr><td>Senha da rede Wi-Fi</td><td>Nao preencher como senha compartilhada ao usar WPA2-Enterprise.</td><td>Nesse modo, cada usuario informa matricula e token no celular. O segredo do servidor vai em Tecla RADIUS, abaixo.</td></tr>
<tr><td>Rede oculta</td><td>Desligado</td><td>Permite localizar o SSID na lista de redes do celular.</td></tr>
<tr><td>AP isolado</td><td>desativado</td><td>Mantem o ajuste mostrado para este laboratorio.</td></tr>
<tr><td>Encriptacao</td><td>WPA2-Enterprise</td><td>Autenticacao pelo servidor do projeto; exibe os campos RADIUS seguintes.</td></tr>
<tr><td>Intervalo Rekey do Grupo WPA</td><td>3600</td><td>Intervalo em segundos usado no laboratorio. Nao e o prazo de validade do token.</td></tr>
<tr><td>Endereco IP do servidor RADIUS</td><td><b>$server</b></td><td>IP do computador que executa o WSL. Nao use $ap neste campo.</td></tr>
<tr><td>Porto do RADIUS</td><td><b>1812</b></td><td>Autenticacao por UDP.</td></tr>
<tr><td>Tecla RADIUS</td><td>Conteudo do arquivo consultado abaixo</td><td>Chave/segredo compartilhado entre roteador e servidor. Nao e o token do usuario.</td></tr>
<tr><td>APLICAR AJUSTES</td><td>Clique depois de preencher e conferir todos os campos.</td><td>Salva a configuracao da rede Convidados/IoT.</td></tr></table>
<h3>1.3 Obter a chave RADIUS</h3>
<ol><li>No Windows, abra o menu Iniciar, procure <b>PowerShell</b> e abra uma janela.</li><li>Copie e execute o comando abaixo. Ele apenas le o segredo ja gerado no WSL.</li></ol>
<code>wsl -d $dist -u root -- cat /opt/wifi-token/staged-assistant/ap-radius-secret.txt</code>
<p>Copie somente a linha com a chave retornada, sem o prompt do PowerShell, aspas ou espacos extras, e cole em <b>Tecla RADIUS</b> (chave RADIUS). O segredo nao foi exportado para este guia.</p>
<h3>1.4 Aplicar e conferir</h3>
<ol><li>Confira: rede <b>Convidados/IoT</b>, WPA2-Enterprise, servidor <b>$server</b>, porta <b>1812</b> e chave preenchida.</li>
<li>Clique em <b>Aplicar Ajustes</b> (ou Salvar, se esse for o nome no seu painel). Aguarde a pagina concluir a operacao.</li>
<li>Reabra a configuracao e confirme que a rede esta habilitada e que servidor, porta e modo de seguranca foram mantidos. A chave pode aparecer mascarada; isso e esperado.</li>
<li>No Android, abra a lista de redes Wi-Fi e confira se o SSID anotado aparece. Por enquanto, isso confirma apenas que a rede esta sendo anunciada; a autenticacao sera testada apos instalar a CA.</li></ol>
<details><summary>Nao encontrei a opcao ou algo ficou diferente</summary>
<ul><li><b>So aparecem WPA2-PSK ou senha comum:</b> confira se esta em Convidados/IoT e procure WPA2-Enterprise. PSK nao utiliza o servidor RADIUS. Na rede principal do firmware inspecionado, a opcao chamada WPA2 tambem exibia RADIUS, mas este roteiro usa a rede separada.</li>
<li><b>Nao aparece Convidados/IoT:</b> confira o modelo e a versao do equipamento; no KAON inspecionado essas informacoes estavam em Status &gt; Software. Se os menus diferirem, registre a tela sem senhas para identificar o caminho correto.</li>
<li><b>A rede nao aparece no celular:</b> confira se foi habilitada e salva, se o nome anotado e o correto e se o aparelho esta ao alcance da rede de 2,4 GHz.</li>
<li><b>A rede aparece, mas nao conecta:</b> conclua a etapa Android abaixo. Depois confira o servidor ativo no assistente, o IP do servidor e a chave RADIUS. Nao desative a verificacao do certificado para contornar falhas.</li></ul></details>
<p>Accounting nao esta configurado: nao preencha um servidor de accounting apenas por haver campos adicionais. Para desfazer o teste, desative somente a rede Convidados/IoT usada no ensaio; nao restaure o roteador para o padrao de fabrica.</p>
<h2>2. Preencher a rede no Android</h2>
<h3>2.1 Antes de abrir o formulario</h3>
<ol><li>Transfira o arquivo <a href="TCC-Lab-CA.crt">TCC-Lab-CA.crt</a>, na mesma pasta deste guia, para o celular e instale como certificado CA para Wi-Fi. O caminho de instalacao varia conforme o Android. Se voce deu o nome <b>tcc lab</b> a esse certificado, esse sera o nome selecionado no formulario.</li>
<li>Escolha um perfil ficticio cadastrado no banco. No app gerador, informe o nome, CPF e nascimento desse mesmo perfil. Para consultar esses dados no PowerShell:</li></ol>
<code>wsl -d $dist -u root -- mariadb wifi_token_lab -e &quot;SELECT matricula, nome, cpf, DATE_FORMAT(data_nascimento, '%d/%m/%Y') AS data_nascimento FROM usuarios ORDER BY matricula;&quot;</code>
<p>Na lista de redes do Android, selecione o SSID Convidados/IoT que voce anotou no roteador. Se a rede ja estiver salva, abra a edicao das suas configuracoes. Expanda as opcoes avancadas quando necessario.</p>
<h3>2.2 Primeira parte da tela</h3>
<p>Preencha de cima para baixo, conforme o formulario Samsung mostrado no laboratorio:</p>
<table><tr><th>Campo</th><th>Valor</th><th>Orientacao</th></tr>
<tr><td>Identidade</td><td>Matricula do perfil escolhido, por exemplo <b>205003010</b></td><td>Use a matricula correspondente aos dados preenchidos no app, sem espacos.</td></tr>
<tr><td>Senha</td><td>Token atual copiado do aplicativo</td><td>Nao use CPF, senha do roteador ou chave RADIUS. Gere/copie perto do momento de conectar.</td></tr>
<tr><td>Certificado de CA</td><td>A CA publica instalada, por exemplo <b>tcc lab</b></td><td>Selecione o certificado exportado pelo assistente, nao apenas outro certificado com nome semelhante. Nao escolha ignorar a validacao da CA.</td></tr>
<tr><td>Dominio</td><td><b>radius.tcc.test</b></td><td>Preencha exatamente assim, sem http://, porta ou IP. Na captura este campo estava vazio; ele precisa ser preenchido.</td></tr>
<tr><td>Reconexao automatica</td><td><b>Desativada para o ensaio</b></td><td>Evita novas tentativas automaticas com uma credencial ja consumida. Nao resolve a limitacao de uso unico.</td></tr></table>
<h3>2.3 Segunda parte da tela</h3>
<table><tr><th>Campo</th><th>Valor</th><th>Orientacao</th></tr>
<tr><td>Metodo EAP</td><td><b>TTLS</b></td><td>Corresponde ao metodo configurado no FreeRADIUS.</td></tr>
<tr><td>Versao minima de TLS</td><td><b>TLS v1.2</b>, se disponivel</td><td>O servidor do laboratorio esta configurado para TLS 1.2. A captura mostra minimo TLS v1.0: isso e um limite minimo, nao a versao necessariamente negociada. Selecione v1.2 quando o menu oferecer.</td></tr>
<tr><td>Status do certificado online</td><td><b>Nao validar</b>, neste laboratorio</td><td>A CA local nao possui servico de status online configurado. Esta opcao e diferente de ignorar a CA: mantenha a CA selecionada e o dominio preenchido acima.</td></tr>
<tr><td>Autenticacao de fase 2</td><td><b>PAP</b></td><td>O token e entregue ao validador dentro do tunel TTLS.</td></tr>
<tr><td>Identidade anonima</td><td>Deixe em branco, se permitido</td><td>A matricula vai no campo Identidade da primeira parte.</td></tr>
<tr><td>Definicoes IP</td><td><b>DHCP</b></td><td>O roteador fornece o endereco IP apos a autenticacao; nao coloque aqui o IP do servidor RADIUS.</td></tr>
<tr><td>Proxy</td><td><b>Nenhum</b></td><td>O laboratorio nao configura proxy.</td></tr>
<tr><td>Rede limitada</td><td><b>Detectar automaticamente</b></td><td>Mantenha o valor mostrado.</td></tr>
<tr><td>Tipo de endereco MAC</td><td><b>MAC aleatorio</b></td><td>Pode manter o valor mostrado; o validador atual nao vincula o token ao MAC do celular.</td></tr>
<tr><td>Enviar nome do aparelho a rede</td><td>Opcional; pode manter o valor atual</td><td>Nao participa da validacao de matricula e token.</td></tr></table>
<h3>2.4 Conferir e conectar</h3>
<p>Confira <b>matricula + token atual + CA correta + radius.tcc.test + TTLS + PAP</b>. Toque em Salvar/Conectar, conforme a tela. A senha deve corresponder ao perfil do app e ainda nao ter sido consumida. Gerar novamente dentro da mesma janela produz o mesmo token; para repetir uma autenticacao apos consumo, aguarde a proxima janela e atualize a senha da rede.</p>
<h2>3. Confirmar o primeiro acesso</h2><p>Conecte o Android ao SSID configurado. Confirme autenticacao, endereco IP e comunicacao com o gateway. O estado local do servidor nao comprova que os pacotes do AP chegam ao WSL.</p>
<p>O token tem uso unico. Uma nova autenticacao com o mesmo token pode ser rejeitada. Se o IP do computador mudar, execute novamente a preparacao e atualize o roteador.</p>
"@
    } else {
        $html += '<h2>Como continuar</h2><p>Resolva a etapa indicada acima e execute novamente <b>Preparar conexao</b>. O assistente verificara novamente os passos e abrira as instrucoes de roteador e Android somente depois de confirmar a preparacao local.</p>'
        if ($state.mode -ne 'mirrored') {
            $html += '<p>Para rede espelhada em Windows 11 compativel, configure <code>networkingMode=mirrored</code> na secao <code>[wsl2]</code> de <code>%USERPROFILE%\.wslconfig</code>. Preserve as demais opcoes. Salve o trabalho nas distribuicoes antes de executar <code>wsl --shutdown</code> e abri-las novamente. Essa alteracao afeta todas as distribuicoes WSL 2; por isso, a parada global nao e executada automaticamente.</p>'
        }
    }
    $html += '<p><a href="https://learn.microsoft.com/windows/wsl/networking">Documentacao Microsoft: rede WSL</a></p></html>'
    [IO.File]::WriteAllText((Join-Path $OutputDirectory 'Continuar.html'), $html, (New-Object Text.UTF8Encoding($false)))
}
if ($RefreshGuide) {
    $saved = Get-Content -LiteralPath (Join-Path $OutputDirectory 'network-state.json') -Raw | ConvertFrom-Json
    if ($saved.distribution -ne $Distribution) { throw 'O resultado salvo pertence a outra distribuicao.' }
    $state = $saved
    Save-Guide
    Write-Output 'Guia atualizado a partir do ultimo resultado, sem executar configuracao de rede.'
    exit 0
}
try {
    if ($Distribution -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$') { throw 'Nome de distribuicao invalido.' }
    $ip = $null
    if (-not [Net.IPAddress]::TryParse($ApAddress, [ref]$ip) -or $ip.AddressFamily -ne 'InterNetwork') { throw 'Informe o IPv4 do AP.' }
    $bytes = $ip.GetAddressBytes()
    if (-not ($bytes[0] -eq 10 -or ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or ($bytes[0] -eq 192 -and $bytes[1] -eq 168))) { throw 'Informe o IPv4 privado do AP do laboratorio.' }
    $state.mode = (Invoke-Linux @('wslinfo','--networking-mode')).Trim()
    if ($state.mode -ne 'mirrored') { $state.stage = 'Ajustar rede WSL'; throw 'Rede espelhada ainda nao esta ativa. Veja abaixo como ativar e reiniciar o WSL preservando seu trabalho.' }
    $state.completed += 'WSL em modo espelhado.'
    $state.stage = 'Identificar endereco do servidor'
    $route = @(Find-NetRoute -RemoteIPAddress $ApAddress -ErrorAction Stop | Where-Object { $_.IPAddress })
    if ($route.Count -ne 1) { throw 'Nao foi possivel determinar um unico endereco local para alcancar o AP.' }
    $adapter = Get-NetAdapter -InterfaceIndex $route[0].InterfaceIndex
    if (-not $adapter.HardwareInterface -or $adapter.Status -ne 'Up') { throw 'A rota ao AP nao usa uma interface fisica ativa. Confira VPN e conexao Ethernet/Wi-Fi.' }
    $state.server = $route[0].IPAddress
    $state.completed += "Endereco do servidor: $($state.server) pela interface $($adapter.Name)."
    $state.stage = 'Conferir preparacao fisica'
    $prepared = Invoke-Linux @('cat','/opt/wifi-token/staged-assistant/preparation.json') | ConvertFrom-Json
    if ($prepared.ap_ipv4 -ne $ApAddress -or -not $prepared.configuration_valid) { throw 'O AP nao corresponde a configuracao preparada. Confira o campo IPv4 e a etapa Preparar Wi-Fi fisico.' }
    $backend = Invoke-Linux @('wslpath','-a','-u',(Join-Path $PSScriptRoot 'backend.py'))
    Invoke-Linux @('python3',$backend.Trim(),'check') | Write-Output
    $state.completed += 'Configuracao fisica, certificado e banco validados.'
    $state.stage = 'Exportar certificado publico'
    $cert = Invoke-Linux @('openssl','x509','-in','/opt/wifi-token/lab/certs/ca.pem','-outform','PEM')
    if ($cert -notmatch '-----BEGIN CERTIFICATE-----') { throw 'Nao foi possivel obter a CA publica.' }
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $OutputDirectory 'TCC-Lab-CA.crt'), $cert + "`n", (New-Object Text.UTF8Encoding($false)))
    $state.completed += 'CA publica exportada; nenhuma chave privada ou segredo exportado.'
    $state.stage = 'Preparar firewall'
    if ($InspectOnly) { throw 'Diagnostico concluido. Execute Preparar conexao para aplicar firewall e iniciar o servidor.' }
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Permissao administrativa necessaria. Aceite a elevacao do Windows ao clicar em Preparar conexao.' }
    if (-not (Get-Command New-NetFirewallHyperVRule -ErrorAction SilentlyContinue)) { throw 'Firewall Hyper-V indisponivel. Atualize Windows/WSL ou configure o acesso UDP 1812 com o administrador da rede.' }
    $name = 'WiFiToken-Assistant-' + $Distribution + '-' + $ApAddress.Replace('.','-')
    if (-not (Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -Name $name -DisplayName $name -Direction Inbound -Action Allow -Protocol UDP -LocalPort 1812 -LocalAddress $state.server -RemoteAddress $ApAddress -Profile Any | Out-Null
    }
    if (-not (Get-NetFirewallHyperVRule -Name $name -ErrorAction SilentlyContinue)) {
        New-NetFirewallHyperVRule -Name $name -DisplayName $name -Direction Inbound -Action Allow -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol UDP -LocalPorts 1812 -RemoteAddresses $ApAddress | Out-Null
    }
    $winRule = Get-NetFirewallRule -Name $name
    $hvRule = Get-NetFirewallHyperVRule -Name $name
    if ($winRule.Enabled -ne 'True' -or $winRule.Action -ne 'Allow' -or $hvRule.Action -ne 'Allow') { throw 'Regra existente nao esta habilitada para permitir o acesso. Confira as regras do assistente.' }
    $addressFilter = $winRule | Get-NetFirewallAddressFilter
    $portFilter = $winRule | Get-NetFirewallPortFilter
    if (($addressFilter.RemoteAddress -join ',') -ne $ApAddress -or ($addressFilter.LocalAddress -join ',') -ne $state.server -or
        ($portFilter.LocalPort -join ',') -ne '1812' -or $portFilter.Protocol -notin @('UDP', '17') -or $winRule.Direction -ne 'Inbound' -or
        ($hvRule.RemoteAddresses -join ',') -ne $ApAddress -or ($hvRule.LocalPorts -join ',') -ne '1812' -or
        $hvRule.Protocol -notin @('UDP','17') -or $hvRule.Direction -ne 'Inbound') {
        throw "A regra $name ja existe com parametros diferentes (possivel mudanca de IP). Revise ou remova somente essa regra do assistente e execute novamente."
    }
    $state.completed += "Regras Windows e Hyper-V para UDP 1812, origem $ApAddress."
    $state.stage = 'Iniciar e conferir servidor'
    Invoke-Linux @('python3',$backend.Trim(),'start') | Write-Output
    . (Join-Path $PSScriptRoot 'KeepAlive.ps1')
    Start-RadiusKeepAlive $Distribution
    $listener = Invoke-Linux @('ss','-H','-lunp','sport = :1812')
    if ($listener -notmatch '0\.0\.0\.0:1812' -or $listener -notmatch 'freeradius') { throw 'Listener fisico FreeRADIUS UDP 1812 nao confirmado.' }
    $state.completed += 'Servico RADIUS ativo e listener UDP 1812 confirmado no Linux.'
    $state.ready = $true
    $state.stage = 'Configurar roteador e Android'
    $state.message = 'Preparacao local concluida. Continue nas etapas abaixo; o acesso de ponta a ponta ainda precisa ser testado.'
} catch { $state.message = $_.Exception.Message }
finally { Save-Guide }
Write-Output ($state.completed -join "`r`n")
Write-Output ("Proxima etapa: " + $state.stage + "`r`n" + $state.message)
Write-Output ("Guia: " + (Join-Path $OutputDirectory 'Continuar.html'))
if (-not $state.ready) { exit 1 }
