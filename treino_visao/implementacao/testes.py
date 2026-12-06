"""Testes de correção do fine-tuning, rodados na CPU antes de qualquer GPU.

Cada teste pega um erro que não gera exceção, só um modelo pior: pesos que não transferem, rótulo 78 onde não devia,
imagem do teste também no treino, perda que não cai. A partir de treino_visao/:
    python implementacao/testes.py            # todos
    python implementacao/testes.py 3 4        # só alguns
"""
import sys, tempfile
from pathlib import Path

import cv2
import numpy as np
import torch

from preparar_dados import CUBO, BOLA, DIST_DUP, NOVO, PESOS, dhash, nomes_com_cubo

NOMES = None


def teste_1_transferencia():
    """Pela carga do trainer (nomes do data.yaml + DetectionModel.load), as 79 classes saem idênticas e só a 78 é nova.

    A ultralytics 8.4.228 remapeia as linhas do cv3 por nome de classe: rubiks_cube não existe no checkpoint, então a
    linha 78 começa da inicialização padrão (pesos aleatórios + bias de prior). Com nc=81, o cv3 inteiro muda de formato.
    """
    from ultralytics.nn.tasks import DetectionModel
    from ultralytics.utils.torch_utils import intersect_dicts
    original = torch.load(PESOS / 'yolo11n.pt', map_location='cpu', weights_only=False)['model'].float().eval()
    novo = DetectionModel('yolo11n.yaml', nc=80, verbose=False)
    novo.names = NOMES                      # como DetectionTrainer.get_model faz antes do load
    novo.load(original, verbose=False)
    novo.eval()
    x = torch.rand(1, 3, 640, 640)
    with torch.no_grad():
        dif = (novo(x)[0] - original(x)[0]).abs()[0].amax(1)   # diferença máxima por canal: 4 da caixa + 80 classes
    outras = torch.cat([dif[:4 + CUBO], dif[4 + CUBO + 1:]]).max().item()
    print(f'  nc=80: caixa e 79 classes, diferença máxima na saída {outras:.2e}')
    assert outras < 1e-5, 'caixa ou classes antigas mudaram na carga'
    # a saída da 78 é uma sigmoide perto de 0 nos dois modelos; a comparação firme é nos pesos da última conv do cv3
    linhas = [(novo.model[-1].cv3[i][-1].weight[CUBO] - original.model[-1].cv3[i][-1].weight[CUBO]).abs().max().item()
              for i in range(3)]
    print('  linha 78 do cv3, diferença máxima dos pesos por escala: ' + ', '.join(f'{d:.2f}' for d in linhas))
    assert min(linhas) > 0.01, 'a linha 78 deveria começar da inicialização padrão, não do secador'
    nc81 = DetectionModel('yolo11n.yaml', nc=81, verbose=False)
    comum = intersect_dicts(original.state_dict(), nc81.state_dict())
    print(f'  nc=81: {len(nc81.state_dict()) - len(comum)}/{len(nc81.state_dict())} tensores reiniciados (o cv3 muda de formato)')


def teste_2_rotulos():
    """A classe 78 só aparece nas imagens de cubo, e toda imagem tem o rótulo humano da sua origem, com caixas válidas."""
    erros, n = [], 0
    for t in sorted(NOVO.glob('labels/*/*.txt')):
        n += 1
        humano = (NOVO / 'labels_humanos' / t.parent.name / t.name).read_text().splitlines()
        todas = [l.split() for l in t.read_text().splitlines()]
        classes_h = {int(l.split()[0]) for l in humano}
        esperada = BOLA if t.stem.startswith('oi_') else CUBO
        if not humano or classes_h != {esperada}:
            erros.append(f'{t.name}: rótulo humano {classes_h}, esperado {{{esperada}}}')
        if t.read_text().splitlines()[:len(humano)] != humano:
            erros.append(f'{t.name}: labels/ não começa pelos rótulos humanos')
        for c, *v in todas[len(humano):]:
            if int(c) == CUBO:
                erros.append(f'{t.name}: pseudo-rótulo com a classe 78')
        for c, *v in todas:
            cx, cy, w, h = map(float, v)
            if not (0 < w <= 1 and 0 < h <= 1 and 0 <= cx <= 1 and 0 <= cy <= 1):
                erros.append(f'{t.name}: caixa fora de [0,1]: {v}')
    imagens = len(list(NOVO.glob('images/*/*.jpg')))
    print(f'  {n} arquivos de rótulo para {imagens} imagens; {len(erros)} problemas')
    assert n == imagens and not erros, erros[:5]


