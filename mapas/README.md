# mapas/

Mapas de ocupação do laboratório (par `.yaml` + `.pgm`, formato do `map_server` do Nav2). Coordenadas no referencial `map`, em metros.

Anotações de posições candidatas das docas: [`pontos_doca.md`](pontos_doca.md) (provisórias; ver incertezas registradas).

| Arquivo | O que é | Origem |
| --- | --- | --- |
| [`lab_final_editado.yaml`](lab_final_editado.yaml) | **Mapa da missão.** Cópia do `lab_final` com a parede virtual no limite do corredor, as áreas espúrias apagadas e, desde 16/12, uma parede curta em cada doca do `lab.yaml` (A5) | `missao/editar_mapa.py` com [`missao/config/lab-edicoes.yaml`](../missao/config/lab-edicoes.yaml). A imagem `lab_final_editado-conferir.png` mostra a parede virtual em vermelho |
| [`lab_final_editado-setores.png`](lab_final_editado-setores.png) | Só para conferir: o mapa da missão com os setores, os pontos de busca numerados e as docas | `python3 missao/desenhar_setores.py missao/config/lab.yaml` no container; refazer ao regerar os pontos |
| [`lab_final.yaml`](lab_final.yaml) | Mapa **original** do SLAM: sala do laboratório e corredor (~37 × 17 m). Não editar: é a cópia de segurança e a entrada das edições | SLAM com o `robot2`, 07/12/2026 ([guia](../docs/laboratorio/mapa-do-laboratorio.md)) |
| [`mapa_lab_novo.yaml`](mapa_lab_novo.yaml) | Mapa antigo da sala, com ~60% não mapeado. Só histórico | Roberto, task 1 |

O estado do SLAM (`lab_final.posegraph` e `lab_final.data`, ~25 MB) fica só no PC do laboratório, fora do Git. Ele permite continuar o mesmo mapa depois, se faltar uma área.

Para mudar o mapa da missão, edite `missao/config/lab-edicoes.yaml` e rode `python3 missao/editar_mapa.py missao/config/lab-edicoes.yaml` no container. Nunca edite `lab_final.pgm` à mão.
