# Visão: próximos passos

Estado em 07/12/2026. Método escolhido para a posição: [projeção no chão](visao.md#posição-pela-projeção-no-chão-0712-robot1). Medições e decisões em [visao.md](visao.md).

## Na ordem

1. Medir bola de vôlei e urso de pelúcia na câmera (detecção e limiar), como no cubo.
2. `visao/no_camera.py` passa a publicar a posição relativa ao robô, com `ponto_no_chao` (já escrita e testada).
3. Converter para o mapa pelo TF e publicar em `/missao/observacao`. Depende do mapa e da localização do laboratório; o `lab.yaml` ainda precisa das docas e do catálogo (cubo e urso).
4. Medir o lateral (dois pontos com a distância entre eles conhecida) e repetir a calibração em cada robô.

## Pendências abertas

- Garrafa vermelha no chão a 1 e 2 m não é detectada.
- Bola de vôlei e urso de pelúcia nunca foram testados na câmera.
- A versão do `no_camera.py` com limiar por classe ainda não rodou no robô.
- `lab.yaml`: mapa novo, docas, pontos de busca e catálogo com cubo e urso (a equipe do mapa está editando o mapa).
