"""Mundo do Gazebo a partir de um mapa de ocupação: cada bloco de células não livres vira uma caixa.

Uso, no container (da raiz do repositório):
    python3 sim/mapa_para_mundo.py mapas/lab_final_editado.yaml sim/mundos/lab.sdf

O referencial do mundo coincide com o do mapa: as poses das docas do YAML da missão servem de
spawn (x1..x3, y1..y3, yaw1..yaw3 do sim.launch.py). Células desconhecidas também viram parede,
como a missão as trata. As cadeiras do mapa são só as pernas: aqui viram pilares, como o lidar as vê.
O cabeçalho (física, plugins, luz, chão) é o do maze oficial do TurtleBot 4.

Colisão: uma caixa por retângulo. Visual: uma malha só (STL ao lado do .sdf). Com 857 visuais
separados, os três lidares derrubavam a simulação a 30% do tempo real; com a malha única, ~100% (09/12).
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from missao.mapa import carregar  # noqa: E402

ALTURA = 0.6   # m: acima do lidar (~0,2 m); a câmera fica desligada nos testes de navegação


def retangulos(ocupado):
    """Junta células ocupadas em retângulos (linha, coluna, altura, largura), guloso por linha."""
    usado = np.zeros_like(ocupado)
    altura, largura = ocupado.shape
    for linha in range(altura):
        coluna = 0
        while coluna < largura:
            if not ocupado[linha, coluna] or usado[linha, coluna]:
                coluna += 1
                continue
            fim = coluna
            while fim + 1 < largura and ocupado[linha, fim + 1] and not usado[linha, fim + 1]:
                fim += 1
            baixo = linha
            while baixo + 1 < altura and ocupado[baixo + 1, coluna:fim + 1].all() \
                    and not usado[baixo + 1, coluna:fim + 1].any():
                baixo += 1
            usado[linha:baixo + 1, coluna:fim + 1] = True
            yield linha, coluna, baixo - linha + 1, fim - coluna + 1
            coluna = fim + 1


def colisao(nome, x, y, sx, sy):
    return (f'<collision name="{nome}"><pose>{x:.3f} {y:.3f} {ALTURA / 2} 0 0 0</pose>'
            f'<geometry><box><size>{sx:.3f} {sy:.3f} {ALTURA}</size></box></geometry></collision>')


def triangulos(x, y, sx, sy):
    """Faces laterais e de cima de uma caixa (o chão não aparece)."""
    a, b, c, d = (x - sx / 2, y - sy / 2), (x + sx / 2, y - sy / 2), (x + sx / 2, y + sy / 2), (x - sx / 2, y + sy / 2)
    for p, q in ((a, b), (b, c), (c, d), (d, a)):
        yield (p[0], p[1], 0), (q[0], q[1], 0), (q[0], q[1], ALTURA)
        yield (p[0], p[1], 0), (q[0], q[1], ALTURA), (p[0], p[1], ALTURA)
    yield (*a, ALTURA), (*b, ALTURA), (*c, ALTURA)
    yield (*a, ALTURA), (*c, ALTURA), (*d, ALTURA)


def salvar_stl(caminho, tris):
    with open(caminho, 'wb') as f:
        f.write(b'\0' * 80 + struct.pack('<I', len(tris)))
        for tri in tris:
            f.write(struct.pack('<12fH', 0, 0, 0, *[v for ponto in tri for v in ponto], 0))


def main():
    mapa_yaml, saida = Path(sys.argv[1]), Path(sys.argv[2])
    mapa = carregar(mapa_yaml)
    r = mapa.resolucao
    partes, tris = [], []
    for i, (linha, coluna, alt, larg) in enumerate(retangulos(mapa.ocupado)):
        # Centro do retângulo: média dos centros da primeira e da última célula.
        x0, y0 = mapa.para_metros(linha, coluna)
        x1, y1 = mapa.para_metros(linha + alt - 1, coluna + larg - 1)
        x, y, sx, sy = (x0 + x1) / 2, (y0 + y1) / 2, larg * r, alt * r
        partes.append(colisao(f'b{i}', x, y, sx, sy))
        tris.extend(triangulos(x, y, sx, sy))
    nome = saida.stem
    malha = saida.resolve().with_suffix('.stl')
    cabecalho = Path('/opt/ros/humble/share/turtlebot4_ignition_bringup/worlds/maze.sdf').read_text()
    cabecalho = cabecalho[:cabecalho.index("<model name='border'>")]
    cabecalho = cabecalho.replace("<world name='maze'>", f"<world name='{nome}'>")
    cabecalho = cabecalho.replace('<size>100 100</size>', '<size>300 300</size>')
    saida.parent.mkdir(parents=True, exist_ok=True)
    salvar_stl(malha, tris)
    visual = (f'<visual name="paredes"><geometry><mesh><uri>file://{malha}</uri></mesh></geometry>'
              '<material><ambient>0.5 0.5 0.55 1</ambient><diffuse>0.5 0.5 0.55 1</diffuse></material></visual>')
    saida.write_text(cabecalho + '<model name="paredes"><static>true</static><link name="link">'
                     + ''.join(partes) + visual + '</link></model>\n    </world>\n</sdf>\n')
    print(f'{saida}: {len(partes)} caixas de colisão, malha {malha.name} com {len(tris)} triângulos, mundo "{nome}"')


if __name__ == '__main__':
    main()
