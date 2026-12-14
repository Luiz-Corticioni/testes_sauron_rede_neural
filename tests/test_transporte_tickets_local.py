import _socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from unittest.mock import patch

from django.test import SimpleTestCase

from inventario.infraestrutura.tickets import enviar_json


class TransporteTicketsLocal(SimpleTestCase):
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
