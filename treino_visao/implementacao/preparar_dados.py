"""Monta o dataset novo do fine-tuning: cubo mágico na vaga 78 e bolas reais na classe 32 (sports ball).

A Ultralytics treina a partir de pastas images/labels prontas; juntar as fontes, dividir sem vazamento e completar os
rótulos das outras 79 classes fica a cargo deste script. Subcomandos, nesta ordem (a partir de treino_visao/):
    python implementacao/preparar_dados.py cubo      # 3 zips do Roboflow -> dados/novo (rótulos humanos)
    python implementacao/preparar_dados.py bolas     # Open Images (Ball, Football, Volleyball) -> dados/novo
    python implementacao/preparar_dados.py pseudo    # yolo11m rotula as outras classes -> dados/novo/labels
    python implementacao/preparar_dados.py conferir  # contagens, tamanhos de caixa, grade.jpg, README
    python implementacao/preparar_dados.py coco --coco-imagens <dir com train2017/ e val2017/>   # no Kaggle: replay
"""
import argparse, collections, csv, os, random, re, shutil, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
BRUTOS, PESOS = RAIZ / 'dados/brutos', RAIZ / 'pesos'
NOVO = Path(os.environ.get('DADOS_NOVO', RAIZ / 'dados/novo'))   # no Kaggle: a pasta do dataset em /kaggle/input
CUBO, BOLA = 78, 32
LADO_MAX = 1280      # o treino roda a 640; 1280 deixa margem para o mosaic e reduz o upload
DIST_DUP = 8         # bits de diferença (de 64) no dHash abaixo dos quais duas imagens são "a mesma cena"
FRACOES = {'train': 0.8, 'val': 0.1, 'test': 0.1}
ZIPS = {'aiminor': 'ai-minor.zip', 'ziad': 'ziad.zip', 'ayush': 'ayush.zip'}
OI_BOLAS = {'/m/018xm', '/m/01226z', '/m/02rgn06'}   # Ball (Object), Football, Volleyball (Ball)
OI_OUTRAS_BOLAS = {'/m/02ctlc', '/m/044r5d', '/m/0wdt60w', '/m/05ctyq'}  # cricket, golfe, rúgbi, tênis: também 32
OI_MAX = 800
ATRIBUICAO = """# Dataset do fine-tuning do YOLO11n (cubo mágico na classe 78, bolas na classe 32)

Gerado por `treino_visao/implementacao/preparar_dados.py` (repositório isasthe/turtlebot4). Formato YOLO, 80 classes
do COCO com a 78 (`hair drier`) renomeada para `rubiks_cube`. `labels/` = rótulos humanos + pseudo-rótulos do yolo11m
(conf >= 0,5); `labels_humanos/` = só os rótulos das fontes.

## Fontes e licenças

| Prefixo | Fonte | Licença |
| --- | --- | --- |
| `aiminor_` | Roboflow Universe, ai-minor/rubiks-cube-detector v4, https://universe.roboflow.com/ai-minor/rubiks-cube-detector | CC BY 4.0 |
| `ziad_` | Roboflow Universe, ziads-workspace-2sz5p/cube-tracker-nihd1, https://universe.roboflow.com/ziads-workspace-2sz5p/cube-tracker-nihd1 | CC BY 4.0 |
| `ayush_` | Roboflow Universe, ayush-anand-6nghe/rubiks-cube-detection-crwey, https://universe.roboflow.com/ayush-anand-6nghe/rubiks-cube-detection-crwey | CC BY 4.0 |
| `oi_` | Open Images V7 (Google), https://storage.googleapis.com/openimages/web/index.html; autor e URL de cada imagem em `atribuicao_openimages.csv` | anotações CC BY 4.0; imagens CC BY 2.0 |

Alterações: rótulos remapeados para as classes 78 e 32, polígonos convertidos em caixas, nova divisão por grupos de
quase-duplicatas, imagens com mais de 1280 px reduzidas, pseudo-rótulos acrescentados.
"""


def nomes_com_cubo():
    """As 80 classes do COCO com a vaga 78 renomeada: é o único lugar onde o cubo 'existe' para a Ultralytics."""
    from ultralytics.utils import ROOT, YAML
    nomes = dict(YAML.load(ROOT / 'cfg/datasets/coco.yaml')['names'])
    nomes[CUBO] = 'rubiks_cube'
    return nomes


