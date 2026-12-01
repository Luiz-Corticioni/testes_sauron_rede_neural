"""Ensaia a restauração de backup cifrado em PostgreSQL descartável."""

from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from inventario.infraestrutura.backup import restaurar_backup
from inventario.management.commands.ensaiar_migracao_sqlite_postgres import validar_destino_descartavel


class Command(BaseCommand):
    help = "Ensaia restauração de backup cifrado em PostgreSQL vazio e descartável."

    def add_arguments(self, parser):
        parser.add_argument("--arquivo", type=Path, required=True)
        parser.add_argument("--destino-descartavel", action="store_true")

    def handle(self, *args, **options):
        validar_destino_descartavel(options["destino_descartavel"])
        try:
            with TemporaryDirectory(prefix="sauron-restauracao-pg-") as pasta:
                sqlite_temporario = Path(pasta) / "restaurado.sqlite3"
                restaurar_backup(options["arquivo"], sqlite_temporario)
                call_command("ensaiar_migracao_sqlite_postgres", origem=sqlite_temporario,
                             destino_descartavel=True, stdout=self.stdout, stderr=self.stderr)
        except (OSError, ValueError) as erro:
            raise CommandError(f"Restauração de ensaio interrompida: {erro}") from erro
        self.stdout.write(self.style.SUCCESS(
            "Backup restaurado no PostgreSQL descartável; confira as exclusões do backup e as âncoras externas."
        ))
