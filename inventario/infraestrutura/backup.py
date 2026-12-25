"""Backup lógico consistente cifrado; restauração explícita em SQLite novo."""
from datetime import datetime, date
import hashlib
import json
import logging
import os
from pathlib import Path
import sqlite3
from contextlib import closing
# Subprocessos usam apenas Python/manage.py locais e argv fixo, sem shell.
import subprocess  # nosec B404
import sys
import tempfile
import uuid
from cryptography.fernet import Fernet, InvalidToken
from django.apps import apps
from django.conf import settings
from django.core import serializers
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection, transaction
from django.utils import timezone
from inventario.infraestrutura.arquivos import trava_arquivo

LOGGER = logging.getLogger(__name__)


class PrecisaoJSONEncoder(DjangoJSONEncoder):
    def default(self,valor):
        if isinstance(valor,(datetime,date)):
            return valor.isoformat()
        return super().default(valor)


def cifra():
    try:
        return Fernet(settings.SAURON_BACKUP_KEY.encode())
    except (ValueError,AttributeError) as erro:
        raise ValueError("Configure SAURON_BACKUP_KEY com uma chave Fernet válida.") from erro


def publicar_token(destino, token):
    """Publica apenas bytes verificados, sem sobrescrever um destino existente."""
    destino = Path(destino)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(mode='w+b', dir=destino.parent, prefix='.backup-', suffix='.tmp', delete=False) as arquivo:
            temporario = Path(arquivo.name)
            arquivo.write(token)
            arquivo.flush()
            os.fsync(arquivo.fileno())
            arquivo.seek(0)
            resumo = hashlib.sha256()
            for bloco in iter(lambda: arquivo.read(1024 * 1024), b''):
                resumo.update(bloco)
            if resumo.digest() != hashlib.sha256(token).digest():
                raise OSError('Verificação dos bytes do backup falhou.')
        temporario.chmod(0o600)
        if os.name == 'nt':
            os.rename(temporario, destino)
        else:
            os.link(temporario, destino)
    finally:
        if temporario:
            temporario.unlink(missing_ok=True)


def decodificar_fixture(dados):
    """Aceita o formato histórico e o envelope opcional com migrações."""
    conteudo = json.loads(dados)
    if isinstance(conteudo, list):
        return dados, None
    if (not isinstance(conteudo, dict) or set(conteudo) != {'formato', 'versao', 'migracoes', 'objetos'}
            or conteudo['formato'] != 'sauron.backup' or type(conteudo['versao']) is not int
            or conteudo['versao'] != 2 or not isinstance(conteudo['objetos'], list)
            or not isinstance(conteudo['migracoes'], list) or not conteudo['migracoes']):
        raise ValueError('Formato de backup inválido ou versão não suportada.')
    migracoes = set()
    for item in conteudo['migracoes']:
        if (not isinstance(item, list) or len(item) != 2
                or any(not isinstance(valor, str) or not valor for valor in item)):
            raise ValueError('Manifesto de migrações inválido.')
        migracoes.add(tuple(item))
    if len(migracoes) != len(conteudo['migracoes']):
        raise ValueError('Manifesto de migrações contém duplicatas.')
    fixture = json.dumps(conteudo['objetos'], ensure_ascii=False).encode()
    return fixture, migracoes


def aplicar_retencao(pasta, criptografia, retencao, versionado):
    """Preserva outros formatos e arquivos que não puderem ser identificados."""
    arquivos = sorted(pasta.glob('sauron-*.json.fernet'),
                      key=lambda arquivo: arquivo.name.replace('sauron-v2-', 'sauron-', 1), reverse=True)
    encontrados = desconhecidos = 0
    for arquivo in arquivos:
        try:
            fixture, migracoes = decodificar_fixture(criptografia.decrypt(arquivo.read_bytes()))
            itens = json.loads(fixture)
            if (any(not isinstance(item, dict) or set(item) != {'model', 'pk', 'fields'}
                    or not isinstance(item['model'], str) or not isinstance(item['fields'], dict) for item in itens)
                    or not {'contenttypes.contenttype', 'auth.permission'}.issubset({item['model'] for item in itens})):
                raise ValueError('Formato de registros não reconhecido.')
        except (OSError, InvalidToken, ValueError, UnicodeError):
            desconhecidos += 1
            continue
        if (migracoes is not None) != versionado:
            continue
        encontrados += 1
        if encontrados > retencao:
            arquivo.unlink()
    if desconhecidos:
        LOGGER.warning('%s backup(s) não puderam ser classificados e foram preservados.', desconhecidos)


