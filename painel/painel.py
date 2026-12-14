"""Painel da missão no navegador: mapa, chat, decisões, estado dos robôs e objetos, e as câmeras (opcionais).

Só a biblioteca padrão e yaml; o ROS entra só no modo ao vivo. Abra http://127.0.0.1:8090.
  Ao vivo, no isac-lab:  python3 painel/painel.py --config missao/config/lab.yaml --robos 'robot1 robot2 robot3'
  Reprodução, no host:   python3 painel/painel.py --reproduzir logs/missao-<data>.jsonl --velocidade 10
Os eventos vêm sempre do registro (logs/missao-*.jsonl): ao vivo, o mais novo, acompanhado como um tail -f.
"""
import argparse
import json
import re
import signal
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

from cameras import Cameras
from estado import Estado, itens_ambiente

RAIZ = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / 'web'
LOGS = RAIZ / 'logs'
LLM = 'http://127.0.0.1:8080'
TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.css': 'text/css; charset=utf-8', '.png': 'image/png'}
sys.path.insert(0, str(RAIZ))
from missao.config import carregar_config  # noqa: E402


def descrever_mapa(caminho_config):
    """O que a página desenha no mapa, no referencial map: imagem, setores, pontos, docas e porta."""
    cfg = carregar_config(caminho_config, aceitar_provisorio=True)
    meta = yaml.safe_load(Path(cfg.mapa).read_text())
    pgm = Path(cfg.mapa).parent / meta['image']
    todos = yaml.safe_load(Path(cfg.pontos).read_text())['areas']
    na_busca = {(nome, tuple(p)) for nome, lista in cfg.areas().items() for p in lista}
    pontos = [{'area': nome, 'n': i, 'x': p[0], 'y': p[1], 'busca': (nome, tuple(p)) in na_busca}
              for nome, area in todos.items() for i, p in enumerate(area['pontos'])]
    return {
        'config': str(Path(caminho_config)),
        'pgm': str(pgm) if pgm.is_file() else None,
        'resolucao': meta['resolution'], 'origem': meta['origin'][:2],
        'setores': [{'nome': n, 'x': list(x), 'y': list(y)} for n, x, y in cfg.limites_setores()],
        'pontos': pontos,
        'docas': [{'robo': r.nome, 'x': r.doca[0], 'y': r.doca[1], 'yaw': r.doca[2]} for r in cfg.robos],
        'porta': (cfg.corredor or {}).get('porta'),
        'robos': [r.nome for r in cfg.robos],
    }


class Painel:
    """Estado da missão, câmeras e mapa; as fontes (registro, ROS) escrevem aqui, o servidor lê."""

    def __init__(self, robos, config, modo, cameras=None):
        self.robos, self.modo = robos, modo
        # Só estes têm câmera assinada e desenhada. None: todos; []: nenhuma (--sem-cameras, sem JPEG no Wi-Fi).
        self.cameras = Cameras(robos if cameras is None else cameras)
        self.trava = threading.Lock()
        self.estado = Estado(robos)
        self.registro = None          # nome do .jsonl em uso
        self.versao = 0               # muda a cada evento: a página só redesenha quando muda
        self.mapa = descrever_mapa(config) if config else None
        self.modelo = None
        self.vivo = {}                # ao vivo: prontidão e situação da rodada, escritos pela ponte ROS

    @staticmethod
    def comandos(acao, corpo):
        """POST da página; ao vivo, a ponte ROS troca este método pelo dela."""
        return {'ok': False, 'erro': 'Reprodução de um registro: o painel não fala com o coordenador.'}

    def atualizar_vivo(self, **dados):
        with self.trava:
            if any(self.vivo.get(k) != v for k, v in dados.items()):
                self.vivo.update(dados)
                self.versao += 1

    def novo_registro(self, nome):
        with self.trava:
            antigo, self.estado, self.registro = self.estado, Estado(self.robos), nome
            for robo, r in antigo.robos.items():   # robô parado não republica a pose: guarda a última
                if robo in self.estado.robos:
                    self.estado.robos[robo].update(pose=r['pose'], yaw=r['yaw'])
            self.estado.pose_t.update(antigo.pose_t)
            self.versao += 1

    def pose(self, robo, x, y, yaw, agora=None):
        with self.trava:
            self.estado.aplicar_pose(robo, x, y, yaw, agora)
            self.versao += 1

    def resumo(self, dados):
        with self.trava:
            self.estado.aplicar_resumo(dados)
            self.versao += 1

    def evento(self, e):
        with self.trava:
            self.estado.aplicar(e)
            self.versao += 1
            config = e.get('config') if e.get('evento') == 'inicio' else None
        if config and (self.mapa is None or Path(self.mapa['config']).resolve() != (RAIZ / config).resolve()):
            try:   # rodada com outra config: o mapa segue o registro
                self.mapa = descrever_mapa(RAIZ / config)
            except (OSError, KeyError, ValueError) as erro:
                print(f'Mapa de {config} indisponível: {erro}', flush=True)

    def instantaneo(self):
        with self.trava:
            return {'versao': self.versao, 'modo': self.modo, 'registro': self.registro,
                    'vivo': dict(self.vivo), **self.estado.instantaneo(time.time())}


