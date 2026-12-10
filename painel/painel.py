"""Painel da missão no navegador: mapa, chat, decisões, estado dos robôs e objetos, e as câmeras.

Só a biblioteca padrão (e yaml); o ROS entra só no modo ao vivo. Abra http://127.0.0.1:8090.
Uso, no isac-lab:  python3 painel/painel.py --robos 'robot1 robot2 robot3'
"""
import argparse
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cameras import Cameras

WEB = Path(__file__).resolve().parent / 'web'
TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8', '.png': 'image/png'}


class Painel:
    """O que o servidor mostra; cada parte é preenchida pela ponte ROS ou pela reprodução."""

    def __init__(self, robos):
        self.robos = robos
        self.cameras = Cameras(robos)

    def instantaneo(self):
        return {'robos': self.robos, 'cameras': self.cameras.resumo()}


def criar_handler(painel):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *args):   # sem uma linha por quadro no terminal
            pass

        def do_GET(self):
            caminho = self.path.split('?')[0]
            if caminho == '/':
                return self._arquivo(WEB / 'index.html')
            if caminho.startswith('/web/'):
                alvo = (WEB / caminho[5:]).resolve()
                if WEB in alvo.parents and alvo.is_file():
                    return self._arquivo(alvo)
            if caminho == '/stream':
                return self._stream()
            achou = re.fullmatch(r'/camera/(\w+)', caminho)
            if achou and achou[1] in painel.robos:
                return self._mjpeg(achou[1])
            self.send_error(404)

        def _arquivo(self, alvo):
            dados = alvo.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', TIPOS.get(alvo.suffix, 'application/octet-stream'))
            self.send_header('Content-Length', str(len(dados)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(dados)

        def _stream(self):
            """Server-Sent Events: o estado do painel duas vezes por segundo."""
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            try:
                while True:
                    dados = json.dumps(painel.instantaneo(), ensure_ascii=False)
                    self.wfile.write(f'data: {dados}\n\n'.encode())
                    self.wfile.flush()
                    time.sleep(0.5)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _mjpeg(self, robo):
            """Repassa cada JPEG como chega, sem decodificar (multipart/x-mixed-replace)."""
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=quadro')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            visto = 0
            try:
                while True:
                    visto, jpeg = painel.cameras.esperar(robo, visto)
                    if jpeg is None:
                        continue
                    self.wfile.write(b'--quadro\r\nContent-Type: image/jpeg\r\nContent-Length: '
                                     + str(len(jpeg)).encode() + b'\r\n\r\n' + jpeg + b'\r\n')
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--robos', default='robot1 robot2 robot3')
    parser.add_argument('--porta', type=int, default=8090)
    parser.add_argument('--sem-ros', action='store_true', help='Só a página, sem ligar ao ROS')
    args = parser.parse_args()

    painel = Painel(args.robos.split())
    ponte = None
    if not args.sem_ros:
        from ponte_ros import PonteRos
        ponte = PonteRos(painel.robos, painel.cameras)
    servidor = ThreadingHTTPServer(('127.0.0.1', args.porta), criar_handler(painel))
    servidor.daemon_threads = True
    print(f'Painel em http://127.0.0.1:{args.porta}', flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        if ponte:
            ponte.fechar()


if __name__ == '__main__':
    threading.current_thread().name = 'painel'
    main()
