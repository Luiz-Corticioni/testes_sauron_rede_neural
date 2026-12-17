"""Consulta contextual por arquivo; PURL declarada não comprova instalação."""
import re

from django.core import signing
from django.core.exceptions import ValidationError

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.dominio.identificadores_scanner import VERSAO, comparar
from inventario.models import IdentificadoresArquivoScanner


def _fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade):
    achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else {}
    achado = achado if isinstance(achado, dict) else {}
    return {'usuario': usuario.pk, 'relatorio': relatorio.pk, 'indice': indice,
            'revisao': revisao_id, 'arquivo': sha256.strip().lower(),
            'ativo_relatorio': relatorio.ativo_id,
            'achado': {k: achado.get(k) for k in ('cve', 'pacote', 'versao')},
            'incidencia': incidencia.pk if incidencia else '',
            'software': incidencia.software_id if incidencia else None,
            'ativo': incidencia.ativo_id if incidencia else None,
            'vulnerabilidade': incidencia.vulnerabilidade_id if incidencia else None,
            'cve': incidencia.vulnerabilidade.cve_id if incidencia else None,
            'versao_afetada': incidencia.versao_afetada if incidencia else None,
            'nome_software': incidencia.software.nome if incidencia and incidencia.software_id else None,
            'versao_software': incidencia.software.versao if incidencia and incidencia.software_id else None,
            'ativo_software': incidencia.software.ativo_id if incidencia and incidencia.software_id else None,
            'estado': identidade['estado'], 'purls': identidade['purls'],
            'cadastro': identidade['cadastro'],
            'motivos': identidade.get('motivos_ambiguidade', [])}


def assinar_contexto(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade):
    return signing.dumps(_fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, identidade),
                         salt='scanner.identidade.decisao.v1', compress=True)


def verificar_contexto(token, usuario, relatorio, indice, revisao_id, sha256, incidencia):
    try:
        salvo = signing.loads(token, salt='scanner.identidade.decisao.v1', max_age=1800)
    except (signing.BadSignature, TypeError):
        raise ValidationError('Confira novamente a identidade do arquivo e da incidência antes de decidir.') from None
    atual = consultar(usuario, relatorio, indice, sha256, incidencia)
    if salvo != _fotografia(usuario, relatorio, indice, revisao_id, sha256, incidencia, atual):
        raise ValidationError('A identidade ou a seleção mudou; confira novamente antes de decidir.')


def consultar(usuario, relatorio, indice, sha256, incidencia=None):
    exigir(usuario, *LEITURA)
    resultado = {'estado': 'sem_arquivo', 'arquivo': None, 'purls': [], 'cadastro': ''}
    if type(indice) is not int or indice < 0:
        return resultado
    if not isinstance(sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', sha256.lower()):
        return resultado
    arquivo = relatorio.arquivos_origem.filter(sha256_arquivo=sha256.lower()).first()
    if not arquivo:
        return resultado
    resultado.update(arquivo=arquivo, estado='nao_coletado')
    metadados = IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo, versao=VERSAO).first()
    if not metadados or not isinstance(metadados.dados, dict):
        return resultado
    if metadados.dados.get('estado') != 'analisado' or not isinstance(metadados.dados.get('achados'), dict):
        resultado['estado'] = 'incompativel'
        return resultado
    registro = metadados.dados['achados'].get(str(indice))
    cadastro = ''
    achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else None
    cve = achado.get('cve') if isinstance(achado, dict) else None
    if (incidencia and isinstance(cve, str) and incidencia.vulnerabilidade.cve_id
            and incidencia.vulnerabilidade.cve_id.upper() == cve.upper()
            and incidencia.ativo_id == relatorio.ativo_id and incidencia.software_id
            and incidencia.software.ativo_id == relatorio.ativo_id):
        cadastro = incidencia.software.purl or ''
    estado = comparar(registro, cadastro)
    resultado.update(estado=estado, cadastro=cadastro)
    if estado == 'ambiguo':
        motivos = []
        if len(registro['purls']) > 1:
            motivos.append('PURLs distintas no mesmo achado')
        if registro['ausentes']:
            motivos.append('Ocorrências sem PURL')
        if registro['nao_suportadas']:
            motivos.append('Ocorrências com PURL fora do perfil suportado')
        if registro['excedidas']:
            motivos.append('Limite de PURLs distintas excedido')
        resultado['motivos_ambiguidade'] = motivos
    if isinstance(registro, dict) and isinstance(registro.get('purls'), list) and len(registro['purls']) <= 8:
        if all(isinstance(p, str) and len(p) <= 512 for p in registro['purls']):
            resultado['purls'] = registro['purls']
    return resultado
