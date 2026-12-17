"""Compara indicadores locais com uma análise financeira previamente exportada."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from inventario.aplicacao.cenario_financeiro import comparar_rastreabilidade_sensibilidade
from inventario.dominio.observacoes import numero_json_finito, pares_unicos, rejeitar_constante


class Command(BaseCommand):
    help = 'Compara identificadores locais com um JSON de sensibilidade; não autentica o documento.'

    def add_arguments(self, parser):
        parser.add_argument('arquivo')
        parser.add_argument('--implantacao', action='store_true', help='Exige também os indicadores declarados e as migrações.')

    def handle(self, *args, **opcoes):
        try:
            with Path(opcoes['arquivo']).open('rb') as arquivo:
                conteudo = arquivo.read(5 * 1024 * 1024 + 1)
            if len(conteudo) > 5 * 1024 * 1024:
                raise ValueError('O arquivo excede 5 MiB.')
            documento = json.loads(conteudo, object_pairs_hook=pares_unicos, parse_constant=rejeitar_constante,
                                   parse_float=numero_json_finito)
            verificacoes = comparar_rastreabilidade_sensibilidade(documento)
            if opcoes['implantacao']:
                from inventario.infraestrutura.identidade_implantacao import comparar_identidade_implantacao, identidade_implantacao
                ambiente = documento.get('ambiente')
                salvo = ambiente.get('implantacao_observada') if isinstance(ambiente, dict) else None
                indicadores = comparar_identidade_implantacao(salvo, identidade_implantacao())
                verificacoes.update({f'implantacao_{campo}': valor for campo, valor in indicadores.items()})
        except (OSError, UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
            raise CommandError(f'Não foi possível verificar a exportação: {erro}') from erro
        for campo, igual in verificacoes.items():
            self.stdout.write(f'{campo}: {"compatível" if igual else "divergente ou indisponível"}')
        self.stdout.write('A comparação não autentica o arquivo, a imagem ou todas as dependências e não garante resultados iguais.')
        if not all(verificacoes.values()):
            raise CommandError('Há identificadores divergentes ou indisponíveis.')
