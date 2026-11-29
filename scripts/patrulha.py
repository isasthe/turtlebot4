#!/usr/bin/env python3
"""Repete rotas cadastradas usando a ação NavigateToPose do Nav2."""

import argparse
import json
import math
import os
import re
import signal
import sys
from pathlib import Path
from time import monotonic
from urllib.error import URLError
from urllib.request import Request, urlopen

MAZE = Path(__file__).resolve().parents[1] / 'config/rotas-maze.json'


def rota_por_pedido(texto, nomes):
    frase = texto.casefold()
    if not re.search(r'\bpatrulh\w*\b', frase):
        return 'recusar'
    if not re.search(r'\b(comece|comecar|começar|inicie|iniciar|execute|rode|faça|patrulhe)\b', frase):
        return 'recusar'
    if re.search(r'\b(não|nao|nunca|pare|parar|cancele|cancelar|suspenda|interrompa)\b', frase):
        return 'recusar'
    if re.search(r'\brotas?\b', frase):
        nomes = [nome for nome in nomes if re.search(
            r'\brota\s+' + re.escape(nome.casefold()) + r'(?!\w)', frase,
        )]
        if len(nomes) != 1:
            return 'recusar'
    opcoes = ['recusar', *nomes]
    dados = {
        'model': 'isac',
        'temperature': 0,
        'max_tokens': 50,
        'messages': [
            {'role': 'system', 'content': (
                'Você seleciona uma rota para iniciar patrulha. '
                f'Rotas disponíveis: {", ".join(nomes)}. '
                'Se pedirem para começar patrulha sem nome e houver uma rota, escolha essa rota. '
                'Se a rota pedida não existir, responda recusar. '
                'Só aceite um pedido afirmativo para começar a patrulha. '
                'Perguntas e outras ações devem retornar recusar. Retorne JSON com a chave rota.'
            )},
            {'role': 'user', 'content': texto},
        ],
        'response_format': {'type': 'json_schema', 'schema': {
            'type': 'object', 'required': ['rota'], 'additionalProperties': False,
            'properties': {'rota': {'type': 'string', 'enum': opcoes}},
        }},
    }
    pedido = Request('http://127.0.0.1:8080/v1/chat/completions',
                     json.dumps(dados).encode(), {'Content-Type': 'application/json'})
    try:
        with urlopen(pedido, timeout=20) as resposta:
            saida = json.load(resposta)['choices'][0]['message']['content']
        decisao = json.loads(saida)
    except (URLError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as erro:
        raise RuntimeError(f'LLM local indisponível ou resposta inválida: {erro}') from erro
    if not isinstance(decisao, dict) or set(decisao) != {'rota'} or decisao['rota'] not in opcoes:
        raise RuntimeError('Resposta da LLM fora da lista de rotas.')
    return decisao['rota']


def carregar_rotas(arquivo):
    rotas = json.loads(arquivo.read_text(encoding='utf-8'))
    if not isinstance(rotas, dict) or not rotas or 'recusar' in rotas:
        raise ValueError('O arquivo deve conter rotas nomeadas e reservar a palavra recusar.')
    for nome, pontos in rotas.items():
        if not nome or not isinstance(pontos, list) or not pontos or any(
            not isinstance(ponto, list) or len(ponto) != 3 or any(
                type(valor) not in (int, float) or not math.isfinite(valor) for valor in ponto
            ) for ponto in pontos
        ):
            raise ValueError(f'Rota {nome!r} inválida. Use listas de [x, y, yaw em graus].')
    return rotas


def patrulhar(pontos, args, ros_args):
    import rclpy
    from action_msgs.msg import GoalStatus
    from irobot_create_msgs.msg import DockStatus
    from lifecycle_msgs.srv import GetState
    from nav2_msgs.action import NavigateToPose
    from rclpy.action import ActionClient
    from rclpy.parameter import Parameter
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.signals import SignalHandlerOptions
    from sensor_msgs.msg import BatteryState

    rclpy.init(args=ros_args, signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('patrulha', parameter_overrides=[
        Parameter('use_sim_time', value=not args.fisico),
    ])
    log = node.get_logger()
    nav = ActionClient(node, NavigateToPose, 'navigate_to_pose')
    doca = None
    bateria = None
    parar = False

    def pedir_parada(_signum, _frame):
        nonlocal parar
        parar = True

    def receber_doca(msg):
        nonlocal doca
        doca = msg.is_docked

    def receber_bateria(msg):
        nonlocal bateria
        bateria = (msg.percentage, monotonic())

    def conferir_bateria():
        if args.fisico and (bateria is None or monotonic() - bateria[1] > 5
                            or not 0.20 <= bateria[0] <= 1.0):
            raise RuntimeError('Bateria ausente, desatualizada ou abaixo de 20%.')

    def aguardar(condicao, segundos, descricao, em_movimento=False, cancelando=False):
        fim = monotonic() + segundos
        while not condicao():
            if parar and not cancelando:
                raise KeyboardInterrupt
            if em_movimento:
                conferir_bateria()
            if monotonic() >= fim:
                raise RuntimeError(f'Tempo esgotado aguardando {descricao}.')
            rclpy.spin_once(node, timeout_sec=0.1)

    def ir_para(x, y, yaw):
        meta = NavigateToPose.Goal()
        meta.pose.header.frame_id = 'map'
        meta.pose.header.stamp = node.get_clock().now().to_msg()
        meta.pose.pose.position.x = float(x)
        meta.pose.pose.position.y = float(y)
        meta.pose.pose.orientation.z = math.sin(math.radians(yaw) / 2)
        meta.pose.pose.orientation.w = math.cos(math.radians(yaw) / 2)
        envio = nav.send_goal_async(meta)
        resultado = None
        try:
            aguardar(envio.done, 8, 'aceite da meta', em_movimento=True)
            if not envio.result().accepted:
                raise RuntimeError('Meta rejeitada pelo Nav2.')
            resultado = envio.result().get_result_async()
            aguardar(resultado.done, args.timeout, 'conclusão da meta', em_movimento=True)
            status = resultado.result().status
            if status != GoalStatus.STATUS_SUCCEEDED:
                raise RuntimeError(f'Nav2 terminou a meta com estado {status}.')
        except (KeyboardInterrupt, RuntimeError):
            if resultado is None or not resultado.done():
                try:
                    aguardar(envio.done, 3, 'aceite para cancelar', cancelando=True)
                    handle = envio.result()
                    if handle.accepted:
                        cancelamento = handle.cancel_goal_async()
                        aguardar(cancelamento.done, 5, 'confirmação do cancelamento', cancelando=True)
                        resultado = resultado or handle.get_result_async()
                        aguardar(resultado.done, 5, 'estado final da meta', cancelando=True)
                        log.info(f'Meta encerrada com estado {resultado.result().status}.')
                except RuntimeError as erro:
                    log.error(f'Cancelamento não confirmado. Pare pelo Gazebo ou controle físico. {erro}')
            raise

    # The signal handler must not interrupt a native ROS callback mid-conversion.
    handlers = {s: signal.signal(s, pedir_parada) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        alvo = os.getenv('TB4_NS')
        if args.fisico and alvo and node.get_namespace() != alvo:
            raise RuntimeError(f'Use --ros-args -r __ns:={alvo} para este robô.')
        node.create_subscription(DockStatus, 'dock_status', receber_doca, qos_profile_sensor_data)
        if args.fisico:
            node.create_subscription(BatteryState, 'battery_state', receber_bateria, qos_profile_sensor_data)
        estado = node.create_client(GetState, 'bt_navigator/get_state')
        if not estado.wait_for_service(timeout_sec=10) or not nav.wait_for_server(timeout_sec=10):
            raise RuntimeError('Nav2 indisponível. Confira o namespace e a inicialização.')
        # Fast DDS may discover the service before its response channel is ready.
        for tentativa in (1, 2):
            consulta = estado.call_async(GetState.Request())
            try:
                aguardar(consulta.done, 5, 'estado do Nav2')
            except RuntimeError:
                estado.remove_pending_request(consulta)
                if tentativa == 2:
                    raise
                log.warn('Sem resposta do Nav2. Repetindo a consulta de estado.')
            else:
                break
        if consulta.result().current_state.label != 'active':
            raise RuntimeError('Nav2 ainda inativo. Confirme a pose inicial e o estado active.')
        aguardar(lambda: doca is not None, 10, 'dock_status')
        if doca:
            raise RuntimeError('Robô acoplado. Faça undock e confirme is_docked: false.')
        if args.fisico:
            aguardar(lambda: bateria is not None, 5, 'battery_state')
        volta = 0
        while not args.voltas or volta < args.voltas:
            for indice, (x, y, yaw) in enumerate(pontos, 1):
                if parar:
                    raise KeyboardInterrupt
                conferir_bateria()
                log.info(f'Volta {volta + 1} · ponto {indice}/{len(pontos)} · ({x}, {y})')
                ir_para(x, y, yaw)
            volta += 1
            log.info(f'Volta {volta} concluída.')
    except KeyboardInterrupt:
        log.info('Patrulha interrompida pelo operador.')
        return 130
    finally:
        for s, handler in handlers.items():
            signal.signal(s, handler)
        node.destroy_node()
        rclpy.shutdown()
    return 0


def main():
    cli = sys.argv[1:]
    inicio_ros = cli.index('--ros-args') if '--ros-args' in cli else len(cli)
    parser = argparse.ArgumentParser(description=__doc__)
    escolha = parser.add_mutually_exclusive_group(required=True)
    escolha.add_argument('--rota', help='nome exato da rota no JSON')
    escolha.add_argument('--pedido', help='frase para a LLM local, em prévia por padrão')
    parser.add_argument('--executar', action='store_true', help='executa a rota selecionada pelo pedido')
    parser.add_argument('--arquivo', type=Path, default=MAZE, help='rotas [x, y, yaw em graus] no mapa')
    parser.add_argument('--fisico', action='store_true', help='usa tempo real e exige telemetria de bateria')
    parser.add_argument('--voltas', type=int, default=0, help='0 = infinito (padrão)')
    parser.add_argument('--timeout', type=int, default=120, help='prazo real de uma meta, em segundos')
    args = parser.parse_args(cli[:inicio_ros])
    if args.voltas < 0 or args.timeout < 1:
        parser.error('--voltas deve ser ≥ 0 e --timeout deve ser ≥ 1.')
    if os.getenv('ISAC_LAB') == '1' and (args.rota or args.executar) and not args.fisico:
        parser.error('Use --fisico e um arquivo de rotas do laboratório para enviar metas aqui.')
    if args.fisico and args.arquivo.resolve() == MAZE:
        parser.error('Para o robô físico, indique --arquivo com rotas do mapa do laboratório.')
    try:
        rotas = carregar_rotas(args.arquivo)
        rota = args.rota
        if args.pedido is not None:
            rota = rota_por_pedido(args.pedido, rotas)
            print(f'LLM selecionou: {rota}', flush=True)
            if rota == 'recusar':
                return 2 if args.executar else 0
            if not args.executar:
                return 0
        if rota not in rotas:
            raise ValueError(f'Rota {rota!r} não cadastrada. Opções: {", ".join(rotas)}.')
        return patrulhar(rotas[rota], args, cli[inicio_ros:])
    except (OSError, RuntimeError, ValueError) as erro:
        print(f'Erro: {erro}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