def miniatura(caminho):
    """Miniatura 32x32 em cinza, normalizada (média 0, desvio 1); confirma se um candidato do dHash é a mesma cena."""
    g = cv2.imdecode(np.frombuffer(caminho.read_bytes(), np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_4)
    v = cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    return (v - v.mean()) / (v.std() + 1e-6)


def teste_3_vazamento():
    """Nenhuma imagem de val/test tem quase-duplicata no treino, comparando entre todas as origens.

    Duas etapas: o dHash (<= DIST_DUP bits) aponta candidatos; a correlação das miniaturas > 0,9 confirma. Só o dHash
    dá falso positivo entre cenas diferentes (medido: um cubo do Ziad e uma quadra de tênis a 8 bits).
    """
    hashes = {}
    for split in ('train', 'val', 'test'):
        caminhos = sorted(NOVO.glob(f'images/{split}/*.jpg'))
        hashes[split] = (caminhos, np.unpackbits(np.stack([dhash(p.read_bytes()) for p in caminhos]), axis=1))
    _, treino = hashes['train']
    for split in ('val', 'test'):
        caminhos, bits = hashes[split]
        dist = np.array([(treino != b).sum(1).min() for b in bits])   # distância ao vizinho mais próximo no treino
        vazados = []
        for i in np.nonzero(dist <= DIST_DUP)[0]:
            m = miniatura(caminhos[i])
            for j in np.nonzero((treino != bits[i]).sum(1) <= DIST_DUP)[0]:
                corr = float(m @ miniatura(hashes['train'][0][j])) / m.size
                print(f'    candidato: {caminhos[i].name} x {hashes["train"][0][j].name}: correlação {corr:.2f}')
                if corr > 0.9:
                    vazados.append(caminhos[i].name)
        print(f'  {split}: {len(caminhos)} imagens, distância mínima ao treino = {dist.min()} bits, '
              f'{len(vazados)} quase-duplicatas confirmadas')
        assert not vazados, vazados[:5]


def teste_4_mini_treino():
    """Superajuste de 16 imagens (10 épocas, 160 px, freeze=11): a perda tem de cair; se não cai, rótulo ou config errados.

    Sem warmup e com lr 1e-3: com os defaults (warmup de 3 épocas, AdamW ~1,2e-4), 12 iterações não saem do ruído.
    """
    from ultralytics import YOLO
    from ultralytics.utils import YAML
    import csv
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # cópia mínima fora de dados/novo, para os .cache da Ultralytics não irem parar no dataset do Kaggle
        for split in ('train', 'val'):
            todas = sorted(NOVO.glob(f'images/{split}/*.jpg'))
            for p in todas[::len(todas) // 16][:16]:   # 16 espalhadas pelas 4 origens
                for sub, ext, origem in (('images', '.jpg', p), ('labels', '.txt', NOVO / 'labels' / split / f'{p.stem}.txt')):
                    (tmp / sub / split).mkdir(parents=True, exist_ok=True)
                    (tmp / sub / split / f'{p.stem}{ext}').symlink_to(origem)
        YAML.save(tmp / 'dados.yaml', {'path': str(tmp), 'train': 'images/train', 'val': 'images/val', 'names': NOMES})
        modelo = YOLO(PESOS / 'yolo11n.pt')
        modelo.train(data=str(tmp / 'dados.yaml'), epochs=10, imgsz=160, batch=8, workers=0, device='cpu', freeze=11,
                     optimizer='AdamW', lr0=1e-3, warmup_epochs=0, close_mosaic=0, plots=False, project=str(tmp), name='run', verbose=False, seed=0, deterministic=True)
        linhas = list(csv.DictReader(open(tmp / 'run' / 'results.csv')))
        perdas = [sum(float(l[f'train/{k}_loss']) for k in ('box', 'cls', 'dfl')) for l in linhas]
        print('  perda de treino (box+cls+dfl) por época: ' + ' -> '.join(f'{p:.3f}' for p in perdas))
        assert perdas[-1] < 0.85 * perdas[0], 'a perda deveria cair pelo menos 15%'


TESTES = {1: teste_1_transferencia, 2: teste_2_rotulos, 3: teste_3_vazamento, 4: teste_4_mini_treino}

if __name__ == '__main__':
    NOMES = nomes_com_cubo()
    falhas = 0
    for i in [int(a) for a in sys.argv[1:]] or TESTES:
        print(f'[{i}] {TESTES[i].__doc__.splitlines()[0]}')
        try:
            TESTES[i]()
            print(f'[{i}] PASSOU')
        except AssertionError as e:
            falhas += 1
            print(f'[{i}] FALHOU {e}')
    sys.exit(falhas)
