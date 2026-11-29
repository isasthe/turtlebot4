"""Ensaio de busca e dupla verificação com três TurtleBots no maze."""

import json
from dataclasses import dataclass
from itertools import cycle
from math import cos, hypot, isfinite, radians, sin
from time import monotonic

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import String


ENTRADA = (-2.55, -0.55, -90)
SAIDA = (-2.55, -2.72, -90)
ESTACIONAR = (-4.3, -2.72, 180)
ESPERA = (-3.55, 0.27, 0)
VARREDURA = ((8.35, -2.75, 0), (8.35, -0.65, 90),
            (4.9, -0.65, 180), (4.9, -2.75, -90))
OBSERVACOES = '/ensaio/observacao'


@dataclass
class Movimento:
    trecho: str
    resposta: object
    prazo: float
    resultado: object = None


class Ensaio:
    def __init__(self, node):
        self.node = node
        self.clientes = {
            robo: ActionClient(node, NavigateToPose, f'/{robo}/navigate_to_pose')
            for robo in ('robot1', 'robot2', 'robot3')
        }
        self.movimentos = {}
        self.passagem = None
        self.robot2_pronto = False
        self.pode_relatar = False
        self.pode_confirmar = False
        self.achado = None
        self.confirmado = False
        self.feedback_durante_verificacao = False
        self.varredura = cycle(VARREDURA)
        self.inicio = monotonic()
        node.create_subscription(String, OBSERVACOES, self.observar, 10)

    def log(self, mensagem):
        print(f'{monotonic() - self.inicio:7.1f}s {mensagem}', flush=True)

    def feedback(self, robo):
        if (robo == 'robot3' and self.passagem == 'robot2'
                and not self.feedback_durante_verificacao):
            self.feedback_durante_verificacao = True
            self.log('robot3 segue em varredura enquanto robot2 verifica')

    def mover(self, robo, trecho, ponto):
        x, y, yaw = ponto
        meia_volta = radians(yaw) / 2
        meta = NavigateToPose.Goal()
        meta.pose.header.frame_id = 'map'
        meta.pose.pose.position.x, meta.pose.pose.position.y = x, y
        meta.pose.pose.orientation.z = sin(meia_volta)
        meta.pose.pose.orientation.w = cos(meia_volta)
        resposta = self.clientes[robo].send_goal_async(
            meta, feedback_callback=lambda _: self.feedback(robo),
        )
        self.movimentos[robo] = Movimento(trecho, resposta, monotonic() + 240)
        self.log(f'{robo} inicia {trecho} em ({x}, {y})')

    def reservar(self, robo):
        if self.passagem is not None:
            raise RuntimeError(f'Passagem ainda ocupada por {self.passagem}')
        self.passagem = robo
        self.log(f'PASSAGEM reservada para {robo}')

    def liberar(self, robo):
        if self.passagem != robo:
            raise RuntimeError(f'{robo} tentou liberar passagem sem reserva')
        self.passagem = None
        self.log(f'PASSAGEM liberada por {robo}')

    def observar(self, mensagem):
        try:
            dados = json.loads(mensagem.data)
            robo, objeto = dados['robo'], dados['objeto'].strip().casefold()
            x, y = dados['x'], dados['y']
            if not objeto or any(type(n) not in (float, int) or not isfinite(n) for n in (x, y)):
                raise ValueError
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            self.log('Observação ignorada. Use robo, objeto, x e y.')
            return
        if (self.pode_relatar and self.achado is None and robo == 'robot1'
                and hypot(x - SAIDA[0], y - SAIDA[1]) <= 0.4):
            self.achado = objeto, x, y
            self.log(f'ACHADO simulado por robot1: {objeto} em ({x}, {y})')
            if self.passagem:
                self.log(f'robot2 aguarda a liberação da passagem por {self.passagem}')
        elif self.pode_confirmar and not self.confirmado and robo == 'robot2':
            alvo, ax, ay = self.achado
            if objeto == alvo and hypot(x - ax, y - ay) <= 0.4:
                self.confirmado = True
                self.log(f'CONFIRMADO por robot2: {objeto} em ({x}, {y})')
            else:
                self.log('Observação de robot2 diverge do objeto ou da posição relatada')
        else:
            self.log('Observação fora da etapa, da região ou do robô esperado')

    def concluir(self, robo, trecho):
        self.log(f'{robo} concluiu {trecho}')
        if trecho == 'entrada':
            self.reservar(robo)
            self.mover(robo, 'travessia', SAIDA)
        elif trecho == 'travessia':
            self.pode_relatar = True
            self.mover(robo, 'recuo da passagem', ESTACIONAR)
            self.log('Envie a observação simulada de robot1')
        elif trecho == 'recuo da passagem':
            self.liberar(robo)
        elif trecho == 'região de espera':
            self.robot2_pronto = True
        elif trecho == 'acesso para verificar':
            self.mover(robo, 'chegada ao achado', SAIDA)
        elif trecho == 'chegada ao achado':
            self.liberar(robo)
            self.pode_confirmar = True
            self.log('Envie a observação simulada de robot2 para confirmar')
        elif trecho == 'varredura' and not self.confirmado:
            self.mover(robo, 'varredura', next(self.varredura))

    def atualizar(self):
        for robo, mov in list(self.movimentos.items()):
            if monotonic() > mov.prazo:
                raise RuntimeError(f'{robo} excedeu o prazo de {mov.trecho}')
            if mov.resultado is None and mov.resposta.done():
                meta = mov.resposta.result()
                if not meta.accepted:
                    raise RuntimeError(f'{robo} rejeitou {mov.trecho}')
                mov.resultado = meta.get_result_async()
            if mov.resultado is not None and mov.resultado.done():
                codigo = mov.resultado.result().status
                if codigo != GoalStatus.STATUS_SUCCEEDED:
                    raise RuntimeError(f'{robo} falhou em {mov.trecho}, status {codigo}')
                del self.movimentos[robo]
                self.concluir(robo, mov.trecho)

        if (self.robot2_pronto and self.achado and self.passagem is None
                and 'robot2' not in self.movimentos and not self.pode_confirmar):
            self.reservar('robot2')
            self.mover('robot2', 'acesso para verificar', ENTRADA)

    def executar(self):
        for robo, cliente in self.clientes.items():
            if not cliente.wait_for_server(timeout_sec=12):
                raise RuntimeError(f'Servidor indisponível para {robo}')
        self.log(f'Escutando observações em {OBSERVACOES}')
        self.mover('robot1', 'entrada', ENTRADA)
        self.mover('robot2', 'região de espera', ESPERA)
        self.mover('robot3', 'varredura', next(self.varredura))
        prazo = monotonic() + 900
        while monotonic() < prazo:
            rclpy.spin_once(self.node, timeout_sec=0.2)
            self.atualizar()
            if self.confirmado and not self.movimentos:
                if not self.feedback_durante_verificacao:
                    raise RuntimeError('Faltou feedback de robot3 durante a verificação')
                self.log('ENSAIO CONCLUÍDO')
                return
        raise RuntimeError('Prazo de 15 minutos do ensaio excedido')

    def cancelar(self):
        prazo = monotonic() + 10
        pedidos = set()
        while self.movimentos and monotonic() < prazo:
            for robo, mov in list(self.movimentos.items()):
                if not mov.resposta.done():
                    continue
                meta = mov.resposta.result()
                if not meta.accepted or (mov.resultado is not None and mov.resultado.done()):
                    del self.movimentos[robo]
                elif robo not in pedidos:
                    meta.cancel_goal_async()
                    if mov.resultado is None:
                        mov.resultado = meta.get_result_async()
                    pedidos.add(robo)
            rclpy.spin_once(self.node, timeout_sec=0.2)
        if self.movimentos:
            self.log(f'Cancelamento sem confirmação para {sorted(self.movimentos)}. Encerre o Gazebo.')


def main():
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('coordenar_ensaio')
    ensaio = Ensaio(node)
    try:
        ensaio.executar()
    except (KeyboardInterrupt, RuntimeError) as erro:
        ensaio.log(f'Ensaio interrompido: {erro or "Ctrl+C"}')
        ensaio.cancelar()
        raise SystemExit(1) from None
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
