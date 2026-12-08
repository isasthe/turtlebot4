# Visão: próximos passos

Estado em 08/12/2026. Método para a posição: [projeção no chão](visao.md#posição-pela-projeção-no-chão-0712-robot1). Medições em [visao.md](visao.md); índice da pasta no [README](README.md).

## Pronto

- YOLO11n próprio dentro da OAK-D (`carregar_modelo.sh`), sem profundidade.
- `no_camera.py`: só as classes da prova, limiar por classe, fração da cor pedida e posição relativa ao robô. Rodou no `robot1`.
- Calibração da projeção no `robot1`: erro de 6 cm num ponto às cegas.
- Ligação com a missão (posição no mapa em `/missao/observacao`, cor do pedido, nomes alternativos no catálogo): **código pronto, ensaiado só com ROS falso**.

## Na ordem

1. **Garrafa:** duas garrafas da cena de teste não saíram (uma vira `parking meter`, a outra fica abaixo do limiar). Decidir entre: aceitar outras classes para "garrafa" quando a cor confirmar (medir antes os falsos positivos); procurar a garrafa só pela cor; ou a opção B, com outro modelo no PC.
2. Conferir com trena a posição publicada, incluindo o desvio lateral.
3. Medir bola de vôlei e urso de pelúcia (detecção e limiar).
4. Testar no robô a ligação com a missão, com a localização ativa: posição no mapa contra a trena; relógios da Raspberry, da Create 3 e do PC (diferença grande quebra o TF); `/missao/estado` chegando à Raspberry; quantos quadros ficam sem TF.
5. Repetir a calibração em cada robô.

## Pendências abertas

- Cores da garrafa ainda não medidas na câmera real: amarelo, azul, verde, laranja, branco, marrom e rosa.
- `lab.yaml`: já aponta para `lab_final_editado`, com os quatro objetos no catálogo (08/12). Com o Isac: docas medidas, pontos gerados de novo (os atuais ainda são do mapa antigo) e áreas com nomes de lugar.
- **Sugestão a testar:** exigir 3 quadros seguidos antes de avisar o coordenador (`QUADROS_SEGUIDOS`). Medir falsos positivos que passam e o atraso, com o robô parado e andando.
- Cinza, prata e transparente não existem na tabela de cores: sem cor reconhecida, qualquer garrafa é aceita.
- Robô em movimento e funcionamento longo: não testados.