def backup_sqlite(retencao=None, versionado=False):
    """Nome legado: exportação lógica também suporta backend PostgreSQL configurado."""
    if connection.vendor == "postgresql" and connection.in_atomic_block:
        raise ValueError("Backup PostgreSQL exige execução fora de uma transação existente para preservar a consistência.")
    retencao=settings.BACKUP_RETENCAO if retencao is None else retencao
    if type(retencao) is not int or not 1<=retencao<=365:
        raise ValueError("Retenção deve estar entre 1 e 365 cópias.")
    criptografia=cifra()
    pasta=settings.DATA_DIR/"backups"
    pasta.mkdir(parents=True,exist_ok=True)
    prefixo = 'sauron-v2-' if versionado else 'sauron-'
    destino=pasta/f"{prefixo}{timezone.now():%Y%m%dT%H%M%S%f}-{uuid.uuid4().hex[:6]}.json.fernet"
    with trava_arquivo(pasta/"backup.lock"),transaction.atomic():
        if connection.vendor=="postgresql":
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        objetos=[]
        # Ao atualizar, novos modelos ainda podem não ter tabela. O backup deve
        # refletir o esquema antigo e continuar restaurável após as migrações.
        from django.db.migrations.recorder import MigrationRecorder
        tabelas=set(connection.introspection.table_names())
        aplicadas=MigrationRecorder(connection).applied_migrations()
        for modelo in apps.get_models():
            if not modelo._meta.managed or modelo._meta.proxy or modelo._meta.label_lower in ("sessions.session", "inventario.limitelogin", "inventario.credencialapi", "inventario.limiteorigemapi"):
                continue
            if modelo._meta.db_table not in tabelas:
                if (modelo._meta.label_lower=="inventario.dispositivoemail"
                        and ("inventario", "0020_dispositivo_email") not in aplicadas):
                    continue
                if modelo._meta.label_lower == "inventario.observacaoepss" and ("inventario", "0022_historico_epss") not in aplicadas:
                    continue
                if modelo._meta.label_lower == "inventario.avaliacaossvc" and ("inventario", "0023_avaliacoes_ssvc") not in aplicadas:
                    continue
                if modelo._meta.model_name in ("documentoinventario", "itemsbom", "achadocomponente", "declaracaovex") and ("inventario", "0024_documentos_componentes") not in aplicadas:
                    continue
                if modelo._meta.model_name == "relacaoativos" and ("inventario", "0025_relacoes_tipadas") not in aplicadas:
                    continue
                if modelo._meta.model_name in ("perimetrorelacoes", "membroperimetro", "revisaocobertura") and ("inventario", "0026_cobertura_evidencias") not in aplicadas:
                    continue
                if modelo._meta.model_name == "versaoinventario" and ("inventario", "0027_versaoinventario_limitelogin_geracao") not in aplicadas:
                    continue
                if modelo._meta.model_name in ("sensorhoneypot", "eventohoneypot") and ("inventario", "0029_alter_alerta_tipo_sensorhoneypot_eventohoneypot") not in aplicadas:
                    continue
                criacao_recente = {
                    "inventario.revisaoeventohoneypot": "0030_revisaoeventohoneypot",
                    "inventario.cenariofinanceiro": "0031_cenariofinanceiro",
                    "inventario.politicaretencaohoneypot": "0032_alter_eventohoneypot_origem_ip_and_more",
                    "inventario.relatorioscanner": "0033_relatorioscanner",
                    "inventario.revisaoachadoscanner": "0034_revisaoachadoscanner",
                    "inventario.cenariofair": "0035_cenariofair",
                    "inventario.execucaofair": "0036_execucaofair",
                    "inventario.serviconegocio": "0039_serviconegocio",
                    "inventario.observacaoimportada": "0044_observacaoimportada_revisaoobservacao_and_more",
                    "inventario.revisaoobservacao": "0044_observacaoimportada_revisaoobservacao_and_more",
                    "inventario.sugestaocorrecao": "0045_sugestaocorrecao",
                    "inventario.ticketremediacao": "0046_ticketremediacao",
                    "inventario.politicaretencaoobservacoes": "0047_sugestaocorrecao_dados_eliminados_and_more",
                    "inventario.execucaosensibilidade": "0052_execucaosensibilidade",
                    "inventario.reconciliacaoobservacao": "0053_reconciliacaoobservacao",
                    "inventario.politicafila": "0054_politicafila",
                    "inventario.investigacao": "0055_investigacao_registroinvestigacao",
                    "inventario.registroinvestigacao": "0055_investigacao_registroinvestigacao",
                    "inventario.arquivorelatorioscanner": "0056_arquivorelatorioscanner",
                    "inventario.verificacaoticket": "0057_verificacaoticket",
                    "inventario.decisaoachadoscanner": "0058_decisaoachadoscanner",
                    "inventario.identificadoresarquivoscanner": "0059_identificadoresarquivoscanner",
                    "inventario.comparacaomontecarlo": "0060_comparacaomontecarlo",
                    "inventario.avisosbom": "0064_avisosbom",
                    "inventario.revisaoaliassbom": "0065_revisaoaliassbom",
                    "inventario.aliasscanner": "0066_aliasscanner_revisaoaliasscanner",
                    "inventario.revisaoaliasscanner": "0066_aliasscanner_revisaoaliasscanner",
                }
                migracao = criacao_recente.get(modelo._meta.label_lower)
                if migracao and ("inventario", migracao) not in aplicadas:
                    continue
                raise ValueError(f"Tabela ausente para {modelo._meta.label}; backup interrompido.")
            registros=modelo.objects.order_by(modelo._meta.pk.name)
            if modelo._meta.label_lower == "inventario.aliasscanner" and ("inventario", "0067_aliasscanner_alvo_sha256") not in aplicadas:
                campos = [f.name for f in modelo._meta.fields if f.name != "alvo_sha256"]
                itens = serializers.serialize("python", registros.only(*campos).iterator(), fields=campos)
            elif modelo._meta.label_lower == "inventario.software" and ("inventario", "0024_documentos_componentes") not in aplicadas:
                campos = [f.name for f in modelo._meta.fields if f.name != "purl"]
                itens = serializers.serialize("python", registros.only(*campos).iterator(), fields=campos)
            elif modelo._meta.label_lower == "inventario.vulnerabilidade" and ("inventario", "0022_historico_epss") not in aplicadas:
                campos = [f.name for f in modelo._meta.fields if f.name != "epss_observacao"]
                itens = serializers.serialize("python", registros.only(*campos).iterator(), fields=campos)
            elif modelo._meta.label_lower == "inventario.cenariofair" and ("inventario", "0038_cenariofair_esforco_da_ameaca_and_more") not in aplicadas:
                novos = {"valor_para_ameaca", "esforco_da_ameaca", "risco_para_ameaca", "habilidades_ameaca", "recursos_ameaca"}
                campos = [f.name for f in modelo._meta.fields if f.name not in novos]
                itens = serializers.serialize("python", registros.only(*campos).iterator(), fields=campos)
            elif modelo._meta.label_lower == "inventario.sugestaocorrecao" and ("inventario", "0047_sugestaocorrecao_dados_eliminados_and_more") not in aplicadas:
                campos = [f.name for f in modelo._meta.fields if f.name != "dados_eliminados"]
                itens = serializers.serialize("python", registros.only(*campos).iterator(), fields=campos)
            else:
                itens=serializers.serialize("python",registros.iterator())
            if modelo._meta.label_lower=="inventario.dispositivoemail":
                for item in itens:
                    item["fields"].update(codigo_hash="", nonce="", pode_adotar=False, expira_em=None)
            objetos.extend(itens)
        conteudo = {'formato': 'sauron.backup', 'versao': 2,
                    'migracoes': sorted([list(item) for item in aplicadas]), 'objetos': objetos} if versionado else objetos
        dados=json.dumps(conteudo,cls=PrecisaoJSONEncoder,ensure_ascii=False).encode()
        token=criptografia.encrypt(dados)
        publicar_token(destino, token)
        adicional=settings.SAURON_BACKUP_DESTINO_ADICIONAL
        if adicional:
            try:
                Path(adicional).mkdir(parents=True,exist_ok=True)
                publicar_token(Path(adicional)/destino.name, token)
            except OSError as erro:
                raise OSError('Cópia adicional falhou; o backup principal foi preservado.') from erro
        aplicar_retencao(pasta, criptografia, retencao, versionado)
    return destino


