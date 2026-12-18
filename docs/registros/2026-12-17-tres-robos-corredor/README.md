# 17/12/2026: primeira rodada com os três robôs, só no corredor

Os três robôs estavam no `Robotica_Deco` (robot1 `.54`, robot2 `.60`, robot3 `.57`), com visão no PC (`--visao pc`) e `missao/config/lab-corredor.yaml`, porque a sala estava cheia. O pedido foi "Encontre o cubo e a garrafa".

Respostas curtas:
- **Subida:** foram 5 tentativas.
  - Com a descoberta pelos robôs, o Nav2 dos 3 nunca ativou: o bond de 4 s estourou ("map_server was unable to be reached after 4.00s by bond").
  - Com `ISAC_DESCOBERTA=pc`, a localização dos 3 ativou em 11 s.
  - Entre uma tentativa e outra houve B6 duas vezes:
    - robot3: voltou com o reinício do `discovery.service`;
    - robot1: o reinício do `discovery.service` não resolveu, e só o reinício da base na mão resolveu.
- **Rodada:** os 3 saíram das docas e foram até o fim do corredor.
  - O robot1 congelou lá: sem dados no PC e pose parada por mais de 800 s.
  - Nenhum objeto foi confirmado.
  - Na volta, robot2 e robot3 esperaram 177 s e 151 s pela fila da doca.
  - O robot2 acoplou na doca do robot3, e o robot3 não acoplou.
- **Nada foi feito à mão nos robôs durante a rodada.** O operador mandou todos voltarem.

**Evidência**, fora do Git, só no PC do laboratório:
- subida: `logs/ambiente-20261217-*.jsonl`, `logs/ambiente-nav2-robot*-20261217-*.log`, `logs/lab-robot*-nav2-20261217-*.log`, `logs/b6-20261217-*`;
- rodada: `logs/missao-20261217-151221.jsonl`, `logs/missao-rodada-20261217-151140.log`, `logs/visao-pc-20261217-151140.log` e `logs/painel-conversa-20261217-151132.jsonl`.

## Achados e correções

1. **Visão: nenhum objeto publicado.**
   - O 1º quadro do robot2 e do robot3 veio em **640x360**. Em 16/12 vinha em 250x250.
   - `k_na_escala` escalava pela largura e supunha uma prévia quadrada: a focal saía 894 px (devia ser ~503) e o horizonte ficava na linha 313 de 360.
   - Por isso, cerca de 41 detecções (cubo 0,87, urso 0,91, garrafa `skateboard` 0,74) viraram "sem posição no chão".
   - **Corrigido:** a escala passou a vir da altura (`visao/no_pc.py`).
   - **Em aberto:**
     - Não sei quem gerou o 640x360: o driver de fábrica do robot2 está com `i_preview_size` 250.
     - Com a conta nova, a distância pelo chão e a distância pela largura do cubo diferem até 2× (linha 45: 3,4 m contra 1,4 m).
     - Falta um quadro real com um objeto a uma distância medida com trena.
2. **robot1 parado no fim do corredor.**
   - `Transform data too old map->odom` (2710 vezes) a partir de t≈116 s, e `map->odom` congelado a partir de t≈200 s.
   - O robot1 também não mandou nenhum quadro da câmera na rodada inteira.
   - Os 3 Pis estavam com o relógio sincronizado (NTP ativo, conferido depois).
   - **Corrigido no coordenador:** robô sem `odom` há 15 s sai da rodada e solta ponto, porta e vez na doca (`ciclo.SEM_DADOS_S`).
   - A causa de fundo está na [spec das quedas](../../../specs/robos-caindo-na-subida/SPEC.md).
3. **Fila da doca travada.**
   - O robot1 congelado tinha a vez de acoplar, e o robot2 só passou com o `PRAZO_ACOPLAR` (90 s).
   - **Corrigido** pelo item 2.
