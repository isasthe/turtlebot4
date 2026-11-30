"""Coordenador da missão: docas → busca distribuída → confirmação cruzada → docas.

Uso, no container (simulação):
    python3 missao/coordenador.py missao/config/maze.yaml \
        --pedido 'Encontre a garrafa amarela, a caixa vermelha, a mochila e o cone' \
        --ros-args -p use_sim_time:=true

Um cliente de ação por robô (Undock, NavigateToPose, Dock). O relógio é o do
ROS: tempo simulado no Gazebo e tempo real no robô físico. Observações chegam
em /missao/observacao como JSON {"robo", "objeto", "x", "y"} no referencial map.
"""

import argparse
import json
import sys
import threading
from datetime import datetime
from math import atan2, cos, degrees, radians, sin
from pathlib import Path
from time import monotonic

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import Point, PoseWithCovarianceStamped
from irobot_create_msgs.action import Dock, Undock
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import ColorRGBA, String
from visualization_msgs.msg import Marker, MarkerArray

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao import logica as L  # noqa: E402
from missao import llm  # noqa: E402
from missao.config import carregar_config  # noqa: E402
from missao.mapa import carregar  # noqa: E402

ESPERA_CONFIRMACAO = 10.0     # s parado no ponto de verificação aguardando a observação
CORES_OBJETO = {L.LOCALIZADO: (1.0, 0.85, 0.0), L.EM_CONFIRMACAO: (1.0, 0.45, 0.0),
                L.CONCLUIDO: (0.1, 0.8, 0.2)}


class Executor:
    """Uma ação ativa por robô. Resultados antigos são descartados pelo número da ordem."""

    def __init__(self, node, nome):
        self.nome = nome
        self.nav = ActionClient(node, NavigateToPose, f'/{nome}/navigate_to_pose')
        self.undock = ActionClient(node, Undock, f'/{nome}/undock')
        self.dock = ActionClient(node, Dock, f'/{nome}/dock')
        self.ordem = 0
        self.handle = None
        self.resultado = None     # (ordem, tipo, sucesso, status)

    def servidores(self, prazo):
        return all(c.wait_for_server(timeout_sec=prazo) for c in (self.nav, self.undock, self.dock))

    def _enviar(self, cliente, meta, tipo):
        self.ordem += 1
        ordem = self.ordem
        self.resultado = None

        def aceito(futuro):
            handle = futuro.result()
            if ordem != self.ordem:
                return
            if not handle.accepted:
                self.resultado = (ordem, tipo, False, 'rejeitada')
                return
            self.handle = handle
            handle.get_result_async().add_done_callback(lambda r: terminou(r))

        def terminou(futuro):
            if ordem != self.ordem:
                return
            status = futuro.result().status
            self.resultado = (ordem, tipo, status == GoalStatus.STATUS_SUCCEEDED, status)

        cliente.send_goal_async(meta).add_done_callback(aceito)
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
        self.ordem += 1
        if self.handle is not None:
            self.handle.cancel_goal_async()
            self.handle = None

    def colher(self):
        """Devolve o resultado da ordem atual uma única vez."""
        if self.resultado and self.resultado[0] == self.ordem:
            r, self.resultado = self.resultado, None
            self.handle = None
            return r
        return None


