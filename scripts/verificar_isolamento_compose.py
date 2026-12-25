"""Confere configurações Compose fictícias sem iniciar serviços ou exibir senhas."""
import json
import os
from pathlib import Path
import subprocess
import tempfile


def verificar():
    raiz = Path(__file__).resolve().parents[1]
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith('SAURON_')
                and k not in {'DATABASE_URL', 'DATABASE_ADMIN_URL', 'POSTGRES_PASSWORD', 'COMPOSE_PROJECT_NAME'}}
    with tempfile.TemporaryDirectory(prefix='alethion-compose-config-') as pasta:
        configuracoes = []
        for nome, porta in (('a', 32961), ('b', 32962)):
            arquivo = Path(pasta) / f'{nome}.env'
            arquivo.write_text('\n'.join([
                f'SAURON_ENV_FILE={arquivo.as_posix()}', f'POSTGRES_PASSWORD=ficticia-{nome}',
                f'DATABASE_URL=postgresql://sauron_app:ficticia-{nome}@postgres:5432/sauron',
                f'DATABASE_ADMIN_URL=postgresql://sauron:ficticia-{nome}@postgres:5432/sauron',
                f'SAURON_POSTGRES_PORT={porta}', f'SAURON_INSTANCE_MARKER=instancia-{nome}',
            ]) + '\n', encoding='utf-8')
            comando = ['docker', 'compose', '--env-file', str(arquivo), '-p', f'alethion-config-{nome}',
                       '-f', str(raiz / 'compose.postgres.yaml'), 'config', '--format', 'json']
            resultado = subprocess.run(comando, cwd=raiz, env=ambiente, capture_output=True, text=True, check=False)
            if resultado.returncode:
                raise RuntimeError('Não foi possível validar a configuração Compose fictícia.')
            configuracao = json.loads(resultado.stdout)
            saude = configuracao['services']['postgres']['healthcheck']['test']
            if not any('pg_isready -h 127.0.0.1' in parte for parte in saude):
                raise RuntimeError('A verificação PostgreSQL deve aguardar disponibilidade TCP.')
            if configuracao['services']['sauron']['environment'].get('SAURON_INSTANCE_MARKER') != f'instancia-{nome}':
                raise RuntimeError('Arquivo de ambiente incorreto para a instância.')
            configuracoes.append(configuracao)
        for volume in ('postgres_dados', 'sauron_arquivos'):
            if configuracoes[0]['volumes'][volume]['name'] == configuracoes[1]['volumes'][volume]['name']:
                raise RuntimeError('As instâncias receberam o mesmo volume.')
        portas = [c['services']['sauron']['ports'][0]['published'] for c in configuracoes]
        if len(set(portas)) != 2:
            raise RuntimeError('As instâncias receberam a mesma porta.')
        padrao = Path(pasta) / 'padrao'
        padrao.mkdir()
        (padrao / 'compose.postgres.yaml').write_text((raiz / 'compose.postgres.yaml').read_text(encoding='utf-8'), encoding='utf-8')
        (padrao / '.env').write_text('SAURON_INSTANCE_MARKER=padrao\n', encoding='utf-8')
        valores = padrao / 'interpolacao.env'
        valores.write_text('POSTGRES_PASSWORD=ficticia\nDATABASE_URL=postgresql://app:ficticia@postgres:5432/sauron\n'
                           'DATABASE_ADMIN_URL=postgresql://sauron:ficticia@postgres:5432/sauron\n', encoding='utf-8')
        comando = ['docker', 'compose', '--env-file', str(valores), '-p', 'alethion-config-padrao',
                   '-f', str(padrao / 'compose.postgres.yaml'), 'config', '--format', 'json']
        resultado = subprocess.run(comando, cwd=padrao, env=ambiente, capture_output=True, text=True, check=False)
        if resultado.returncode or json.loads(resultado.stdout)['services']['sauron']['environment'].get('SAURON_INSTANCE_MARKER') != 'padrao':
            raise RuntimeError('O uso padrão de .env deixou de funcionar.')
    print('Arquivos de ambiente, volumes, portas e uso padrão de .env: OK.')


if __name__ == '__main__':
    verificar()
