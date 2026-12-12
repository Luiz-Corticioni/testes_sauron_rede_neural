"""Compara indicadores locais com uma análise financeira previamente exportada."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from inventario.aplicacao.cenario_financeiro import comparar_rastreabilidade_sensibilidade


class Command(BaseCommand):
    help = 'Compara identificadores locais com um JSON de sensibilidade; não autentica o documento.'

    def add_arguments(self, parser):
        parser.add_argument('arquivo')

    def handle(self, *args, **opcoes):
        try:
            with Path(opcoes['arquivo']).open('rb') as arquivo:
                conteudo = arquivo.read(5 * 1024 * 1024 + 1)
            if len(conteudo) > 5 * 1024 * 1024:
                raise ValueError('O arquivo excede 5 MiB.')
            verificacoes = comparar_rastreabilidade_sensibilidade(json.loads(conteudo))
        except (OSError, UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
            raise CommandError(f'Não foi possível verificar a exportação: {erro}') from erro
        for campo, igual in verificacoes.items():
            self.stdout.write(f'{campo}: {"compatível" if igual else "divergente ou indisponível"}')
        self.stdout.write('A comparação não autentica o arquivo, a imagem ou todas as dependências e não garante resultados iguais.')
        if not all(verificacoes.values()):
            raise CommandError('Há identificadores divergentes ou indisponíveis.')
