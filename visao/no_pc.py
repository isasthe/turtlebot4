"""Visão no PC (ADR-001): YOLO11n + HSV sobre a prévia da câmera de fábrica de cada robô, sem nada implantado nele.

Roda no container do laboratório, um processo para todos os robôs (o rodada.sh --visao pc o sobe):
  python3 visao/no_pc.py --ros-args -p robos:='robot1 robot2 robot3' -p horizontes:='robot2=270' \
      -p profundidades:='robot1=0.051'
Entrada: /<robô>/oakd/rgb/preview/image_raw/compressed, do driver de fábrica da OAK-D (prévia quadrada;
a subida a põe em 640 a 10 Hz) e, nos robôs com constante em `profundidades`,
/<robô>/oakd/stereo/image_raw/compressedDepth (RGBD que a subida liga, 640×360 a 5 Hz; scripts/ambiente_lab.sh).
Sem profundidade, a posição vem do horizonte.
Saídas: as mesmas do visao/no_camera.py (regras em visao/comum.py):
  /<robô>/visao/deteccoes  tudo o que passou do limiar, a cada quadro processado
  /missao/observacao       {"robo", "objeto", "x", "y", "confianca", "distancia", "cor"} no mapa;
                           no 1º quadro de uma candidata, {"pista": true, ...} (o coordenador vira o robô para ela)
Processa só o último quadro de cada robô, `hz` vezes por segundo: a 640 px o YOLO leva ~40 ms na CPU do PC (14/12).
"""

import json
import os
import sys
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from missao.detectores import cor_do_objeto  # noqa: E402
from missao.percepcao_camera import HORIZONTE, com_horizonte, ligar_tf, transformacao_no_mapa  # noqa: E402
from visao.comum import BORDA_PADRAO, LARGURA_CUBO, Visao  # noqa: E402

MODELO = RAIZ / 'treino_visao/pesos/fase1_ep30.pt'   # o mesmo ep30 que vai para a OAK-D (carregar_modelo.sh)
SEM_QUADRO_S = 5.0   # aviso no log quando um robô fica este tempo sem quadro (câmera desligada na doca, Wi-Fi)
# Profundidade a 5 Hz e prévia a 10 Hz: cada profundidade nova vai com a prévia de carimbo mais próximo, guardada
# do último ~1 s. 18/12: a profundidade chega ~240 ms atrás da prévia (robot1 parado; 52% acima de 0,15 s), e a
# 1ª versão, que comparava com a última prévia, descartou a profundidade em quase toda a rodada.
DEFASAGEM_MAXIMA_S = 0.06
PREVIAS_GUARDADAS = 12


def k_na_escala(horizonte, largura, altura=None):
    """Intrínsecas da prévia 640×640 (K_PREVIA, com o horizonte do robô) no tamanho da imagem recebida.
    Com keep_preview_aspect_ratio a prévia ocupa sempre a altura inteira do sensor 1080p: a quadrada (250 ou 640)
    é o recorte central e a 16:9 (640×360, vista em 17/12) é o quadro inteiro. Por isso a escala vem da altura.
    Escalar pela largura dava focal 894 px em 640×360 (devia ser ~503) e o horizonte na linha 313 de 360:
    quase toda caixa ficava "acima do horizonte" e nenhum objeto foi publicado (rodada de 17/12)."""
    s = (altura or largura) / 640.0
    K = com_horizonte(horizonte)
    cx = largura / 2.0 + (K[0][2] - 320.0) * s
    return ((K[0][0] * s, 0.0, cx), (0.0, K[1][1] * s, K[1][2] * s), (0.0, 0.0, 1.0))


def horizontes_do_texto(texto):
    """'robot2=270 robot3=300' -> {'robot2': 270, 'robot3': 300}."""
    return {n: int(h) for n, h in (par.split('=') for par in texto.split() if '=' in par)}


