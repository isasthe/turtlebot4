"""Coordenador da missão: docas → busca distribuída → confirmação cruzada → docas.

Uso, no container (simulação):
    python3 missao/coordenador.py missao/config/maze.yaml \
        --pedido 'Encontre o hidrante vermelho, a caixa de papelão marrom, o extintor vermelho e o cone de sinalização' \
        --ros-args -p use_sim_time:=true

Um cliente de ação por robô (Undock, NavigateToPose, Dock). O relógio é o do
ROS: tempo simulado no Gazebo e tempo real no robô físico. Observações chegam
em /missao/observacao como JSON {"robo", "objeto", "x", "y", "distancia"?, "cor"?} no referencial map;
com "pista": true, o objeto apareceu num quadro só e o robô que busca vira para ele (ciclo.pista).
As decisões ficam em missao/ciclo.py e missao/logica.py.
"""

import argparse
import json
import sys
from datetime import datetime
from math import atan2, cos, degrees, radians, sin
from pathlib import Path
from time import monotonic
from uuid import uuid4

import numpy as np

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Point, PoseWithCovarianceStamped
from irobot_create_msgs.action import Dock, Undock
from irobot_create_msgs.msg import DockStatus
from nav_msgs.msg import Odometry
from nav2_msgs.action import NavigateToPose
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import ColorRGBA, String
from visualization_msgs.msg import Marker, MarkerArray

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao import logica as L  # noqa: E402
from missao import llm  # noqa: E402
from missao import orquestrador as O  # noqa: E402
from missao.ciclo import Ciclo, criar_missao  # noqa: E402
from missao.config import carregar_config  # noqa: E402

CORES_OBJETO = {L.LOCALIZADO: (1.0, 0.85, 0.0), L.EM_CONFIRMACAO: (1.0, 0.45, 0.0),
                L.CONCLUIDO: (0.1, 0.8, 0.2)}


class AcaoLeve:
    """Cliente de ação pelos serviços do protocolo (send_goal, get_result, cancel_goal).

    O ActionClient do rclpy assina o feedback e o status da ação. O bt_navigator
    publica feedback a ~100 Hz por robô, que o coordenador não usa: eram ~300
    mensagens/s desserializadas em Python e, no laboratório, tráfego no Wi-Fi.
    """

    def __init__(self, node, tipo, nome):
        impl = tipo.Impl
        self.tipo = tipo
        self.envio = node.create_client(impl.SendGoalService, f'{nome}/_action/send_goal')
        self.resultado = node.create_client(impl.GetResultService, f'{nome}/_action/get_result')
        self.cancelamento = node.create_client(impl.CancelGoalService, f'{nome}/_action/cancel_goal')

    def esperar(self, prazo):
        return all(c.wait_for_service(timeout_sec=prazo)
                   for c in (self.envio, self.resultado, self.cancelamento))

    def enviar(self, meta, ao_aceitar, ao_terminar):
        pedido = self.tipo.Impl.SendGoalService.Request()
        pedido.goal_id.uuid = np.frombuffer(uuid4().bytes, dtype=np.uint8)
        pedido.goal = meta

        def aceito(futuro):
            resposta = futuro.result()
            ao_aceitar(bool(resposta and resposta.accepted))
            if resposta and resposta.accepted:
                consulta = self.tipo.Impl.GetResultService.Request()
                consulta.goal_id = pedido.goal_id
                self.resultado.call_async(consulta).add_done_callback(
                    lambda f: ao_terminar(f.result().status if f.result() else GoalStatus.STATUS_UNKNOWN))

        self.envio.call_async(pedido).add_done_callback(aceito)
        return pedido.goal_id

    def cancelar(self, goal_id):
        pedido = self.tipo.Impl.CancelGoalService.Request()
        pedido.goal_info.goal_id = goal_id
        self.cancelamento.call_async(pedido)

    def cancelar_todas(self):
        """Cancela todas as metas do servidor (goal_id e stamp zerados, pelo protocolo de ações)."""
        self.cancelamento.call_async(self.tipo.Impl.CancelGoalService.Request())


