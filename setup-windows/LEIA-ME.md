# Assistente Windows / WSL

A interface organiza as acoes em Ambiente, Rede e conexao, e Operacao e testes. O console permanece visivel. O indicador superior consulta o estado aproximadamente a cada 20 segundos quando nao ha operacao em andamento: azul para execucao, amarelo para pendencias, vermelho para falha de verificacao e verde quando o servidor local esta pronto para uma tentativa. A consulta verifica servicos, listener fisico, validade do certificado, acesso ao banco, registro da preparacao de rede, IP local e existencia de regras habilitadas do assistente. Verde nao comprova a chave salva no roteador, o certificado selecionado no celular ou a validade do token recebido. A consulta automatica pode iniciar a distribuicao WSL para inspeciona-la, mas nao inicia o servico RADIUS.

Use **Verificar componentes** para listar os pacotes e suas versoes, identificar ausentes ou instalacoes incompletas, consultar systemd e servicos e verificar os modulos Python do ambiente virtual. Essa consulta funciona antes de instalar Python, inclusive em WSL 1, e nao instala pacotes, converte distribuicoes ou reinicia servicos. O WSL pode iniciar a distribuicao para executar a consulta. **Verificar Windows** continua responsavel pelo inventario das distribuicoes; **Verificar configuracao** confere a configuracao funcional do projeto, banco e certificados.

O assistente identifica a versao de cada distribuicao com `wsl --list --verbose`. Este projeto usa WSL 2. Verificar Windows apenas consulta; Instalar / ajustar WSL, Instalar componentes e Configurar projeto convertem a distribuicao selecionada de WSL 1 para WSL 2 quando necessario e conferem o resultado antes de continuar. A conversao pode demorar e interromper o uso da distribuicao, conforme informado na confirmacao da etapa. Distribuicoes que ja usam WSL 2 nao sao convertidas. A versao padrao global e outras distribuicoes nao sao alteradas. Falha de conversao interrompe a preparacao; nao ha fallback para WSL 1.

Abra `Iniciar.cmd` nesta pasta. Requer Windows PowerShell 5.1 e acesso ao projeto pelo disco montado no WSL. Nenhuma instalacao ocorre ao abrir a janela. Para instalar o proprio WSL, execute o launcher como administrador. A instalacao de pacotes precisa de internet.

1. Verifique o Windows. Se Debian estiver ausente, use Instalar WSL / Debian. Complete a inicializacao da distribuicao pelo menu Iniciar do Windows, se solicitada. Reinicie o Windows apenas se necessario.
2. Escolha uma distribuicao Debian dedicada ao experimento. O backend exige systemd; se ausente, configure `[boot]` e `systemd=true` em `/etc/wsl.conf`, encerre essa distribuicao e abra-a novamente.
3. Instale componentes. Pacotes do Debian podem iniciar os servicos padrao. Antes de Configurar projeto, pare qualquer FreeRADIUS existente pelo mecanismo que o iniciou (para o servico padrao, `systemctl stop freeradius`). O assistente recusa interferir em um processo RADIUS em execucao.
4. Configure o projeto. Reutiliza `scripts/network_lab/setup.py`: instala em `/opt/wifi-token`, cria `wifi_token_lab`, configura credencial SQL aleatoria e certificados de laboratorio de 30 dias. Desativa o servico FreeRADIUS padrao. Recusa instalacoes sem o marcador do laboratorio. Nao apaga usuarios ou tokens existentes. Bases antigas podem precisar da migracao anti-replay documentada no servidor.
5. Valide a instalacao. A verificacao confere configuracao RADIUS, validade do certificado, acesso ao banco e indice unico anti-replay; nao consome um token e nao comprova conexao Wi-Fi.
6. Inicie o servidor. O painel cria a unidade `wifi-token-assistant.service`, sem habilitar inicializacao automatica. Sem a etapa fisica, os listeners ficam no loopback. Parar servidor nao para MariaDB nem servidores externos ao painel.

## Wi-Fi fisico

Depois de preparar a configuracao fisica, use **Preparar conexao**. O Windows solicita elevacao administrativa. Em WSL com rede espelhada, o assistente identifica o IP pela rota ate o AP, confere a configuracao preparada, valida banco/certificado, exporta a CA publica, cria regras Windows/Hyper-V para UDP 1812 restritas ao AP e inicia o RADIUS. Confere o servico e o listener Linux antes de indicar conclusao local. Nao e uma verificacao de trafego vindo do AP.

