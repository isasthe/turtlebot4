# 15/12/2026: descoberta no PC, subida de 27 s e quatro rodadas reais com o robot1

Dia de teste com o **robot1 sozinho** na rede `PixelLab-2.4GHz` (robot2 e robot3 fora do ar). Pergunta: a descoberta no PC (`ISAC_DESCOBERTA=pc`) resolve o B6, a subida cabe em 60 s e a rodada real funciona? Respostas curtas:

- **Subida:** 27 s com 1 robô (era 3 a 5 min). A conferência caiu de 56 s para 3 s.
- **Descoberta no PC:** funciona com o robô recém-reiniciado e limpo, mas **o B6 não está resolvido**.
- **Rodada real:** 4 rodadas, só a 2ª completa (3 de 3 objetos e volta à doca). O robô **parou no meio da patrulha** em 2 das 4, as rodadas 3 e 4 (Nav2 sem sair do lugar nos pontos 0 e 1), e ficou fora da doca.

Evidência (fora do Git, só no PC do laboratório): `logs/queda-robot1-20261215-1426/` e `logs/queda-robot1-20261215-1626/` (logs do servidor de descoberta do robô, das rodadas e da visão) e `logs/ambiente-20261215-*.jsonl`.

## O que foi feito

| Hora | O quê | Resultado |
|---|---|---|
| 14:10 | Subida no modo atual (`painel.sh robot1 --visao pc`) | 61 s, `odom` 19,9 Hz, `scan` 7,9 Hz, 0 erros |
| ~14:20 | Undock, meta de 1,2 m à frente da doca, dock | Undock ✅, meta **abortada** (DWB: "Trajectory Hits Obstacle"); depois o grafo do robô caiu (B6) |
| 14:52 | `ISAC_DESCOBERTA=pc`, robô **sujo** (6.340 erros de um container esquecido) | Reprovou: Nav2 sem `active` em 120 s, 643 erros em 1 min. **Não vale** como reprovação |
| 15:01 | `ISAC_DESCOBERTA=pc`, robô reiniciado e limpo | Subida em 92 s, 0 erros; undock, meta e dock ✅ |
| 15:15 a 15:38 | 3 ciclos de undock, meta e dock, 8 min entre eles | 3 metas ✅; 2 docks ✅ e 1 abortado (`dock_visible: false`), reposicionado e acoplado; 0 erros |
| 16:09 | Nova `conferir.py` (nó só) | Conferência em 3 s, subida em 27,7 s |
| 16:18 | **Rodada 1:** `lab.yaml`, pedido de 3 objetos | 0 objetos, cobertura 29,7 %; ver a causa abaixo |
| 16:25 e 16:40 | Descer e subir no mesmo boot | **Falhou** (Nav2 sem `active`, `odom`/`dock_status`/TF sem chegar), com 0 erros no servidor do robô |
| 16:55 | **Rodada 2:** `lab-sala-um-robo.yaml`, robô reiniciado | **3 de 3 objetos**, cobertura 90,9 %, 351 s, acoplou e fechou válida |
| 17:16 | **Rodada 3:** mesma config, robô reiniciado | Garrafa 16 s e cubo 50 s; depois o Nav2 travou. **Inválida aos 155 s, fora da doca** |
| 17:34 | **Rodada 4:** mesma config, robô reiniciado | Cubo 89 s e urso 102 s; o Nav2 travou de novo. **Inválida aos 355 s, fora da doca**, cobertura 36,4 % |

## Erros identificados

### 1. Zero objetos na rodada 1: o TF chegava depois da imagem (corrigido, commit `f226ff0`)
- O quadro da câmera de fábrica chega ao PC com o TF 10 a 100 ms **atrás**. As duas buscas existentes (no instante da imagem e ancorada no `odom`) falhavam com "Lookup would require extrapolation into the future": 55 avisos e 28 detecções sem posição no mapa.
- A visão só publica uma observação depois de 3 quadros seguidos com posição (`QUADROS_SEGUIDOS = 3`). Houve 3 candidatas (garrafa 0,54, cubo 0,44 e 0,36) e nenhuma chegou a 3 seguidas: **0 observações ao coordenador**.
- **Correção:** `missao/percepcao_camera.py`, `transformacao_no_mapa`: terceiro recurso, o TF mais recente. A 0,2 m/s, 0,1 s de atraso são 2 cm. Teste: `missao/test_percepcao.py::test_imagem_a_frente_do_tf_usa_o_mais_recente`. Depois dela, 0 avisos de extrapolação e 16 observações publicadas na rodada 2.

### 2. Um robô só nunca conclui um objeto com o `lab.yaml`
- A confirmação exige o relato de outro robô. Sem `ensaio.sem_confirmacao`, o achado fica `localizado`.
- **Config nova (commit `f226ff0`):** `missao/config/lab-sala-um-robo.yaml`, busca só em `sala_leste` e `sala_oeste`, `sem_confirmacao: true` e `repetir_pontos: true`.

