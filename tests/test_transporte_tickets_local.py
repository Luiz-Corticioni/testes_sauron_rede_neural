import _socket
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from unittest.mock import patch

from django.test import SimpleTestCase

from inventario.infraestrutura.tickets import GLPI, Jira, enviar_json


class TransporteTicketsLocal(SimpleTestCase):
    def test_adaptadores_com_servidor_simulado_sucesso_e_falhas_sem_repeticao(self):
        recebidos = []
        respostas = [(201, b'{"key":"SAU-123"}'), (201, b'{"id":42}'),
                     (400, b'{}'), (503, b'{}'), (201, b'invalido'), (None, b'')]

        class Servidor(BaseHTTPRequestHandler):
            def do_POST(self):
                corpo = self.rfile.read(int(self.headers.get('Content-Length', '0')))
                recebidos.append((self.path, json.loads(corpo)))
                codigo, resposta = respostas.pop(0)
                if codigo is None:
                    self.close_connection = True
                    return
                self.send_response(codigo)
                self.end_headers()
                self.wfile.write(resposta)

            def log_message(self, formato, *args):
                pass

        servidor = ThreadingHTTPServer(('127.0.0.1', 0), Servidor)
        thread = Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        base = f'http://127.0.0.1:{servidor.server_port}'

        def somente_local(sock, endereco):
            if endereco != ('127.0.0.1', servidor.server_port):
                raise AssertionError('Destino fora do servidor local de teste.')
            return _socket.socket.connect(sock, endereco)

        def transporte_local(url, headers, payload):
            return enviar_json(base + urlsplit(url).path, headers, payload)

        jira = Jira('https://jira.example', 'Basic ficticio', 'SAU', 'Task', transporte_local)
        glpi = GLPI('https://glpi.example', 'sessao-ficticia', 'app-ficticio', transporte_local)
        with patch('socket.socket.connect', new=somente_local), \
                patch('urllib.request.getproxies', return_value={}):
            self.assertEqual(jira.criar('Título', 'Referência'), 'SAU-123')
            self.assertEqual(glpi.criar('Título', 'Referência'), '42')
            for codigo in (400, 503):
                with self.subTest(codigo=codigo), self.assertRaises(HTTPError):
                    jira.criar('Título', 'Referência')
            with self.assertRaises(ValueError):
                glpi.criar('Título', 'Referência')
            with self.assertRaises(ConnectionError):
                glpi.criar('Título', 'Referência')
        self.assertEqual(len(recebidos), 6)
        self.assertEqual(recebidos[0][0], '/rest/api/3/issue')
        self.assertEqual(recebidos[1][0], '/apirest.php/Ticket')
        self.assertEqual(recebidos[0][1]['fields']['project'], {'key': 'SAU'})
        self.assertEqual(recebidos[1][1]['input']['name'], 'Título')

    def test_recusa_redirecionamentos_sem_enviar_credenciais_ao_destino(self):
        recebidos = []

        class Servidor(BaseHTTPRequestHandler):
            def do_POST(self):
                recebidos.append((self.path, self.headers.get('Authorization')))
                self.rfile.read(int(self.headers.get('Content-Length', '0')))
                if self.path.startswith('/redirecionar/'):
                    codigo = int(self.path.rsplit('/', 1)[1])
                    self.send_response(codigo)
                    self.send_header('Location', '/destino')
                else:
                    self.send_response(201)
                    self.send_header('Content-Type', 'application/json')
                self.end_headers()
                if self.path == '/valido':
                    self.wfile.write(b'{"key":"SAU-1"}')

            do_GET = do_POST

            def log_message(self, formato, *args):
                pass

        servidor = ThreadingHTTPServer(('127.0.0.1', 0), Servidor)
        thread = Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        base = f'http://127.0.0.1:{servidor.server_port}'
        def conectar_loopback(sock, endereco):
            if endereco != ('127.0.0.1', servidor.server_port):
                raise AssertionError('Destino fora do servidor local de teste.')
            return _socket.socket.connect(sock, endereco)

        with patch('socket.socket.connect', new=conectar_loopback), \
                patch('urllib.request.getproxies', return_value={}):
            for codigo in (301, 302, 303, 307, 308):
                with self.subTest(codigo=codigo), self.assertRaises(HTTPError):
                    enviar_json(f'{base}/redirecionar/{codigo}', {'Authorization': 'credencial-ficticia'}, {})
            self.assertEqual(enviar_json(f'{base}/valido', {}, {}), {'key': 'SAU-1'})
        self.assertEqual([caminho for caminho, _ in recebidos],
                         [f'/redirecionar/{codigo}' for codigo in (301, 302, 303, 307, 308)] + ['/valido'])
        self.assertTrue(all(valor == 'credencial-ficticia' for _, valor in recebidos[:-1]))
