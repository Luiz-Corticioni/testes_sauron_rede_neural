"""Compara indicadores de um JSON FAIR sem exibir as premissas."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from inventario.dominio.observacoes import pares_unicos, rejeitar_constante
from inventario.infraestrutura.rastreabilidade_fair import comparar


class Command(BaseCommand):
    help = 'Compara indicadores de um JSON FAIR com o processo atual; não autentica o arquivo.'

    def add_arguments(self, parser):
        parser.add_argument('arquivo')

    def handle(self, *args, **opcoes):
        try:
            with Path(opcoes['arquivo']).open('rb') as arquivo:
                conteudo = arquivo.read(5 * 1024 * 1024 + 1)
            if len(conteudo) > 5 * 1024 * 1024:
                raise ValueError('O arquivo excede 5 MiB.')
            documento = json.loads(conteudo, object_pairs_hook=pares_unicos, parse_constant=rejeitar_constante)
            if not isinstance(documento, dict) or not isinstance(documento.get('resultado'), dict):
                raise ValueError('Resultado FAIR ausente.')
            verificacoes = comparar(documento['resultado'].get('rastreabilidade_calculo'))
        except (OSError, UnicodeDecodeError, ValueError, TypeError, RecursionError) as erro:
            raise CommandError(f'Não foi possível verificar a exportação: {erro}') from erro
        for campo, igual in verificacoes.items():
            self.stdout.write(f'{campo}: {"compatível" if igual else "divergente ou indisponível"}')
        self.stdout.write('A comparação não autentica o arquivo, o código carregado ou a imagem e não garante resultados iguais.')
        if not all(verificacoes.values()):
            raise CommandError('Há indicadores divergentes ou indisponíveis.')
