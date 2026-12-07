"""Roda um ou dois detectores YOLO sobre os mesmos quadros (webcam ou vídeo) e resume o que cada um achou.

Serve aos blocos 1 e 6 do treino_visao: gravar os clipes fixos com o modelo base e depois passar
o mesmo clipe pelo base e pelo ajustado, para a comparação usar exatamente os mesmos pixels.

Exemplos (com o venv treino_visao/.venv ativo, a partir de treino_visao/implementacao):
  python webcam.py                                                   # yolo11n.pt ao vivo, até fechar
  python webcam.py --modelos ../pesos/fase1_ep30.pt                  # o ajustado ao vivo
  python webcam.py --modelos ../pesos/yolo11n.pt ../pesos/fase1_ep30.pt   # base e ajustado lado a lado
  python webcam.py --gravar ../dados/clipes/1m.mp4 --segundos 15     # grava o clipe e mede
  python webcam.py --fonte ../dados/clipes/1m.mp4 --modelos ../pesos/yolo11n.pt ../pesos/fase1_ep30.pt

Saída: uma janela com os modelos lado a lado (Esc ou q na janela, ou Ctrl+C no terminal, fecha) e, no fim, por modelo e por classe-alvo,
a fração dos quadros com pelo menos uma detecção, a confiança mediana e a área mediana da caixa em px;
mais os ms por quadro (p50/p90). Com --csv, uma linha por detecção (para refazer as contas depois).
"""

import argparse
import csv
import signal
import statistics
import time
from collections import Counter
from pathlib import Path

import cv2
from ultralytics import YOLO

ALVOS = ['teddy bear', 'bottle', 'sports ball', 'rubiks_cube']   # classes resumidas; as outras só contam como "outras"


def resumir(nome, deteccoes, n_quadros, tempos):
    """Imprime a tabela de um modelo: por classe-alvo, % de quadros com detecção, conf e área medianas."""
    print(f'\n== {nome}: {n_quadros} quadros, {statistics.median(tempos):.0f} ms p50, '
          f'{sorted(tempos)[int(0.9 * (len(tempos) - 1))]:.0f} ms p90')
    print(f'{"classe":<14}{"quadros %":>10}{"conf med":>10}{"área px med":>13}')
    for classe in ALVOS + ['outras']:
        linhas = [d for d in deteccoes if (d[1] == classe if classe != 'outras' else d[1] not in ALVOS)]
        if not linhas and classe == 'rubiks_cube':
            continue
        quadros = {d[0] for d in linhas}
        conf = statistics.median(d[2] for d in linhas) if linhas else 0
        area = statistics.median(d[3] for d in linhas) if linhas else 0
        print(f'{classe:<14}{100 * len(quadros) / max(n_quadros, 1):>9.0f}%{conf:>10.2f}{area:>13.0f}')
    outras = Counter(d[1] for d in deteccoes if d[1] not in ALVOS)
    if outras:
        print('outras (detecções):', ', '.join(f'{c} {n}' for c, n in outras.most_common(5)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--modelos', nargs='+', default=['../pesos/yolo11n.pt'], help='1 ou 2 arquivos .pt')
    parser.add_argument('--fonte', default='0', help='índice da câmera ou caminho de vídeo')
    parser.add_argument('--imgsz', type=int, default=640)
    parser.add_argument('--conf', type=float, default=0.25, help='limiar de confiança (default da Ultralytics)')
    parser.add_argument('--segundos', type=float, default=0, help='para após N s (0 = até Esc)')
    parser.add_argument('--gravar', help='grava os quadros brutos neste .mp4 (o clipe fixo)')
    parser.add_argument('--csv', help='uma linha por detecção: quadro, modelo, classe, conf, área_px')
    parser.add_argument('--sem-janela', action='store_true')
    args = parser.parse_args()

    modelos = [YOLO(m) for m in args.modelos]
    nomes = [Path(m).stem for m in args.modelos]
    for nome, m in zip(nomes, modelos):
        print(f'{nome}: classe 78 = {m.names[78]!r}, {len(m.names)} classes')
    captura = cv2.VideoCapture(int(args.fonte) if args.fonte.isdigit() else args.fonte)
    if not captura.isOpened():
        raise SystemExit(f'Não abriu a fonte {args.fonte}')
    gravador = None
    deteccoes = {n: [] for n in nomes}     # nome -> [(quadro, classe, conf, área_px)]
    tempos = {n: [] for n in nomes}
    quadro, inicio = 0, time.perf_counter()
    parar = []                             # Ctrl+C no terminal só pede a parada: o resumo ainda sai
    signal.signal(signal.SIGINT, lambda *_: parar.append(1))
    while not parar:
        ok, imagem = captura.read()
        if not ok or (args.segundos and time.perf_counter() - inicio > args.segundos):
            break
        if args.gravar:
            if gravador is None:
                Path(args.gravar).parent.mkdir(parents=True, exist_ok=True)
                altura, largura = imagem.shape[:2]
                gravador = cv2.VideoWriter(args.gravar, cv2.VideoWriter_fourcc(*'mp4v'), 10, (largura, altura))
            gravador.write(imagem)
        paineis = []
        for nome, modelo in zip(nomes, modelos):
            t0 = time.perf_counter()
            resultado = modelo.predict(imagem, imgsz=args.imgsz, conf=args.conf, verbose=False)[0]
            if quadro > 0:                 # o 1º quadro inclui o aquecimento do modelo
                tempos[nome].append((time.perf_counter() - t0) * 1000)
            for caixa, classe, conf in zip(resultado.boxes.xyxy.tolist(), resultado.boxes.cls.tolist(),
                                           resultado.boxes.conf.tolist()):
                area = (caixa[2] - caixa[0]) * (caixa[3] - caixa[1])
                deteccoes[nome].append((quadro, modelo.names[int(classe)], conf, area))
            painel = resultado.plot()
            cv2.putText(painel, nome, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            paineis.append(painel)
        if not args.sem_janela:
            cv2.imshow('webcam.py (Esc sai)', cv2.hconcat(paineis))
            if cv2.waitKey(1) & 0xFF in (27, ord('q')):
                break
        quadro += 1
    captura.release()
    if gravador:
        gravador.release()
        print(f'Clipe gravado: {args.gravar} ({quadro} quadros)')
    cv2.destroyAllWindows()

    for nome in nomes:
        resumir(nome, deteccoes[nome], quadro, tempos[nome] or [0])
    if args.csv:
        novo = not Path(args.csv).exists()
        with open(args.csv, 'a', newline='') as f:
            escritor = csv.writer(f)
            if novo:
                escritor.writerow(['fonte', 'modelo', 'quadro', 'classe', 'conf', 'area_px'])
            for nome in nomes:
                escritor.writerows([args.gravar or args.fonte, nome, *d] for d in deteccoes[nome])


if __name__ == '__main__':
    main()
