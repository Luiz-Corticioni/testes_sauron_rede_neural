"""Consulta contextual por arquivo; PURL declarada não comprova instalação."""
import re

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.documentos import LEITURA
from inventario.dominio.identificadores_scanner import VERSAO, comparar
from inventario.models import IdentificadoresArquivoScanner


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
