"""Inspeção de metadados de backup sem apresentar registros ou credenciais."""
import hashlib
import json
from pathlib import Path

from cryptography.fernet import InvalidToken
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection
from django.db.migrations.recorder import MigrationRecorder

from inventario.infraestrutura.backup import cifra, decodificar_fixture


class Command(BaseCommand):
    help = 'Inspeciona metadados de backup cifrado sem restaurar registros.'

    def add_arguments(self, parser):
        parser.add_argument('--arquivo', type=Path, required=True)
        parser.add_argument('--comparar-banco', action='store_true', help='Compara migrações com o banco configurado, somente leitura.')

    def handle(self, *args, **options):
        try:
            token = options['arquivo'].read_bytes()
            fixture, migracoes = decodificar_fixture(cifra().decrypt(token))
            objetos = json.loads(fixture)
        except (OSError, InvalidToken, ValueError, UnicodeError) as erro:
            raise CommandError('Não foi possível ler o backup ou a chave é inválida.') from erro
        comparacao = 'não solicitada'
        if options['comparar_banco']:
            if migracoes is None:
                comparacao = 'desconhecida: backup sem manifesto'
            else:
                try:
                    atuais = set(MigrationRecorder(connection).applied_migrations())
                except DatabaseError as erro:
                    raise CommandError('Não foi possível consultar as migrações do banco configurado.') from erro
                comparacao = 'iguais' if migracoes == atuais else 'diferentes'
        resumo = {
            'sha256_arquivo_cifrado': hashlib.sha256(token).hexdigest(),
            'formato': 'v2' if migracoes is not None else 'histórico',
            'quantidade_objetos': len(objetos),
            'migracoes_backup': len(migracoes) if migracoes is not None else None,
            'comparacao_migracoes': comparacao,
            'limite': 'Inspeção sem validar registros, cadeia, esquema físico, arquivos externos ou autenticidade da origem.',
        }
        self.stdout.write(json.dumps(resumo, ensure_ascii=False))
        if options['comparar_banco'] and comparacao != 'iguais':
            raise CommandError('Não foi possível confirmar migrações iguais.')