### 3. O robot1 para no meio da patrulha: Nav2 não sai do lugar nos pontos 0 e 1 (**causa achada em 16/12, ver o fim desta seção**)
- Nas rodadas 3 e 4 (e na saída da doca do dia), o `status 6` aparece nos pontos 0 e 1 da `sala_leste` (aprox. (-23,7; -1,4) e (-22,7; -1,4)), o robô anda de 0 a 0,6 m e o coordenador encerra com "Nav2: ele não sai do lugar". A rodada acaba **inválida e o robô fica fora da doca**.
- O controlador (DWB) recusa todas as 419 trajetórias: "Trajectory Hits Obstacle" **268 vezes** na rodada 3 (804 no log de 17:15 até o fim), "Controller patience exceeded" 42 vezes, "Collision Ahead" 17 vezes.
- **Não é rede nem B6:** `odom` 20 Hz, `scan` 8 Hz, 0 erros no servidor do robô, ping médio de 3 a 16 ms.
- **Não é o robô encurralado:** o laser mostrou 0,91 m livre à frente e 1 a 2 m nos outros lados, com um único ponto a 0,36 m.
- Limpar os costmaps (`clear_entirely_*`) e mandar uma meta ao ponto de saída **não resolveu** (o log subiu de 265 para 357 "Hits Obstacle").
- Os pontos ficam perto das docas vazias do robot2 e do robot3 e dos objetos da prova (o mapa não mostra docas nem objetos). **Hipótese, não confirmada:** a inflação do costmap local vê obstáculo nesse trecho.
- **16/12, causa pelos logs (a hipótese acima estava errada):** o robô travou em (-23,89; -2,35) e (-24,01; -2,16), a caminho do ponto 0, entre pés de cadeira que estão no mapa de 07/12. O costmap local do TurtleBot 4 inclui o mapa (`static_layer`): o centro do robô ficou a 0,17 m de um pixel ocupado (raio 0,175 m), enquanto o laser via 0,36 m livres. O laser não apaga o que vem do mapa, e o giro e a ré também recusaram ("Collision Ahead"). A falha no ponto 1 é o mesmo travamento. Correção: costmap local sem o mapa, como no `nav2_bringup` oficial (E22 nas [pendências](../../entregas/entrega-final-pendencias.md)).

### 4. O B6 (queda do grafo ROS do robô) não está resolvido pela descoberta no PC
- Com o robô limpo, a descoberta no PC funcionou: 8 subidas boas, 0 erros em rodadas inteiras, `odom` 20 Hz.
- Depois de descer e subir no mesmo boot, o robô perdeu o grafo em 2 de 4 casos (16:25 e 16:40): o PC via 1 a 47 tópicos do robot1, contra ~70, e o servidor do robô tinha **0 erros**. A hipótese de que o PC suja o servidor **não explica** esse caso.
- No modo atual, o grafo também caiu depois do undock e da meta abortada (1.160 erros em 3 min, 83 % do prefixo do PC).
- **Regra prática até achar a causa:** reiniciar o Raspberry do robô antes de cada subida (`ssh ubuntu@<ip> sudo systemctl reboot`), com o container do PC descido. Reiniciar resolveu todas as vezes.

### 5. A rodada com robô sujo reprova por engano
Uma primeira rodada com `ISAC_DESCOBERTA=pc` foi dada como reprovada porque o servidor do robô ainda tinha 6.340 erros de um container que ficou ligado durante o reinício. Antes de comparar modos: descer o container, reiniciar o robô, conferir `erros=0` em `journalctl -u discovery -b`.

### 6. Rede oscilante
No `PixelLab-2.4GHz` o ping ao robô foi de 8 ms, depois 500 a 1.700 ms (média 1,1 s, com sinal de -35 dBm e pouco tráfego nosso), depois 3,5 ms, em 30 min. Nessa janela o `odom` caiu para 7 Hz e o `scan` para 1,6 Hz. Medir o ping antes de qualquer taxa e não mover o robô com latência acima de ~100 ms.

### 7. Outros achados menores
- A imagem de prévia da câmera de fábrica é **250×250**: a garrafa tem de 9 a 24 px de largura e as confianças ficam baixas (0,12 a 0,28 em muitos quadros).
- O dock abortou 1 vez de 4 (ciclo 3) por alinhamento: `dock_visible: false` a (-22,76; -4,06). Reposicionar no ponto de saída resolveu.
- O robô levou ~106 s para entregar o 1º quadro na rodada 1 (câmera desligada na doca, como já documentado).
- Na rodada 4, a LLM classificou "volte pra onde esta o cubo magico" e "qual a cor do urso de pelucia" sem ação visível no log da missão; não analisado.

## O que melhorar, em ordem

1. ~~O Nav2 não sai do lugar nos pontos 0 e 1 (item 3).~~ Causa achada e corrigida em 16/12 (costmap local sem o mapa); falta passar pelo trecho com o robô.
2. **Volta à doca quando o Nav2 falha:** hoje a rodada acaba inválida e deixa o robô fora da doca. O coordenador deveria tentar acoplar (ou pedir ajuda) antes de encerrar. Ver o E20 e o E21.
3. **Achar a causa do B6 depois de uma rodada ou de descer e subir.** Coletar `ros2 topic info -v` e o `journalctl -u discovery` **no instante da falha**, antes de reiniciar. Testar a descoberta com 2 robôs e no 5 GHz.
4. **Resolução da câmera:** subir de 250×250 para algo maior, ou usar a câmera RGB cheia, se a rede aguentar.
5. ~~Commitar a correção do TF, o teste e a config~~ feito em `f226ff0`.

## O que ainda não foi verificado
- Rodada com 2 ou 3 robôs, com a descoberta no PC (o caso em que o servidor de um recebe os nós do outro).
- O 5 GHz (`PixelLab-5GHz`, só no laboratório).
- ~~A causa do travamento do Nav2 nos pontos 0 e 1.~~ Achada em 16/12 pelos logs; **a correção (costmap local sem o mapa) ainda não foi vista com o robô.**
- O comportamento depois de 25 min ligado, no modo atual, comparado à descoberta no PC (uma amostra só).
