# Visão: próximos passos

Estado em 07/12/2026. Método para a posição: [projeção no chão](visao.md#posição-pela-projeção-no-chão-0712-robot1). Medições em [visao.md](visao.md); índice da pasta no [README](README.md).

## Pronto

- YOLO11n próprio dentro da OAK-D (`carregar_modelo.sh`), sem profundidade.
- `no_camera.py`: só as classes da prova, limiar por classe, fração da cor pedida e posição relativa ao robô. Rodou no `robot1`.
- Calibração da projeção no `robot1`: erro de 6 cm num ponto às cegas.

## Na ordem

1. **Garrafa:** duas garrafas da cena de teste não saíram (uma vira `parking meter`, a outra fica abaixo do limiar). Decidir entre: aceitar outras classes para "garrafa" quando a cor confirmar (medir antes os falsos positivos); procurar a garrafa só pela cor; ou a opção B, com outro modelo no PC.
2. Conferir com trena a posição publicada, incluindo o desvio lateral.
3. Medir bola de vôlei e urso de pelúcia (detecção e limiar).
4. Converter para o mapa pelo TF e publicar em `/missao/observacao`, com o nome do catálogo e a cor vinda do pedido. Depende do mapa, da localização e das docas.
5. Repetir a calibração em cada robô.

## Pendências abertas

- Cores da garrafa ainda não medidas na câmera real: amarelo, azul, verde, laranja, branco, marrom e rosa.
- `lab.yaml`: mapa novo, docas, pontos de busca e catálogo com cubo e urso (a equipe do mapa está editando o mapa).
- Robô em movimento e funcionamento longo: não testados.