4. **Doca trocada.**
   - O robot2 começou o Dock a 0,33 m da própria aproximação, e do lado oposto ao da doca do robot3. Apertar a tolerância não teria evitado.
   - O `doca_trocada` não disparou, porque o AMCL deu 0,28 m da doca 2 contra 0,53 m da doca 3.
   - **Feito:** o `dock_visible` vai no evento de início do acoplamento, e na 2ª falha de acoplar com um vizinho acoplado ao lado o coordenador avisa: "confira se robotN acoplou na doca dele".
   - **A causa continua sem prova:** falta testar com robô qual doca a Create 3 escolhe a ~0,9 m da sua, com a vizinha a ~0,8 m.

## Rodada das 17:09 UTC (cubo, garrafa e urso)

Registro `logs/missao-20261217-170951.jsonl`, saída `missao-rodada-20261217-170906.log`, visão `visao-pc-20261217-170906.log`. Com `folga_amcl` 0,30 e `ESPERA_LONGE` (commit 22c4c65). Nenhum objeto confirmado; robot1 e robot2 acoplaram; o robot3 ficou no corredor.

1. **Parar não parava.** O botão mandava "parem todos"; o prazo (`ciclo.py`, laço da volta) inclui `PARADO` e mandava voltar 0,1 a 0,2 s depois (7 cliques, 899–902 s). **Corrigido:** o botão agora encerra a rodada (`POST /parar` → `Rodada.fechar()`, SIGINT no grupo do rodada.sh, que leva coordenador e vigias). **Não verificado ao vivo:** a rodada seguinte não subiu porque o robot3 estava fora da doca.
2. **robot2 na doca do robot3, de novo (2 de 2 voltas hoje).** Desta vez o `doca_trocada` disparou (453 s), com `dock_visible=True` e alinhado à própria doca. O robot3 tentou planejar até a própria doca ocupada: 149 falhas para a espera (-22,98; -2,57), 109 para a aproximação, 13 `chegada_falsa` e 35 `backup failed` (`lab-robot3-nav2-20261217-163439.log`). Provável origem do para-e-anda com luz amarela; a cor não foi conferida no manual. **Corrigido:** com a doca trocada, o dono que ainda não acoplou fica com a doca livre e volta para ela (`ciclo._trocar_docas`). **Em aberto:** o operador vai conferir a doca física do robot2.
3. **robot1 demorou na volta:** 45 falhas de planejamento até a espera (-23,02; -4,09) enquanto o robot2 acoplava a ~0,8 m. Causa não provada: a porta de 0,70 m com raio 0,175 e inflação 0,45, ou o vizinho na espera. Falta testar o robot1 sozinho.
4. **Urso divergente:** a distância entre o urso do robot3 e o do relato caiu de 2,22 m para 1,39 m enquanto ele se aproximava (tolerância 0,85): erro de escala que cresce com a distância. Só o robot2 tem horizonte calibrado (270); robot1 e robot3 usam 313. Falta calibrar com trena. A garrafa teve 86 detecções com confiança baixa; os "cubos" eram caixas de 0,3 a 0,4 m.

## Rodada das 18:50 e teste de localização: a altura da câmera vinha da odometria

