# 16/12/2026: E22 corrigido e verificado, três rodadas e um teste com o robot1

Dia com o **robot1 sozinho** na `PixelLab-2.4GHz`, depois de corrigir o E22 sem robô ([pendências](../../entregas/entrega-final-pendencias.md), E22). Perguntas: o robô ainda trava entre os pés de cadeira? Ele acha os três objetos (urso, garrafa de tinta gasta, cubo)? Respostas curtas:

- **E22, resolvido:** 4 passagens pela fresta onde ele travava, todas limpas, e **0** "Trajectory Hits Obstacle" com a localização certa (eram 357 na rodada 3 de 15/12).
- **Objetos:** o urso foi achado nas rodadas 2 e 3 (aos 45 s e 36 s). A garrafa foi **vista** (0,76 a 1,7 m) e recusada por uma regra de classe. O cubo caiu num **ponto cego**: o giro nos pontos de busca, que o espaçamento de 1,8 m supõe, ainda é a tarefa C6, que esperava este teste.
- **Nenhuma rodada fechou 3 de 3.** A última foi interrompida pelo operador aos 162 s (convidados na sala).

Evidência (fora do Git, só no PC do laboratório): `logs/missao-20261216-*.jsonl`, `logs/lab-robot1-nav2-20261216-*.log`, `logs/visao-pc-20261216-*.log`, `logs/ambiente-20261216-*.jsonl` e `logs/obstrucao-20261216/` (configs e mapa temporários do dia, poses do AMCL gravadas, scripts de teste).

**Atenção ao reproduzir:** as subidas deste dia rodaram com mudanças ainda não commitadas de outra sessão no `scripts/ambiente_lab.sh` e no `missao/conferir.py` (QD3 a QD5; o aviso "bateria não chegou" é delas).

## O que foi feito

| Hora | O quê | Resultado |
|---|---|---|
| 09:48 | Subida (`painel.sh robot1 --visao pc --config missao/config/lab-sala-um-robo.yaml`) | O robô não estava na doca (cabo da doca solto); descida e subida de novo |
| 09:51 | Subida de novo, robô acoplado | 29 s; costmap local `[voxel_layer, inflation_layer]` e global com o mapa, conferidos com `ros2 param get` |
| 09:57 | **Rodada 1:** sem objetos no chão | **Inválida** aos 567 s, fora da doca. O robô **não estava na doca do desafio**: o AMCL começou com a pose errada e ficou espelhado. Ver o erro 1 |
| 10:30 | Subida com mapa **temporário** (área ocupada por pessoas como parede) e a doca de hoje em (-24,35; -0,88), 90° | 82 s |
| 10:33 | **Rodada 2:** urso, garrafa e cubo no chão | **Válida**, 467 s, acoplou. Urso aos 45 s; 0 falhas de navegação em 2,5 voltas. Garrafa e cubo não. O operador mudou o cubo de lugar aos ~280 s e mandou voltar à doca aos 434 s |
| 13:31 | Subida com o mapa oficial e a doca de hoje | 86 s |
| 13:35 | **Teste do E22:** metas manuais entre o ponto 2 e o ponto 0 | 3 passagens ✅ (15 a 25 s cada); 1 meta perdida pela ferramenta de teste; 1 sem caminho por pessoas no trecho; parado pelo operador |
| 13:44 | Reinício do Raspberry do robot1 e subida | Robô limpo (0 erros na descoberta); subida "94 s", mas a localização ativou em 4,2 s |
| 13:52 | **Rodada 3:** mapa oficial, objetos no chão | Urso aos 36 s; 1 passagem limpa pela fresta. **Interrompida** aos 162 s pelo operador (convidados); o robô foi levado à mão |

## Resultados

### 1. E22 resolvido
- O robô passou **4 vezes** pela fresta entre os pés de cadeira, em (-23,67; -2,3) e (-24,17; -2,2), com a localização certa: 3 no teste manual e 1 na rodada 3. Nenhuma travou. A pose foi gravada pelo AMCL a cada mensagem.
- Na rodada 2, válida e com 35 metas, o log do Nav2 teve **0** "Trajectory Hits Obstacle" e **0** "Collision Ahead".
- A única tentativa sem caminho, a 2ª volta do teste manual, tinha o **laser** vendo algo colado ao robô e o planejador global sem caminho: pessoas no trecho. Sem o mapa no costmap local, "Collision Ahead" agora quer dizer obstáculo real.

### 2. Visão: a garrafa foi vista e recusada pela regra de classe
- Rodada 3: a garrafa de tinta gasta saiu como **`skateboard` 0,76 a 1,70 m** em (-25,83; -5,27), e também 0,53 a 1,11 m. Motivo da recusa: "cor não confere (None)".
- A regra (`visao/comum.py`, decisão de 09/12 em `docs/estudo_task_real.md`): **sem cor no pedido, só a classe `bottle` vale como garrafa**; `skateboard` só vale com a cor pedida conferida. O motivo é que, sem garrafa na cena, o modelo deu `skateboard` ≥ 0,30 em até 17 de 143 quadros.
- **Decisão do operador em 16/12: a garrafa deveria ter sido validada.** A regra precisa mudar (ver o que melhorar).
- Em 15/12 a garrafa era outra e saía como `bottle`, com 0,46 a 0,83. Hoje o urso também teve confiança menor (0,49 a 0,67, contra 0,80 a 0,93). Hipóteses não verificadas: a luz (manhã × fim de tarde) e os objetos diferentes.