# ---------- fontes de eventos ----------

def ler_linhas(arquivo, posicao):
    """Linhas completas a partir de `posicao`; devolve (eventos, nova posição). Linha pela metade fica para depois."""
    with arquivo.open('rb') as f:
        f.seek(posicao)
        dados = f.read()
    fim = dados.rfind(b'\n') + 1
    eventos = []
    for linha in dados[:fim].decode('utf-8', 'replace').splitlines():
        try:
            eventos.append(json.loads(linha))
        except ValueError:
            pass
    return eventos, posicao + fim


def acompanhar(painel, pasta=LOGS, desde=0.0):
    """Ao vivo: segue o logs/missao-*.jsonl mais novo; um registro novo (nova rodada) recomeça o estado.
    `desde`: ignora registros anteriores (o painel que sobe a rodada não mostra a rodada de ontem)."""
    atual, posicao = None, 0
    while True:
        registros = sorted((p for p in pasta.glob('missao-*.jsonl') if p.stat().st_mtime >= desde),
                           key=lambda p: p.stat().st_mtime)
        if registros and registros[-1] != atual:
            atual, posicao = registros[-1], 0
            painel.novo_registro(atual.name)
        if atual is not None and atual.exists():
            eventos, posicao = ler_linhas(atual, posicao)
            for e in eventos:
                painel.evento(e)
        time.sleep(0.3)


def acompanhar_ambiente(painel, arquivo, ao_pronto):
    """--ambiente: segue o jsonl do script do host; itens vão para vivo['ambiente'], o desfecho para `ao_pronto`."""
    posicao, linhas, entregue = 0, [], False
    while not entregue:
        if arquivo.exists():
            novas, posicao = ler_linhas(arquivo, posicao)
            linhas += novas
            itens, desfecho = itens_ambiente(linhas)
            painel.atualizar_vivo(ambiente=itens)
            if desfecho:
                entregue = True
                ao_pronto(desfecho)
        time.sleep(0.5)


def reproduzir(painel, arquivo, velocidade):
    """Reprodução: os eventos do registro no ritmo do campo `t`, `velocidade` vezes mais rápido."""
    painel.novo_registro(arquivo.name)
    eventos, _ = ler_linhas(arquivo, 0)
    inicio, t0 = time.monotonic(), (eventos[0].get('t', 0.0) if eventos else 0.0)
    for e in eventos:
        espera = (e.get('t', 0.0) - t0) / velocidade - (time.monotonic() - inicio)
        if espera > 0:
            time.sleep(espera)
        painel.evento(e)
    print(f'Reprodução terminada: {len(eventos)} eventos.', flush=True)


def consultar_modelo(painel):
    """Nome do modelo servido pelo llama-server (troca de modelo aparece sozinha)."""
    while True:
        try:
            with urllib.request.urlopen(f'{LLM}/v1/models', timeout=2) as r:
                dados = json.load(r)['data']
            painel.modelo = dados[0]['id'] if dados else None
        except (OSError, ValueError, KeyError, IndexError):
            painel.modelo = None
        time.sleep(30)