class Executor:
    """Uma ação ativa por robô. Resultados antigos são descartados pelo número da ordem."""

    def __init__(self, node, nome, esperar_camera=False):
        self.nome = nome
        self.nav = AcaoLeve(node, NavigateToPose, f'/{nome}/navigate_to_pose')
        self.undock = AcaoLeve(node, Undock, f'/{nome}/undock')
        self.dock = AcaoLeve(node, Dock, f'/{nome}/dock')
        # Prova de saída e de acoplamento quando a resposta do Undock/Dock se perde (10/12, ciclo.py).
        self.acoplado = None      # is_docked do último /robotN/dock_status; None até a primeira mensagem
        self.doca_visivel = None  # dock_visible do mesmo tópico: vai no evento de início do acoplamento (17/12)
        node.create_subscription(DockStatus, f'/{nome}/dock_status',
                                 lambda m: self.__dict__.update(acoplado=bool(m.is_docked),
                                                                doca_visivel=bool(m.dock_visible)),
                                 qos_profile_sensor_data)
        # Prova de que os dados do robô chegam ao PC (ciclo.SEM_DADOS_S; o B6 de 17/12 congelou o robot1).
        self.odom_em = None
        node.create_subscription(Odometry, f'/{nome}/odom',
                                 lambda m: setattr(self, 'odom_em', monotonic()), qos_profile_sensor_data)
        # 18/12: a câmera fica parada na doca e só entrega o 1º quadro ~14 s depois do undock; o robot3 passou pelo
        # 1º ponto, junto do urso, sem imagem. Com câmera, o 1º ponto de busca espera o 1º quadro (ciclo.ESPERA_CAMERA).
        self.quadro_em = None if esperar_camera else 0.0
        if esperar_camera:
            node.create_subscription(String, f'/{nome}/visao/deteccoes',
                                     lambda m: setattr(self, 'quadro_em', monotonic()), 10)
        self.ordem = 0
        self.ativa = None         # (cliente, goal_id) da ação em andamento
        self.cancelar_pendente = None
        self.resultado = None     # (ordem, tipo, sucesso, status)

    def camera_pronta(self):
        """True depois do 1º quadro processado pela visão (ou sem --esperar-camera)."""
        return self.quadro_em is not None

    def sem_dados_ha(self):
        """Segundos desde o último odom; None antes do primeiro (robô que nunca mandou não é julgado aqui)."""
        return None if self.odom_em is None else monotonic() - self.odom_em

    def servidores(self, prazo):
        return all(c.esperar(prazo) for c in (self.nav, self.undock, self.dock))

    def _enviar(self, cliente, meta, tipo):
        # Meta nova no mesmo servidor substitui a anterior (preempção do Nav2): não cancele,
        # pois o cancelamento chegaria depois e abortaria a meta nova (status 6).
        # Ação ativa em outro servidor (Undock/Dock da Create 3) é cancelada: senão disputa a base
        # com o Nav2 (11/12 17:40).
        if self.ativa is not None and self.ativa[0] is not cliente:
            self.ativa[0].cancelar(self.ativa[1])
        if self.cancelar_pendente is not None and self.cancelar_pendente[0] is not cliente:
            self.cancelar_pendente[0].cancelar(self.cancelar_pendente[1])
        self.cancelar_pendente = None
        self.ordem += 1
        ordem = self.ordem
        self.resultado = None

        def aceito(ok):
            if ordem == self.ordem and not ok:
                self.ativa = None
                self.resultado = (ordem, tipo, False, 'rejeitada')

        def terminou(status):
            if ordem == self.ordem:
                self.ativa = None
                self.resultado = (ordem, tipo, status == GoalStatus.STATUS_SUCCEEDED, status)

        self.ativa = (cliente, cliente.enviar(meta, aceito, terminou))
        return ordem

    def navegar(self, x, y, yaw):
        meta = NavigateToPose.Goal()
        meta.pose.header.frame_id = 'map'
        meta.pose.pose.position.x, meta.pose.pose.position.y = float(x), float(y)
        meta.pose.pose.orientation.z = sin(radians(yaw) / 2)
        meta.pose.pose.orientation.w = cos(radians(yaw) / 2)
        return self._enviar(self.nav, meta, 'navegar')

    def desacoplar(self):
        return self._enviar(self.undock, Undock.Goal(), 'desacoplar')

    def acoplar(self):
        return self._enviar(self.dock, Dock.Goal(), 'acoplar')

    def cancelar(self):
        """Adia o cancelamento até o fim do passo; uma meta nova o dispensa."""
        self.ordem += 1
        if self.ativa is not None:
            self.cancelar_pendente = self.ativa
            self.ativa = None

    def cancelar_acoplamento(self):
        """Encerra um Dock que ficou rodando na Create 3 ("docking behavior already running")."""
        self.dock.cancelar_todas()

    def processar(self):
        """Envia o cancelamento adiado, se nenhuma meta nova o substituiu."""
        if self.cancelar_pendente is not None:
            cliente, goal_id = self.cancelar_pendente
            cliente.cancelar(goal_id)
            self.cancelar_pendente = None

    def colher(self):
        """Devolve o resultado da ordem atual uma única vez."""
        if self.resultado and self.resultado[0] == self.ordem:
            r, self.resultado = self.resultado, None
            return r
        return None


