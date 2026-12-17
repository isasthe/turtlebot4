# Visão: próximos passos

Estado em 09/12/2026. Método para a posição: [projeção no chão](visao.md#posição-pela-projeção-no-chão-0712-robot1). Medições em [visao.md](visao.md); índice da pasta no [README](README.md).

## Pronto

- YOLO11n próprio dentro da OAK-D (`carregar_modelo.sh`), sem profundidade.
- `no_camera.py`: só as classes da prova, limiar por classe, fração da cor pedida e posição relativa ao robô. Rodou no `robot1`.
- Calibração da projeção no `robot1`: erro de 6 cm num ponto às cegas.
- Ligação com a missão (posição no mapa em `/missao/observacao`, cor do pedido, nomes alternativos no catálogo): **código pronto, ensaiado só com ROS falso**.

## Na ordem

1. **Garrafa (09/12):** decidido e implementado: `skateboard` com 0,30 ou mais vale como garrafa só com a cor pedida conferida; sem cor, só `bottle`. Bege em `CORES` e transparente como pedido sem cor, testados nos 3 robôs. Falta: mais cenas (fundo escuro para a transparente, outra garrafa bege) e a preta no robot1, perto do limiar. Detalhes em [visao.md](visao.md#alcance-e-garrafa-d3-e-d4-0912).
2. **Alcance real (D4):** confirmar em campo o horizonte 270 do robot2 com um ponto de trena independente; medir o alcance a 0,5, 1 e 2 m, parado e andando; medir robot1 e robot3 com trena. O robot1 não tem `base_footprint` no TF: reiniciar fisicamente a Create 3. Conferir também a posição publicada, incluindo o desvio lateral.
3. Medir bola de vôlei e urso de pelúcia (detecção e limiar).
4. Testar no robô a ligação com a missão, com a localização ativa: posição no mapa contra a trena; relógios da Raspberry, da Create 3 e do PC (diferença grande quebra o TF); `/missao/estado` chegando à Raspberry; quantos quadros ficam sem TF.
5. Repetir a calibração em cada robô (09/12: o robot2 já tem o horizonte 270; faltam a confirmação em campo, o robot1 e o robot3 com trena).

## Pendências abertas

- Cores ainda não medidas na câmera real: amarelo, azul, verde, laranja, branco, marrom, rosa e ciano (ciano e rosa nem calibrados). Desde 10/12 a cor do pedido filtra também bola e urso (`cores` em `/missao/estado`, caixa inteira, limiar 0,3), mas nunca foi medida neles: o urso pode ficar abaixo de 0,3 por causa do fundo na caixa.
- `lab.yaml`: já aponta para `lab_final_editado`, com os quatro objetos no catálogo (08/12). Com o Isac: docas medidas, pontos gerados de novo (os atuais ainda são do mapa antigo) e áreas com nomes de lugar.
- **Sugestão a testar:** exigir 3 quadros seguidos antes de avisar o coordenador (`QUADROS_SEGUIDOS`). Medir falsos positivos que passam e o atraso, com o robô parado e andando.
- Cinza e prata não existem na tabela de cores: sem cor reconhecida, qualquer garrafa é aceita. Bege entrou em 09/12 e transparente tem tratamento próprio.
- Profundidade pela câmera: `over-current` só com a rede neural junto (07/12 e 09/12). Sem a rede (visão no PC), o `robot3` ficou 5 min sem corte e mediu com erro ~0,12·d², corrigível por `1/d_real = 1/d_medida + 0,10` (17/12). Adiada: ~80 s por robô a cada subida e Wi-Fi não medido; ver [rede e docas](../docs/laboratorio/rede-e-docas-da-frota.md).
- Robô em movimento e funcionamento longo: não testados.