def dhash(dados):
    """Hash perceptual de 64 bits dos bytes de um JPEG; acha quadros quase iguais, que não podem cair em divisões diferentes."""
    # decodifica reduzida (1/4 por lado) e em cinza: uma foto de 12 MP ocupa ~0,8 MB em vez de 36 MB
    g = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_4)
    s = cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)
    return np.packbits(s[:, 1:] > s[:, :-1])


def ler_rotulo(texto, classe):
    """Converte as linhas YOLO (caixa ou polígono) em caixas cx cy w h com a classe nova; o Ziad usa polígonos."""
    caixas = []
    for linha in texto.split('\n'):
        v = [float(x) for x in linha.split()[1:]]
        if len(v) == 4:
            cx, cy, w, h = v
        elif len(v) >= 6 and len(v) % 2 == 0:   # polígono: a caixa é o mínimo/máximo dos vértices
            xs, ys = np.clip(v[0::2], 0, 1), np.clip(v[1::2], 0, 1)
            cx, cy, w, h = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, xs.max() - xs.min(), ys.max() - ys.min()
        else:
            continue
        if w > 0 and h > 0:
            caixas.append((classe, cx, cy, w, h))
    return caixas


def agrupar(hashes, chaves):
    """Une (union-find) imagens a até DIST_DUP bits de distância ou com a mesma chave; cada grupo vai inteiro para uma divisão."""
    bits = np.unpackbits(np.stack(hashes), axis=1)
    perto = (bits[:, None, :] != bits[None, :, :]).sum(2) <= DIST_DUP
    pai = list(range(len(hashes)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i, j in zip(*np.nonzero(np.triu(perto, 1))):
        pai[raiz(i)] = raiz(j)
    primeiro = {}
    for i, k in enumerate(chaves):
        if k is not None:
            pai[raiz(i)] = raiz(primeiro.setdefault(k, i))
    grupos = collections.defaultdict(list)
    for i in range(len(hashes)):
        grupos[raiz(i)].append(i)
    return list(grupos.values())


def dividir(grupos, rng):
    """Distribui os grupos em train/val/test perto de 80/10/10: maiores primeiro, cada um para a divisão com maior falta."""
    total = sum(map(len, grupos))
    rng.shuffle(grupos)
    grupos.sort(key=len, reverse=True)
    atual, saida = dict.fromkeys(FRACOES, 0), {}
    for g in grupos:
        s = max(FRACOES, key=lambda k: FRACOES[k] * total - atual[k])
        atual[s] += len(g)
        saida.update(dict.fromkeys(g, s))
    return saida


def salvar(dados, caixas, origem, nome, split):
    """Grava imagem e rótulo humano; só recodifica o JPEG quando precisa reduzir (cada recodificação perde detalhe)."""
    for sub in ('images', 'labels_humanos'):
        (NOVO / sub / split).mkdir(parents=True, exist_ok=True)
    stem = f'{origem}_{nome}'
    img = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    if max(h, w) > LADO_MAX:
        f = LADO_MAX / max(h, w)
        img = cv2.resize(img, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(NOVO / 'images' / split / f'{stem}.jpg'), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    else:
        (NOVO / 'images' / split / f'{stem}.jpg').write_bytes(dados)
    (NOVO / 'labels_humanos' / split / f'{stem}.txt').write_text(
        ''.join(f'{c} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}\n' for c, cx, cy, bw, bh in caixas))


def gravar_origem(origem, itens, rng):
    """itens: (nome, chave_de_grupo, ler_bytes, caixas). Agrupa, divide, tira duplicatas e grava uma imagem por vez."""
    hashes = [dhash(ler()) for _, _, ler, _ in itens]
    grupos = agrupar(hashes, [k for _, k, _, _ in itens])
    split = dividir(grupos, rng)
    vistos, cont = set(), collections.Counter()
    for g in grupos:
        for i in g:
            nome, chave, ler, caixas = itens[i]
            # duplicata exata (mesmo hash) ou cópia aumentada da mesma foto fora do treino: fica só uma
            marca = (hashes[i].tobytes(),) if split[i] == 'train' or chave is None else (chave,)
            if marca in vistos or not caixas:
                cont['descartadas'] += 1
                continue
            vistos.add(marca)
            salvar(ler(), caixas, origem, nome, split[i])
            cont[split[i]] += 1
    print(f'{origem:8s} entrada={len(itens)} grupos={len(grupos)} ' + ' '.join(f'{k}={v}' for k, v in sorted(cont.items())))


def cmd_cubo(rng):
    for origem, arq in ZIPS.items():
        z = zipfile.ZipFile(BRUTOS / arq)
        itens = []
        for n in sorted(z.namelist()):
            m = re.match(r'(train|valid|test)/images/((.+)\.rf\.(\w+))\.\w+$', n)
            if not m:
                continue
            caixas = ler_rotulo(z.read(f'{m[1]}/labels/{m[2]}.txt').decode(), CUBO)
            # no ai-minor o nome antes de .rf. identifica a foto original das 3 cópias aumentadas; no Ayush ele se repete
            # entre vídeos diferentes, então só o hash agrupa
            chave = m[3] if origem != 'ayush' else None
            itens.append((f'{m[3]}_{m[4][:8]}', chave, lambda n=n: z.read(n), caixas))
        gravar_origem(origem, itens, rng)


def baixar(args):
    split, iid = args
    destino = BRUTOS / 'openimages/imagens' / f'{iid}.jpg'
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(f'https://open-images-dataset.s3.amazonaws.com/{split}/{iid}.jpg', destino)
    return destino


def cmd_bolas(rng):
    caixas, ruins, split_oi = collections.defaultdict(list), set(), {}
    for s in ('validation', 'test'):
        with open(BRUTOS / f'openimages/{s}-bbox.csv') as f:
            for r in csv.DictReader(f):
                if r['LabelName'] not in OI_BOLAS | OI_OUTRAS_BOLAS:
                    continue
                if r['IsGroupOf'] == '1' or r['IsDepiction'] == '1':   # caixa sobre várias bolas, ou desenho
                    ruins.add(r['ImageID'])
                x0, x1, y0, y1 = (float(r[k]) for k in ('XMin', 'XMax', 'YMin', 'YMax'))
                caixas[r['ImageID']].append((BOLA, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, r['LabelName']))
                split_oi[r['ImageID']] = s
    # metadados: licença/autor (a CC BY exige atribuição) e rotação; com rotação != 0 as caixas valem para a imagem
    # girada, e o arquivo no S3 não está girado, então essas imagens ficam de fora
    meta = {}
    for s in ('validation', 'test'):
        with open(BRUTOS / f'openimages/{s}-metadados.csv') as f:
            meta.update((r['ImageID'], r) for r in csv.DictReader(f) if r['ImageID'] in caixas)
    elegiveis = sorted(i for i, cs in caixas.items() if i not in ruins and meta[i]['Rotation'] == '0.0'
                       and any(c[-1] in OI_BOLAS for c in cs))
    escolhidas = rng.sample(elegiveis, min(OI_MAX, len(elegiveis)))
    print(f'open images: {len(caixas)} imagens com bola, {len(ruins)} com group-of/desenho, '
          f'{len(elegiveis)} elegíveis, baixando {len(escolhidas)}')
    with ThreadPoolExecutor(8) as ex:
        arquivos = list(ex.map(baixar, [(split_oi[i], i) for i in escolhidas]))
    itens = [(i, None, a.read_bytes, [c[:5] for c in caixas[i]]) for i, a in zip(escolhidas, arquivos)]
    gravar_origem('oi', itens, rng)
    with open(NOVO / 'atribuicao_openimages.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ImageID', 'Author', 'OriginalURL', 'License'])
        w.writerows([i, meta[i]['Author'], meta[i]['OriginalURL'], meta[i]['License']] for i in escolhidas)


def iou(a, b):
    """IoU entre caixas cx cy w h normalizadas."""
    ax0, ay0, ax1, ay1 = a[0] - a[2] / 2, a[1] - a[3] / 2, a[0] + a[2] / 2, a[1] + a[3] / 2
    bx0, by0, bx1, by1 = b[0] - b[2] / 2, b[1] - b[3] / 2, b[0] + b[2] / 2, b[1] + b[3] / 2
    inter = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
    return inter / (a[2] * a[3] + b[2] * b[3] - inter + 1e-9)


def cmd_pseudo(conf):
    """Completa os rótulos com as detecções do yolo11m nas outras classes, para pessoa e mesa ao fundo não virarem 'fundo'."""
    from ultralytics import YOLO
    modelo = YOLO(PESOS / 'yolo11m.pt')
    classes = [c for c in range(80) if c != CUBO]
    cont = collections.Counter()
    imagens = sorted(NOVO.glob('images/*/*.jpg'))
    for i, p in enumerate(imagens):
        # uma imagem por chamada: com uma lista, a Ultralytics carrega todas na RAM antes de começar (autocast_list)
        destino = NOVO / 'labels' / p.parent.name / f'{p.stem}.txt'
        if destino.exists():   # retomável: só rotula o que falta
            continue
        r = modelo.predict(str(p), conf=conf, classes=classes, verbose=False)[0]
        humano = (NOVO / 'labels_humanos' / p.parent.name / f'{p.stem}.txt').read_text()
        caixas_h = [[float(x) for x in l.split()[1:]] for l in humano.splitlines()]
        linhas = []
        for c, b in zip(r.boxes.cls.tolist(), r.boxes.xywhn.tolist()):
            if any(iou(b, h) > 0.5 for h in caixas_h):   # o mesmo objeto já tem rótulo humano (cubo ou bola)
                cont['sobreposta_descartada'] += 1
                continue
            linhas.append(f'{int(c)} {b[0]:.6f} {b[1]:.6f} {b[2]:.6f} {b[3]:.6f}\n')
            cont[modelo.names[int(c)]] += 1
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(humano + ''.join(linhas))
        if i % 200 == 0:
            print(f'{i}/{len(imagens)}', flush=True)
    print('pseudo-rótulos:', dict(cont.most_common(15)))


def cmd_conferir(rng):
    nomes = nomes_com_cubo()
    cont, lados = collections.Counter(), collections.defaultdict(list)
    rotulados = sorted(NOVO.glob('labels/*/*.txt'))
    for t in rotulados:
        origem, split = t.stem.split('_')[0], t.parent.name
        h, w = cv2.imread(str(NOVO / 'images' / split / f'{t.stem}.jpg')).shape[:2]
        esc = 640 / max(h, w)   # escala do letterbox para imgsz=640
        cont[origem, split, 'imagens'] += 1
        n_h = len((NOVO / 'labels_humanos' / split / t.name).read_text().splitlines())
        for k, l in enumerate(t.read_text().splitlines()):
            c, cx, cy, bw, bh = l.split()
            cont[origem, split, 'humanas' if k < n_h else 'pseudo'] += 1
            if k < n_h:
                lados[origem].append(np.sqrt(float(bw) * w * float(bh) * h) * esc)
    origens = sorted({k[0] for k in cont})
    tabela = ''.join(f'| {o} | ' + ' | '.join(str(cont[o, sp, 'imagens']) for sp in FRACOES) + ' |\n' for o in origens)
    (NOVO / 'README.md').write_text(ATRIBUICAO + '\n## Imagens por divisão\n\n| Origem | train | val | test |\n'
                                    '| --- | --- | --- | --- |\n' + tabela)
    print(f'{"origem":8s} ' + '  '.join(f'{s:>18s}' for s in FRACOES) + '   (imagens/caixas humanas/pseudo)')
    for o in origens:
        print(f'{o:8s} ' + '  '.join(f'{cont[o, s, "imagens"]:6d}/{cont[o, s, "humanas"]:5d}/{cont[o, s, "pseudo"]:5d}'
                                     for s in FRACOES))
    print('\nlado da caixa humana a imgsz=640 (px): p10 / p50 / p90, fração < 32 px (objeto "small" do COCO)')
    for o in origens:
        v = np.array(lados[o])
        print(f'{o:8s} {np.percentile(v, 10):5.0f} / {np.percentile(v, 50):5.0f} / {np.percentile(v, 90):5.0f}   '
              f'{(v < 32).mean():.0%}')
    # grade 4x4 de amostras: verde = rótulo humano, laranja = pseudo-rótulo
    painel = []
    for t in rng.sample(rotulados, 16):
        img = cv2.imread(str(NOVO / 'images' / t.parent.name / f'{t.stem}.jpg'))
        h, w = img.shape[:2]
        n_h = len((NOVO / 'labels_humanos' / t.parent.name / t.name).read_text().splitlines())
        for k, l in enumerate(t.read_text().splitlines()):
            c, cx, cy, bw, bh = (float(x) for x in l.split())
            p0 = (int((cx - bw / 2) * w), int((cy - bh / 2) * h))
            p1 = (int((cx + bw / 2) * w), int((cy + bh / 2) * h))
            cor = (0, 255, 0) if k < n_h else (0, 140, 255)
            cv2.rectangle(img, p0, p1, cor, max(2, w // 200))
            cv2.putText(img, nomes[int(c)], (p0[0], max(p0[1] - 5, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, w / 800, cor, max(1, w // 400))
        f = 400 / max(h, w)
        img = cv2.resize(img, (int(w * f), int(h * f)))
        painel.append(cv2.copyMakeBorder(img, 0, 400 - img.shape[0], 0, 400 - img.shape[1], cv2.BORDER_CONSTANT))
    cv2.imwrite(str(NOVO / 'grade.jpg'), cv2.vconcat([cv2.hconcat(painel[i:i + 4]) for i in range(0, 16, 4)]))
    print(f'\ngrade: {NOVO / "grade.jpg"}')


def ligar(pares, destino):
    """Cria links simbólicos (imagem, rótulo) em destino/images e destino/labels: o replay sem copiar 12 mil imagens."""
    for sub in ('images', 'labels'):
        shutil.rmtree(destino.parent.parent / sub / destino.name, ignore_errors=True)
        (destino.parent.parent / sub / destino.name).mkdir(parents=True)
    for img, rot in pares:
        (destino.parent.parent / 'images' / destino.name / img.name).symlink_to(img)
        if rot is not None:
            (destino.parent.parent / 'labels' / destino.name / rot.name).symlink_to(rot)


def cmd_coco(coco_imagens, trabalho, n_replay, n_val, rng):
    """Monta o replay do COCO e a validação sem a classe 78; existe porque o COCO original tem 78 = secador."""
    from ultralytics.utils import ASSETS_URL, YAML
    from ultralytics.utils.downloads import download
    coco = trabalho / 'coco'
    if not (coco / 'labels/train2017').exists():
        download([f'{ASSETS_URL}/coco2017labels.zip'], dir=trabalho)   # extrai em trabalho/coco/labels/{train,val}2017
    rot = coco / 'labels'
    # treino: tira as imagens com secador (rótulo 78 antigo contradiria o cubo) e sorteia o replay
    todas = sorted((rot / 'train2017').glob('*.txt'))
    sem78 = [t for t in todas if not any(l.split()[0] == str(CUBO) for l in t.read_text().splitlines())]
    replay = rng.sample(sem78, n_replay)
    ligar([(coco_imagens / 'train2017' / f'{t.stem}.jpg', t) for t in replay], coco / 'images' / 'replay')
    # validação: as 5 mil imagens, com as linhas 78 removidas (cópia filtrada; imagem sem rótulo = fundo, como no oficial)
    filtrado = rot / 'val2017_filtrado'   # os links em labels/val2017_sem78 apontam para cá
    shutil.rmtree(filtrado, ignore_errors=True)
    filtrado.mkdir()
    removidas, pares = 0, []
    for img in sorted((coco_imagens / 'val2017').glob('*.jpg')):
        t = rot / 'val2017' / f'{img.stem}.txt'
        if t.exists():
            linhas = t.read_text().splitlines()
            manter = [l for l in linhas if l.split()[0] != str(CUBO)]
            removidas += len(linhas) - len(manter)
            (filtrado / t.name).write_text(''.join(f'{l}\n' for l in manter))
        pares.append((img, filtrado / t.name if t.exists() else None))
    ligar(pares, coco / 'images' / 'val2017_sem78')
    ligar(rng.sample(pares, n_val), coco / 'images' / 'val_epocas')   # validação por época: mais barata
    nomes = nomes_com_cubo()
    YAML.save(trabalho / 'treino.yaml', {'train': [str(coco / 'images/replay'), str(NOVO / 'images/train')],
                                        'val': [str(coco / 'images/val_epocas'), str(NOVO / 'images/val')],
                                        'names': nomes})
    print(f'coco train2017: {len(todas)} rótulos, {len(todas) - len(sem78)} com secador fora, replay={len(replay)}')
    print(f'coco val2017: {len(pares)} imagens, {removidas} caixas 78 removidas, val_epocas={n_val}')
    print(f'data.yaml: {trabalho / "treino.yaml"}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('etapa', choices=['cubo', 'bolas', 'pseudo', 'conferir', 'coco'])
    ap.add_argument('--conf', type=float, default=0.5, help='confiança mínima dos pseudo-rótulos')
    ap.add_argument('--coco-imagens', type=Path, help='coco: pasta com train2017/ e val2017/ (imagens)')
    ap.add_argument('--trabalho', type=Path, default=Path('/kaggle/working'), help='coco: onde gravar links e yaml')
    ap.add_argument('--n-replay', type=int, default=12000, help='coco: imagens do replay (provisório, bloco 5)')
    ap.add_argument('--n-val', type=int, default=1000, help='coco: imagens do COCO val usadas a cada época')
    a = ap.parse_args()
    rng = random.Random(0)
    {'cubo': lambda: cmd_cubo(rng), 'bolas': lambda: cmd_bolas(rng),
     'pseudo': lambda: cmd_pseudo(a.conf), 'conferir': lambda: cmd_conferir(rng),
     'coco': lambda: cmd_coco(a.coco_imagens, a.trabalho, a.n_replay, a.n_val, rng)}[a.etapa]()
