# mapas/

Mapas de ocupação do laboratório (o par `.yaml` + `.pgm`, no formato do `map_server` do Nav2). As coordenadas estão no referencial `map`, em metros. Como gerar e editar: [mapa do laboratório](../docs/laboratorio/mapa-do-laboratorio.md).

| Arquivo | O que é | Origem |
| --- | --- | --- |
| [`lab_20261217_editado.yaml`](lab_20261217_editado.yaml) | **Mapa da missão** (`missao/config/lab.yaml`): sala e corredor, com as paredes virtuais e as áreas espúrias apagadas | `missao/editar_mapa.py` com `missao/config/lab-edicoes-20261217.yaml` sobre o `lab_20261217_reto` |
| [`lab_20261217_editado-conferir.png`](lab_20261217_editado-conferir.png) | Para conferir: as edições destacadas | `missao/editar_mapa.py` |
| [`lab_20261217-setores.png`](lab_20261217-setores.png) | Para conferir: os setores, os pontos de busca numerados e as docas | `python3 missao/desenhar_setores.py missao/config/lab.yaml` |
| [`lab_20261217_reto.yaml`](lab_20261217_reto.yaml) | O mapa do SLAM girado -16,4°, com o corredor no eixo x | `missao/girar_mapa.py` |
| [`lab_20261217.yaml`](lab_20261217.yaml) | O mapa **original** do SLAM. Não se edita: é a entrada das edições | SLAM com o `robot1`, 17/12/2026 |
| [`lab_final_editado.yaml`](lab_final_editado.yaml) | O mapa de 07/12, anterior à mudança da sala. Só a simulação o usa (`missao/config/lab-sim.yaml`) | SLAM com o `robot2`, 07/12/2026, editado |

O estado do SLAM (`*.posegraph` e `*.data`) fica só no PC do laboratório, fora do Git. Ele permite continuar o mesmo mapa depois, se faltar uma área.

Para mudar o mapa da missão, edite `missao/config/lab-edicoes-20261217.yaml` e rode `python3 missao/editar_mapa.py missao/config/lab-edicoes-20261217.yaml` no container. Nunca edite um `.pgm` à mão.
