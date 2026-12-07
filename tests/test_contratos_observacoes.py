from django.contrib.auth import get_user_model
from django.urls import reverse

from inventario.aplicacao.contratos_observacoes import PERFIS
from inventario.dominio.observacoes import FORMATOS
from inventario.models import ObservacaoImportada
from .base import BancoTeste


class ContratosObservacoesTeste(BancoTeste):
    def test_todos_os_formatos_tem_perfil_unico_e_descricao(self):
        formatos = [perfil['formato'] for perfil in PERFIS]
        self.assertEqual(len(formatos), len(set(formatos)))
        self.assertEqual(set(formatos), set(FORMATOS))
        for perfil in PERFIS:
            with self.subTest(formato=perfil['formato']):
                self.assertTrue(all(perfil[chave] for chave in ('entrada', 'identidade', 'campos')))

    def test_pagina_restrita_consultiva_e_sem_cache(self):
        url = reverse('observacoes_contratos')
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        self.assertContains(resposta, ObservacaoImportada.VERSAO)
        self.assertContains(resposta, 'não garantem compatibilidade')
        for formato in FORMATOS:
            self.assertContains(resposta, formato)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertContains(self.client.get(reverse('observacoes_importar')), url)
        self.autenticar(get_user_model().objects.create_user('sem-observacoes'))
        self.assertEqual(self.client.get(url).status_code, 403)