### 3. Visão: o cubo caiu num ponto cego
- Nenhuma detecção do cubo a menos de 2,5 m em nenhuma rodada. O operador viu o robô passar perto dele, olhando para outro lado.
- **Causa:** o estudo de 09/12 ([ronda e visão](../2026-12-09-ronda-e-visao/README.md)) escolheu pontos a 1,8 m **com giro de 360° em cada ponto** ("sem giro, a cobertura parada cai para 48 %"). O giro é a tarefa **C6** das pendências, deixada para decidir depois do teste andando (D7): hoje `tempo.por_ponto` só entra na conta do prazo, e o robô chega e segue para o próximo ponto. O único giro que existe é a varredura de ±35° no ponto de **confirmação** (`ciclo.VARREDURA`, 10/12). **Este dia responde ao D7: andando, o cubo ficou num ponto cego.**
- Em 15/12 o cubo foi achado nas rodadas 2 a 4 com caixas de 10 a 18 px e confiança de 0,13 a 0,51 (limiar 0,10): a prévia de 250 px (decisão do ADR-001) basta quando o robô olha para ele.

### 4. Navegação e volta à doca
- A rodada 2 deu 2,5 voltas pelos 9 pontos com **0 falhas** de busca e acoplou. O ponto 2 levou 35 s e 27 s (eram 144 s na rodada 1, com a pose errada).
- O desvio do AMCL ficou entre 0,2 e 0,43 m e 14° a 24° na rodada 2; o acoplamento funcionou porque a doca estava ao alcance do infravermelho.

## Erros e lições

1. **A doca na config precisa ser a doca real.** Na rodada 1 o robô estava numa doca diferente da do `lab.yaml`; o AMCL começou na doca do desafio e o robô "trocou os lados do mapa" (visto no painel). Daí vieram as demoras (144 s e 107 s em dois pontos), o acoplamento que falhou 4 vezes com `dock_visible: false` e o robô parado a mais de 1,5 m da doca, enquanto o AMCL dizia 16 cm. Com a doca medida no mapa (`scripts/marcar_mapa.py`) e posta em `robos[].doca`, a rodada 2 funcionou.
2. **Sem o mapa no costmap local, um robô mal localizado não trava: ele vai calmo ao lugar errado.** Antes, as paredes do mapa fora do lugar o prendiam. A causa de fundo é a pose errada, não a mudança do E22.
3. **Respostas de serviço e de ação se perdem para processos novos do PC.** `ros2 param get`, `ros2 lifecycle get` e `ros2 action send_goal` deram timeout várias vezes ("failed to send response … timeout" no log do Nav2), mesmo com o robô limpo. O Nav2 recebeu uma meta, mas a resposta não chegou ao comando, e a meta nunca começou. Para testes com metas, usar **um nó só** que fica no ar (como o coordenador), não um `ros2 action send_goal` por meta.
4. **A subida lenta não é o Nav2.** Na subida das 13:49 o Nav2 ativou a localização em 4,2 s, mas o passo "nav2" do `ambiente_lab.sh` levou 94 s: o tempo foi gasto na checagem, que consulta o estado por um processo novo (lição 3). O reinício do robô não mudou isso.
5. **O laser fica a ~19 cm do chão** (TF `base_link → rplidar_link`: z = 0,193 m). O cubo (5,7 cm), as docas e um robô cachorro deitado ficam abaixo dele: o Nav2 não os vê, e o robô só os sente pelo para-choque.
6. **O painel não sabe de testes manuais.** Com a rodada descida para as metas manuais, a página seguiu mostrando a rodada; avisar o operador antes de um teste fora da rodada.

## O que melhorar, em ordem

1. **Garrafa (D13):** validar `skateboard` como garrafa sem cor pedida (decisão do operador), com algum filtro contra os falsos positivos medidos em 09/12 (por exemplo, confiança mais alta e os 3 quadros seguidos). Precisa de proposta e teste.
2. **Pontos cegos (C6):** um giro em **pontos escolhidos**, e não em todos (o operador acha 360° em todo ponto demais). Precisa de proposta: quais pontos (cantos, perto de paredes e de móveis) e quanto girar.
3. **Checagem da subida (B9) por um nó que fica no ar**, ou com espera mais curta, para tirar os ~90 s do passo "nav2" (lição 4).
4. **Ferramenta de teste de metas num nó só** (`logs/obstrucao-20261216/teste_e22.py` serve de base).

## O que ainda não foi verificado
- Uma rodada com 3 de 3 objetos depois das correções de garrafa e giro.
- Rodada com 2 ou 3 robôs e confirmação cruzada (E13).
- A causa da confiança mais baixa de hoje (luz ou objetos).
