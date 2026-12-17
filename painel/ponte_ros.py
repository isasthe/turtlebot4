"""Ligações ROS do painel (só no modo ao vivo): poses, estado da missão, comandos e câmeras.

No laboratório o JPEG da OAK-D (nn/passthrough, comprimido) é repassado sem decodificar, e as caixas
vêm do visao/no_camera.py; o navegador desenha as caixas. Na simulação, a imagem já anotada pelo
missao/percepcao_camera.py é comprimida aqui (cv2), porque não há tópico comprimido.
"""
import json
import subprocess
import threading
import time
import urllib.request
from math import atan2, degrees

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from rclpy.executors import SingleThreadedExecutor
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import String


class PonteRos:
    def __init__(self, robos, painel, rodada=None, llm=None, visao=True):
        """`rodada`: painel/rodada.Rodada, ou None se a rodada foi subida pelo terminal.
        `llm`: URL do llama-server a conferir na prontidão (None com --sem-llm)."""
        # Sem os tratadores do rclpy: o painel encerra pelo próprio Ctrl+C/SIGTERM (como o coordenador.py).
        rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
        self.no = rclpy.create_node('painel_missao')
        self.painel, self.robos, self.rodada, self.llm, self.visao = painel, robos, rodada, llm, visao
        self.ultima_pose = {}
        self.robos_aprovados = None   # --ambiente: só estes entram na prontidão
        cameras = painel.cameras
        # Mesma QoS do coordenador: o AMCL publica a pose com transient_local.
        qos_pose = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                              durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for r in robos:
            self.no.create_subscription(PoseWithCovarianceStamped, f'/{r}/amcl_pose',
                                        lambda msg, r=r: self._pose(r, msg), qos_pose)
            if r not in cameras.robos:
                continue          # sem câmera no painel: nenhum JPEG deste robô pelo Wi-Fi
            self.no.create_subscription(
                CompressedImage, f'/{r}/oakd/nn/passthrough/image_raw/compressed',
                lambda msg, r=r: cameras.quadro(r, msg.data), qos_profile_sensor_data)
            self.no.create_subscription(String, f'/{r}/visao/deteccoes', lambda msg, r=r: self._caixas(r, msg), 10)
            self.no.create_subscription(Image, f'/missao/{r}/deteccoes_imagem',
                                        lambda msg, r=r: self._imagem_crua(r, msg), qos_profile_sensor_data)
        self.no.create_subscription(String, '/missao/estado', self._resumo, 1)
        self.saida_comando = self.no.create_publisher(String, '/missao/comando', 10)
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.no)
        self.parar = threading.Event()
        self.threads = [threading.Thread(target=self.executor.spin, daemon=True),
                        threading.Thread(target=self._prontidao, daemon=True)]
        for t in self.threads:
            t.start()

    # ---------- entradas ----------

    def _pose(self, robo, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = degrees(atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))
        self.ultima_pose[robo] = agora = time.time()
        self.painel.pose(robo, p.x, p.y, yaw, agora)

    def _resumo(self, msg):
        try:
            self.painel.resumo(json.loads(msg.data))
        except ValueError:
            pass

    def _caixas(self, robo, msg):
        try:
            self.painel.cameras.deteccoes(robo, json.loads(msg.data))
        except ValueError:
            pass

    def _imagem_crua(self, robo, msg):
        import cv2
        import numpy as np
        imagem = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.width, -1)
        if msg.encoding == 'rgb8':
            imagem = cv2.cvtColor(imagem, cv2.COLOR_RGB2BGR)
        ok, jpeg = cv2.imencode('.jpg', imagem, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            self.painel.cameras.quadro(robo, jpeg.tobytes())

    # ---------- saídas ----------

    def comandos(self, acao, corpo):
        """POST da página: texto para o coordenador (como o falar.sh) ou uma nova rodada."""
        if acao == 'comando':
            texto = str(corpo.get('texto', '')).strip()
            if not texto:
                return {'ok': False, 'erro': 'Texto vazio.'}
            if self.no.count_subscribers('/missao/comando') == 0:
                return {'ok': False, 'erro': 'Coordenador fora do ar: nada ouve /missao/comando.'}
            self.saida_comando.publish(String(data=texto))
            return {'ok': True}
        if acao == 'nova_rodada':
            if self.rodada is None:
                return {'ok': False, 'erro': 'Painel aberto com --sem-rodada: suba a rodada pelo terminal.'}
            visao = corpo.get('visao')
            if visao not in (None, 'pc', 'robo'):
                return {'ok': False, 'erro': f'Visão desconhecida: {visao}'}
            if visao == 'robo' and not self.visao_no_robo_pronta():
                return {'ok': False, 'erro': 'Visão no robô indisponível: o passo visao não está ✅ em todos os robôs.'}
            if self.rodada.rodando():
                # PA8: só antes do pedido. Com a missão em andamento, a troca esperaria a próxima rodada.
                if self.painel.estado.missao['iniciada'] and self.painel.estado.missao['fim'] is None:
                    return {'ok': False, 'erro': 'Rodada em andamento: a visão muda na próxima.'}
                if visao is None or visao == self.rodada.visao:
                    return {'ok': True}
                self.rodada.fechar()      # a rodada só esperava o pedido: sobe de novo com a outra visão
            return self.rodada.iniciar(visao)
        if acao == 'parar':
            # Botão Parar (17/12): encerra a rodada como o Ctrl+C (coordenador e vigias cancelam as metas, os
            # robôs param onde estão). "parem todos" no chat segue como ordem por robô, que o prazo desfaz.
            if self.rodada is None or not self.rodada.rodando():
                return {'ok': False, 'erro': 'Nenhuma rodada no ar.'}
            self.rodada.fechar()
            return {'ok': True, 'texto': 'Rodada encerrada: robôs parados onde estão.'}
        if acao == 'desligar':
            # Botão Desligar (17/12), o `painel.sh --descer` de dentro do container: fecha a rodada e encerra o
            # `sleep infinity` que segura o isac-lab (lab.sh). O container (--rm) leva o Nav2 e o painel junto.
            # A LLM e a câmera no robô ficam: o container não alcança o host nem tem chave ssh.
            if self.rodada is not None and self.rodada.rodando():
                self.rodada.fechar()
            threading.Timer(1.0, lambda: subprocess.run(['pkill', '-TERM', '-f', '^sleep infinity$'])).start()
            return {'ok': True, 'texto': 'Desligando: rodada, Nav2, painel e container isac-lab. '
                                         'A LLM segue no PC (./scripts/descer.sh --tudo).'}
        return {'ok': False, 'erro': f'Ação desconhecida: {acao}'}

    def visao_no_robo_pronta(self):
        """PA8: `robo` só com o passo `visao` ✅ em todos os robôs ativos (o ambiente_lab.sh grava um por robô)."""
        itens = {i['item']: i.get('ok') for i in self.painel.vivo.get('ambiente') or []}
        return all(itens.get(f'visao: {r}') is True for r in (self.robos_aprovados or self.robos))

    def _prontidao(self):
        """Lista mostrada até o pedido: LLM, localização de cada robô, visão e a rodada esperando."""
        while not self.parar.is_set():
            itens = list(self.painel.vivo.get('ambiente') or [])
            ativos = self.robos_aprovados or self.robos
            if self.llm:
                try:
                    with urllib.request.urlopen(f'{self.llm}/health', timeout=2) as r:
                        ok = r.status == 200
                except OSError:
                    ok = False
                itens.append({'item': 'LLM', 'ok': ok, 'detalhe': '' if ok else 'sem resposta em /health'})
            for r in ativos:
                visto = self.ultima_pose.get(r)
                itens.append({'item': f'{r}: localização (amcl_pose)', 'ok': visto is not None,
                              'detalhe': '' if visto else 'nenhuma pose ainda'})
            if self.visao:
                n = self.no.count_publishers('/missao/observacao')
                # --visao pc: um só no_pc.py publica por todos os robôs; --visao robo: um no_camera.py por robô.
                pc = self.rodada is not None and self.rodada.visao == 'pc'
                precisa = 1 if pc else len(ativos)
                itens.append({'item': 'visão no PC' if pc else 'visão dos robôs', 'ok': n >= precisa,
                              'detalhe': f'{n} de {precisa} publicando em /missao/observacao'})
            ouvindo = self.no.count_subscribers('/missao/comando') > 0
            itens.append({'item': 'coordenador esperando o pedido', 'ok': ouvindo,
                          'detalhe': '' if ouvindo else 'ainda subindo'})
            self.painel.atualizar_vivo(prontidao=itens)
            self.parar.wait(2)

    def fechar(self):
        """Para as threads antes do rclpy: chamada ao ROS com o contexto desligado aborta o processo."""
        self.parar.set()
        self.executor.shutdown()
        for t in self.threads:
            t.join(timeout=5)
        self.no.destroy_node()
        rclpy.try_shutdown()
