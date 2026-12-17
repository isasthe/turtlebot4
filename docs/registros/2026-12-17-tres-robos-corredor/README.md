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