# ---------- servidor HTTP ----------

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
            if caminho == '/mapa.json':
                return self._json(painel.mapa)
            if caminho == '/mapa.pgm' and painel.mapa and painel.mapa['pgm']:
                return self._arquivo(Path(painel.mapa['pgm']))
            if caminho == '/stream':
                return self._stream()
            achou = re.fullmatch(r'/camera/(\w+)', caminho)
            if achou and achou[1] in painel.cameras.robos:
                return self._mjpeg(achou[1])
            self.send_error(404)

        def do_POST(self):
            tamanho = int(self.headers.get('Content-Length') or 0)
            try:
                corpo = json.loads(self.rfile.read(tamanho) or b'{}')
            except ValueError:
                return self.send_error(400)
            acao = {'/comando': 'comando', '/nova_rodada': 'nova_rodada'}.get(self.path)
            if acao is None:
                return self.send_error(404)
            return self._json(painel.comandos(acao, corpo))

        def _resposta(self, dados, tipo, codigo=200):
            self.send_response(codigo)
            self.send_header('Content-Type', tipo)
            self.send_header('Content-Length', str(len(dados)))
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(dados)

        def _arquivo(self, alvo):
            self._resposta(alvo.read_bytes(), TIPOS.get(alvo.suffix, 'application/octet-stream'))

        def _json(self, obj, codigo=200):
            self._resposta(json.dumps(obj, ensure_ascii=False).encode(), 'application/json; charset=utf-8', codigo)

        def _stream(self):
            """Server-Sent Events, duas vezes por segundo: câmeras (se houver) sempre; o estado quando mudou,
            e a cada 2 s mesmo sem mudança, para a idade das poses andar na página."""
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            enviada, ultimo = None, 0.0
            try:
                while True:
                    pacote = {'modelo': painel.modelo}
                    if painel.cameras.robos:
                        pacote['cameras'] = painel.cameras.resumo()
                    if painel.versao != enviada or time.monotonic() - ultimo >= 2:
                        pacote['estado'] = painel.instantaneo()
                        enviada, ultimo = pacote['estado']['versao'], time.monotonic()
                    self.wfile.write(f'data: {json.dumps(pacote, ensure_ascii=False)}\n\n'.encode())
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