Rodada com os 3 robôs e gravação de quadros (`logs/missao-20261217-185035.jsonl`, `logs/quadros-20261217-184937/`): nenhum objeto confirmado.
- A "garrafa" fora do mapa era uma **lixeira azul** (`bottle` 0,39). Limiar da garrafa 0,20 → 0,50 (as garrafas reais dão 0,89 a 0,96).
- robot2 e robot3 fotografaram o mesmo cubo, junto da lixeira, e o puseram a 2,4 m um do outro no mapa.
- Visão no PC com os objetos a 1 m (robôs parados): os três detectaram cubo, garrafas e urso em todos os quadros, distância 0,78–1,09 m.
- **Causa:** a visão usava `base_footprint` como chão, mas `base_footprint -> base_link` carrega o z da odometria da Create 3, que deriva: +0,63 m no robot1, −0,48 no robot2 e −0,32 no robot3 depois de horas ligados (`base_link -> câmera` = 0,244 m nos três, certo). Com a câmera "a 0,87 m", um cubo a 0,75 m saía a 2,8 m; com altura negativa, sem posição. Por isso as calibrações logo depois de religar davam certo e as rodadas do fim do dia divergiam.
- **Corrigido** em `visao/no_pc.py`: a altura vem de `base_link -> câmera`; a orientação segue a de `base_footprint`.
- **Verificado:** cada robô foi sozinho a (−27,57; −9,98), olhando para leste. O cubo saiu em (−26,75; −9,58), (−26,82; −9,57) e (−26,88; −9,61) nos robôs 1, 2 e 3: 13 cm de diferença, contra 2,4 m antes. A garrafa: (−25,80; −9,95) no robot1 e (−26,00; −9,85) no robot3.

## Lições

- **Sem o container `isac-lab`, `conferir_robos.sh` dá "sem resposta do conferir.py" nos 3**, porque o `2>/dev/null` esconde o erro do `docker exec`. Para abrir só o container: `ISAC_DESTACADO=1 ./scripts/lab.sh robot1 robot2 robot3`.
- **A câmera desliga na doca** (FAQ oficial). Não dá para conferir o tamanho da prévia com o robô acoplado.
- **O manual oficial desaconselha um servidor de descoberta no PC** ("would add significant load on all of the robots"). Ver a spec antes de adotar o `ISAC_DESCOBERTA=pc` como padrão.

## Mapa novo (18:00–18:33 local) e teste curto

- Sala mudou: mapa refeito só com o robot1 (SLAM no PC), girado -16,4° (`missao/girar_mapa.py`), editado com os cliques do operador (`lab-edicoes-20261217.yaml`), commit 37c9881. Setores: limite sala/corredor em y = -0,6 (com -0,92 a borda de cima do corredor caía na sala).
- `subir_lab.sh robot1 robot2 robot3` + `preparar.sh lab-corredor.yaml`: robot1 e robot2 ativos. **robot3: AMCL com pose inicial, mas `/robot3/scan` nunca chegou ao PC** (planner: `Invalid frame ID "map"`; `retomar_nav2.py robot3 navegacao` sem resposta do `planner_server`); ping ao .57 ok. Primeiro sintoma às 18:2x; causa não investigada.
- Teste curto (script de scratchpad, `navigate_to_pose` + Dock): robot1 e robot2, doca → junção (-2,59; -2,7) → aproximação → Dock, **todos SUCCEEDED** (~2 min cada). Pose AMCL acoplado depois do teste: robot1 (0,32; 2,35; -2,6°), robot2 (0,44; 3,04; -4,7°), incerteza ~0,36 m.

### Depois de reiniciar os três (18:40 local): pontos para revisar

1. **Descoberta instável depois do reinício:** com os três ligando, o `preparar.sh` viu robot1+robot3 e não o robot2; na segunda tentativa só o robot3. A Create 3 do robot2 respondia por HTTP (303) e `discovery.service`/`turtlebot4.service` ativos, mas o PC não recebia `/robot2/dock_status`. Causa não investigada.
2. **Create 3 do robot1 "fora do ar":** `curl -X POST http://192.168.186.2/api/restart-app` de dentro do robot1 deu timeout (rc=28, 10 s); ~1 min depois a base respondia (303). Não se sabe se o restart pegou ou se ela só terminava de ligar.
3. **robot3 não acoplou no teste curto:** saiu, foi à junção e voltou à aproximação (-0,34; 3,95; 1,8°), mas o Dock não terminou com `is_docked: true` (resultado perdido: saída interrompida). A doca do robot3 no `lab.yaml` (0,383; 4,0) foi clicada, não medida; o operador achou ela "quase dentro da parede". Segundo Dock cancelado ao descer tudo.
4. **A partir daqui o robot3 fica com outro colega** (outra máquina): testes só com robot1 e robot2, container sem o Discovery Server do robot3.
5. Saídas do `preparar.sh`/teste passando por `| grep` ficam em buffer e se perdem se o comando é interrompido: gravar em arquivo de log.

