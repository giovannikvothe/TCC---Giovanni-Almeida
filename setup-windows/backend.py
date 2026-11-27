"""Fixed operations invoked by the Windows assistant inside a dedicated WSL."""
import argparse
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import json

ROOT = Path('/opt/wifi-token')
UNIT = 'wifi-token-assistant.service'
UNIT_PATH = Path('/etc/systemd/system') / UNIT
MARKER = '# Managed by wifi-token-assistant'


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def require_lab():
    if not (ROOT / '.isolated-network-lab').is_file():
        raise RuntimeError('Instale primeiro o laboratorio isolado (etapa 3).')


def check_config(conf):
    result = subprocess.run(['freeradius', '-XC', '-d', str(conf)], capture_output=True, text=True)
    # Debug/config output can contain credentials; never forward it to Windows.
    if result.returncode:
        raise RuntimeError('Configuracao RADIUS invalida. Inspecione localmente no Linux; a saida pode conter segredos.')
    print('Configuracao FreeRADIUS valida.', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['readiness', 'status', 'dependencies', 'setup', 'check', 'start', 'stop', 'physical', 'tests'])
    parser.add_argument('--ap-ip')
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise RuntimeError('Execute como root dentro do WSL.')
    with open('/run/lock/wifi-token-assistant.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(args)


def execute(args):
    if args.action == 'readiness':
        issues = []
        for service in ('mariadb', UNIT):
            if subprocess.run(['systemctl', 'is-active', '--quiet', service]).returncode:
                issues.append('Banco parado' if service == 'mariadb' else 'Servidor RADIUS parado: clique em Iniciar servidor')
        preparation = ROOT / 'staged-assistant/preparation.json'
        ap = None
        if not preparation.is_file():
            issues.append('Configuracao de Wi-Fi fisico pendente')
        else:
            ap = json.loads(preparation.read_text()).get('ap_ipv4')
        listener = subprocess.run(['ss', '-H', '-lunp', 'sport = :1812'], capture_output=True, text=True)
        if '0.0.0.0:1812' not in listener.stdout or 'freeradius' not in listener.stdout:
            issues.append('Porta RADIUS da rede fisica indisponivel')
        certificate = subprocess.run(['openssl', 'x509', '-checkend', '0', '-noout', '-in', str(ROOT / 'lab/certs/server.pem')], capture_output=True, text=True)
        if certificate.returncode:
            issues.append('Certificado ausente ou vencido')
        python = ROOT / 'server/.venv/bin/python'
        if python.is_file():
            code = "import sys; sys.path.insert(0, '/opt/wifi-token/server'); import token_validator as v; c=v.mysql.connector.connect(**v.get_db_config()); q=c.cursor(); q.execute('SELECT matricula FROM usuarios LIMIT 0'); q.fetchall(); c.close()"
            try:
                result = subprocess.run([str(python), '-c', code], capture_output=True, text=True, timeout=8)
                if result.returncode:
                    issues.append('Validador sem acesso ao banco: use Verificar configuracao')
            except subprocess.TimeoutExpired:
                issues.append('Banco nao respondeu a verificacao')
        else:
            issues.append('Ambiente Python do projeto ausente')
        print(json.dumps({'local_ready': not issues, 'issues': issues, 'ap': ap}))
        return
    if args.action == 'status':
        for service in ('mariadb', UNIT):
            result = subprocess.run(['systemctl', 'is-active', service], capture_output=True, text=True)
            print(f'{service}: {result.stdout.strip() or "indisponivel"}')
        print('Laboratorio instalado:', (ROOT / '.isolated-network-lab').is_file())
        print('Configuracao fisica preparada:', (ROOT / 'staged-assistant/raddb').is_dir())
        print('Estes estados nao comprovam conectividade do AP ou do Android.')
        return
    if Path('/proc/1/comm').read_text().strip() != 'systemd':
        raise RuntimeError('Habilite systemd no /etc/wsl.conf ([boot] systemd=true) e reinicie esta distribuicao.')
    if args.action == 'dependencies':
        env = dict(os.environ, DEBIAN_FRONTEND='noninteractive')
        run('apt-get', 'update', env=env)
        run('apt-get', 'install', '-y', 'mariadb-server', 'freeradius', 'freeradius-utils',
            'python3-venv', 'eapoltest', 'openssl', 'nodejs', env=env)
        return
    if args.action in ('setup', 'physical', 'tests'):
        if subprocess.run(['systemctl', 'is-active', '--quiet', UNIT]).returncode == 0:
            raise RuntimeError('Pare o servidor do painel antes desta operacao.')
        # Do not disturb a physical server started outside this assistant.
        if subprocess.run(['pgrep', '-x', 'freeradius'], stdout=subprocess.DEVNULL).returncode == 0:
            raise RuntimeError('Existe um FreeRADIUS em execucao. Encerre-o pelo mecanismo que o iniciou antes de continuar.')
    if args.action == 'setup':
        source = Path(__file__).resolve().parent.parent
        run('python3', str(source / 'scripts/network_lab/setup.py'), str(source))
        return
    require_lab()
    conf = ROOT / 'staged-assistant/raddb'
    if not conf.is_dir():
        conf = ROOT / 'lab/raddb'
    if args.action == 'physical':
        if not args.ap_ip:
            raise RuntimeError('Informe o IPv4 privado do ponto de acesso.')
        # Older installed labs may predate this script. Use the source shipped
        # with the assistant, without reinstalling or overwriting the lab.
        stage_script = Path(__file__).resolve().parent.parent / 'scripts/network_lab/stage_physical.py'
        if not stage_script.is_file():
            raise RuntimeError('Script de preparacao ausente no projeto. Restaure scripts/network_lab/stage_physical.py junto ao assistente.')
        run('python3', str(stage_script), '--ap-ip', args.ap_ip, '--name', 'assistant')
        print('Preparado. Segredo: /opt/wifi-token/staged-assistant/ap-radius-secret.txt (somente root).')
        print('Configure AP, acesso UDP 1812 e CA no Android conforme o guia. Nenhuma regra de firewall foi alterada.')
    elif args.action == 'check':
        check_config(conf)
        run('openssl', 'x509', '-checkend', '0', '-noout', '-in', str(ROOT / 'lab/certs/server.pem'))
        code = "import sys; sys.path.insert(0, '/opt/wifi-token/server'); import token_validator as v; c=v.mysql.connector.connect(**v.get_db_config()); q=c.cursor(); q.execute('SELECT matricula FROM usuarios LIMIT 0'); q.fetchall(); q.execute('SHOW INDEX FROM tokens WHERE Key_name=\"uq_token_hash\" AND Non_unique=0'); assert q.fetchall(), 'Indice anti-replay ausente'; c.close(); print('Banco e indice anti-replay acessiveis.')"
        result = subprocess.run([str(ROOT / 'server/.venv/bin/python'), '-c', code], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError('Falha ao verificar banco/indice anti-replay. Confira o .env e as migracoes no Linux.')
        print(result.stdout.strip())
    elif args.action == 'start':
        check_config(conf)
        run('openssl', 'x509', '-checkend', '0', '-noout', '-in', str(ROOT / 'lab/certs/server.pem'))
        if UNIT_PATH.exists() and MARKER not in UNIT_PATH.read_text():
            raise RuntimeError('Unidade existente nao pertence ao assistente.')
        UNIT_PATH.write_text(f'{MARKER}\n[Unit]\nDescription=TCC WiFi Token\nAfter=mariadb.service\nRequires=mariadb.service\n[Service]\nType=simple\nExecStart=/usr/sbin/freeradius -f -d {conf}\nRestart=no\n[Install]\nWantedBy=multi-user.target\n')
        run('systemctl', 'daemon-reload')
        run('systemctl', 'start', UNIT)
        run('systemctl', 'is-active', '--quiet', UNIT)
        print('Servico iniciado. Use Verificar estado para consultar novamente. Wi-Fi fisico ainda requer teste no Android.')
    elif args.action == 'stop':
        if not UNIT_PATH.exists() or MARKER not in UNIT_PATH.read_text():
            raise RuntimeError('Servico do assistente ainda nao foi criado.')
        run('systemctl', 'stop', UNIT)
        print('Servico do assistente parado. MariaDB permanece disponivel.')
    elif args.action == 'tests':
        runner = Path(__file__).resolve().parent.parent / 'scripts/network_lab/run.py'
        if not runner.is_file():
            raise RuntimeError('Runner de testes ausente no projeto.')
        run(str(ROOT / 'server/.venv/bin/python'), str(runner))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f'Falha: {error}', file=sys.stderr)
        sys.exit(1)