class Ros:
    """Ligações ROS do coordenador: poses, observações, marcadores e estado."""

    def __init__(self, node, ciclo):
        self.node, self.c = node, ciclo
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for r in ciclo.m.robos:
            node.create_subscription(PoseWithCovarianceStamped, f'/{r}/amcl_pose',
                                     lambda msg, r=r: self.pose(r, msg), qos)
        node.create_subscription(String, '/missao/observacao', self.observacao, 20)
        # Operador: comandos em português a qualquer momento; respostas do orquestrador.
        node.create_subscription(String, '/missao/comando', lambda msg: ciclo.comando(msg.data), 10)
        self.resposta = node.create_publisher(String, '/missao/resposta', 10)
        ciclo.ao_responder = self.responder
        self.marcadores = node.create_publisher(MarkerArray, '/missao/marcadores', 1)
        self.estado = node.create_publisher(String, '/missao/estado', 1)

    def responder(self, texto, para=None):
        # JSON: {"texto", "para"}; "para" é o comando do operador respondido (ou null).
        self.resposta.publish(String(data=json.dumps({'texto': texto, 'para': para}, ensure_ascii=False)))
        print(f'>>> {texto}', flush=True)

    def pose(self, robo, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = degrees(atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))
        self.c.m.atualizar_pose(robo, p.x, p.y, yaw)

    def observacao(self, msg):
        try:
            d = json.loads(msg.data)
            robo, objeto, x, y = d['robo'], d['objeto'], float(d['x']), float(d['y'])
        except (ValueError, KeyError, TypeError) as erro:
            self.c.evento('observacao_invalida', erro=str(erro))
            return
        if d.get('pista'):               # 1 quadro só (visao/comum.py): o robô vira para ela e olha (C6)
            self.c.pista(robo, objeto, x, y)
            return
        distancia = d.get('distancia')   # opcional: sem ela vale o alcance (pior caso)
        self.c.observacao(robo, objeto, x, y, None if distancia is None else float(distancia), d.get('cor'))

    def publicar(self):
        m = self.c.m
        resumo = {**m.resumo(self.c.agora()), 'cores': self.c.cores}
        self.estado.publish(String(data=json.dumps(resumo, ensure_ascii=False)))
        marcas = MarkerArray()

        def marca(ident, tipo, escala, cor, x=0.0, y=0.0, z=0.1, texto=''):
            k = Marker()
            k.header.frame_id = 'map'
            k.ns, k.id, k.type, k.action = 'missao', ident, tipo, Marker.ADD
            k.pose.position.x, k.pose.position.y, k.pose.position.z = x, y, z
            k.pose.orientation.w = 1.0
            k.scale.x = k.scale.y = k.scale.z = escala
            k.color = ColorRGBA(r=cor[0], g=cor[1], b=cor[2], a=1.0)
            k.text = texto
            marcas.markers.append(k)
            return k

        livres = marca(0, Marker.POINTS, 0.12, (0.2, 0.5, 1.0))
        vistos = marca(1, Marker.POINTS, 0.12, (0.6, 0.6, 0.6))
        for p in m.pontos:
            (vistos if p.visitado else livres).points.append(Point(x=p.x, y=p.y, z=0.05))
        for i, o in enumerate(m.objetos.values()):
            if o.relato is None:
                continue
            x, y = o.relato['x'], o.relato['y']
            marca(10 + 2 * i, Marker.CYLINDER, 0.35, CORES_OBJETO[o.estado], x, y, 0.2)
            marca(11 + 2 * i, Marker.TEXT_VIEW_FACING, 0.35, (1.0, 1.0, 1.0), x, y, 0.8,
                  f'{o.id}: {o.estado}')
        for i, r in enumerate(m.robos.values()):
            marca(30 + i, Marker.TEXT_VIEW_FACING, 0.3, (1.0, 1.0, 0.6), r.pose[0], r.pose[1], 0.6,
                  f'{r.nome} {r.fase} {r.area or ""}')
            if r.tarefa is not None:
                marca(34 + i, Marker.SPHERE, 0.25, (1.0, 0.2, 0.8), r.tarefa.x, r.tarefa.y, 0.15)
        concluidos = sum(o.estado == L.CONCLUIDO for o in m.objetos.values())
        xs, ys = [p.x for p in m.pontos], [p.y for p in m.pontos]
        marca(40, Marker.TEXT_VIEW_FACING, 0.6, (1.0, 1.0, 1.0), (min(xs) + max(xs)) / 2,
              max(ys) + 1.5, 0.5,
              f'Restante {max(0, resumo["restante"]):.0f} s | concluidos {concluidos}/{len(m.objetos)}'
              f' | cobertura {resumo["cobertura"] * 100:.0f}%')
        # Requisito 8 (supervisão numa só visão): a última decisão da LLM, abaixo do placar.
        decisao = next((e for e in reversed(m.eventos) if e['evento'] == 'decisao_llm'), None)
        if decisao:
            marca(41, Marker.TEXT_VIEW_FACING, 0.4, (0.7, 0.9, 1.0), (min(xs) + max(xs)) / 2,
                  max(ys) + 0.8, 0.5,
                  f'LLM ({decisao["t"]:.0f} s, {decisao["segundos"]:.0f} s): ' + ', '.join(decisao['acoes'])[:90])
        self.marcadores.publish(marcas)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--pedido', help='Pedido inicial em português. Sem ele, espera o primeiro '
                                          'comando em /missao/comando (./scripts/falar.sh).')
    parser.add_argument('--sem-llm', action='store_true', help='Usa só as regras determinísticas')
    parser.add_argument('--esperar-camera', action='store_true',
                        help='Câmera real: o 1º ponto de cada robô espera o 1º quadro em /robotN/visao/deteccoes')
    parser.add_argument('--limite', type=float, help='Substitui o limite de tempo da configuração')
    parser.add_argument('--estrategia', choices=L.ESTRATEGIAS,
                        help='Substitui a estratégia de busca da configuração')
    args, ros_args = parser.parse_known_args()

    cfg = carregar_config(args.config)
    if args.limite:
        cfg.tempo['limite'] = args.limite
    estrategia = args.estrategia or cfg.estrategia
    if args.sem_llm and estrategia == 'llm':
        estrategia = 'gulosa'
    alvos, origem = [], ''
    if args.pedido:
        if args.sem_llm:
            alvos, origem = llm.alvos_por_palavras(args.pedido, cfg.catalogo), 'regra: --sem-llm'
        else:
            alvos, origem = llm.interpretar_pedido(args.pedido, cfg.catalogo)
        alvos = llm.com_repetidos(alvos, args.pedido, cfg.catalogo)
        print(f'Alvos ({origem}): {", ".join(alvos) or "nenhum"}', flush=True)
        if not alvos:
            raise SystemExit('Nenhum objeto do catálogo reconhecido no pedido.')

    print('Calculando distâncias pelo mapa...', flush=True)
    missao, areas, _ = criar_missao(cfg, alvos, estrategia)

    logs = Path(__file__).resolve().parent.parent / 'logs'
    logs.mkdir(exist_ok=True)
    arquivo = logs / f'missao-{datetime.now():%Y%m%d-%H%M%S}.jsonl'
    print(f'Registro: {arquivo}', flush=True)

    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']],
               signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('coordenador_missao')
    # Executor próprio: rclpy.spin_once(node) adiciona e remove o nó a cada chamada.
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    executores = {r: Executor(node, r, args.esperar_camera) for r in missao.robos}
    orquestrar = {'llm': O.consultar, 'plano': O.decidir_sem_llm}.get(estrategia)
    # Comando que as regras não entendem: a LLM classifica e o código executa (ADR-002, ligado em 15/12).
    # Latência aceita até 4,5 s (16/12, E18; o LL11 pedia 3 s): rever depois da 1ª rodada real.
    classificar = ((lambda texto: llm.classificar_comando(texto, cfg.catalogo, list(missao.robos), cfg.lugares, tempo=10))
                   if estrategia == 'llm' else None)
    with arquivo.open('w', encoding='utf-8') as registro:
        ciclo = Ciclo(missao, executores, lambda: node.get_clock().now().nanoseconds / 1e9,
                      registro, args.pedido or '',
                      None if args.sem_llm or orquestrar else llm.priorizar_areas, areas,
                      orquestrar=orquestrar, descricoes=cfg.descricoes(), catalogo=cfg.catalogo,
                      config=args.config, classificar=classificar)
        ros = Ros(node, ciclo)
        try:
            for nome, ex in executores.items():
                if not ex.servidores(45):   # 15 s não bastou para achar as ações do robot1 no Discovery Server (10/12)
                    raise RuntimeError(f'Ações de {nome} indisponíveis')
            # Com tempo simulado, espere o /clock antes de marcar o início.
            while ciclo.agora() == 0.0:
                executor.spin_once(timeout_sec=0.2)
            if args.pedido:
                ciclo.evento('interpretacao', origem=origem, alvos=alvos)
                ciclo.iniciar()
            else:
                print('Aguardando o pedido em /missao/comando (./scripts/falar.sh "encontre a mochila")',
                      flush=True)
                while missao.inicio is None:
                    executor.spin_once(timeout_sec=0.2)
            ultimo, proximo_passo = 0.0, 0.0
            while not ciclo.encerrado:
                executor.spin_once(timeout_sec=0.1)
                # O /clock acorda o laço centenas de vezes por segundo; decida a 5 Hz.
                if monotonic() < proximo_passo:
                    continue
                proximo_passo = monotonic() + 0.2
                ciclo.passo()
                if ciclo.agora() - ultimo >= 1.0:
                    ultimo = ciclo.agora()
                    ros.publicar()
            ros.publicar()
            ciclo.finalizar()
        except (KeyboardInterrupt, RuntimeError) as erro:
            ciclo.evento('interrompido', motivo=str(erro) or 'Ctrl+C')
            for ex in executores.values():
                ex.cancelar()
            for _ in range(20):
                executor.spin_once(timeout_sec=0.1)
            raise SystemExit(1) from None
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == '__main__':
    main()