### Teste curto de novo, só robot1 e robot2 (19:18 local, depois de reiniciar à mão)

Container `lab.sh robot1 robot2` (sem o Discovery Server do robot3, que ficou com outro colega). `subir_lab.sh` + `preparar.sh`: os dois ativos na primeira. Teste doca → junção → aproximação → Dock: **todos os passos SUCCEEDED nos dois** (~2 min cada; `logs/teste-curto-robotN-<marca>.log`). Acoplados no fim: robot1 (0,32; 2,39; -8,2°), robot2 (0,43; 3,13; 0,1°).

## Rodada de busca no mapa novo, três robôs, mapa inteiro (19:28 local)

**Comando:** `./scripts/painel.sh robot1 robot2 robot3 --visao pc` (config `lab.yaml`, mapa `lab_20261217_editado`), pedido no painel "Encontre o cubo, a garrafa e o urso de pelúcia". Commit 37c9881 + setores com y = -0,6 (sem commit). Logs: `logs/missao-20261217-222816.jsonl`, `logs/missao-rodada-20261217-222725.log`, `logs/visao-pc-20261217-222725.log`, quadros em `logs/quadros-20261217-222725/` (1246).

**Resultado:** rodada válida em 496 s (limite 600), **garrafa e urso confirmados**, cubo não, os três acoplados, cobertura 31,6 %.

| Tempo (s) | Fato |
|---|---|
| 0–27 | Saída em fila robot1 → robot2 → robot3, sem falha (o mapa novo resolveu a porta) |
| 88 | Garrafa localizada pelo robot1 em (-1,38; -3,14), na junção |
| 133 | **Garrafa confirmada** pelo robot2: distância entre relatos 0,45 m, tolerância 0,85 m |
| 162 | Pista de cubo do robot1 em (-15,6; -1,15) olhada por 2,5 s: não achou |
| 205–250 | Corredor fundo esgotado; nova volta com 35 pontos |
| 334 | Urso localizado pelo robot1 em (-3,6; 5,88), sala oeste |
| 375 | **Urso confirmado** pelo robot2: distância 0,25 m, tolerância 0,86 m |
| 401–496 | Volta por prazo e acoplamento um por vez; robot3 acoplou na doca dele (0,18; 3,86) |

**Confirmação funcionou pela primeira vez com dois robôs** (garrafa a 0,45 m, urso a 0,25 m): a correção da altura da câmera (bb42d97) e o mapa novo fecharam a divergência de 17:09 e 18:50.

### Cubo: visto, mas com confiança baixa

51 detecções `rubiks_cube` no log da visão (18 robot1, 19 robot2, 14 robot3), quase todas descartadas por largura (0,3–1,2 m: cadeiras, lixeiras, robôs e docas no fim) ou alcance > 2,5 m. Só três "candidatas":

| Visão (epoch) | Robô | Confiança | Distância | Mapa | Quadro |
|---|---|---|---|---|---|
| …687,15 (t ≈ 163) | robot1 | 0,17 | 1,19 m | (-15,6; -1,15) | cubo atrás do pé da cadeira, quase escondido |
| …756,83 (t ≈ 232) | robot3 | **0,12** | 1,70 m | (-16,27; -1,11) | **cubo nítido no chão, ao lado da lixeira verde** |
| …789,35 (t ≈ 265) | robot1 | 0,13 | 0,83 m | (-11,04; -2,27) | na borda; quadro sem cubo visível (falso) |