class Coordenador:
    def __init__(self, node, cfg, alvos, pedido, usar_llm, registro):
        self.node, self.cfg, self.pedido, self.usar_llm = node, cfg, pedido, usar_llm
        self.registro = registro
        mapa = carregar(cfg.mapa)
        self.areas = cfg.areas()
        self.m = L.Missao.criar(cfg, self.areas, alvos, visibilidade=mapa.visivel)
        self.exec = {r: Executor(node, r) for r in self.m.robos}
        self.espera = {}               # robo -> instante em que chegou para confirmar
        self.consulta = None           # thread da LLM em andamento
        self.resposta_llm = None
        self.encerrado = False
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.TRANSIENT_LOCAL)
        for r in self.m.robos:
            node.create_subscription(PoseWithCovarianceStamped, f'/{r}/amcl_pose',
                                     lambda msg, r=r: self.pose(r, msg), qos)
        node.create_subscription(String, '/missao/observacao', self.observacao, 20)
        self.marcadores = node.create_publisher(MarkerArray, '/missao/marcadores', 1)
        self.estado = node.create_publisher(String, '/missao/estado', 1)

    # ---------- utilidades ----------

    def agora(self):
        return self.node.get_clock().now().nanoseconds / 1e9

    def log(self, evento):
        if evento is None:
            return
        self.registro.write(json.dumps(evento, ensure_ascii=False) + '\n')
        self.registro.flush()
        dados = ' '.join(f'{k}={v}' for k, v in evento.items() if k not in ('t', 'evento'))
        print(f'{evento["t"]:7.1f}s {evento["evento"].upper()} {dados}', flush=True)

    def evento(self, tipo, **dados):
        self.log(self.m.registrar(self.agora(), tipo, **dados))

    def fase(self, robo, fase, **dados):
        self.m.robos[robo].fase = fase
        self.evento('fase', robo=robo, fase=fase, **dados)

    # ---------- entradas ----------

    def pose(self, robo, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = degrees(atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))
        self.m.atualizar_pose(robo, p.x, p.y, yaw)

    def observacao(self, msg):
        if self.m.inicio is None or self.encerrado:
            return
        try:
            d = json.loads(msg.data)
            robo, objeto, x, y = d['robo'], d['objeto'], float(d['x']), float(d['y'])
            if robo not in self.m.robos:
                raise ValueError(robo)
        except (ValueError, KeyError, TypeError) as erro:
            self.evento('observacao_invalida', erro=str(erro))
            return
        evento = self.m.observar(robo, objeto, x, y, self.agora())
        self.log(evento)
        if evento and evento['evento'] == 'concluido':
            # O verificador designado, se ainda a caminho ou esperando, volta à busca.
            verificador = self.m.objetos[objeto].verificador
            r = self.m.robos.get(verificador)
            if r and r.fase == L.CONFIRMANDO and r.tarefa and r.tarefa.objeto == objeto:
                self.espera.pop(verificador, None)
                self.exec[verificador].cancelar()
                r.tarefa = None
                self.fase(verificador, L.LIVRE, motivo=f'{objeto} confirmado por {robo}')
            self.priorizar()

    # ---------- LLM ----------

    def priorizar(self):
        if not self.usar_llm or self.consulta is not None:
            return
        resumo = {}
        for nome, area in self.areas.items():
            pontos = [p for p in self.m.pontos if p.area == nome]
            resumo[nome] = (f'{sum(not p.visitado for p in pontos)} de {len(pontos)} pontos sem visita; '
                            f'centro ({sum(p.x for p in pontos) / len(pontos):.1f}, '
                            f'{sum(p.y for p in pontos) / len(pontos):.1f})')
        situacao = {
            'robos': {r.nome: [round(v, 1) for v in r.pose[:2]] for r in self.m.robos.values()},
            'objetos': {o.id: o.estado for o in self.m.objetos.values()},
            'tempo_restante_s': round(self.m.restante(self.agora())),
        }

        def consultar():
            try:
                self.resposta_llm = ('ok', *llm.priorizar_areas(self.pedido, resumo, situacao))
            except Exception as erro:  # a missão segue sem a LLM
                self.resposta_llm = ('erro', str(erro), '')

        self.consulta = threading.Thread(target=consultar, daemon=True)
        self.consulta.start()

    def aplicar_llm(self):
        if self.consulta is None or self.consulta.is_alive():
            return
        self.consulta = None
        estado, valor, motivo = self.resposta_llm
        if estado == 'ok':
            self.m.prioridade = valor
            self.evento('prioridade_llm', ordem=valor, motivo=motivo)
        else:
            self.evento('llm_indisponivel', erro=valor[:120])

    # ---------- ciclo ----------

    def iniciar(self):
        for nome, ex in self.exec.items():
            if not ex.servidores(15):
                raise RuntimeError(f'Ações de {nome} indisponíveis')
        self.m.inicio = self.agora()
        self.evento('inicio', pedido=self.pedido, alvos=list(self.m.objetos),
                    limite=self.m.tempo['limite'])
        for nome, ex in self.exec.items():
            ex.desacoplar()
            self.fase(nome, L.SAINDO)
        self.priorizar()

    def voltar(self, robo, motivo):
        r = self.m.robos[robo]
        self.m.liberar_ponto(r.tarefa, False)
        if r.tarefa and r.tarefa.tipo == 'CONFIRMAR':
            self.m.confirmacao_falhou(r.tarefa.objeto, self.agora(), 'verificador voltou à doca')
        self.espera.pop(robo, None)
        ax, ay, ayaw = r.aproximacao
        r.tarefa = L.Tarefa('RETORNAR', ax, ay, ayaw, inicio=self.agora())
        self.exec[robo].navegar(ax, ay, ayaw)
        self.fase(robo, L.RETORNANDO, motivo=motivo)

    def passo(self):
        agora = self.agora()
        self.aplicar_llm()
        todos_concluidos = not self.m.pendentes()

        # 1. Resultados das ações.
        for nome, ex in self.exec.items():
            r = self.m.robos[nome]
            res = ex.colher()
            if res is None:
                continue
            _, tipo, ok, status = res
            if r.fase == L.SAINDO:
                if ok:
                    self.fase(nome, L.LIVRE)
                else:
                    r.falhas += 1
                    self.evento('falha', robo=nome, acao='desacoplar', status=status)
                    if r.falhas < 2:
                        ex.desacoplar()
                    else:
                        self.fase(nome, L.FALHA, motivo='desacoplamento')
            elif r.fase == L.BUSCANDO:
                self.m.liberar_ponto(r.tarefa, ok)
                if not ok:
                    self.evento('falha', robo=nome, acao='buscar', status=status, ponto=r.tarefa.ponto)
                r.tarefa = None
                r.fase = L.LIVRE
            elif r.fase == L.CONFIRMANDO:
                if ok:
                    self.espera[nome] = agora
                    self.evento('chegou_para_confirmar', robo=nome, objeto=r.tarefa.objeto)
                else:
                    self.m.confirmacao_falhou(r.tarefa.objeto, agora, f'navegação status {status}')
                    r.tarefa = None
                    self.fase(nome, L.LIVRE)
            elif r.fase == L.RETORNANDO:
                if not ok:
                    self.evento('falha', robo=nome, acao='retornar', status=status)
                # Mesmo sem chegar à aproximação, o Dock procura a doca visível.
                ex.acoplar()
                self.fase(nome, L.ACOPLANDO)
            elif r.fase == L.ACOPLANDO:
                if ok:
                    r.tarefa = None
                    self.fase(nome, L.ACOPLADO, restante=round(self.m.restante(agora), 1))
                else:
                    r.falhas += 1
                    self.evento('falha', robo=nome, acao='acoplar', status=status)
                    if r.falhas < 3:
                        self.voltar(nome, 'nova tentativa de acoplar')
                    else:
                        self.fase(nome, L.FALHA, motivo='acoplamento')

        # 2. Espera no ponto de verificação.
        for nome, chegada in list(self.espera.items()):
            r = self.m.robos[nome]
            if agora - chegada > ESPERA_CONFIRMACAO:
                del self.espera[nome]
                self.m.confirmacao_falhou(r.tarefa.objeto, agora, 'sem observação no ponto')
                r.tarefa = None
                self.fase(nome, L.LIVRE)

        # 3. Prazo: quem precisa voltar volta, independentemente da LLM.
        for nome, r in self.m.robos.items():
            if r.fase in (L.BUSCANDO, L.CONFIRMANDO, L.LIVRE) and (
                    todos_concluidos or self.m.precisa_voltar(nome, agora)):
                self.exec[nome].cancelar()
                self.voltar(nome, 'todos concluídos' if todos_concluidos else 'prazo')

        # 4. Confirmações pendentes têm prioridade sobre a busca.
        for alvo in self.m.objetos.values():
            if alvo.estado != L.LOCALIZADO:
                continue
            escolha = self.m.escolher_verificador(alvo.id, agora)
            if escolha is None:
                continue
            nome, tarefa = escolha
            r = self.m.robos[nome]
            self.log(self.m.eventos[-1])
            if r.fase == L.BUSCANDO:
                self.m.liberar_ponto(r.tarefa, False)
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)   # substitui a meta atual
            self.fase(nome, L.CONFIRMANDO, objeto=alvo.id)

        # 5. Robôs livres recebem o próximo ponto de busca.
        for nome, r in self.m.robos.items():
            if r.fase != L.LIVRE:
                continue
            tarefa = self.m.proxima_busca(nome, agora)
            if tarefa is None:
                self.voltar(nome, 'sem ponto que caiba no prazo')
                continue
            r.tarefa = tarefa
            self.exec[nome].navegar(tarefa.x, tarefa.y, tarefa.yaw)
            r.fase = L.BUSCANDO
            ponto = self.m.pontos[tarefa.ponto]
            self.evento('busca', robo=nome, ponto=ponto.indice, area=ponto.area,
                        x=ponto.x, y=ponto.y)

        if all(r.fase in (L.ACOPLADO, L.FALHA) for r in self.m.robos.values()):
            self.encerrado = True

    def publicar(self):
        agora = self.agora()
        resumo = self.m.resumo(agora)
        self.estado.publish(String(data=json.dumps(resumo, ensure_ascii=False)))
        marcas = MarkerArray()
        cabecalho = dict(frame_id='map')

        def marca(ident, tipo, escala, cor, x=0.0, y=0.0, z=0.1, texto=''):
            m = Marker()
            m.header.frame_id = cabecalho['frame_id']
            m.ns, m.id, m.type, m.action = 'missao', ident, tipo, Marker.ADD
            m.pose.position.x, m.pose.position.y, m.pose.position.z = x, y, z
            m.pose.orientation.w = 1.0
            m.scale.x = m.scale.y = m.scale.z = escala
            m.color = ColorRGBA(r=cor[0], g=cor[1], b=cor[2], a=1.0)
            m.text = texto
            marcas.markers.append(m)
            return m

        livres = marca(0, Marker.POINTS, 0.12, (0.2, 0.5, 1.0))
        vistos = marca(1, Marker.POINTS, 0.12, (0.6, 0.6, 0.6))
        for p in self.m.pontos:
            (vistos if p.visitado else livres).points.append(Point(x=p.x, y=p.y, z=0.05))
        for i, o in enumerate(self.m.objetos.values()):
            if o.relato is None:
                continue
            x, y = o.relato['x'], o.relato['y']
            marca(10 + 2 * i, Marker.CYLINDER, 0.35, CORES_OBJETO[o.estado], x, y, 0.2)
            marca(11 + 2 * i, Marker.TEXT_VIEW_FACING, 0.35, (1.0, 1.0, 1.0), x, y, 0.8,
                  f'{o.id}: {o.estado}')
        for i, r in enumerate(self.m.robos.values()):
            marca(30 + i, Marker.TEXT_VIEW_FACING, 0.3, (1.0, 1.0, 0.6), r.pose[0], r.pose[1], 0.6,
                  f'{r.nome} {r.fase}')
        concluidos = sum(o.estado == L.CONCLUIDO for o in self.m.objetos.values())
        xs = [p.x for p in self.m.pontos]
        ys = [p.y for p in self.m.pontos]
        marca(40, Marker.TEXT_VIEW_FACING, 0.6, (1.0, 1.0, 1.0), (min(xs) + max(xs)) / 2,
              max(ys) + 1.5, 0.5,
              f'Restante {max(0, resumo["restante"]):.0f} s | concluídos {concluidos}/{len(self.m.objetos)}'
              f' | cobertura {resumo["cobertura"] * 100:.0f}%')
        self.marcadores.publish(marcas)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('config')
    parser.add_argument('--pedido', required=True, help='Pedido em linguagem natural')
    parser.add_argument('--sem-llm', action='store_true', help='Usa só as regras determinísticas')
    parser.add_argument('--limite', type=float, help='Substitui o limite de tempo da configuração')
    args, ros_args = parser.parse_known_args()

    cfg = carregar_config(args.config)
    if args.limite:
        cfg.tempo['limite'] = args.limite
    if args.sem_llm:
        alvos, origem = llm.alvos_por_palavras(args.pedido, cfg.catalogo), 'regra: --sem-llm'
    else:
        alvos, origem = llm.interpretar_pedido(args.pedido, cfg.catalogo)
    print(f'Alvos ({origem}): {", ".join(alvos) or "nenhum"}', flush=True)
    if not alvos:
        raise SystemExit('Nenhum objeto do catálogo reconhecido no pedido.')

    logs = Path(__file__).resolve().parent.parent / 'logs'
    logs.mkdir(exist_ok=True)
    arquivo = logs / f'missao-{datetime.now():%Y%m%d-%H%M%S}.jsonl'
    print(f'Registro: {arquivo}', flush=True)

    rclpy.init(args=['--ros-args', *[a for a in ros_args if a != '--ros-args']],
               signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('coordenador_missao')
    with arquivo.open('w', encoding='utf-8') as registro:
        c = Coordenador(node, cfg, alvos, args.pedido, not args.sem_llm, registro)
        c.evento('interpretacao', origem=origem, alvos=alvos)
        try:
            # Com tempo simulado, espere o /clock antes de marcar o início.
            while c.agora() == 0.0:
                rclpy.spin_once(node, timeout_sec=0.2)
            c.iniciar()
            ultimo, proximo_passo = 0.0, 0.0
            while not c.encerrado:
                rclpy.spin_once(node, timeout_sec=0.1)
                # O /clock acorda o laço centenas de vezes por segundo; decida a 5 Hz.
                if monotonic() < proximo_passo:
                    continue
                proximo_passo = monotonic() + 0.2
                c.passo()
                if c.agora() - ultimo >= 1.0:
                    ultimo = c.agora()
                    c.publicar()
                if c.m.restante(c.agora()) < -120:
                    raise RuntimeError('Prazo excedido em mais de 2 min sem todos acoplados')
            c.publicar()
            resumo = c.m.resumo(c.agora())
            acoplados = [r.nome for r in c.m.robos.values() if r.fase == L.ACOPLADO]
            valido = len(acoplados) == len(c.m.robos) and resumo['restante'] >= 0
            c.evento('fim', valido=valido, concluidos=[o.id for o in c.m.objetos.values()
                                                       if o.estado == L.CONCLUIDO],
                     acoplados=acoplados, cobertura=resumo['cobertura'])
        except (KeyboardInterrupt, RuntimeError) as erro:
            c.evento('interrompido', motivo=str(erro) or 'Ctrl+C')
            for ex in c.exec.values():
                ex.cancelar()
            for _ in range(20):
                rclpy.spin_once(node, timeout_sec=0.1)
            raise SystemExit(1) from None
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == '__main__':
    main()
