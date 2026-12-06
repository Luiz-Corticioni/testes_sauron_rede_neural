import io
from contextlib import redirect_stderr
from unittest import TestCase
from unittest.mock import patch

from scripts import healthcheck


class DiagnosticoHealthcheck(TestCase):
    def executar(self, heartbeat, resposta=None, argumentos=()):
        saida = io.StringIO()
        with patch("sys.argv", ["healthcheck", *argumentos]), \
                patch.object(healthcheck, "verificar_heartbeat", return_value=heartbeat), \
                patch.object(healthcheck, "urlopen", side_effect=resposta) as consulta, \
                redirect_stderr(saida):
            codigo = healthcheck.main()
        return codigo, saida.getvalue(), consulta

    def test_rotina_expirada_explicita_causa_e_nao_consulta_http(self):
        codigo, saida, consulta = self.executar(False)
        self.assertEqual(codigo, 1)
        self.assertIn("sinal da rotina", saida)
        consulta.assert_not_called()

    def test_falha_http_explica_causa_sem_expor_excecao(self):
        codigo, saida, _ = self.executar(True, OSError("detalhe privado"))
        self.assertEqual(codigo, 1)
        self.assertIn("endpoint HTTP local", saida)
        self.assertNotIn("detalhe privado", saida)

    def test_rotina_saudavel_nao_consulta_http_no_agendador(self):
        codigo, saida, consulta = self.executar(True, argumentos=("--somente-rotina",))
        self.assertEqual(codigo, 0)
        self.assertEqual(saida, "")
        consulta.assert_not_called()