Além delas, o robot3 viu algo do tamanho do cubo (0,12–0,13 m) a ~4,2 m em (-17,5; -1,97) (fora do alcance). As duas primeiras estão a 0,67 m uma da outra: o cubo real estava perto de (-16; -1,1), na parede norte do corredor, perto da divisão meio/fundo. Quadros lado a lado: [cubo-candidatas.jpg](cubo-candidatas.jpg).

**Por que não confirmou:** cada candidata virou só uma *pista*. O robot1 olhou a primeira por 2,5 s e não viu (a cadeira tapa o cubo daquele ângulo). A do robot3 (t ≈ 232) caiu na troca de volta (`nova_volta`, ações obsoletas) e não gerou pista nova; ninguém voltou lá. **Causa de fundo: o YOLO dá ao cubo 0,10–0,23 a 1–2 m na prévia de 250 px**, mesmo com o cubo nítido no quadro (no teste de 1 m de hoje, ele passava). Hipótese: o cubo encostado na parede, pequeno na imagem de 250 px.

### Outros achados

- `vá para o teatro`: a classificação pela LLM estourou 10 s (`timed out`); a resposta "Não mudei nada" veio 31 s depois.
- `refaça a busca pelos pontos do corredor gundo…`: interpretado como "adicionar" sem objeto ("Não reconheci objetos"); a ordem de voltar ao corredor fundo não foi entendida (erro de digitação "gundo" + frase condicional).
- Urso: três `verificacao` seguidas no mesmo instante com `reavaliacao: robot2 recebeu outra ação` antes de valer; confirmou mesmo assim.
- Volta por prazo começou em 401 s com estimativas de 90–139 s; terminou em 496 s, com 104–149 s de sobra.
- `desacoplar_sem_resposta`/`acoplar_sem_resposta` em todos (o `dock_status` atrasa; o ciclo seguiu pelo tempo).

### Pendências desta rodada

- [ ] Cubo: medir a confiança do YOLO no cubo encostado em parede a 1–2 m na prévia de 250 px, junto com os falsos positivos. **18/12: não baixar o limiar sem essa medida; a confirmação por duas pistas de robôs diferentes foi descartada** (relaxaria a evidência).
- [x] Pista do robot3 perdida: **18/12, pela leitura do código, a causa provável não é a `nova_volta`**. A pista estava a 0,67 m da que o robot1 já tinha olhado, e o `PISTA_REPETIDA` (0,7 m) valia para a frota. Agora vale por robô (`c33d13b`). O log não foi relido para confirmar.
- [x] Classificação de comando pela LLM com timeout de 10 s: 18/12, o lugar inexistente é recusado pelo código, e o tempo estourado responde na hora (`383f66e`).

### robot3 não localizou nem confirmou nada: coincidência (análise dos logs)

- **Câmera e visão ok:** 423 quadros gravados (robot1 426, robot2 397); 76 detecções (robot1 113, robot2 104). Erros no log só no início (`sem quadro` antes da 1ª imagem, até 62 s) e no fim (descida: `sem quadro` e `RCLError … context is invalid`).
- **Ele viu:** garrafa `skateboard` 0,53 em (-2,74; 5,63) aos ~38 s (pista olhada por ele mesmo, não achou); **urso publicado como observação** (teddy bear 0,61, 3 quadros) em (-3,49; 5,71) aos ~446 s, **depois** de o urso já estar confirmado (375 s), então foi ignorado; está a 0,2 m da posição confirmada (-3,6; 5,88). Cubo candidato a 0,12 (ver acima).
- **Nunca recebeu confirmação:** a LLM escolheu o robot2 para as duas (garrafa e urso); aos 100 s a confirmação dele foi recusada ("garrafa já está sendo confirmado por robot2").
- 14 detecções "sem posição no chão": caixas acima do horizonte (objetos longe ou em mesas) e duas encostadas na borda de baixo; mais que nos outros (6 e 2), sem efeito na rodada. Horizonte do robot3: 313 (padrão; trena deu 316).