**Abrir guia** abre um HTML local com a etapa em que a automacao parou e os passos ja confirmados. Se a preparacao local terminou, o guia comeca no roteador e continua no Android, com IP real do servidor, porta, comando para consultar o segredo e link para a CA. Arquivos ficam em `%LOCALAPPDATA%\WiFiTokenAssistant\<distribuicao>`. O segredo permanece no Linux. Se nao houver rede espelhada, o guia orienta a alteracao e reinicializacao global do WSL; o painel nao encerra outras distribuicoes automaticamente. Regras corporativas e bloqueios externos podem impedir a conexao mesmo com regras locais criadas.

As regras criadas usam nomes `WiFiToken-Assistant-<distribuicao>-<IP do AP>`. Reexecutar verifica e reutiliza essas regras; parametros divergentes interrompem o fluxo para revisao. Regras preexistentes de outros nomes nao sao modificadas. Parar servidor nao remove regras de firewall. Ao desativar o laboratorio, remova suas regras pelo Windows Firewall e `Remove-NetFirewallHyperVRule -Name <nome>` como administrador. Alterar o AP nao remove regras antigas automaticamente; revise as regras anteriores ao trocar de rede.

Referencia de rede e firewall: https://learn.microsoft.com/windows/wsl/networking

O botao **Detectar AP**, ao lado do campo IPv4, consulta o gateway das interfaces fisicas Ethernet e Wi-Fi ativas do Windows (exclui adaptadores virtuais). Com um resultado, oferece preencher o campo apos confirmacao. Com varios resultados, lista as interfaces para escolha manual; sem conexao/gateway, orienta conectar a rede ou informar o IP. O gateway e uma sugestao: em redes institucionais pode nao ser o endereco do AP. A consulta nao modifica a rede nem exige WSL.

Pare o servidor e informe o IPv4 privado do ponto de acesso. Preparar Wi-Fi fisico cria uma configuracao separada em `/opt/wifi-token/staged-assistant`; recusa sobrescrever essa pasta. O proximo inicio usa essa configuracao, escutando UDP 1812 nas interfaces Linux. O segredo exclusivo fica em `ap-radius-secret.txt`, acessivel somente a root; nao aparece no painel.

Configure o AP com WPA2-Enterprise, o endereco alcancavel do servidor, porta UDP 1812 e esse segredo. O WSL precisa de um caminho de rede que permita UDP entre AP e servidor; encaminhamento TCP com `netsh portproxy` nao atende RADIUS. Verifique a modalidade de rede do WSL e regras de firewall Windows/Hyper-V restritas ao IP do AP. O painel nao modifica `.wslconfig`, firewall ou roteador automaticamente, pois isso depende da topologia existente.

No Android, instale somente a CA publica `/opt/wifi-token/lab/certs/ca.pem`, configure EAP-TTLS, PAP interno e dominio `radius.tcc.test`. Use a matricula previamente cadastrada no banco e o token do app. Nunca exporte chaves privadas ou o `.env`. Cadastro de usuarios ainda e feito pelo procedimento SQL em `server/TESTE_FREERADIUS_RADTEST.md`; esta versao nao possui formulario de cadastro.

Confirme separadamente autenticacao, IP atribuido e trafego ao gateway. Um servico ativo nao significa Wi-Fi validado. Tokens consumidos nao podem ser reutilizados. Certificados expirados exigem renovacao conforme o roteiro do laboratorio; o painel nao os substitui silenciosamente.

## Testes e limites

Executar testes usa a suite existente, com usuarios ficticios. Ela interrompe MariaDB e modifica/restaura permissoes e credenciais do usuario de laboratorio. Execute apenas sem clientes ativos, sem outro runner e com RADIUS parado. Evidencias ficam nas pastas `lab/run-*` do Linux. O painel bloqueia acoes simultaneas na mesma instancia; o backend tambem usa um lock entre instancias. Scripts iniciados fora do assistente precisam de coordenacao manual.

O painel mostra saida da operacao atual e remove seus arquivos temporarios ao concluir. Saidas de verificacao RADIUS e erros de conexao SQL nao sao exibidos porque podem conter segredos. Nao e um terminal arbitrario nem visualizador de logs brutos de autenticacao.

Verificacao da interface sem abrir janela: `powershell -NoProfile -STA -File .\Assistente.ps1 -CheckOnly`. Isso nao instala nem inicia servicos.
