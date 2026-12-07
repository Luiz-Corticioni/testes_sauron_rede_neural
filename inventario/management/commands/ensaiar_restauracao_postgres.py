"""Ensaia a restauração de backup cifrado em PostgreSQL descartável."""

from pathlib import Path
from django.core.management.base import BaseCommand, CommandError

from inventario.infraestrutura.restauracao_postgres import restaurar_direto
from inventario.infraestrutura.ensaio_postgres import validar_destino_descartavel


class Command(BaseCommand):
    help = "Ensaia restauração de backup cifrado em PostgreSQL vazio e descartável."

    def add_arguments(self, parser):
        parser.add_argument("--arquivo", type=Path, required=True)
        parser.add_argument("--destino-descartavel", action="store_true")

    def handle(self, *args, **options):
        validar_destino_descartavel(options["destino_descartavel"])
        try:
            restaurar_direto(options["arquivo"], confirmado=options["destino_descartavel"])
        except (OSError, ValueError) as erro:
            raise CommandError(f"Restauração de ensaio interrompida: {erro}") from erro
        self.stdout.write(self.style.SUCCESS(
            "Backup restaurado diretamente no PostgreSQL descartável; confira as exclusões e as âncoras externas."
        ))
