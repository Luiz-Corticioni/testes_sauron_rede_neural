from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connection, connections
from django.test import Client
from django.urls import reverse

from inventario.models import Ativo, Incidencia
from .base import BancoTesteComBackup


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
class ConcorrenciaBuscaMonteCarlo(BancoTesteComBackup):
    def test_leituras_simultaneas_com_alteracao_de_estado(self):
        for numero in range(28):
            ativo = Ativo.objects.create(tipo='1', nome=f'Ativo carga {numero}', fabricante='Sintético', sala=self.sala)
            Incidencia.objects.create(id=f'INC-CARGA-{numero:03}', ativo=ativo, vulnerabilidade=self.v)
        clientes = []
        for numero in range(4):
            usuario = get_user_model().objects.create_superuser(f'carga-{numero}', password='senha-ficticia')
            cliente = Client()
            self.autenticar(usuario, cliente)
            clientes.append(cliente)
        inicio = Barrier(5)
        url = reverse('buscar_incidencias_montecarlo')

        def ler(cliente):
            close_old_connections()
            try:
                inicio.wait(timeout=15)
                respostas = []
                for _ in range(4):
                    resposta = cliente.get(url, {'q': 'INC-CARGA'})
                    if resposta.status_code != 200:
                        raise AssertionError(f'Busca retornou HTTP {resposta.status_code}.')
                    dados = resposta.json()
                    ids = [item['id'] for item in dados['resultados']]
                    if len(ids) != 25 or len(ids) != len(set(ids)) or ids != sorted(ids):
                        raise AssertionError('Página inválida ou com incidências repetidas.')
                    if dados['proximo'] != ids[-1] or resposta['Cache-Control'] != 'no-store':
                        raise AssertionError('Cursor ou política de cache inesperados.')
                    respostas.append(ids)
                return respostas
            finally:
                connections.close_all()

        def alterar():
            close_old_connections()
            try:
                inicio.wait(timeout=15)
                for _ in range(8):
                    Incidencia.objects.filter(pk='INC-CARGA-000').update(status='CORRIGIDA')
                    Incidencia.objects.filter(pk='INC-CARGA-000').update(status='ABERTA')
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as executor:
            leituras = [executor.submit(ler, cliente) for cliente in clientes]
            escritor = executor.submit(alterar)
            self.assertEqual(sum(len(tarefa.result()) for tarefa in leituras), 16)
            escritor.result()
