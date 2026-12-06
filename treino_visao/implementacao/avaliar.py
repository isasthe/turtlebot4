"""Mede cada modelo nos mesmos conjuntos e grava uma linha por (modelo, conjunto) em resultados/execucoes.csv.

Existe para que toda comparação do relatório saia de números medidos do mesmo jeito: COCO val2017 sem a classe 78
(esquecimento nas 79 classes), teste do cubo por origem (classe 78) e teste das bolas (classe 32). A partir de
treino_visao/:
    python implementacao/avaliar.py --modelos pesos/yolo11n.pt                         # só os testes do dataset novo
    python implementacao/avaliar.py --modelos yolo11n.pt best.pt --coco /kaggle/working/coco --device 0
"""
import argparse, csv, time
from datetime import datetime
from pathlib import Path

from preparar_dados import BOLA, CUBO, NOVO, RAIZ, nomes_com_cubo

# origem -> classe que o teste mede; o resto dos rótulos (pseudo) não entra na métrica
TESTES = {'aiminor': CUBO, 'ziad': CUBO, 'ayush': CUBO, 'oi': BOLA}
CAMPOS = ['data', 'modelo', 'conjunto', 'classe', 'imagens', 'mAP50', 'mAP50_95', 'segundos']


def conjuntos(coco, pasta):
    """Monta (nome, data.yaml, classe, imagens) de cada conjunto; classe None = média das 79 classes sem a 78."""
    from ultralytics.utils import YAML
    nomes, saida = nomes_com_cubo(), []
    if coco:
        pasta_val = coco / 'images/val2017_sem78'
        saida.append(('coco_val2017', str(pasta_val), None, len(list(pasta_val.iterdir()))))
    for origem, classe in TESTES.items():
        lista = pasta / f'test_{origem}.txt'
        imagens = sorted(NOVO.glob(f'images/test/{origem}_*.jpg'))
        lista.write_text(''.join(f'{p}\n' for p in imagens))
        saida.append((f'test_{origem}', str(lista), classe, len(imagens)))
    resultado = []
    for nome, val, classe, n in saida:
        arq = pasta / f'{nome}.yaml'
        YAML.save(arq, {'train': val, 'val': val, 'names': nomes})   # a Ultralytics exige a chave train
        resultado.append((nome, arq, classe, n))
    return resultado


def medir(modelo, arq, classe, args):
    m = modelo.val(data=str(arq), imgsz=args.imgsz, batch=args.batch, device=args.device, plots=False, verbose=False)
    idx, ap = list(m.box.ap_class_index), m.box.all_ap   # ap: (classes presentes, 10 limiares de IoU 0,50..0,95)
    if classe is None:
        manter = [i for i, c in enumerate(idx) if c != CUBO]
        return ap[manter, 0].mean(), ap[manter].mean()
    if classe not in idx:
        return 0.0, 0.0
    i = idx.index(classe)
    return ap[i, 0], ap[i].mean()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--modelos', nargs='+', required=True)
    ap.add_argument('--coco', type=Path, help='pasta coco/ montada por preparar_dados.py coco (só no Kaggle)')
    ap.add_argument('--csv', type=Path, default=RAIZ / 'resultados/execucoes.csv')
    ap.add_argument('--imgsz', type=int, default=640)
    ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--device', default='cpu')
    args = ap.parse_args()
    from ultralytics import YOLO
    pasta = args.csv.parent / 'listas'
    pasta.mkdir(parents=True, exist_ok=True)
    novo_csv = not args.csv.exists()
    with open(args.csv, 'a', newline='') as f:
        w = csv.writer(f, lineterminator='\n')   # LF, como o resto do repositório
        if novo_csv:
            w.writerow(CAMPOS)
        for caminho in args.modelos:
            modelo = YOLO(caminho)
            for nome, arq, classe, n in conjuntos(args.coco, pasta):
                t0 = time.time()
                m50, m5095 = medir(modelo, arq, classe, args)
                linha = [datetime.now().isoformat(timespec='minutes'), caminho, nome,
                         '79 classes' if classe is None else nomes_com_cubo()[classe], n,
                         f'{m50:.4f}', f'{m5095:.4f}', f'{time.time() - t0:.0f}']
                w.writerow(linha)
                f.flush()
                print(' | '.join(map(str, linha)), flush=True)