def profundidade_do_compressed(msg, c):
    """compressedDepth (16UC1 em mm) -> metros corrigidos, 0 sem leitura. Formato do image_transport: cabeçalho de
    12 bytes (ConfigHeader: formato + 2 floats, compression_common.h) e um PNG de 16 bits. Correção por robô
    1/d_real = 1/d_medida + c (scripts/robos.sh): a profundidade crua erra ~0,12·d² no robot3 (17/12)."""
    dados = bytes(msg.data)
    mm = cv2.imdecode(np.frombuffer(dados[dados.find(b'\x89PNG'):], np.uint8), cv2.IMREAD_UNCHANGED)
    if mm is None:
        return None
    d = mm.astype(np.float32) / 1000.0
    valido = d > 0
    d[valido] = 1.0 / (1.0 / d[valido] + c)
    return d


def caixas_do_yolo(resultado):
    """[(classe, confiança, (u0, v0, u1, v1))] de um resultado do ultralytics."""
    nomes = resultado.names
    return [(nomes[int(c)], float(s), tuple(float(v) for v in xyxy))
            for c, s, xyxy in zip(resultado.boxes.cls, resultado.boxes.conf, resultado.boxes.xyxy)]


def main():
    from ultralytics import YOLO        # só aqui: importar o módulo (testes) não exige o ultralytics
    rclpy.init()
    no = rclpy.create_node('visao_pc')
    robos = no.declare_parameter('robos', 'robot1 robot2 robot3').value.split()
    horizontes = horizontes_do_texto(no.declare_parameter('horizontes', '').value)
    profundidades = {n: float(c) for n, c in (par.split('=') for par in
                                              no.declare_parameter('profundidades', '').value.split() if '=' in par)}
    modelo = YOLO(no.declare_parameter('modelo', str(MODELO)).value)
    hz = no.declare_parameter('hz', 5.0).value
    imgsz = no.declare_parameter('imgsz', 640).value      # a resolução do treino; a prévia de 250 px é ampliada
    cor_fixa = cor_do_objeto(no.declare_parameter('cor', '').value)
    alcance = no.declare_parameter('alcance', 2.5).value
    borda = no.declare_parameter('borda', BORDA_PADRAO).value
    largura_cubo = no.declare_parameter('largura_cubo', LARGURA_CUBO).value
    # 17/12: o verificador não via o objeto e o log só tem detecções. Um JPEG por segundo e robô, como chegou
    # (sem recomprimir; ~10 KB): <pasta>/<robô>-<epoch em ms>.jpg, para ver o que a câmera via no ponto.
    pasta_quadros = no.declare_parameter('quadros', '').value
    if pasta_quadros:
        os.makedirs(pasta_quadros, exist_ok=True)
    log = no.get_logger()
    observacao = no.create_publisher(String, '/missao/observacao', 20)
    pedido = {'cores': {}}
    no.create_subscription(String, '/missao/estado',
                           lambda m: pedido.update(cores=json.loads(m.data).get('cores') or {}), 10)
    estado = {}
    log.info(f'visão no PC pronta: {" ".join(robos)}, {hz} Hz, imgsz {imgsz}')
    for robo in robos:
        tf = Buffer()
        ligar_tf(no, tf, robo)
        e = estado[robo] = {'tf': tf, 'ultimo': None, 'quadros': 0, 'desde': time.monotonic(), 'K': None,
                            'saida': no.create_publisher(String, f'/{robo}/visao/deteccoes', 10),
                            'visao': None, 'tamanho': None, 'gravado': 0.0, 'profundidade': None,
                            'previas': deque(maxlen=PREVIAS_GUARDADAS), 'prof_usada': None}
        no.create_subscription(CompressedImage, f'/{robo}/oakd/rgb/preview/image_raw/compressed',
                               lambda m, e=e: (e.update(ultimo=m, quadros=e['quadros'] + 1, desde=time.monotonic()),
                                              e['previas'].append(m)),
                               qos_profile_sensor_data)
        if robo in profundidades:
            no.create_subscription(CompressedImage, f'/{robo}/oakd/stereo/image_raw/compressedDepth',
                                   lambda m, e=e: e.update(profundidade=m), qos_profile_sensor_data)
        log.info(f'{robo}: assinando a prévia comprimida (horizonte {horizontes.get(robo, HORIZONTE)}; profundidade '
                 + (f'com c = {profundidades[robo]})' if robo in profundidades else 'não: sem constante em robos.sh)'))

    def processar(robo):
        e = estado[robo]
        quadro, e['ultimo'] = e['ultimo'], None
        prof, msg_prof = None, e['profundidade']
        if quadro is not None and msg_prof is not None and msg_prof.header.stamp != e['prof_usada']:
            t_prof = Time.from_msg(msg_prof.header.stamp).nanoseconds
            par = min(e['previas'], key=lambda m: abs(Time.from_msg(m.header.stamp).nanoseconds - t_prof))
            defasagem = abs(Time.from_msg(par.header.stamp).nanoseconds - t_prof) / 1e9
            if defasagem <= DEFASAGEM_MAXIMA_S:
                quadro, e['prof_usada'] = par, msg_prof.header.stamp
                prof = profundidade_do_compressed(msg_prof, profundidades[robo])
            else:
                log.warn(f'{robo}: profundidade sem prévia a menos de {DEFASAGEM_MAXIMA_S * 1000:.0f} ms '
                         f'({defasagem * 1000:.0f} ms): posição pelo chão', throttle_duration_sec=10.0)
        if quadro is None:
            parado = time.monotonic() - e['desde']
            if parado > SEM_QUADRO_S:
                log.warn(f'{robo}: sem quadro há {parado:.0f} s', throttle_duration_sec=10.0)
            return
        if pasta_quadros and time.monotonic() - e['gravado'] >= 1.0:
            e['gravado'] = time.monotonic()
            with open(os.path.join(pasta_quadros, f'{robo}-{int(time.time() * 1000)}.jpg'), 'wb') as f:
                f.write(bytes(quadro.data))
        imagem = cv2.imdecode(np.frombuffer(quadro.data, np.uint8), cv2.IMREAD_COLOR)   # BGR
        if imagem is None:
            log.warn(f'{robo}: quadro que não decodifica ({quadro.format})', throttle_duration_sec=10.0)
            return
        altura, largura = imagem.shape[:2]
        if e['visao'] is not None and e['tamanho'] != (largura, altura):
            e['visao'] = None       # a prévia mudou de tamanho no meio da rodada: refaz K
        if e['visao'] is None:      # na 1ª imagem: a escala de K depende do tamanho da prévia
            e['tamanho'] = (largura, altura)
            K = k_na_escala(horizontes.get(robo, HORIZONTE), largura, altura)
            e['visao'] = Visao(robo, K, lambda texto, r=robo: log.info(f'{r}: {texto}'), cor_fixa, alcance, borda,
                               largura_cubo)
            log.info(f'{robo}: 1º quadro {largura}x{altura} ({quadro.format}); focal {K[0][0]:.0f} px')
        hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV)
        caixas = caixas_do_yolo(modelo.predict(imagem, imgsz=imgsz, conf=0.10, verbose=False)[0])
        tf = e['tf']
        try:
            pose = tf.lookup_transform('base_footprint', quadro.header.frame_id, Time()).transform
            # 17/12: base_footprint -> base_link carrega o z da odometria da Create 3, que deriva (+0,63 m no robot1,
            # -0,48 no robot2 depois de horas ligados): a câmera "subia" e o cubo a 0,75 m saía a 2,8 m. A altura vem
            # do TF rígido base_link -> câmera (0,244 m); a orientação segue a de base_footprint (a da calibração).
            pose.translation.z = tf.lookup_transform('base_link', quadro.header.frame_id, Time()).transform.translation.z
        except TransformException as erro:
            pose = None
            log.warn(f'{robo}: sem TF da câmera: {erro}', throttle_duration_sec=5.0)
        try:
            no_mapa = transformacao_no_mapa(tf, 'base_footprint', Time.from_msg(quadro.header.stamp)).transform
        except TransformException as erro:
            no_mapa = None
            log.warn(f'{robo}: sem posição no mapa: {erro}', throttle_duration_sec=5.0)
        lista, publicar = e['visao'].quadro(caixas, hsv, largura, altura, pose, no_mapa, pedido['cores'], prof)
        e['saida'].publish(String(data=json.dumps(lista, ensure_ascii=False)))
        for _, _, mensagem in publicar:
            observacao.publish(String(data=json.dumps(mensagem)))

    no.create_timer(1.0 / hz, lambda: [processar(r) for r in robos])
    rclpy.spin(no)


if __name__ == '__main__':
    main()