def restaurar_backup(arquivo,saida):
    destino=Path(saida).resolve()
    if destino.exists():
        raise ValueError("Restauração exige arquivo de destino novo; nenhum banco é sobrescrito.")
    try:
        dados, migracoes_origem = decodificar_fixture(cifra().decrypt(Path(arquivo).read_bytes()))
    except (InvalidToken,UnicodeError,json.JSONDecodeError) as erro:
        raise ValueError("Backup inválido ou chave Fernet incorreta.") from erro
    destino.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent,prefix="restauracao-") as pasta:
        fixture=Path(pasta)/"inventario.json"
        fixture.write_bytes(dados)
        fixture.chmod(0o600)
        ambiente=dict(os.environ)
        temporario=Path(pasta)/"restaurado.sqlite3"
        ambiente.update(SAURON_DB_PATH=str(temporario),DATABASE_URL="",SAURON_EXIGIR_POSTGRES="0",
                        SAURON_DATA_DIR=str(Path(pasta)/"dados"),
                        SAURON_AUDIT_HMAC_KEY=settings.SAURON_AUDIT_HMAC_KEY)
        raiz=Path(__file__).resolve().parents[2]
        try:
            comandos = (["migrate","--noinput"],["carregar_fixture_restauracao",str(fixture)],["verificar_auditoria", "--somente-cadeia"])
            for indice, comando in enumerate(comandos):
                subprocess.run([sys.executable,str(raiz/"manage.py"),*comando],cwd=raiz,env=ambiente,check=True,capture_output=True,text=True)  # nosec B603
                if indice == 0 and migracoes_origem is not None:
                    with closing(sqlite3.connect(temporario)) as banco:
                        migracoes_destino = set(banco.execute('SELECT app, name FROM django_migrations'))
                    if migracoes_origem != migracoes_destino:
                        raise ValueError('Migrações do backup diferem do destino; restauração recusada.')
            with closing(sqlite3.connect(temporario)) as banco:
                banco.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                banco.execute("PRAGMA journal_mode=DELETE")
            temporario.chmod(0o600)
            # Link exclusivo no mesmo volume publica somente o banco validado.
            # O destino surgido durante a restauração nunca é substituído.
            if os.name == "nt":
                os.rename(temporario, destino)  # Windows recusa destino existente.
            else:
                os.link(temporario, destino)
        except FileExistsError as erro:
            raise ValueError("O destino passou a existir; restauração não publicada.") from erro
        except subprocess.CalledProcessError as erro:
            raise ValueError("Restauração interrompida: migração, carga ou auditoria falhou; destino preservado.") from erro
    return destino

