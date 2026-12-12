"""Experimento offline: EPSS histórico versus inclusão posterior em KEV.

Não avalia a fila do Alethion nem mede exploração em uma organização.
"""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import random
import re

LIMITE_BYTES = 64 * 1024 * 1024
CVE = re.compile(r'CVE-\d{4}-\d{4,19}\Z')


def ler_limitado(caminho):
    with Path(caminho).open('rb') as arquivo:
        dados = arquivo.read(LIMITE_BYTES + 1)
    if len(dados) > LIMITE_BYTES:
        raise ValueError('Arquivo excede 64 MiB.')
    return dados


def avaliar(epss_gzip, kev_json, corte, orcamento, seed):
    """Compara cobertura de inclusões KEV, sem atribuir ausência de exploração."""
    if type(corte) is not date or type(orcamento) is not int or orcamento < 1 or type(seed) is not int:
        raise ValueError('Corte, orçamento ou semente inválidos.')
    with gzip.GzipFile(fileobj=io.BytesIO(epss_gzip)) as arquivo:
        texto = arquivo.read(LIMITE_BYTES + 1)
    if len(texto) > LIMITE_BYTES:
        raise ValueError('EPSS descompactado excede 64 MiB.')
    linhas = io.StringIO(texto.decode('utf-8-sig'))
    cabecalho = linhas.readline().strip()
    padrao = r'#model_version:([^,]+),score_date:(.+)'
    metadados = re.fullmatch(padrao, cabecalho)
    try:
        publicacao = datetime.fromisoformat(metadados.group(2)) if metadados else None
    except ValueError as erro:
        raise ValueError('Data de publicação EPSS inválida.') from erro
    if not publicacao or publicacao.utcoffset() is None or publicacao.astimezone(timezone.utc).date() != corte:
        raise ValueError('Cabeçalho EPSS ausente ou data diferente do corte.')
    leitor = csv.DictReader(linhas)
    if leitor.fieldnames != ['cve', 'epss', 'percentile']:
        raise ValueError('Colunas EPSS inválidas.')
    scores = {}
    for linha in leitor:
        if None in linha or any(valor is None for valor in linha.values()):
            raise ValueError('Linha EPSS incompleta ou com colunas extras.')
        identificador = linha['cve']
        try:
            score, percentil = float(linha['epss']), float(linha['percentile'])
        except (TypeError, ValueError) as erro:
            raise ValueError('Score EPSS inválido.') from erro
        if (not CVE.fullmatch(identificador or '') or identificador in scores
                or not all(math.isfinite(v) and 0 <= v <= 1 for v in (score, percentil))):
            raise ValueError('CVE, score, percentil ou duplicata inválidos.')
        scores[identificador] = score
    catalogo = json.loads(kev_json)
    if not isinstance(catalogo, dict) or not isinstance(catalogo.get('vulnerabilities'), list):
        raise ValueError('Catálogo KEV inválido.')
    entradas = catalogo['vulnerabilities']
    if type(catalogo.get('count')) is not int or catalogo['count'] != len(entradas):
        raise ValueError('Contagem do catálogo KEV inconsistente.')
    fim = corte + timedelta(days=30)
    try:
        instante_catalogo = datetime.fromisoformat(catalogo['dateReleased'])
        if instante_catalogo.utcoffset() is None:
            raise ValueError('Fuso ausente.')
        publicado = instante_catalogo.astimezone(timezone.utc).date()
    except (KeyError, TypeError, ValueError) as erro:
        raise ValueError('Data do catálogo KEV inválida.') from erro
    if publicado <= fim:
        raise ValueError('Catálogo deve ser publicado após o último dia UTC da janela de 30 dias.')
    datas = {}
    for entrada in entradas:
        if not isinstance(entrada, dict):
            raise ValueError('Entrada KEV inválida.')
        identificador = entrada.get('cveID')
        try:
            adicionada = date.fromisoformat(entrada['dateAdded'])
        except (KeyError, TypeError, ValueError) as erro:
            raise ValueError('Data de inclusão KEV inválida.') from erro
        if (not isinstance(identificador, str) or not CVE.fullmatch(identificador)
                or identificador in datas or adicionada > publicado):
            raise ValueError('Identificador, data ou duplicata KEV inválidos.')
        datas[identificador] = adicionada
    elegiveis = sorted(cve for cve in scores if cve not in datas or datas[cve] > corte)
    if orcamento > len(elegiveis):
        raise ValueError('Orçamento excede o universo elegível.')
    eventos = {cve for cve in elegiveis if cve in datas and corte < datas[cve] <= fim}
    ordenadas = sorted(elegiveis, key=lambda cve: (-scores[cve], cve))[:orcamento]
    aleatorias = random.Random(seed).sample(elegiveis, orcamento)
    def medir(selecao):
        acertos = len(eventos.intersection(selecao))
        return {'selecionadas': len(selecao), 'inclusoes_kev': acertos,
                'cobertura': acertos / len(eventos) if eventos else None}
    return {'corte': corte.isoformat(), 'fim': fim.isoformat(), 'modelo_epss': metadados.group(1),
            'epss_publicado_em': publicacao.isoformat(),
            'catalogo_publicado': publicado.isoformat(), 'universo': len(elegiveis),
            'eventos_kev_no_universo': len(eventos), 'orcamento': orcamento, 'seed': seed,
            'epss': medir(ordenadas), 'aleatorio': medir(aleatorias),
            'aleatorio_esperado': {'inclusoes_kev': len(eventos) * orcamento / len(elegiveis),
                                   'cobertura': orcamento / len(elegiveis) if eventos else None},
            'sha256_epss_arquivo': hashlib.sha256(epss_gzip).hexdigest(),
            'sha256_kev_arquivo': hashlib.sha256(kev_json).hexdigest(),
            'aviso': ('Inclusão em KEV não é data de início da exploração; ausência no catálogo não prova '
                      'ausência de exploração. O experimento não avalia a fila do Alethion nem uma empresa.')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('epss_gzip')
    parser.add_argument('kev_json')
    parser.add_argument('--corte', required=True)
    parser.add_argument('--orcamento', type=int, required=True)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    try:
        resultado = avaliar(ler_limitado(args.epss_gzip), ler_limitado(args.kev_json),
                            date.fromisoformat(args.corte), args.orcamento, args.seed)
    except (OSError, EOFError, ValueError, TypeError, KeyError) as erro:
        parser.exit(2, f'Erro na avaliação: {erro}\n')
    print(json.dumps(resultado, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
