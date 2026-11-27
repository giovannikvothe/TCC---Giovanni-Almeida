#!/bin/sh
# Read-only inventory: works before Python or the project has been installed.
missing=0
printf 'COMPONENTES DO DEBIAN\n\n'
for package in mariadb-server freeradius freeradius-utils python3 python3-venv eapoltest openssl nodejs; do
    info=$(dpkg-query -W -f='${Status}|${Version}' "$package" 2>/dev/null) || info=''
    case "$info" in
        'install ok installed|'*) printf '[OK] %-20s %s\n' "$package" "${info#*|}" ;;
        *) printf '[FALTA] %s (ausente ou instalacao incompleta)\n' "$package"; missing=$((missing + 1)) ;;
    esac
done
printf '\nINICIALIZACAO E SERVICOS\n'
if [ "$(cat /proc/1/comm)" = systemd ]; then
    printf '[OK] systemd ativo\n'
    for service in mariadb freeradius wifi-token-assistant.service; do
        state=$(systemctl is-active "$service" 2>/dev/null) || :
        printf '%s: %s\n' "$service" "${state:-indisponivel}"
    done
else
    printf '[PENDENTE] systemd nao e o processo de inicializacao. Habilite-o em /etc/wsl.conf e reinicie a distribuicao.\n'
fi
printf '\nAMBIENTE PYTHON DO PROJETO\n'
python=/opt/wifi-token/server/.venv/bin/python
if [ -x "$python" ]; then
    for module in mysql.connector dotenv; do
        if "$python" -c "import $module" >/dev/null 2>&1; then
            printf '[OK] %s no ambiente virtual\n' "$module"
        else
            printf '[PENDENTE] %s ausente ou com erro no ambiente virtual\n' "$module"
        fi
    done
else
    printf '[PENDENTE] Ambiente virtual ainda nao foi criado. Use Configurar projeto apos instalar os componentes.\n'
fi
printf '\nVerificacao concluida: %s pacote(s) ausente(s) ou incompleto(s).\n' "$missing"
if [ "$missing" -gt 0 ]; then
    printf 'Proximo passo: Instalar componentes.\n'
else
    printf 'Pacotes presentes. Para conferir banco e certificados, use Verificar configuracao.\n'
fi
printf 'Servico parado nao significa pacote ausente. Nenhum pacote foi instalado ou servico reiniciado por esta verificacao.\n'