def interromper(*_):
    """SIGTERM (docker stop, kill) encerra como o Ctrl+C: a rodada filha recebe o mesmo cancelamento."""
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--config', help='YAML da missão (padrão: o do evento inicio, ou missao/config/lab.yaml)')
    parser.add_argument('--robos', default='robot1 robot2 robot3')
    parser.add_argument('--cameras', help='Robôs cuja câmera aparece (padrão: todos). Cada câmera puxa um JPEG pelo Wi-Fi; 11/12: uma só para poupar o PC')
    parser.add_argument('--sem-cameras', action='store_true',
                        help='Nenhuma câmera: só mapa, poses e conversa (padrão do scripts/painel.sh desde 14/12)')
    parser.add_argument('--porta', type=int, default=8090)
    parser.add_argument('--reproduzir', type=Path, help='Registro .jsonl a reproduzir, sem ROS')
    parser.add_argument('--velocidade', type=float, default=1.0, help='Na reprodução: vezes o tempo real')
    parser.add_argument('--sem-ros', action='store_true', help='Ao vivo, mas sem ligar ao ROS (só o registro)')
    parser.add_argument('--sem-rodada', action='store_true',
                        help='Não sobe a rodada: só acompanha a que foi subida pelo terminal')
    parser.add_argument('--ambiente', type=Path, help='jsonl do scripts/painel.sh (passos de preparo do ambiente); '
                        'ao vir {"pronto":true,"robos":[...]} sobe a rodada com esses robôs (vale mesmo com --sem-rodada)')
    parser.add_argument('--sem-llm', action='store_true', help='Repassado à rodada; tira a LLM da prontidão')
    parser.add_argument('--sem-visao', action='store_true', help='Repassado à rodada; tira a visão da prontidão')
    parser.add_argument('--visao', choices=('pc', 'robo'), help='Repassado à rodada: onde roda a visão (ADR-001)')
    args = parser.parse_args()

    robos = args.robos.split()
    config = args.config
    if args.reproduzir and not config:
        primeiro = next((e for e in ler_linhas(args.reproduzir, 0)[0] if e.get('evento') == 'inicio'), {})
        config = primeiro.get('config') and str(RAIZ / primeiro['config'])
    config = config or str(RAIZ / 'missao/config/lab.yaml')
    cameras = [] if args.sem_cameras else (args.cameras.split() if args.cameras else None)
    modo = 'reprodução' if args.reproduzir else 'ao vivo'
    try:
        painel = Painel(robos, config, modo, cameras)
    except (OSError, KeyError) as erro:   # ex.: mapa do maze, que só existe dentro do container
        print(f'Mapa de {config} indisponível ({erro}); o painel segue sem mapa.', flush=True)
        painel = Painel(robos, None, modo, cameras)
    if args.reproduzir and painel.mapa:
        painel.robos = robos = [r for r in painel.mapa['robos'] if r in robos] or robos

    # A porta primeiro: com outro painel no ar, para aqui, antes de subir ponte ROS e rodada.
    try:
        servidor = ThreadingHTTPServer(('127.0.0.1', args.porta), criar_handler(painel))
    except OSError as erro:
        raise SystemExit(f'Porta {args.porta} ocupada ({erro}): já há um painel no ar? Feche-o antes.')
    servidor.daemon_threads = True
    signal.signal(signal.SIGTERM, interromper)

    ponte, rodada = None, None
    if args.reproduzir:
        threading.Thread(target=reproduzir, args=(painel, args.reproduzir, args.velocidade), daemon=True).start()
    else:
        desde = 0.0 if args.sem_ros else time.time()   # sem rodada antiga na tela; rodada em andamento segue sendo escrita e aparece
        threading.Thread(target=acompanhar, args=(painel, LOGS, desde), daemon=True).start()
        threading.Thread(target=consultar_modelo, args=(painel,), daemon=True).start()
        if not args.sem_ros:
            from ponte_ros import PonteRos
            from rodada import Rodada
            if not args.sem_rodada and not args.ambiente:
                opcoes = [o for o, ligada in (('--sem-llm', args.sem_llm), ('--sem-visao', args.sem_visao)) if ligada]
                opcoes += ['--visao', args.visao] if args.visao and not args.sem_visao else []
                rodada = Rodada(str(Path(config).relative_to(RAIZ)) if Path(config).is_relative_to(RAIZ) else config,
                                robos, opcoes, ao_mudar=painel.atualizar_vivo)
            ponte = PonteRos(robos, painel, rodada, llm=None if args.sem_llm else LLM, visao=not args.sem_visao)
            painel.comandos = ponte.comandos
            if rodada:
                rodada.iniciar()
            if args.ambiente:   # F11 (11/12): com --sem-rodada junto, a rodada nunca subia
                def ao_pronto(d):
                    if not d.get('pronto'):
                        return painel.atualizar_vivo(rodada='falhou', rodada_texto='Ambiente não ficou pronto: ' + str(d.get('detalhe', '')))
                    aprovados = d.get('robos') or robos
                    ponte.robos_aprovados = aprovados
                    opcoes = [o for o, ligada in (('--sem-llm', args.sem_llm), ('--sem-visao', args.sem_visao)) if ligada]
                    opcoes += ['--visao', args.visao] if args.visao and not args.sem_visao else []
                    ponte.rodada = Rodada(str(Path(config).relative_to(RAIZ)) if Path(config).is_relative_to(RAIZ) else config,
                                          aprovados, opcoes, ao_mudar=painel.atualizar_vivo)
                    ponte.rodada.iniciar()
                threading.Thread(target=acompanhar_ambiente, args=(painel, args.ambiente, ao_pronto), daemon=True).start()
    print(f'Painel ({painel.modo}) em http://127.0.0.1:{args.porta}', flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        rodada = ponte.rodada if ponte else rodada
        if rodada:
            rodada.fechar()
        if ponte:
            ponte.fechar()


if __name__ == '__main__':
    main()
