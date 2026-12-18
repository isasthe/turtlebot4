# Entrega final: o que falta

**Esta é a lista viva das pendências da task 2.** Ela substitui as listas antigas, que ficam como histórico:
- [semana 1](semana-1-plano-e-diario.md#trabalho-até-a-entrega-final);
- [entrega 1, pontos a revisar](entrega-1-relatorio.md#pontos-a-revisar-e-em-aberto).

Criada em 09/12/2026. **Última atualização: 18/12/2026**, sem robô: pista repetida por robô, lugar inexistente recusado pelo código, LLM lenta responde na hora, frases sem acento conferidas e pesquisa do driver de fábrica da câmera (seção "O que falta de mais próximo"). Antes, 16/12 (noite): E18 e D13 marcados como decisões provisórias a revisar (seção ⚠️). Antes, à tarde: E22 corrigido e verificado com o robot1 (4 passagens limpas pela fresta); 3 rodadas e um teste no laboratório, com o urso achado, a garrafa vista e recusada pela regra de classe e o cubo visto em 1 quadro só, sem chegar aos 3 seguidos ([registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md)). Antes, em 16/12: causa do E22 achada pelos logs (costmap local com o mapa). Antes, em 15/12 (noite): subida de 27 s, descoberta no PC e 4 rodadas reais com o robot1 ([registro](../registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md)). Antes, em 15/12: comandos do operador medidos fim a fim e o classificador da LLM ligado ao ciclo (E14, E16, E18, achados E19 a E21 no ensaio na simulação, E20 e E21 corrigidos); painel com histórico da conversa e nova subida pelo terminal (F13, F14). Anterior: 14/12, apresentação ao Victor de 11/12 e as tarefas novas B7, B8, D12, E14 a E17, F11 e F12. Antes: 10/12 (C3, C5, C6, C7, E7, E9, E11, B5, D10, a rodada no laboratório e o painel, bloco F).

## ⚠️ Decisões provisórias: PRECISAM SER REVISADAS

Aceitas em 16/12 para não travar a entrega. Nenhuma está provada; cada uma tem um risco conhecido.

1. **⚠️ E18, tempo do classificador da LLM: aceito até 4,5 s (Roberto, 16/12); o LL11 pede 3 s.** Medido no PC do laboratório só com o YOLO no ar: mediana 3,3 s, p90 4,1 s. **Não medido com o Nav2 de 3 robôs no ar**, que disputa a mesma CPU. **Risco já medido:** quando o cache do servidor se perde, a frase leva **6,7 s**. Isso acontece quando outro prompt de sistema (o orquestrador ou o pedido do painel) passa entre duas frases. **Rever:** depois da primeira rodada real com 3 robôs, medir com `missao/medir_comandos.py` e ler `cache_n` no log da LLM; se passar de 4,5 s, cortar os tokens gerados ou separar um slot para o classificador ([item E18](#e-agentes-llm-e-coordenação)).
2. **⚠️ D13, garrafa `skateboard` sem cor pedida: vale a partir de 0,50 (operador, 16/12).** A garrafa de tinta gasta só saía como `skateboard` (0,76 e 0,53) e era recusada. **Por que é provisório:** o limiar vem da medição de 09/12 (sem garrafa na cena, `skateboard` ≥ 0,50 em 2 de 446 quadros), feita com o **modelo na câmera a 640 px**; a visão no PC usa a **prévia de 250 px**, onde os falsos positivos não foram medidos. **A garrafa fácil:** no teste final com o Victor a garrafa deve ser fácil (sai como `bottle`), e então esta regra quase não entra em jogo; ela só importa com uma garrafa difícil, como a de hoje. Uma garrafa fácil no teste não prova a regra. **Rever:** gravar a sala sem garrafa com `--visao pc` e contar `skateboard` ≥ 0,50 em 3 quadros seguidos; se aparecer, subir o limiar ou voltar à regra de 09/12 ([item D13](#d-visão-com-os-objetos-reais)).

## O que falta de mais próximo (16/12)

**18/12, sem robô** (o que mudou está nas [novidades](../novidades.md)):
- [~] **Lidar do robot3 (18/12, com robô; [registro](../registros/2026-12-18-lidar-robot3/README.md)):** a outra equipe viu o lidar "um pouco ruim" e suspeitou do motor (tensão medida por eles, sem os valores). Parado e com ~45% de bateria, o `scan_time` do robot3 é 0,1221 s, igual ao do robot1 (0,1220) e do robot2 (0,1219), a ~8 Hz nos três (normal no modo Sensitivity). **Única diferença: `get_throttled = 0x50000` (subtensão do Pi) no boot anterior; depois do reinício, 0x0** em 5 partidas do motor, scan e câmera ligada. Não reproduzi a falha; o motor **não está provado saudável**. **Falta:** rodada curta com o robô andando e `get_throttled` ao final; pedir a medição da outra equipe; se o `0x50000` voltar, trocar bateria/carregador e o cabo USB do lidar.
- [x] **Pista do cubo descartada (17/12):** a pista do robot3 a 0,67 m de uma que o robot1 já tinha olhado caía no `PISTA_REPETIDA` (0,7 m), que valia para a frota inteira. Agora a regra vale por robô (`c33d13b`). A causa vem da leitura do código e dos números do registro; o `logs/missao-20261217-222816.jsonl` não foi lido (está no PC do laboratório). **Conferir com robô:** numa rodada, um robô olha uma pista perto de outra já olhada por outro robô.
- [x] **"Vá para o teatro":** responde "Não há lugar chamado "teatro". Lugares conhecidos: …" pelo código, sem a LLM. O classificador que estoura os 10 s responde na hora, sem passar pelo orquestrador (`383f66e`).
- [x] **Frases sem acento e sem vírgula:** as regras do código entendem igual nas 87 frases do banco (`missao/test_frases_simples.py`). O caminho da LLM não foi testado.
- [x] **Cubo: é identificável na prévia de 250 px até ~2 m (18/12, sem robô; [registro](../registros/2026-12-18-driver-camera-e-quadros/README.md)).** Com gabarito à vista: às 22:27 o cubo aparece nítido em **1 quadro só** (na borda, de quina, robô girando: 0,12). No teste parado de 17/12, 0,91–0,94 a 0,76 m e até 0,94 com 16 px (≈1,5 m). Encolhendo esses quadros: mediana ≥ 0,80 até 2 m (mínimo 0,55), 0,47 a 2,5 m, 0,19 a 3 m. **O limiar (0,10) não é o problema**; o que falta é o robô ver o cubo de frente e por 3 quadros seguidos (giro nos cantos, C6). Falsos positivos ≥ 0,10 existem e a `LARGURA_CUBO` os barra.
- [~] **D13 nos mesmos quadros (18/12):** `skateboard` ≥ 0,50 em 1 quadro (22:27) e 4 (18:49), **nunca 2 seguidos**. Não decide o D13: havia garrafa na cena e a gravação é de 1 quadro por segundo. Segue ⚠️; falta gravar a sala **sem garrafa** com `--visao pc`.
- [x] **Driver de fábrica da câmera (testado em 18/12 com o robot1 e o robot2, [registro](../registros/2026-12-18-driver-camera-e-quadros/README.md)):** `param set RGBD` + `stop`/`start` liga a profundidade em 28 a 30 s (contra ~80 s), a ~29 Hz, 0 `over-current`, 57 °C em 5 min; sobrevive à doca; o reinício desfaz. A prévia de fábrica é 250×250, então o 640×360 de 17/12 não vem do driver de fábrica. Pesquisa: [driver de fábrica da OAK-D](../referencias/driver-oakd-de-fabrica.md). Roteiro: [roteiro de 18/12](../laboratorio/roteiro-2026-12-18-driver-camera.md).
- [~] **Rodada no mapa inteiro com a câmera nova (18/12 13:59, robot1 + robot3; [registro](../registros/2026-12-18-driver-camera-e-quadros/README.md)):** válida, 520 s, cubo e garrafa concluídos, urso não. Corrigido depois, sem rodada nova: (a) a profundidade era descartada quase sempre (chega ~240 ms atrás da prévia; agora vai com a prévia de carimbo mais próximo, 108/109 a até 60 ms); (b) confirmação através da parede (agora só pontos do setor do objeto). **Falta:** rodada que confirme (a) e (b); o urso: câmera sem imagem nos ~14 s depois do undock e o modelo não reconhece este urso de longe ou borrado (`person` 0,27–0,40); "dois cubos" (o catálogo só conhece um de cada); "a garrafa foi encontrada?" respondida com o estado geral; robot2 sem rede depois de reiniciado; o Nav2 do 2º robô a subir falhou nas três subidas (bond de 4 s).
- [~] **Profundidade e prévia 640 pelo driver de fábrica (decisão do operador, 18/12: usar a profundidade).** **18/12, feito:** (1), (2) e (3) (commits `934e240`, `3c3afb2`; emparelhamento corrigido depois da rodada); faltam (4) e (5). Medido no robot1 com trena a 1,5, 2,0 e 2,5 m ([registro](../registros/2026-12-18-driver-camera-e-quadros/README.md), teste A/B 2): a 2,5 m a prévia 250 dá cubo 0,39 e a 640 dá 0,74; a profundidade 640×360 a 5 Hz custa 0,73 MB/s e ~35 % de CPU, com a mesma distância da cheia; calibrada (`c` = 0,051 no robot1), erra ≤ 3,5 cm. **Falta:** (1) a subida aplicar os parâmetros por `ssh` (`--visao pc`); (2) o `no_pc.py` ler a `compressedDepth` e usar a profundidade com a constante por robô, com o chão como reserva; (3) corrigir o mapeamento caixa → profundidade, porque o `ponto_no_mapa` escala largura e altura separadamente, o que está errado para o recorte quadrado da OAK-D; (4) `c` e horizonte do robot2 e do robot3 com trena; (5) banda com 3 robôs (~5,5 MB/s, estimativa).

**17/12 (noite): mapa novo e primeira busca com confirmação** ([registro](../registros/2026-12-17-tres-robos-corredor/README.md)). Sala mudou; mapa refeito com o robot1 (`lab_20261217_editado`, girado -16,4°). Busca com os 3 no mapa inteiro: garrafa e urso **confirmados** (relatos a 0,45 e 0,25 m), os 3 acoplados em 496 s. **Para a próxima sessão:**
- **Cubo visto e não confirmado:** YOLO deu 0,10–0,23 ao cubo nítido a 1–2 m (prévia de 250 px); duas candidatas de robôs diferentes a 0,67 m uma da outra viraram só pistas, e a do robot3 se perdeu na `nova_volta`. Investigar a confiança do cubo e o caminho pista → confirmação.
- **Não subir driver RGB em cada robô:** revisar o item da profundidade (seção D) junto: o que o driver de fábrica já dá (RGB e, desligada, a profundidade) e se dá para não implantar nada nos robôs.
- Docas do robot2 e do robot3 no mapa novo foram clicadas (robot3 falhou um Dock no teste curto, acoplou na rodada); refinar com o AMCL. Descoberta instável logo depois de reiniciar os 3 robôs.
- LLM: `vá para o teatro` estourou 10 s; ordem com erro de digitação ("corredor gundo") não entendida.

**17/12, primeira rodada com os 3 no corredor** ([registro](../registros/2026-12-17-tres-robos-corredor/README.md)). Correções feitas sem robô; falta verificar com robô:
- **Visão:** prévia em 640x360 com a escala corrigida pela altura. Falta medir a distância com trena, e falta saber quem gera os 640x360.
- **Robô sem dados:** fora da rodada em 15 s, liberando a doca.
- **Doca tomada:** aviso ao operador e `dock_visible` no log. Falta descobrir com robô por que o robot2 foi à doca vizinha.
- **Quedas na subida:** [spec aprovada em 17/12](../../specs/robos-caindo-na-subida/SPEC.md), com as soluções S1 a S6 ainda por fazer.

**Só com robô, na mesma sessão** (uma rodada `lab-sala-um-robo.yaml` com o robot1 cobre os três primeiros):
1. ~~**E22**~~ **verificado em 16/12** com o robot1: 4 passagens limpas pela fresta ([registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md)).
2. **E20:** ler `andou` e `segundos` dos eventos `falha` e `falha_do_robo` do `logs/missao-*.jsonl` e conferir os limites de 10 s e 0,3 m. **16/12:** as 3 rodadas não tiveram nenhuma falha de busca nem `falha_do_robo` (só de acoplar e de retornar, na rodada 1 com a doca fora do lugar e na 3 com o robô levado à mão): o robô saudável não foi tirado da rodada, mas os limites ficaram sem ser exercitados. Ler de novo na próxima rodada com falha.
3. **Volta à doca de uma rodada inválida:** hoje o robô fica fora da doca (E20, E21, [registro de 15/12](../registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md)). Sem desenho nem código ainda. **16/12: fica como está, decisão do operador** (no desafio a área é só nossa; o caso de hoje veio da doca fora do lugar).
4. **Na próxima queda do B6** (`odom` ou `dock_status` sem chegar): **não reiniciar antes de olhar `logs/b6-*/`**, que a conferência já salvou (`robo.txt`, `create3.txt`); conferir se veio completo.
5. **Com 2 ou 3 robôs** (hoje só o robot1 foi testado): SB1 com 3 robôs, descoberta no PC com 2 robôs, 5 GHz, B6 depois de 25 min. **Adiado em 16/12** (a sessão com robô foi interrompida), junto com a rodada de validação da B (C6) com o robot1.

**Sem robô, ainda não feito:**
- ~~**D13**~~ **feito em 16/12, sem robô; a revisar** (ver a seção ⚠️ acima e o item D13 no bloco D).
- **C6, cubo visto de passagem: "olhar a candidata" feito em 16/12, sem robô** (`af6df84`): no 1º quadro de uma candidata a visão manda uma pista, e o robô que busca vira para ela, olha 2 s parado (máx. 8 s) e retoma o ponto. 6 testes novos; 323 passam. **Falta com o robô:** uma rodada com o cubo onde estava em 16/12. O giro nos cantos (pontos 4, 6 e 7) fica para depois ([registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md), resultado 3).
- **B9, feito em 16/12, sem robô** (`20e103e`): a checagem pelo log nunca funcionou, porque o lifecycle_manager pinta a linha "Managed nodes are active" com cor e o grep não casava (0 de 17 logs de 15 e 16/12). A subida dependia do `ros2 lifecycle get`, que perde a resposta na descoberta. Também retoma já um "Aborting bringup" da localização, sem esperar os 40 s. Pelos logs de 16/12, a subida de 94 s teria ~5 s nesse passo; as de 27 s (15/12 e 09:51 de 16/12) foram as vezes em que o `lifecycle get` respondeu logo. **Falta com o robô:** ver o passo nav2 no `scripts/tempos_subida.py`.
- ~~QD3, QD4 e QD5 da spec~~ **feitos em 16/12, sem robô** (bateria < 30 % reprova, ausente só avisa; coleta do B6 em `logs/b6-<data>-<robô>/`; teste de que nada reinicia o robô). Falta ver com robô: a taxa do `battery_state` (a espera extra de 3 s é palpite) e a pasta `b6-*` numa queda real.
- ~~E19~~ feito em 16/12.
- **E18:** aceito provisoriamente; **⚠️ precisa ser revisado** (ver a seção ⚠️ acima).
- ~~**A5**~~ **feito em 16/12** (`7c7316b`): parede curta em cada doca do `lab.yaml` no mapa da missão (só o costmap global usa o mapa).

## As maiores pendências (14/12, primeira subida pelo painel com robôs na rede nova)

Medido com o `./scripts/painel.sh robot1 robot3 --visao pc`, depois de reiniciar os dois robôs:

1. **Subir leva ~27 s com 1 robô (15/12, SB1 ✅ com 1 robô; falta com 3).** A conferência era o maior passo (37 a 62 s, 60 a 70 % do total): o `tf2_echo` sempre gastava os 15 s do `timeout`, e com `--visao pc` a checagem de `oakd/nn/detections` esperava 10 s por um tópico que o driver de fábrica não publica. Trocada por um nó só, `missao/conferir.py`, que sai quando tudo chegou: **3 s** (era 56 s no modo `ISAC_DESCOBERTA=pc`); subida de 27,7 s (container 0, descoberta 4, LLM 6, Nav2 13, conferência 3), 0 erros no servidor do robô. A câmera e o `no_camera` só são conferidos com a visão no robô (`conferir_robos.sh --camera`). Falta medir com 3 robôs (a conferência é uma só para todos, o Nav2 sobe em paralelo). Abaixo, o histórico de 14/12 (3 a 5 min): O terminal ficou pronto em ~3,5 min:
   - o passo `nav2` deu ❌ nos dois aos 149 s, porque a localização não ficou `active` em 120 s. O robot1 ficou ativo depois, o que uma nova chamada mostrou;
   - a conferência levou 62 s;
   - a rodada (pose inicial, navegação, visão, vigias e coordenador) levou mais ~1 min até esperar o pedido.

   Medir cada passo pelo `.jsonl` e atacar o maior: hoje são a localização e a conferência. **Ferramenta (15/12):** `python3 scripts/tempos_subida.py --ultimas 3` lista cada passo com a duração e a janela, o total e os três maiores.
2. **Algo que nós fazemos derruba partes do robô** (B6, detalhes abaixo): o robô continua ligado, mas o PC para de receber `odom`, `dock_status` e TF.
   - Antes de reiniciar, foi o robot1, com `odom` e `scan`. Depois de reiniciar os dois, foi o **robot3**, com `odom`, `dock_status` e `TF_do_corpo`, e o robot1 voltou.
   - A falha troca de robô depois do reinício. Por isso não parece defeito de um robô, e sim algo da nossa subida, da descoberta ou da rede.
   - Hipóteses: os nós do Nav2 duplicados pelo `ambiente_lab.sh` (corrigido em 14/12), ou o servidor de descoberta do robô sobrecarregado pelos nós do PC.
   - **Rodada com só o robot1 (14/12, 21:56, depois do reinício):**
     - O pedido foi aceito ("garrafa e urso"), mas o robô **não saiu do lugar**: ~20 cm em 6 min. As 5 metas de busca, o retorno e 2 acoplamentos terminaram em `status 6`, e o `fim` saiu inválido.
     - Os dados do robô chegavam bem (`odom` 20 Hz, `scan` 7,7 Hz). O que travou foi o Nav2 **no próprio PC**:
       - 663× `local_costmap: Can't update static costmap layer, no map received`;
       - 39× `Timed out while waiting for action server to acknowledge goal request for compute_path_to_pose`;
       - 55× timeout no serviço de limpar o costmap.
     - Os nós do PC não se ligavam entre si: eles só se descobrem pelo servidor do robô, pelo Wi-Fi. O `PixelLab-2.4GHz` teve ping médio de 22 ms com picos de 138 ms (no Deco eram 3 a 5 ms). O tremor era a recuperação (`backup`, "Collision Ahead").
     - O servidor do robot1 tinha 0 erros, mas o container também estava registrado no do robot3, doente, e o Nav2 reprovado do robot3 seguia rodando.
   - **Correções de 14/12, sem teste com robô:**
     - `ISAC_DESCOBERTA=pc`, opcional: um Discovery Server no PC (ID 0), ligado aos dos robôs servidor a servidor, e os processos do container como clientes só dele. Testado sem robô: o servidor sobe pelo XML gerado, dois processos do container se falam por ele, e o passo é idempotente. **Falta verificar com os robôs** se os tópicos deles aparecem pelo servidor do PC e se o Nav2 ativa e planeja.
     - O `ambiente_lab.sh` encerra o Nav2 do robô reprovado.
   - **Próximo teste com robôs:** `ISAC_DESCOBERTA=pc ./scripts/painel.sh robot1 robot3 --visao pc`. Medir o `odom` no PC, a ativação do Nav2, uma meta curta e os `DISCOVERY_DATABASE Error` por minuto nos robôs, contra o modo atual. Depois, o 5 GHz (`PixelLab-5GHz`, só no laboratório) como segunda variável.
   - **Teste de 15/12, só com o robot1, `PixelLab-2.4GHz`** (evidência em `logs/queda-robot1-20261215-1426/` e `logs/ambiente-20261215-*.jsonl`, fora do Git; sem commit de código; resumo abaixo):
     - **Modo atual:** subida pronta em **61 s** (meta SB1: 60 s), `odom` 19,9 Hz, `scan` 7,9 Hz, 0 erros por ~25 min parado. Depois do undock, a meta de 1,2 m à frente da doca foi **abortada** (DWB: "No valid trajectories … Trajectory Hits Obstacle", costmap local com obstáculo colado ao robô). Pouco depois, o **B6 apareceu com um robô só e sem Nav2 duplicado**: o PC perdeu `odom`, `scan`, `dock_status` e o servidor da ação `dock`, e o `ros2 topic info -v /robot1/odom` também não respondia dentro do robô. O servidor do robô foi de 0 a **1.160 erros em 3 min**, 83% do prefixo do PC (`28.e5`). Parado o PC, o contador parou. O robô ficou fora da doca e não aceitou o `dock`: foi preciso reiniciá-lo.
     - **Lição 1: um robô sujo invalida o teste.** A 1ª rodada com `ISAC_DESCOBERTA=pc` falhou (Nav2 sem `active` em 120 s, conferência ❌, 643 erros em 1 min, 6 tópicos do robot1 vistos no PC contra 71) **porque o servidor do robô ainda tinha 6.340 erros** do container da rodada anterior, que ficou ligado durante o reinício. Esse resultado **não vale** como reprovação. Antes de cada comparação: desça o container (`painel.sh --descer`), reinicie o Raspberry (`sudo systemctl reboot`) e confira `erros=0` em `journalctl -u discovery -b`.
     - **Com o robô limpo, `ISAC_DESCOBERTA=pc` passou:** subida pronta em **92 s**, Nav2 `active` em 23 s, 0 erros. Undock, meta de 1,2 m e dock `SUCCEEDED`, e depois `odom` 20,0 Hz, `scan` 8,1 Hz, 0 erros.
     - **Lição 2: a rede oscila e confunde as taxas.** No `PixelLab-2.4GHz`, o ping ao robô foi de 8 ms, depois 500 a 1.700 ms (média 1,1 s, com o sinal em -35 dBm e pouco tráfego nosso) e depois 3,5 ms, em 30 min. Nessa janela o `odom` caiu para 7 Hz e o `scan` para 1,6 Hz. **Medir o ping antes de cada taxa**, e não mover o robô com latência acima de ~100 ms.
     - **Falta:** uma rodada só não prova. O B6 do modo atual apareceu depois de ~25 min, e a rodada com `ISAC_DESCOBERTA=pc` durou menos de 10 min antes do 1º movimento. **Repetição (15/12, 15:15 a 15:38, `ISAC_DESCOBERTA=pc`, 3 ciclos de undock, meta de 1,2 m e dock, a cada 8 min):** undock e meta `SUCCEEDED` nos 3; dock `SUCCEEDED` em 2. No ciclo 3, o dock **abortou duas vezes** com `dock_visible: false` (robô em -22,76; -4,06, fora do cone de visão da doca); uma nova meta ao ponto de saída e o dock funcionou. Em todos, **0 erros no servidor do robô** e `odom` ~20 Hz, `scan` ~8 Hz depois de cada movimento, ping entre 4 e 30 ms. O aborto é de alinhamento da aproximação à doca, não da descoberta (o grafo ficou inteiro). **Leitura:** com o robô limpo, a descoberta no PC não caiu em ~1 h 40 min e 4 movimentos; o modo atual caiu na 1ª navegação, depois de 25 min. A amostra ainda é pequena. Falta com 2 robôs (o caso do servidor de um receber os nós do outro) e o 5 GHz.
     - **Novo problema, à parte do B6:** a saída da doca, a 1,2 m à frente, falha no Nav2 do modo atual com "Trajectory Hits Obstacle" logo depois do undock. Ainda não reproduzido nem investigado (na rodada com `ISAC_DESCOBERTA=pc` a mesma meta funcionou).
3. **Comandos do operador (15/12, sem robô):** o caminho em uso acertava 59,8 % das frases no estilo do Victor; o classificador do ADR-002 não estava ligado ao ciclo. Ligado e ajustado: 96,6 %, 21/22 no controle, até 3,2 s no notebook ([registro](../registros/2026-12-15-comandos-fim-a-fim/README.md)). **Falta:** o tempo no PC do laboratório e uma rodada real (E18).
4. **Histórico da conversa no chat do painel:** as mensagens trocadas com a LLM e o coordenador não ficam visíveis como histórico. **Feito em 15/12, sem robô (F13):** a conversa sobrevive às rodadas, a não entregue fica com o motivo, e tudo vai a `logs/painel-conversa-*.jsonl` ([registro](../registros/2026-12-15-painel-conversa-e-subida/README.md)).
   - Uma mensagem mandada antes de o coordenador subir é recusada ("Coordenador fora do ar") e some: ela não fica registrada no histórico.
   - O log do painel não registra as mensagens enviadas.
   - "volte para a doca" no singular, com um robô só, ia para a LLM e voltava `outro`; o orquestrador acabou mandando voltar. Corrigido em 14/12: com um robô na missão, o singular vale (`missao/ordem.py`).
5. **O painel não acompanha uma nova subida pelo terminal:** ele segue só o `.jsonl` com que abriu. Um `subir.sh --lab` rodado depois grava outro arquivo, e a página não muda. ~~Por ora, a dica do `painel.sh` manda fechar e abrir o painel de novo.~~ **Feito em 15/12, sem robô (F14):** o painel segue o `ambiente-*.jsonl` mais novo e sobe a rodada com os aprovados se a missão não começou.
6. **Bugs achados e corrigidos em 14/12:**
   - o `rodada.sh` passava `-p horizontes:=` vazio quando o robô não tem horizonte próprio, o `no_pc.py` morria na partida e a rodada seguia sem visão;
   - a dica do `painel.sh` omitia o `--visao pc`, e a nova subida tentou implantar a visão nos robôs;
   - a prontidão do painel exigia um publicador de visão por robô, mas com `--visao pc` há um só.
7. **Um Nav2 fora do ar apagava a busca dos três robôs** (achado no ensaio na simulação de 15/12; E20 e E21). Cada meta rejeitada contava como falha do ponto, e o ponto saía da busca para todos: 36 de 37 pontos em 4 s. **Corrigido em 15/12, sem robô:** a recusa, ou o robô travado (≥ 10 s sem andar 0,3 m), não conta contra o ponto. Com 2 seguidas, o robô sai da rodada, na busca, na confirmação ou numa ordem, e os outros seguem. O que falta conferir com robô está no E20.

## Depois da apresentação de 11/12 (prioridade)

A apresentação ao Victor teve duas rodadas e **nenhum objeto confirmado** ([registro](../registros/2026-12-11-apresentacao-victor/README.md)). As frentes, em ordem de prioridade:
1. **Painel e subida:** o painel não funcionou; pelo terminal foram ~8 min até o pedido; o robot2 não subiu na 2ª rodada. Tarefas F11, F12, B7 e B8.
2. **LLM:** aceitou o "cachorrinho" e não tirou o urso da busca. Tarefas E14 a E17.
3. **Visão no PC como opção** (D12) e **o que nós fazemos que derruba os robôs** (B6).
4. **Rede dos robôs: ✅ resolvida em 16/12, os três estão no `Robotica_Deco`** (robot1 `.54`, robot2 `.60`, robot3 `.57`, em `scripts/robos.sh`). **Falta:** medir a latência com o robot1 (1º ping: média 55 ms, esperado 3 a 5 ms) e as taxas na rede nova; refazer B2/M2. Detalhe: [rede e docas](../laboratorio/rede-e-docas-da-frota.md). *Histórico (14/12):* o `Robotica_Deco` (192.168.68.x) parou de funcionar; o PC está no `PixelLab-2.4GHz` (192.168.7.x). **O `robot1` (192.168.7.6) e o `robot3` (192.168.7.7) já estavam nele:** os dois tinham um perfil `PixelLab-2.4GHz` do NetworkManager, de 16/11, além do `Robotica_Deco` do netplan. A prioridade desse perfil subiu de −10 para 10, para eles não voltarem ao Deco. Os IPs estão no `scripts/robos.sh`. **Falta o `robot2`**, que ficou sem IP (tela com UNKNOWN). Ele só tem o perfil do Deco. Em 14/12 tentei por um hotspot de celular chamado `Robotica_Deco`, com a mesma senha, colado no robô reiniciado: o robô não entrou e continuou com UNKNOWN, e o celular desligou o hotspot sozinho. Caminhos que restam:
   - cabo de rede direto do PC ao Pi: perfil `robo-cabo`, `192.168.185.10`, e o Pi em `192.168.185.3`;
   - teclado e monitor no Pi, com o `turtlebot4-setup`;
   - conferir com o Vidal qual Wi-Fi o `robot2` usa: na tabela da rede ele é "do Vidal", sem o nome do Wi-Fi.

   Até lá, os testes usam o `robot1` e o `robot3`. Também falta refazer as medidas de banda (B2, M2) na rede nova.

A correção está na [spec pós-apresentação](../../specs/correcao-pos-apresentacao/BRAINSTORM.md) e nos [ADRs](../decisoes/README.md).

## Como usar

- **Estrutura:**
  - **bloco** (`##`): uma frente de trabalho;
  - **tarefa** (item numerado, como `A2`): o que precisa estar pronto;
  - **etapas** (caixas `- [ ]` abaixo da tarefa): os passos para chegar lá.
- **Ao concluir uma etapa:** troque `[ ]` por `[x]` e anote a data e onde está o resultado (commit, log, guia).
- **Ao concluir todas as etapas de uma tarefa:** marque a tarefa e atualize a tabela de [visão geral](#visão-geral).
- **Ao mudar um comando, script ou arquivo de configuração:** atualize também o guia que o usa e esta lista, no mesmo commit.
- Marcas: `[ ]` a fazer · `[x]` feito · **❓ decidir** quando a tarefa depende de uma decisão do trio ou do professor.
- **Fontes:**
  - [requisitos do enunciado](../sistema/requisitos-do-enunciado.md);
  - [próximos passos da visão](../../visao/proximos-passos.md);
  - [estudo dos setores](../registros/2026-12-07-setores-do-mapa/CONTEXTO.md);
  - [docas medidas em 08/12](../../mapas/pontos_doca.md).

## Visão geral

| Bloco | Para quê (enunciado) | Estado (a maioria da coluna é de 11/12; o que mudou depois está nas seções do topo) |
| --- | --- | --- |
| [A. Mapa, docas e localização](#a-mapa-docas-e-localização) | Requisitos 1 e 6 | Mapa pronto; docas medidas e em uso, falta conferir com trena |
| [B. Navegação com três robôs](#b-navegação-com-três-robôs) | Requisito 6 | Nav2 no PC com os 3 (11/12); **bloqueia o resto:** a base Create 3 que sai da descoberta (B6), a subida lenta (B7) e os comandos espalhados em 3 terminais (B8) |
| [C. Setores e busca](#c-setores-e-busca) | Requisito 4 | Setores, porta, pontos e espaçamento prontos; ❓ divisão do corredor (C5) e giro (C6) |
| [D. Visão com os objetos reais](#d-visão-com-os-objetos-reais) | Requisito 2 | Modelo nos três robôs; alcance 2,5 m (robot2); **rodadas reais de 10/12 sem nenhuma confirmação**: falta medir a detecção parada (D11), calibrar o robot1 e o robot3 e ❓ cores (D10) |
| [E. Agentes, LLM e coordenação](#e-agentes-llm-e-coordenação) | Requisitos 3, 4, 5 e 7 | Rodadas reais de 10/12 com 2 robôs: saem, buscam e acoplam, mas nenhum objeto foi confirmado (E13); ❓ tolerância (E7). **11/12, apresentação:** a LLM aceitou um objeto fora do catálogo e não removeu um objeto (E14 a E17) |
| [F. Ferramenta de visualização (mapa e chat)](#f-ferramenta-de-visualização-da-task-mapa-e-chat) | Requisito 8 | Painel web pronto e conferido sem robô ([guia](../guias/painel.md)); fluxo novo de 11/12 (ambiente na página, conferência, rodada automática, N robôs, doca por robô) pronto e testado sem robô; falta conferir com os robôs (F10). **11/12, apresentação: não funcionou** (bug F11); requisito novo: só o mapa com as poses, sem câmeras (F12) |
| [G. Diagrama dos agentes](#g-diagrama-dos-agentes-ferramentas-e-comunicação) | Entrega 2 | Existe o de 02/12, só da simulação; fica para depois dos testes reais |
| [H. Demonstração, registro e relatório](#h-demonstração-registro-e-relatório) | Entregas 1, 3, 4 e 5 | Guia da rodada no laboratório em rascunho (H5) |
| [I. Infraestrutura e repositório](#i-infraestrutura-e-repositório) | Tudo | Parcial |

**Ordem sugerida:**
1. B1 (Nav2) e A2 (docas): sem eles, nada roda com três robôs.
2. Um robô fazendo a missão inteira.
3. Três robôs (A6, A7, B4, C4, E3).
4. Busca boa (C, D).
5. G **depois dos primeiros testes reais** (decisão de 10/12): o desenho depende de onde cada processo roda (B1). O F foi adiantado no mesmo dia, a pedido do usuário, com reprodução de registros; falta só a conferência com os robôs (F10).
6. Fechamento (H). Organizar pastas e escrever o relatório também ficam para o fim (10/12).

## Sem robô: o que dá para adiantar só no PC

Tarefas (ou partes) que **não precisam ligar um TurtleBot**. Só o PC, os testes, o avaliador e, quando indicado, a simulação (pedir OK antes de subir o Gazebo). Os detalhes e as etapas estão no bloco de cada uma.

| Frente | Tarefas | Observação |
| --- | --- | --- |
| Pontos, ronda e setores | A4 (regerar os pontos no mapa novo), C1, C2, C3, C5, C6, C7, C8 | O `lab-pontos.yaml` da `main` ainda é do mapa antigo |
| Porta | C4 | Plano em [ronda e visão](../registros/2026-12-09-ronda-e-visao/README.md) |
| LLM e coordenação | E2, E3, E5, E6, E9, E10 | E5: mais cenários e o Qwen3.5-2B, com a LLM no PC; E10 pede o Gazebo |
| Visualização com mapa e chat | F5 (medir a justificativa), F7 (no PC do lab) | O resto do F foi feito em 10/12; F10 precisa dos robôs |
| Diagrama | G1 a G6 | G2 já tem onde cada processo roda (B1 decidido em 10/12) |
| Documentação | H5 (rascunho do guia), H6 (esqueleto do relatório), H7 (perguntas ao professor) | Os números finais dependem do H1 |
| Infraestrutura | I2, I3, I5 | |
| Visão sem robô | Parte do D3 e do D5 (decidir a abordagem com quadros já gravados) | Medir alcance e cores (D4, D6) precisa da câmera |

**Só com robô:** D11 (medição parada), E13 (rodada de teste), A2, A3 (Victor), A6, A7, B1 a B4, D2 (trena e calibração), D4, D6, D7, E8, F10 e H1 a H4.

---

## A. Mapa, docas e localização

1. [x] **A1. Mapa final do laboratório**: `mapas/lab_final_editado`, 07/12 ([guia](../laboratorio/mapa-do-laboratorio.md)).
   - [x] Gerar por SLAM com o robot2 e salvar (07/12).
   - [x] Cortar o que fica além do limite do corredor e os raios espúrios (`missao/config/lab-edicoes.yaml`).
   - [x] Corrigir o `free_thresh` para 0,196, porque o cinza contava como livre (07/12).
2. [ ] **A2. Pose das três docas com incerteza abaixo de 0,1 m** ([guia](../laboratorio/docas-no-mapa.md)).
   - [x] 1ª medição: provisória, com 0,29–0,40 m de incerteza (08/12, `mapas/pontos_doca.md`).
   - [x] Vista do RViz centrada na sala (`sim/localizacao-lab.rviz`, 09/12). Antes era preciso afastar e arrastar até o mapa para clicar a pose.
   - [x] 2ª medição (09/12, robot1, laser encostado nas paredes): `[-21.84, -4.29, -9.6]`, `[-22.03, -3.32, -1.2]`, `[-21.78, -2.51, 2.9]`, em uso no `lab.yaml` (doca 1 = robot1, 2 = robot2, 3 = robot3); podem ser refinadas depois. Incerteza declarada ~0,40 m: parado, o AMCL quase não a reduz, nem com `request_nomotion_update`. O undock gira rápido e desalinha o laser; o scan chega ao PC ~0,14 s atrasado (provável relógio do robô fora do PC; assunto da equipe do INF).
   - [ ] Conferir com trena a distância entre os centros: o AMCL dá 0,99 m (1–2) e 0,85 m (2–3). Diferença até ~0,1 m: manter. O robô acerta a própria doca com erro lateral menor que metade dessa distância.
   - [ ] Confirmar o yaw: as docas estão na mesma parede, mas os ângulos vão de −9,6° a 2,9°.
3. [ ] **A3. Lugar final das docas confirmado com o Victor** ❓ decidir. Hipótese: lado a lado na parede direita da sala, a ~0,6 m.
4. [x] **A4. Docas no `lab.yaml`** (09/12, sem `provisorio`; pontos regerados com o `lab.yaml`: 37 em 6 setores).
5. [x] **A5. Docas como obstáculo no mapa**, porque o lidar não as vê. **Feito em 16/12** (`7c7316b`), nas posições do `lab.yaml` (as da entrega, decisão do operador).
   - [x] Uma parede de 0,3 m, perpendicular a cada doca, 0,25 m à frente do robô acoplado (o robô fica de frente para a doca), em `lab-edicoes.yaml`.
   - [x] `missao/editar_mapa.py` regerado: sem as docas o mapa sai idêntico ao anterior; com elas mudam 57 células. Pose da doca a 0,21–0,23 m do obstáculo mais perto (raio inscrito 0,175 m); aproximação a 0,62–0,83 m.
   - [ ] Com o robô: sair e voltar à doca com o mapa novo. **Efeito a observar:** o AMCL também lê o mapa, e o laser não vê essas paredes (efeito esperado pequeno).
6. [ ] **A6. Os três robôs localizados ao mesmo tempo.**
   - [ ] Conferir o `create3_repub` no robot1 e no robot3.
   - [ ] `./scripts/lab.sh robot1 robot2 robot3` e `ros2 node list` com os três.
   - [ ] Um AMCL por robô, os três com o laser encostado nas paredes.
7. [ ] **A7. `Undock` e `Dock` com as docas a ~0,6 m.** O infravermelho de uma doca pode atrapalhar a vizinha; no Gazebo, 0,5 m funcionou.
   - [ ] Um robô, 5 ciclos em cada doca.
   - [ ] Três robôs saindo e voltando em fila.
   - [ ] Calibrar no real as constantes das docas em `ciclo.py` (`SAIDA` 1,2 m, `APROXIMACAO_MAXIMA` 0,75 m) e o `acoplamento` do YAML, hoje calibrados só no Gazebo.

8. [ ] **A8. Pose das docas medida a cada subida, pelo próprio robô acoplado** (pedido em 10/12). Hoje a `doca` de cada robô é fixa no `lab.yaml`, e o `preparar.sh` entrega essa pose ao AMCL. Se a doca ou os móveis mudam (como em 10/12), a pose inicial já nasce errada e a navegação falha. O script inverte isso: mede onde o robô acoplado está e passa a usar essa medida como doca daquela rodada.
   - **Entrada:** mapa da missão, doca anterior do `lab.yaml` (ponto de partida da busca) e o robô **acoplado** (`dock_status`). Recusar se não estiver acoplado.
   - **Ligar o lidar:** acoplado e parado, o modo de economia do TurtleBot 4 para o lidar (`rplidar_composition: Stop` no log do robot2 em 10/12). Religar antes de medir e conferir a taxa do `/robotN/scan`.
   - **Medir sem depender do AMCL parado:** em 09/12, o AMCL parado quase não reduziu a incerteza, nem com `request_nomotion_update` (A2). Em vez disso: juntar ~20 scans com o robô imóvel e fazer *scan matching* contra o mapa. Busca em grade de x, y e yaw em torno da doca anterior (±1 m, ±20°, passos de 5 cm e 1°, depois refinamento), com pontuação por campo de probabilidade (distância de cada ponto do laser à parede mais próxima do mapa; reaproveitar `missao/mapa.py`).
   - **Aceite:** pontuação mínima (fração de pontos a menos de ~10 cm de uma parede), pico único (a 2ª melhor pose longe da 1ª, senão há ambiguidade), deslocamento em relação à doca anterior abaixo de um teto (~1 m) e coerência com as docas vizinhas (distâncias de 0,85 a 1 m medidas em 09/12). Se falhar, parar e pedir conferência no RViz, sem chutar.
   - **Saída:** `logs/docas-<data>.yaml` com pose, pontuação e incerteza por robô, e uma config derivada (`base: lab.yaml` + `robos` com as docas medidas) que o `preparar.sh` e o coordenador usam naquela rodada. O `lab.yaml` não é sobrescrito sozinho. Mesma convenção de hoje: pose do `base_link` acoplado. Se a doca andar mais de ~0,5 m, avisar para regerar os pontos (`longe_das_docas` depende delas).
   - **Vários robôs:** um de cada vez. Os vizinhos acoplados aparecem no laser e não no mapa: descartar os pontos a menos de ~0,4 m das outras docas antes da pontuação.
   - **Uso:** chamado pelo `preparar.sh` antes do `set_initial_pose`; a pose dada ao AMCL passa a ser a medida, com covariância pequena.
   - **Testes:** a busca e o aceite como funções puras, com `pytest` sobre um scan sintético do mapa. No Gazebo, com as docas deslocadas 0,3 m e 10°. No laboratório, conferido no RViz (laser sobre as paredes).
   - **Tamanho estimado:** ~100–150 linhas de Python e ~5 no `preparar.sh`. **Depende de A1:** com o mapa de outro arranjo do laboratório, o casamento erra junto. Fazer depois do mapa novo.

## B. Navegação com três robôs

1. [x] **B1. Testar o Nav2 no PC com a rede de hoje (robot2).** **Testado, medido e corrigido em 10/12. Decisão: Nav2 no PC, com o remap do `/parameter_events`** (`missao/nav2_lab.launch.py`, subido por `missao/subir_lab.sh`). O que sobra de navegação (colisões, metas recusadas) vem do mapa diferente do laboratório e fica com A1, B3 e C9.
   - **Histórico:**
     - 25/11: Nav2 **dentro do robô** sobrecarregou o Raspberry Pi (carga 12 em 4 núcleos). Isso foi antes da visão, que hoje roda no chip da câmera.
     - 26/11: Nav2 **no PC** saturou o Wi-Fi (1–3,6 MB/s, até 58% de perda) no robot1 e no robot3. Naquela época, o PC falava com o robô por rotas para as sub-redes internas dele, a principal suspeita.
     - 07/12: essas rotas não existem mais (republicador `create3_repub`), e SLAM, RViz e teleop do robot2 usaram ~0,2 MB/s.
     - **10/12: causa achada e corrigida** ([rede e docas da frota, seção 6](../laboratorio/rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)). Quem saturava o Wi-Fi era o tópico global `/parameter_events`, que ligava os nós do Nav2 no PC a todos os nós do robô: 23 000 a 38 000 pacotes/s e até 62% de perda. Com o remap em `missao/nav2_lab.launch.py`, ficou em 360 a 2 600 pacotes/s e 0% de perda. O Nav2 no robô de novo sobrecarregou o Pi (carga 21). **Decisão proposta: Nav2 no PC, com o remap.**
   - **Etapas:**
     - [x] Subir localização + Nav2 no PC para o robot2 (10/12, agora por `missao/nav2_lab.launch.py`).
     - [x] Medir o Wi-Fi do PC a cada segundo e o `ping` ao robô (10/12).
     - [x] **Se falhar:** gravar o tráfego com `tcpdump` (10/12: captura completa decodificada por tópico) e testar o Nav2 no robô (10/12: carga 21 no Pi).
     - [x] Ensaio 1 da rodada com o robot2 (10/12, 17:25): rede limpa (0% de perda, mediana de 333 pacotes/s). Saiu da doca e voltou a acoplar sozinho.
     - [x] **Passou se:** chega nas metas, o envio fica bem abaixo de 1 MB/s e a perda fica perto de 0%. Na 1ª tentativa, a rede passou e a navegação não: as metas abortaram com `No valid trajectories` / `Collision Ahead` (seção 6, erro 5). **Depois passou:**
       - ensaio 1 (17:25): saiu da doca, navegou e voltou a acoplar sozinho;
       - ensaio 2 (18:08, robot2 com visão e LLM): visitou os 7 pontos da `sala_leste`, achou a bola aos 83 s e terminou com `FIM valido=True`;
       - robot1 (~18h): metas curtas com `Goal succeeded` (B6);
       - ensaio 1.5 (robot1): `FIM valido=True` e acoplou aos 228 s ([registro](../registros/2026-12-10-ensaio-1-5/README.md)).
     - [x] **O que ficou da navegação, fora do B1:** no ensaio 1 o robot2 bateu várias vezes no pé de uma mesa e foi preciso levantá-lo (mais de 600 erros de colisão ou plano no log do Nav2); no ensaio 2 bateu numa cadeira que não está no mapa, com 3 erros do Nav2 (colisão à frente e meta sem plano), e um ponto ficou atrás da bancada. A causa é o laboratório estar diferente do mapa (A1); a porta e a inflação ficam com B3, os pontos ruins com C9. Até o mapa novo, alguém fica ao lado do robô.
     - [x] Localização travada por resposta de serviço perdida dentro do PC (3 de 9 subidas): o `preparar.sh` agora ativa a localização se ela ficou parada (seção 6, erro 2).
     - [x] Registrar o resultado em [rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md) (10/12).
2. [ ] **B2. Tráfego no Wi-Fi com os três robôs**: scan, odometria, TF e detecções ([PC do laboratório](../laboratorio/pc-do-laboratorio.md#a-medir-neste-pc-antes-de-decidir)). Depende de B1.
   - [ ] Medir a banda (2,4 ou 5 GHz) de cada robô: `iwgetid -r` e `iw dev wlan0 link` no robô.
   - [ ] Medir o tráfego com os três robôs ligados e localizados.
   - [x] **Medido e corrigido em 11/12.** Com o Nav2 dos 3 no PC, cada robô transmitia 31 a 44 Mbit/s e o ping ia a 157 ms; o `preparar.sh` não via o `dock_status`. Captura de 20 s no robot3: ~92 % era **descoberta** (anúncios SEDP que o Discovery Server do robô reenvia), porque os 33 processos do Nav2 herdavam `ROS_SUPER_CLIENT=True` do container e recebiam todos os anúncios. Correção: `missao/subir_lab.sh` sobe o Nav2 com `ROS_SUPER_CLIENT=False`. Depois: 2,3 a 3,1 Mbit/s e ping de 2 a 5 ms, e a preparação deu a pose ao robot1 com os 3 Nav2 no ar.
   - [ ] Em aberto: o robô manda cada pacote de descoberta **duas vezes**, ao IP do PC no Wi-Fi e a `172.18.0.1` (ponte do Docker no PC, anunciada pelo Fast DDS). Restringir a interface do Fast DDS no PC cortaria metade do que sobrou.
3. [ ] **B3. Passar pela porta da sala (~0,70 m livres) com o Nav2.**
   - [ ] Metas dos dois lados da porta, ida e volta.
   - [ ] Se o Nav2 recusar a passagem, ajustar a inflação (0,45 m no oficial).
4. [ ] **B4. Três robôs navegando juntos sem se bater.** Depende de B1 e C4.
5. [ ] **B5. Conferir a configuração de rede do TurtleBot 4 em cada robô e no PC** (recomendação do Victor, 10/12, para problemas de conexão). Seguir o [manual, Networking](https://turtlebot.github.io/turtlebot4-user-manual/setup/networking.html): os dois modos, Simple Discovery e Discovery Server. Nós usamos o **Discovery Server** (`scripts/lab.sh` monta o `ROS_DISCOVERY_SERVER` com um servidor por robô).
   - [ ] Ler a seção do manual e comparar, robô por robô, com o que está configurado (`/etc/turtlebot4/setup.bash`, `ROS_DISCOVERY_SERVER`, domínio, `RMW_IMPLEMENTATION`).
   - [ ] Comparar o PC com o que o manual pede para o modo Discovery Server (super cliente, daemon do `ros2` reiniciado).
   - [ ] Anotar diferenças e correções em [rede e docas da frota](../laboratorio/rede-e-docas-da-frota.md).
6. [ ] **B6. robot1 não entrega a base (odometria) de forma estável.** Em 11/12 foi o **robot2**, três vezes: os tópicos da Create 3 aparecem para o PC, mas `odom`, `dock_status` e bateria não trazem mensagem (o `scan`, do Raspberry, chega). Numa rodada isso deixou o robot2 parado com `Failed to make progress`. Reiniciar o robô não resolveu de vez; `curl -X POST http://192.168.186.2/api/restart-app` (dentro do robô) resolveu por algumas dezenas de minutos e derruba a câmera (reimplantar). Texto original de 10/12 sobre o robot1: (10/12, notebook do Isac, robot1 na doca, robot2 e robot3 com os colegas). Comando de checagem no robô: `ros2 topic hz /robot1/odom`, com `source /etc/turtlebot4/setup.bash` e `ROS_SUPER_CLIENT=True`. **11/12 à noite:** também no robot1 (17:1x sem odom; 17:40 com odom e sem `dock_status`), já com o Wi-Fi limpo (2–3 Mbit/s): a tempestade de descoberta não explica tudo. Causa ainda aberta. Próximo passo: no instante da falha, salvar `curl -s http://192.168.186.2/logs-raw` (log da Create 3, dentro do robô) e `ss -ulpn` do servidor de descoberta. Contramedida: `scripts/conferir_robos.sh` antes de largar e o coordenador tira da rodada o robô que não prova a saída da doca (commit `a2b6c10`).
   - **14/12, robot1, rede nova (`PixelLab-2.4GHz`).** Desta vez caiu também o `scan`, que vem do Raspberry, e não só a Create 3: o PC listava os tópicos do robot1, mas não recebia `odom` nem `scan`, mesmo sem o Nav2.
     - **Observado:**
       - no robô, `odom` a 20 Hz (`create3_repub`);
       - visto do robô, o `odom` só tinha o publicador, sem o assinante do PC;
       - `discovery.service` e `turtlebot4.service` `active`; carga 1,7; uptime ~2 h;
       - sinal −38 dBm, igual ao do robot3;
       - um UDP do robot1 chegou ao PC.
     - **O robot3, na mesma hora e rede, entregou tudo:** `odom` 20 Hz, `scan` 8 Hz, câmera 35 quadros/s.
     - **Hipóteses, a analisar:**
       1. **Causado por nós:** antes da falha, o `ambiente_lab.sh` deixou nós do Nav2 órfãos e subiu outro conjunto com os mesmos nomes (3 `amcl` e 8 `lifecycle_manager` no PC). Os nós do PC se descobrem pelo servidor do robot1 (ID 1, o primeiro da lista), e participantes duplicados ou mortos podem ter deixado o servidor dele num estado ruim. O bug foi corrigido no mesmo dia: o `pkill` pega o `__ns:=/robotN`.
       2. **Tempo ligado:** aqui eram só ~2 h. Em 11/12 o robot1 tinha ~18 h e funcionava, então não explica sozinho.
       3. **A Create 3 que sai da descoberta (o B6 de antes):** não explica o `scan`, que não passa pela Create 3.
     - **Próximo passo:** reiniciar os robôs (Roberto, 14/12) e ver se volta. Se cair de novo, coletar **no instante da falha, antes de reiniciar**:
       - do lado do robô: `ros2 topic info -v /robotN/odom`;
       - `journalctl -u discovery -b` e `ss -ulpn` no robô;
       - `curl -s http://192.168.186.2/logs-raw`;
       - no PC: `docker exec isac-lab pgrep -af '[a]mcl|[l]ifecycle_manager'`, para ver se há nós duplicados;
       - o uptime.
   - **14/12, depois de reiniciar os dois robôs:** o robot1 voltou a entregar tudo (conferência ✅). Agora foi o **robot3** que parou: `odom`, `dock_status` e `TF_do_corpo` não chegaram ao PC, e a localização dele não ficou `active` em 120 s. Antes de reiniciar, o robot3 entregava tudo. A falha muda de robô, o que reforça a hipótese de causa nossa.
   - **Primeira evidência (14/12, coletada no robot3 caído, antes de reiniciar; arquivos em `logs/queda-robot3-20261214-185248/`, fora do Git, só no PC do laboratório; os números abaixo são o resumo):**
     - **Grafo do robô quebrado:** dentro do próprio robot3, `ros2 topic hz /robot3/odom` e `ros2 topic info` não responderam. Não é só o caminho até o PC.
     - **Erros do servidor:** o Discovery Server do robot3 (`journalctl -u discovery`) registrou **13.216 `[DISCOVERY_DATABASE Error] Matching unexisting participant`** em 18 min de boot, isto é, endpoints de participantes que o servidor não conhece ou que já morreram.
     - **Origem por host** (bytes 3-4 do prefixo GUID): 7.414 do `28.e5`, com PIDs pequenos, ou seja, processos do container do PC; 3.291 do `ff.a7`; 1.633 do `40.4d`.
     - **Picos por minuto** (21:41–42, 21:46–47 e 21:52–53, no relógio do robô): coincidem com a subida pelo painel, a segunda subida e as coletas.
   - **Hipótese principal, a confirmar com uma medida:** os nossos processos do PC sobrecarregam o Discovery Server do robô.
     - Todo processo do container se registra em **todos** os servidores da lista: o Nav2 do robot1 também entra no servidor do robot3.
     - Cada `ros2 topic echo` ou `ros2 lifecycle get` dos scripts (`ambiente_lab.sh`, `conferir_robos.sh`, `preparar.sh`) cria um participante que vive segundos e morre, deixando lixo no banco do servidor.
   - **O que testar, um de cada vez:**
     1. o Nav2 de cada robô no PC falando só com o servidor do próprio robô (`ROS_DISCOVERY_SERVER` por robô no `subir_lab.sh`);
     2. trocar os `ros2` de linha de comando das checagens por um só nó (o `missao/conferir.py` do passo 6) e por leitura de log;
     3. um Discovery Server no PC, ligado aos dos robôs, para cada robô ver um participante só do PC.

     A medida é a contagem de `DISCOVERY_DATABASE Error` por minuto no `journalctl -u discovery` e o `odom` chegando ao PC.
   - **Primeiro sintoma:** o Nav2 do robot1 "não subia". Causa: sem `odom` e `tf` da base, o Nav2 espera para sempre. Não era carga: a CPU do Raspberry ficou 87–93% ociosa por 4 min, e a da Create 3 em ~44% de média.
   - **Antes de mexer** (ligado havia 1h10): mesmo dentro do robô, só 6 tópicos na descoberta, nenhum da Create 3. O servidor de descoberta chegou a ter 174 KB parados na fila de entrada (`ss -ulpn`). Configuração coerente: domínio 0, Fast DDS, servidor ID 1 no Raspberry e na Create 3, namespace `/robot1/_do_not_use` na Create 3.
   - **Reinícios, nesta ordem:** `sudo systemctl restart discovery`, `sudo systemctl restart turtlebot4` e o programa da Create 3 (`curl -X POST http://192.168.186.2/api/restart-app`, de dentro do robô). Nenhum outro aparelho usava o servidor do robot1 (porta 11811 escutada por 15 s).
     - Depois do bringup: 36 tópicos, `scan` a 8 Hz.
     - Depois da Create 3: `odom` a 20 Hz no robô.
     - Do PC chegaram `tf` (31 Hz), `dock_status` (acoplado) e bateria (100%).
   - **~10 min depois:** dentro do robô, `/robot1/_do_not_use/odom` (o nativo da Create 3) segue a 20 Hz, mas o `/robot1/odom` republicado deixou de aparecer. `imu` (34 Hz) e `dock_status` (1 Hz) seguem. Do PC, `odom` e `scan` não chegam.
   - **A Create 3 do robot1 não repete o robot3:** depois do reinício, 100% só no minuto da subida e 51–55% de média nos 15 minutos seguintes (log `system_health` em `http://192.168.186.2/logs-raw`).
   - **Armadilha de medição:** no Humble, `ros2 topic hz` não aceita `--qos-reliability` (o `echo` aceita). Com a opção, ele sai com erro e parece que "não chega nada".
   - [x] Desligado e ligado de verdade (10/12, 17h33): fora da doca, botão segurado até o anel apagar, de volta na doca. O `odom` voltou no robô ~3,5 min depois de ligar (20 Hz). No notebook, pelo Discovery Server do robot1: `odom` 19 Hz, `tf` 37 Hz, `scan` 8,4 Hz e `dock_status` acoplado.
   - [x] Acompanhado de 17:37 a 17:49 (uma medida por ~50 s, dentro do robô): `odom` e o nativo da Create 3 a 20 Hz o tempo todo; CPU da Create 3 com média de 56–60% (máx. 78%); Raspberry 70–78% ocioso. A única medida vazia foi às 17:49:44, no minuto em que o Nav2 subia no PC. Medido de novo depois: robô e PC com `odom` a 20 Hz e `scan` a 8 Hz.
   - [x] Nav2 do robot1 no PC (17:49, `missao/subir_lab.sh robot1`, com o remap do `/parameter_events`): o `lifecycle_manager` parou no meio (`failed to send response ... change_state`, o erro 2 do ensaio com o robot2). O `planner_server` só respondeu depois da pose inicial, porque o costmap global espera a TF `map`. Com `ISAC_ROBOS=robot1 missao/preparar.sh`, ficou tudo `active`, e o AMCL ficou a 1 cm e 2° da doca do `lab.yaml`, com desvio de 0,2 m. **Ordem que funcionou:** `subir_lab.sh`, esperar ~1 min, `preparar.sh`.
   - [x] `local_costmap` na doca: livre atrás do robô e obstáculos à frente (a doca e a parede), sem cercar o robô. A rodada sai da doca de ré, para o lado livre.
   - [x] Metas curtas com o robot1 (10/12, ~18h, Isac pelo RViz com **Nav2 Goal**): ida a ~1 m e volta para perto da doca, as duas com `Goal succeeded`, e depois acoplou pelo comando de doca. O erro 5 do robot2 não se repetiu aqui. Velocidade: a padrão do TurtleBot 4 (`max_vel_x` 0,26 m/s), que pareceu alta dentro do lab. O `lab.yaml` estima o tempo com 0,2 m/s.
   - [ ] **Pose da doca do robot1:** com a pose do `lab.yaml`, o laser ficou um pouco torto em relação às paredes. De volta à doca, o AMCL deu (-22.05, -4.08, 5,1°), contra (-21.84, -4.29, -9,6°) no `lab.yaml`, ou seja, ~0,3 m e ~15° de diferença, mas com desvio de 17° no ângulo. Decidido em 10/12: no futuro a pose vem da medição automática na doca (A8), e não de pose estimate à mão; até lá, refinar no RViz se precisar. Este caso é um exemplo do que A8 resolve.
   - [ ] Comparar com o que os colegas acharem no robot3.

7. [ ] **B7. Subida rápida** (apresentação de 11/12: ~8 min do Nav2 ao pedido; o Victor conta esse tempo). Meta proposta: com o ambiente pronto antes, "iniciar rodada" aceita o pedido em ≤ 60 s com 3 robôs. Espera do Nav2 pelo lifecycle, e não pelo `sleep` fixo; `ssh`/`scp` com timeout; `preparar.sh` em paralelo. Ver a [spec](../../specs/correcao-pos-apresentacao/DEFINE.md).
8. [ ] **B8. Um terminal e os mesmos comandos da simulação** (pedido de 14/12). Hoje são 3 terminais e ~10 comandos, alguns com `ssh` montado à mão ([como rodar no mundo real](../guias/como-rodar-real.md)). Proposta: `subir.sh --lab`, `rodada.sh`, `falar.sh` e `descer.sh --lab`; o `painel.sh` usa o mesmo `subir.sh --lab`.

## C. Setores e busca

1. [x] **C1. `gerar_pontos.py` aceita setores com nome** (09/12): `geracao.setores` no YAML, retângulos `x: [mín, máx]`, `y: [mín, máx]` (null = sem limite); cada ponto vai para o primeiro que o contém. Sem setores, segue o k-means. Retângulo bastou: a sala e o corredor são quase alinhados aos eixos. Teste em `test_config.py`.
2. [x] **C2. Setores do laboratório** (09/12, `lab.yaml`): `sala_leste` (lado das docas), `sala_oeste` (lado da porta), `juncao`, `corredor_perto`, `corredor_meio` e `corredor_fundo`, cada um com descrição para a LLM. Divisas: porta em y −7,8, bancada em x −24,6, corredor em x −29, −35,5 e −42.
   - [ ] Conferir os nomes com o trio (a LLM e as ordens do operador usam esses nomes).
3. [x] **C3. Espaçamento dos pontos: fica 1,8 m** (10/12, alcance de 2,5 m no avaliador: 2,2 e 2,6 m não acham mais objetos e acham menos os escondidos; [registro](../registros/2026-12-10-giro-e-espacamento/README.md)). Histórico: proposta de 1,8 m (09/12, seção 8 do estudo), com pontos extras perto de mesas e cadeiras quando o alcance (D4) for medido. Hoje é 1,2 m. Com volta em cada ponto, 1,8 m funciona se o alcance for ≥ 1,5 m; 1,2 m com volta passa do prazo (09/12). Depende do alcance real (D4).
4. [ ] **C4. Semáforo da porta** (no `lab.yaml` desde 10/12: antes a seção `corredor` só existia no `lab-sim.yaml`, e a rodada real ficaria sem a trava): um robô por vez, controlado pelo coordenador (código), não pela LLM. Plano em duas fases em [ronda e visão](../registros/2026-12-09-ronda-e-visao/README.md#4-plano-da-porta-a-implementar-depois-do-c1): primeiro partição sala × corredor e verificador do mesmo lado; a trava só se sobrarem travessias de frente. Revisto em 09/12 (seção 7): com um robô por vez na porta, a espera média é de 0–1 s. A trava simples entra desde o começo.
   - [x] Fila no `ciclo.py` (09/12, `f72ec92`): quem chega a 1,5 m com a porta ocupada para e retoma a mesma meta; quem a segura por mais de 60 s a perde. Porta real em (−26,07, −7,75), 0,70 m (o (−27,1, −7,8) dos estudos é a quina da parede).
   - [x] Testes com executores falsos (`test_porta_*`).
   - [x] Gazebo (09/12): espera de 0–23 s por rodada; um robô preso dentro da porta segurou outro por 12 min antes do prazo da porta.
   - [ ] Testar com dois robôs reais.
5. [ ] **C5. Divisão: corredor primeiro, do fundo para a porta; a sala por último** (proposta de 09/12, com a volta obrigatória). Cada robô do corredor pega o ponto livre mais longe da porta; acabado o corredor, a sala. Bateu k-means, a divisão da equipe e "o mais longe com a sala" ([estudo, seções 7 e 8](../registros/2026-12-09-ronda-e-visao/README.md)). Revisitar pontos e fazer a segunda volta não cabem no prazo.
   - [x] Implementada (09/12, `f72ec92`): `estrategia: corredor` e `corredor: {porta, y_max, robos}`; o de doca mais perto da porta sai primeiro.
   - [x] Gazebo, 3 × 2 no corredor (09/12): inconclusivo (3/6 × 3/5 válidas); as falhas vêm de pontos em lugares apertados (C9). Padrão: **2 no corredor e 1 na sala**.
   - [ ] **❓ decidir com o trio: os dois do corredor juntos ou em trechos separados?** Preocupação do Isac (10/12): os dois do corredor vão "ao mesmo lugar". No código, o 2º pega o ponto livre mais ao fundo, então os dois vêm do fundo para a porta alternando pontos, a ~2 m um do outro. No avaliador (10/12, [registro](../registros/2026-12-10-giro-e-espacamento/README.md#complemento-dois-robôs-no-corredor-indo-ao-mesmo-lugar)), isso empata com o corredor dividido em x = −38 (4,00 × 3,90–3,97 objetos visíveis; 2,87–3,07 × 2,70–2,97 escondidos). Mas o avaliador não simula um robô atrapalhando o outro, e o corredor real é estreito. Dividir em trechos mantém os robôs separados sem custo medido.
   - [ ] **A rodada real ainda não usa esta divisão:** o `lab.yaml` está com `estrategia: llm` (a LLM e o planejador escolhem as áreas). Decidir se o laboratório roda com `estrategia: corredor` (a testada no Gazebo) ou se a LLM recebe essa regra.
   - [ ] Aprovar com o trio.
6. [ ] **C6. Olhar em volta em cada ponto.** Estudo de 09/12: parado e numa direção só, o robô vê 48–73% do chão a 1,5 m; com uma volta, 96% (pontos a 1,8 m). 3 vistas não bastam. **Hoje o robô não gira:** chega ao ponto e segue.
   - [x] Avaliador com alcance de 2,5 m (10/12, [registro](../registros/2026-12-10-giro-e-espacamento/README.md)): giro de 8 s custa ~10 s em média (objetos visíveis) a ~45 s (escondidos), rende +0,1 a 0,2 objeto escondido, e 30/30 acoplam no prazo. A volta obrigatória impede que o giro estoure o prazo; ele só custa pontos visitados.
   - [ ] **Decidir depois do teste andando (D7):** se a câmera detecta bem com o robô andando, o giro é opcional; se não, entra.
   - [x] **16/12, rodadas reais com o robot1:** andando, o cubo apareceu em 1 quadro a 1,6 m (0,15) e não chegou aos 3 seguidos; pelas poses do AMCL, a câmera nunca olhou para os cantos sudeste (pontos 4 e 6) e noroeste (ponto 7) ([registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md)). **Resposta ao D7: andando, a câmera vê, mas por pouco tempo.** O operador acha 360° em todo ponto demais; **decidido: parar e olhar onde aparece candidata (opção B)**; o giro nos cantos fica para depois.
   - [x] Medir no avaliador o custo de uma volta de 10 s por ponto (09/12: ~15 s no total com 1,8 m).
   - [ ] Usar a ação oficial `spin` do Nav2 no coordenador. (16/12: para a pista bastou a meta de navegação na pose atual, como a varredura da confirmação.)
   - [ ] Medir o tempo real do `spin` no TurtleBot 4.
7. [x] **C7. Ponto que falha fica para depois; "desistido" não conta como visto** (10/12). Antes, depois de uma falha o mesmo robô voltava em seguida ao mesmo ponto (era o mais perto), e o ponto que falhava duas vezes contava como coberto.
   - Agora (`logica.falhou_ponto`): na 1ª falha o ponto fica **adiado**, ou seja, só volta à busca quando não houver outro ponto livre, e aí vai para quem estiver mais perto. Na 2ª falha sai da busca como **desistido** e não entra na `cobertura`; o resumo traz `desistidos`. Teste em `test_logica.py` (158 passam).
   - [ ] Ver no laboratório quanto tempo uma meta que falha consome: o Nav2 tenta até 6 recuperações (girar 90°, esperar 5 s, recuar 0,30 m) antes de desistir.
9. [ ] **C9. Pontos de busca longe da bagunça.** No Gazebo (09/12), as falhas de navegação se concentram em pontos junto a paredes e pés de móveis (fundo do corredor, junção a leste da porta, sala perto da porta). Os pontos usam folga de 0,20 m; o Nav2 tem raio de 0,175 m e inflação de 0,45 m.
   - [x] Folga própria para os pontos (09/12): `geracao.folga_pontos: 0.45` (fora da inflação do Nav2), mantendo `raio_robo: 0.20` para o caminho; e `longe_das_docas: 1.2` (havia um ponto a 0,40 m das docas, entre os robôs acoplados, que o mapa não mostra). 48 → 37 pontos; cobertura de 97% do chão a 1,5 m (o resto é a área das docas); avaliador igual (30/30 válidas).
   - [ ] Conferir no robô real os pontos do fundo do corredor e da junção (sem mais Gazebo, decisão de 09/12).
8. [ ] **C8. Avaliador com a LLM e pistas**, para medir se setores menores ajudam. Precisa do `scripts/llm.sh` no ar; dezenas de minutos por configuração.

## D. Visão com os objetos reais

Detalhes em [visão: próximos passos](../../visao/proximos-passos.md).

1. [x] **D1. YOLO11n próprio dentro da OAK-D** e `no_camera.py` (07/12).
2. [ ] **D2. Posição do objeto no mapa para o coordenador.**
   - [x] Projeção no chão calibrada no robot1, com 6 cm de erro (07/12).
   - [x] Observação no mapa e cor da garrafa vinda do pedido (commit `7dec108`, 08/12).
   - [ ] Conferir com trena a posição publicada, incluindo o desvio lateral.
   - [ ] Calibrar a projeção no robot2 e no robot3.
3. [ ] **D3. Garrafa** ❓ decidir: duas da cena de teste não foram detectadas. Aceitar outras classes quando a cor confirmar, procurar só pela cor, ou outro modelo no PC.
   - [ ] **Candidata provisória (09/12): opção 1.** Aceitar classes próximas de `bottle` (ex.: `parking meter`, `vase`), conferir a cor pedida e esperar a confirmação de outro robô. Não é decisão final: antes, medir com quadros reais da OAK-D quais classes o modelo dá às garrafas e quantos falsos positivos passam. Fallback: outro modelo no PC (opção B); só pela cor, evitar.
   - [x] **Medido em 09/12 com 4 garrafas (vermelha, bege, plástico transparente, preta), 3 robôs, `visao/medir.py garrafas 20`** (dados em `treino_visao/dados/medicoes/2026-12-09/`, fora do Git): a garrafa de plástico vira `bottle` com 0,85–0,89 nos três robôs; a térmica vermelha vira `bottle` 0,68 de frente e `skateboard` 0,23 cortada na borda; a bege vira `bottle` 0,56 ou `skateboard` 0,78; a preta vira `skateboard` 0,33–0,56 (nunca `bottle`). A classe vizinha é **`skateboard`, não `parking meter`**. Sem garrafas na cena, `skateboard` ≥ 0,30 apareceu em 4 de 157 quadros (robot1), 17 de 143 (robot2) e 4 de 146 (robot3), e ≥ 0,50 só em 2 do robot2.
   - [x] **Regra implementada (09/12, aprovada pelo Roberto):** `skateboard` ≥ 0,30 vale como garrafa só com a cor pedida conferida (`visao/no_camera.py`; sem cor pedida, só `bottle`). Testada nos 3 robôs com o nó real, cada cor por 10 s: vermelha confere no `bottle` (robot1 e robot3, 0,59–0,61); preta confere no `skateboard` do robot2 (74 detecções, 0,45); bege confere no `bottle` do robot3 (60/60 quadros, 0,65) e no `skateboard` do robot1 (19 de 82 quadros, 0,37); `skateboard` de outra cor ficou `confere=False`. Sem cor pedida, `bottle` passa e `skateboard` é rejeitado. 24 testes de `missao/test_detectores.py` passam no contêiner. Fraco: a preta no robot1 (0,34, perto do limiar) e a bege no robot1 (poucos quadros).
   - [x] **Bege calibrado (09/12):** `'beg'` em `CORES` (H 8–28, S 20–90, V 120–255). Pega ~70% da garrafa bege nas fotos dos robôs 1 e 3 e no máximo 2% de chão, parede, vermelha, preta e transparente. **Uma garrafa só:** refazer com outra bege.
   - [x] **Transparente implementada (09/12):** `cor_do_objeto` devolve `transparent` para "transparente" ou "incolor" (fora de `CORES`, que são faixas HSV), então `cor_garrafa` do coordenador troca a cor do pedido anterior em vez de herdá-la (antes, um pedido vermelho seguido de "transparente" continuaria vermelho). No nó, o pedido transparente aceita só `bottle` com nenhuma cor da tabela passando de 0,30 na caixa; `skateboard` é sempre rejeitado sem cor. Testes: 152 passam no contêiner, com um novo para o pedido em sequência (`test_ordem.py`) e outro para a leitura do pedido (`test_detectores.py`). No robô (nó real, 12 s): a transparente passou em 95/95 quadros no robot1 (0,88) e 71/71 no robot2 (0,91); a vermelha, a preta e a bege ficaram `confere=False`. Uma segunda transparente, na estante ao fundo do robot1, também passou (0,54), correto. **Risco:** uma transparente contra fundo escuro pode ter `pret` acima de 0,30 e ser recusada; só foi medida contra o chão claro. "Sem cor" dito por extenso não é reconhecido, só "transparente" e "incolor".
4. [ ] **D4. Alcance real de cada objeto**, a 0,5, 1 e 2 m, parado e andando devagar. **A medição mais importante que falta:** com 1,0 m a missão não fecha no prazo; com 1,5 m ou mais, fecha ([ronda e visão](../registros/2026-12-09-ronda-e-visao/README.md)). Define C3, C6 e o `percepcao.alcance` (hoje 2 m, escolhido por conta de pixels).
   - [x] **Erro de distância do robot2 explicado (09/12):** com as distâncias reais (cubo 1,31, bola 1,82, urso 2,14 m) a linha do horizonte implícita sai em 262, 258 e 259 px, contra 313 usados; o modelo de projeção está certo, o robot2 só tem a câmera ~3,4° mais inclinada para cima que o TF diz. Com horizonte 260 as três distâncias saem 1,29, 1,85 e 2,16 m (erro ≤ 3 cm). O robot3 bate com 313.
   - [x] **Parâmetro `horizonte` implementado (09/12):** `com_horizonte()` em `missao/percepcao_camera.py`, parâmetro inteiro `horizonte` em `visao/no_camera.py` (padrão 313), `HORIZONTE=` em `visao/medir.py`, e tabela `horizontes` em `scripts/robos.sh` (robot2 = 266), que o `implantar_visao.sh` põe no comando impresso. Ajuste offline com a pose real da câmera do robot2 e os três pontos de trena: ótimo 266,5; erros de −7, +11 e −6 cm (sem a correção: 0,43, 1,48 e 1,75 m). Teste novo em `test_percepcao.py` (153 testes passam no contêiner). O nó sobe no robot2 com `-p horizonte:=266`.
   - [x] **Horizonte do robot2 confirmado em campo (09/12), com objetos novos a ~1,08 m (trena, aproximado):** com `HORIZONTE=313` o `medir.py` estimou cubo 1,34, bola 1,42 e `teddy bear` 1,27 m (erros de +0,19 a +0,34 m); com 266, cubo 1,02, bola 1,07 e `teddy bear` 0,97 m (erros de −0,11 a −0,01 m). Esta cena não entrou no ajuste, então é um ponto independente. Falta o robot3 com a trena (313) e uma distância maior que 1,1 m.
   - [x] **D4, primeira medição só no robot2 (09/12, `HORIZONTE=266`, 15 s, 94 quadros; garrafa transparente a 1,08 m e cubo, bola e urso a 1,5 m, trena):** todos em 94 de 94 quadros. Garrafa transparente `bottle` 0,94, estimada a 1,07 m; cubo 0,88 a 1,39 m; bola 0,95 a 1,36 m; urso (coelho rosa) 0,91 a 1,42 m. A 1,5 m o erro foi de −8 a −14 cm. Refeito o ajuste com os 10 pontos de trena (1,08 a 2,14 m): horizonte ótimo **270** (erro médio −2 cm, contra −6 cm com 266). `scripts/robos.sh` passou a 270. Alcance: até 1,5 m os quatro objetos passam com folga; faltam 0,5, 2,0 e 2,5 m.
   - [x] **D4, objetos a 2,0 m (robot2, 09/12, `HORIZONTE=270`, 15 s, 90 quadros, trena):** os quatro em 90 de 90 quadros. Garrafa transparente `bottle` 0,90, estimada a 2,05 m; cubo 0,47 (o mais fraco, mas acima do limiar 0,10) a 1,98 m; bola 0,93 a 2,14 m; urso (coelho rosa) 0,89 a 1,97 m. Erros de distância: +5, −2, +14 e −3 cm. A 2,0 m nada sumiu: o alcance atual de 2 m não é o limite de detecção. Foto: `treino_visao/dados/medicoes/2026-12-09/robot2_d4_o200.png`.
   - [x] **D4, objetos a 2,5 m (robot2, 09/12, `HORIZONTE=270`, 15 s, 94 quadros, trena):** os quatro em 94 de 94 quadros. Garrafa transparente `bottle` 0,77 a 2,54 m; cubo 0,84 a 2,53 m; bola 0,82 a 2,53 m; urso (coelho rosa) 0,81 a 2,55 m. Erros de distância de +3 a +5 cm. A confiança do cubo oscilou (0,47 a 2,0 m, 0,84 a 2,5 m), então depende da face voltada para o robô, não só da distância. Ainda sem objeto sumir. Foto: `treino_visao/dados/medicoes/2026-12-09/robot2_d4_o250.png`.
   - [x] **D4, objetos a 3,5 m (robot2, 09/12, `HORIZONTE=270`, 15 s, 96 quadros; a distância estimada saiu 3,79 a 3,86 m, +0,3 m, perto de 5 px de erro):** **a garrafa transparente se perde**: `bottle` com 0,14 de mediana (máx 0,23), acima do limiar 0,20 em 3 de 96 quadros e com sequência máxima de 1 (o nó exige 3 seguidos). Cubo (0,75), bola (0,89) e urso (0,73) seguem em 96 de 96 quadros. **Alcance útil, hoje: a garrafa é o limite, entre 2,5 m (0,77, 100% dos quadros) e 3,5 m (3%).** Falta 3,0 m para achar o ponto. Os outros três objetos passam de 3,5 m. Foto: `treino_visao/dados/medicoes/2026-12-09/robot2_d4_o350.png`.
   - [x] **D4, objetos a 0,5 m (robot2, 09/12, 15 s, 91 quadros):** garrafa transparente 0,83, cubo 0,72 e urso (coelho rosa) 0,88, os três em 91 de 91 quadros; a bola não estava no quadro. **Mas nenhum teve distância:** a base de cada caixa encosta na borda de baixo da imagem (linha ≥ 636 de 640), então a projeção no chão recusa (`ponto_no_chao` devolve `None` com a base a 4 px da borda) e o nó não publicaria em `/missao/observacao`, que exige `x_mapa`. Alcance mínimo, na prática, ~0,7 m (já registrado em 07/12). Foto: `treino_visao/dados/medicoes/2026-12-09/robot2_d4_o050.png`.
   - [x] **Resumo do D4 (robot2) e decisão (Roberto, 09/12):** do mínimo ~0,7 m até 2,5 m os quatro objetos passam; a 3,5 m a garrafa transparente se perde (3%) e os outros três seguem. **`percepcao.alcance` subiu de 2,0 para 2,5 m** em `missao/config/lab.yaml` e no padrão de `visao/no_camera.py`. A medição de 3,0 m foi dispensada. Efeitos a conferir: espaçamento dos pontos (C3) e o tempo da missão, que dependem do alcance. Só o robot2 mediu; robot1 e robot3 ficaram fora.
   - [ ] D4, robot3 e robot1 fora da medição por decisão do Roberto (09/12): robot3 não participa mais e o robot1 é de um colega. Só o robot2 mede o alcance; o horizonte do robot3 (313) fica sem confirmação com a trena.
     - **Esclarecido em 10/12 (Isac): no desafio, os três robôs participam.** A frase acima vale, ao que parece, só para aquela medição; confirmar com o Roberto. Então ainda falta conferir o horizonte do robot1 e do robot3 com a trena (D2), porque um erro de 0,3 m na posição já pesa contra a tolerância de 0,5 m da confirmação.
   - **Como fazer o D4 (procedimento):** (1) o objeto fica parado no chão, em frente ao robô, a uma distância medida com a trena; (2) distâncias 0,5 / 1,0 / 1,5 / 2,0 / 2,5 m; (3) em cada uma, `visao/medir.py <rótulo> 15` conta os quadros com o objeto, a confiança mediana e a distância estimada; (4) o alcance é a maior distância com o objeto em pelo menos 80% dos quadros, valor que o Roberto decide para o `percepcao.alcance` (hoje 2 m); (5) com dois robôs, cada um a uma distância diferente do mesmo objeto, a medição sai ao mesmo tempo; quem move os robôs é o Roberto, a Claude só lê. Repetir para garrafa, cubo, bola e urso. "Andando" fica no D7.
   - [ ] D4 ainda sem rodar: só há uma distância por objeto (~1,0 m). Faltam as demais.
   - [ ] **robot1 não tem `base_footprint` nem `base_link` no TF** (48 quadros contra 50 nos outros; `odom` e `tf` da base não chegam, embora a Create 3 responda a ping). Sem isso o robot1 não dá distância nem posição no mapa. Conferir a Create 3 do robot1.
     - **Provavelmente já resolvido (10/12, a confirmar):** o problema foi anotado às 18h18 de 09/12, e às 21h21 as docas foram medidas com o AMCL do robot1, que precisa da odometria e do TF da base. Conferir com `ros2 run tf2_ros tf2_echo map base_footprint --ros-args -r /tf:=/robot1/tf -r /tf_static:=/robot1/tf_static`, ou rodando o `visao/medir.py` no robot1 e vendo se sai distância.
   - [x] **Profundidade com resolução menor (09/12, robot3):** `RGBD` + rede, IR desligado e estéreo em 400P (a menor resolução nativa) ainda gerou 9 eventos de `over-current` em ~40 s e a câmera caiu (`X_LINK_ERROR`). Resolução do estéreo não resolve; o limite é a energia da porta USB. Voltou com `carregar_modelo.sh ep30`.
5. [ ] **D5. Bola de vôlei, urso e cubo.**
   - [ ] Medir a detecção e o limiar da bola e do urso.
   - Em 09/12 (robot2, ~1,08 m): bola 0,90 (95/95 quadros), cubo 0,79 (95/95) e um coelho de pelúcia rosa saiu como `teddy bear` com 0,92 (95/95). **O polvo de pelúcia azul não vale como substituto do urso** (decisão do Roberto; o modelo não o detectou como `teddy bear`); outro urso será usado depois.
   - Garrafa térmica preta a ~1 m, ao lado do coelho: **não detectada** pelo robot2 (nem `bottle` nem `skateboard`, acima de 0,10). Ponto fraco do D3.
   - [ ] Cubo: só o `ep30` detectou, em 21–39% dos quadros. Decidir a abordagem.
6. [ ] **D6. Cores da garrafa na câmera real**: amarelo, azul, verde, laranja, branco, marrom e rosa.
7. [ ] **D7. Funcionamento longo e com o robô em movimento.**
8. [x] **D8. Modelo da câmera no PC do laboratório e publicado.** Concluída em 09/12: as 3 etapas abaixo feitas e conferidas por SHA-256.
   - [x] Copiar `ep30` e `final` (`.blob` e `.json`) para `treino_visao/pesos/oakd/robo/` do clone do laboratório (`~/physical_ai/isac/turtlebot4`), por `scp`, com o SHA-256 conferido (09/12).
   - [x] Copiar os `.pt` publicados para `treino_visao/pesos/` do mesmo clone: `versao2_final_ep40.pt` e o `fase1_ep30.pt` publicado (em `oakd/hf/`), com SHA-256 igual ao do Hugging Face (09/12). O `fase1_ep30.pt` completo (15,7 MB, com o otimizador) virou `fase1_ep30_treino.pt` e o `fase1_ep30.pt` passou a ser o enxuto, igual ao publicado, no notebook e no laboratório (09/12; [como-rodar](../../treino_visao/como-rodar.md#versões-dos-modelos)).
   - [x] Publicar os `.blob` e `.json` no Hugging Face (`Roberto2799/yolo11n-rubiks-cube`, pasta `oakd/`) e ajustar o README dele com o SHA-256 (09/12; tamanhos e hash dos `.blob` conferidos pela API do Hugging Face). O `treino_visao/huggingface/README.md` local é o mesmo texto.
9. [ ] **D9. Implantar o modelo nos três robôs** (`scripts/implantar_visao.sh robotN modelo`: copia os arquivos, mostra a hora do robô e chama `carregar_modelo.sh`).
   - [x] Escrever o script, a partir do passo "Rodar" de [visao.md](../../visao/visao.md) (09/12, commit `8fc220c`).
   - [x] robot1 (`192.168.68.59`): `./scripts/implantar_visao.sh robot1 ep30` rc 0 (09/12, relógio do robô = o do PC), `/robot1/oakd/nn/detections` a 10,00 Hz. `no_camera.py` por 40 s: `/robot1/visao/deteccoes` a 8,1 Hz. Sem `over-current`, 55 °C.
   - [x] robot2 (`192.168.68.60`): mesmo comando, rc 0; `detections` a 9,99 Hz; `no_camera.py` por 40 s: `/robot2/visao/deteccoes` a 7,1 Hz, mensagem com `classe`, `confianca`, `caixa`, `x`, `y`, `cor`, `fracao_cor`, `confere`. Sem `over-current`, 67 °C.
   - [x] robot3 (`192.168.68.57`): reimplantado em 09/12 (rc 0); `detections` a 10,00 Hz; `no_camera.py` por 40 s: `/robot3/visao/deteccoes` a 6,9 Hz. Sem `over-current`, 67 °C. Os três rodaram ao mesmo tempo, apontados para a mesma cena (cor pedida: preta), com `depthai_ros_driver` 2.11.2. **Ainda falta:** `/missao/observacao` com o coordenador no ar e o robô em movimento (D7).
   - [x] Voltar ao driver de fábrica com `... robot3 original` (09/12, rc 0). Os três robôs continuam com o `ep30` carregado para os testes de D3 e D4; restaurar com `original` ao final.
   - [x] Tabela de IPs numa fonte só, `scripts/robos.sh`, lida por `lab.sh` e `implantar_visao.sh` (09/12): robot1 `.59`, robot2 `.60`, robot3 `.57`, confirmados pelo `ROBOT_NAMESPACE` de cada um.
   - [x] **`scripts/camera.sh` só funcionava com o driver de fábrica (09/12).** Resolvido em 10/12 removendo o `camera.sh` e o `fotos.py`: há um jeito só de fotografar, o `no_camera.py` com `-p fotos:=...` (uma foto por aviso, com a caixa, a confiança e a posição no mapa, com o modelo carregado), e a câmera se vê no RViz com o `visao/ver_deteccoes.py`.
   - [x] Relógio do **notebook do Roberto** corrigido por ele (09/12); era 3 min atrasado. Conferido contra o cabeçalho `Date` de um servidor web.
11. [ ] **D11. Por que a visão não confirmou nada em 10/12** (prioridade 1; [registro](../registros/2026-12-10-rodadas-reais/README.md)). Cinco rodadas com robot1 e robot2: o robot2 localizou os objetos, o robot1 nunca viu os mesmos. A última (22:31, com o filtro de borda ligado) não teve nenhum achado, e o log não dizia por quê.
    - [x] `no_camera.py` registra o destino de cada detecção (confiança, sem posição, alcance, cor, borda, candidata, observação); o `rodada.sh` traz o log para `logs/visao-robotN-<data>.log` (10/12, `1b48d37`, `4003a0c`; testado só na bancada, `visao/test_no_camera.py`).
    - [x] Filtro de borda desligado por padrão (`-p borda:=3` liga).
    - [ ] **Medição parada, sem rodada:** `implantar_visao.sh` nos dois robôs e cada objeto a 0,5, 1, 1,5, 2 e 2,5 m, no centro e no canto; piso tátil e móvel branco (falsos do cubo do robot2). Ler `no_camera.log`. Roteiro no registro.
    - [x] Filtro de borda: decidido em 11/12 (fica desligado). Medido, ele descartaria urso cortado ao meio detectado certo (1,47 m, conf. até 0,73). Hipótese melhor para o falso do cubo (piso tátil): limite de largura física (cubo ≤ ~0,09 m; falso ~0,12 m, real ~0,05 m). **Implementado em 11/12** (`no_camera.py`, `-p largura_cubo:=0.10`, 0 desliga; testes em `visao/test_no_camera.py`): falta validar nos robôs, com cubo real e passando pelo piso tátil.
    - [x] `horizonte` do robot1 conferido com trena em 11/12 (urso e garrafa de 1 a 2,5 m): erro constante de ~0,1 m, dentro de ±0,3 m; 313 serve ([registro](../registros/2026-12-10-rodadas-reais/README.md#medição-parada-do-robot1-1112-fora-da-doca-sem-localização-horizonte-313-filtro-de-borda-desligado)). Cubo: não detectado a 2,5 m (alcance prático ~2,0 m).
    - [ ] Câmera cai em todo acoplamento (`Segmentation fault` no `container.log`); suspeita de `power_saver: True` do TurtleBot 4. Contorno: `implantar_visao.sh` antes de cada rodada. Confirmar a causa e decidir desligar o `power_saver`.
10. [ ] **D10. Qualquer objeto pode ter qualquer cor** ❓ decidir (análise do trio, 10/12). Exemplo: o cubo mágico não tem uma cor só.
    - **Antes:** só a garrafa tinha cor (`cor_garrafa`); bola, cubo e urso eram aceitos pela classe, de qualquer cor.
    - [x] **Decidido (Roberto, 10/12):** garrafa, bola e urso, com filtro rígido; cubo sem cor. Qualquer objeto também pode ser pedido sem cor.
    - [x] **Implementado (10/12, revisão estática + testes):** `ciclo._atualizar_cores` guarda uma cor por objeto citado no pedido; objeto citado sem cor limpa a cor anterior (antes a garrafa herdava a do pedido anterior), objeto não citado mantém. `/missao/estado` publica `cores`; `no_camera.py` confere a cor do objeto de cada detecção (garrafa mantém `skateboard` e transparente; transparente em bola/urso não filtra). Ciano entrou em `CORES` (não calibrado). 165 testes passam no contêiner. **Não verificado no robô:** a fração de cor de bola e urso na OAK-D, a caixa inteira pode dar menos de 0,3 no urso.
    - [x] **Pares objeto-cor sem separador (10/12, testes):** `detectores.cores_no_pedido` dá a cada objeto a primeira cor depois dele e antes do próximo objeto citado (o cubo conta como fronteira), com ou sem vírgula: "bola azul urso vermelho". Só `. ; ! ?` cortam a frase. Limites: cor antes do objeto não é lida; objeto fora do catálogo ("mochila") não é fronteira. Frase livre mais complexa fica para a LLM.
    - [ ] Medir bola e urso reais por cor na OAK-D (ligado ao D6); branco só pega V ≥ 230, cinza e prata seguem sem faixa.

12. [ ] **D12. Visão no PC como opção** (`--visao pc|robo`, [ADR-001](../decisoes/ADR-001-visao-no-pc.md)): o PC assina a imagem comprimida do driver de fábrica e roda o YOLO11n + HSV. Tira da subida o `implantar_visao.sh` e o container da câmera que cai a cada acoplamento. Falta medir a banda com 3 robôs e comparar a detecção parada com o D11. **14/12: código pronto, conferido só sem robô** (`visao/no_pc.py`, regras comuns em `visao/comum.py`; `rodada.sh`/`painel.sh --visao pc`; YOLO a 640 px em ~37 ms na CPU do PC). Sem teste com robô: o PC estava na rede 192.168.7.x e os robôs na 192.168.68.x. O padrão segue `robo` até a medida M1. O seletor na página (PA8) foi feito em 14/12, sem robô (`painel/web/index.html`, `painel/test_rodada.py`); falta conferir com robô.

13. [x] **D13. Garrafa `skateboard` sem cor pedida** (16/12, [registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md), resultado 2). **⚠️ A revisar** (ver a seção ⚠️ no topo).
    - [x] Decisão do operador (16/12): a garrafa de tinta gasta (`skateboard` 0,76) deveria valer. Antes (Roberto, 09/12): sem cor pedida, só `bottle`.
    - [x] Código (16/12, sem robô): `visao/comum.py`, `SKATEBOARD_SEM_COR = 0.50`; abaixo disso, o log diz "sem cor pedida: skateboard abaixo de 0.5". Teste `visao/test_no_pc.py::test_skateboard_sem_cor_pedida_vale_como_garrafa_so_com_confianca_alta`.
    - [ ] Medir falsos positivos de `skateboard` na prévia de 250 px (visão no PC), sem garrafa na cena.
    - [ ] Com garrafa difícil de novo: conferir que vira observação. A garrafa fácil do teste com o Victor não prova a regra.
   - [ ] **Revisar a decisão sobre a profundidade da câmera (pedido em 17/12, para análise futura).** Contexto do operador: o plano antigo subia um driver/container de câmera nosso em cada robô (`implantar_visao.sh`, que caía a cada acoplamento; trocado pela visão no PC, D12). O driver de fábrica (`depthai_ros_driver`) já tem profundidade, mas vem desligada (pipeline `RGB`; precisa de `RGBD`). Analisar o que já está registrado (`docs/estudo_task_real.md`, `rede-e-docas-da-frota.md`, registros de 10/12 e 11/12), informar a equipe e testar se ligar a profundidade do driver de fábrica ajuda (distância medida em vez do horizonte) e se dá para ligar sem custo alto. Confirmar se vamos usá-la, se os testes de 17/12 estão certos (o `robot3` sem corte em 5 min e a correção `1/d_real = 1/d_medida + 0,10`, medidos com a altura da câmera ainda vinda da odometria? Conferir: a profundidade não depende do TF, mas a posição no mapa sim) e se é preciso mesmo ~80 s por robô para carregar o driver com profundidade a cada subida (medido uma vez, no nosso container: `carregar_modelo.sh`, 17:55:23 a 17:56:43; não foi testado carregar só os parâmetros no container de fábrica nem em paralelo). Dados em [rede e docas](../laboratorio/rede-e-docas-da-frota.md). **18/12:** pesquisa nas fontes oficiais e testes obrigatórios em [driver de fábrica da OAK-D](../referencias/driver-oakd-de-fabrica.md).

## E. Agentes, LLM e coordenação

1. [x] **E1. Catálogo da prova no `lab.yaml`** (garrafa, bola, cubo, urso; commit `7dec108`).
2. [x] **E2. Setores com nomes reais para a LLM** (conferido em 10/12): o `lab-pontos.yaml` leva o nome e a descrição de cada setor, e o orquestrador os passa à LLM. Se o trio renomear os setores (C2), regerar os pontos e refazer o `lab-lugares.yaml`.
3. [ ] **E3. Volta por prazo: obrigatória** (decidido em 09/12). Os três robôs têm de estar nas docas até 600 s, tenham ou não terminado a busca. Isso desfaz a decisão de 02/12 (`logica.cabe` sempre verdadeiro; `ciclo._sem_pontos` para o robô no lugar).
   - [x] Decidir.
   - [x] Medir no avaliador (09/12, `hipoteses.py` com `PRAZO=1`): a regra antiga (ida + giro + volta + fila das docas + margem cabem no restante) deixa os três docados a tempo.
   - [x] Margem: 30 s. Com 60 s sobra tempo; com 0 s, a doca falha em até 8 de 30 cenários ([estudo, seção 8](../registros/2026-12-09-ronda-e-visao/README.md#8-volta-obrigatória-até-600-s-0912-noite)).
   - [x] Religar no código (09/12, `f72ec92`): `cabe` e `precisa_voltar`; o prazo vale até sobre ordem do operador.
   - [x] Gazebo (09/12): volta real 0,4–0,5 da estimativa; acoplar 11–16 s contra 40 s na conta. Proposta: `acoplar: 20`, `margem: 30` ([registro](../registros/2026-12-09-gazebo-lab/README.md)).

   - [x] Teste em `missao/test_logica.py::test_prazo_barra_o_ponto_que_nao_cabe_e_manda_voltar`: tarefa que não cabe é recusada e `precisa_voltar` vale perto do prazo (já existia desde `f72ec92`, 09/12; conferido em 16/12). "Sem tarefa, volta" está em `test_ordem.py` (`test_todos_concluidos_voltam_mas_pare_segura_na_volta`).
4. [x] **E4. Latência da LLM no PC do laboratório.** Medida em 10/12 (GPU Arc, Vulkan): 8,0 s por decisão (mediana), leitura 259 tokens/s, geração 10,5 tokens/s, que é o gargalo. [Registro](../registros/2026-12-10-latencia-llm/README.md).
5. [ ] **E5. Baixar a latência** ([sugestões do Roberto](../roberto_sugestoes.md)). **Na `main` desde 10/12** (merge da branch `teste_latencia_llms`): 8,0 → 5,0 s por decisão (mediana) e 1ª decisão a frio 8,4 → 3,6 s, com a mesma qualidade ([registro](../registros/2026-12-10-latencia-llm/README.md)). Não troca o modelo: a LLM escreve menos e lê menos.
   - [x] Medir os tokens de cada campo do `ESTADO` (`missao/medir_llm.py tokens`): SISTEMA 800, MISSAO 295, ESTADO ~360 no início e ~460 no meio da missão.
   - [x] Resposta em JSON compacto (48 → 22 tokens), aquecimento do cache antes do início, `confirmar` só quando outro robô pode confirmar, no máximo uma ação por robô e a MISSAO na mensagem de sistema.
   - [x] Campos estáveis antes dos voláteis e `--cache-reuse`: **sem efeito** com o Qwen3.5 (modelo híbrido, o cache só vale até o início da mensagem do usuário). Revertidos.
   - [x] `-ub 1024`: sem ganho (259 tokens/s, igual ao 512).
   - [ ] Ensaio real com a `main` atual: a 1ª decisão deve ficar bem abaixo dos 25 s do ensaio 2 e sem recusas de `confirmar`.
   - [ ] Repetir o avaliador com mais cenários (`--cenarios 8`) e com o `maze.yaml`.
   - [ ] Conferir as respostas ao operador (`falar.sh`) com a resposta compacta.
   - [ ] Testar o Qwen3.5-2B com os mesmos critérios (pedidos ≥ 9/10, objetos e recusas iguais): a geração é o gargalo, e um modelo menor gera mais rápido.
   - [ ] Cortar campos do `ESTADO`, um de cada vez, conferindo no avaliador.
6. [ ] **E6. Agente por robô como processo próprio** ❓ decidir. Hoje é um objeto dentro do coordenador, e só o vigia é processo separado (limite do requisito 3).
7. [ ] **E7. Tolerância da confirmação** ❓ perguntar ao professor. Hoje 0,5 m, provisória. **Decidido pelo trio (10/12): opção (b), com teto de 1,5 m.**
   - **Análise do trio (10/12):** dá para aumentar, porque os testes de 09/12 mostram o robô reconhecendo o objeto com confiança a 2,5 m. **Proposta:** cada identificação leva o erro da sua projeção, e a confirmação usa esses erros em vez de um valor fixo.
   - **Erros medidos no robot2 (D4, 09/12, horizonte 270):** −8 a −14 cm a 1,5 m; +5 a +14 cm a 2,0 m; +3 a +5 cm a 2,5 m; ~+0,3 m a 3,5 m, onde 5 px de erro na base da caixa já pesam. O erro cresce com a distância porque a projeção no chão depende da linha da base da caixa.
   - **O que pesa contra os 0,5 m:** os relatos de **dois robôs** se somam. Dois erros de 0,25 m em sentidos opostos já dão 0,5 m. Some-se o erro de localização (AMCL) de cada robô, que não foi medido com o robô andando.
   - [x] **Regra decidida (10/12): opção (b).** Tolerância do par = `min(e(dA) + e(dB) + folga_AMCL, 1,5 m)`, onde `e(d)` é o erro estimado da projeção na distância `d` do robô ao objeto. Os 1,5 m são um teto fixo: nenhum par confirma com os pontos mais distantes que isso, qualquer que seja a soma dos erros. O teto protege contra um `e(d)` mal estimado ou uma distância absurda; com os erros medidos (até ~0,3 m a 3,5 m) a soma fica em ~0,3–0,8 m, abaixo do teto. A opção (a), valor fixo, foi descartada: afrouxaria os relatos bons sem justificativa medida.
   - [x] **Avaliada (10/12):** a fusão errada só ocorre entre objetos de mesmo nome, e o catálogo tem um de cada, então 1,5 m não funde objetos distintos. Pendente: a folga do AMCL (palpite de 0,10 m por robô) e o `e(d)` (envelope, não curva ajustada a quatro medidas).
   - [x] **Implementado (10/12):** `no_camera.py`, `percepcao_camera.py` e `percepcao_simulada.py` publicam `distancia` em `/missao/observacao` (opcional; sem ela vale o alcance); `logica.tolerancia_do_par` calcula `min(e(dA) + e(dB) + 2·folga_amcl, teto)` com `e(d) = 0,10 + 0,02·d²`; `confirmacao.tolerancia` do `lab.yaml` e do `maze.yaml` é o teto (1,5), com `erro_base`, `erro_por_m2` e `folga_amcl` ao lado. Os eventos `divergente` e `concluido` registram a `tolerancia` usada.
   - [x] `avistar` ficou com um valor fixo de 0,5 m (`MUDOU_DE_LUGAR`), pois não há par.
   - [x] Testes em `test_logica.py`: o mesmo par de pontos confirma com relatos a 3,5 m e diverge a 1,5 m; o teto vale; sem distância, comportamento antigo. **Execução verificada (10/12):** `pytest missao` no contêiner `isac-tb4:humble`, 163 passaram. Os três publicadores só passaram por `py_compile` (revisão estática): falta rodar com a câmera.
   - [ ] Medir o AMCL com o robô andando e conferir a `folga_amcl`; conferir `e(d)` com mais distâncias.
   - [ ] Ainda levar ao professor (H7) como informação, não mais como dúvida de regra.
8. [ ] **E8. Vigia (`vigia.py`) em cada robô real.**
   - [ ] Rodar no robô e derrubar o coordenador de propósito.
   - [x] Rever os 15 s de silêncio antes de assumir (10/12): agora são **duas checagens de 15 s** (30 s) antes de voltar à doca; com o prazo encostando, age já na primeira (`missao/vigia.py`, `CHECAGENS = 2`). Testes em `test_vigia.py`.
   - [x] Vigia de cada robô real rodando nos ensaios 1, 2 e 1.5, no PC (sobe pelo `rodada.sh`), sem precisar assumir.
9. [x] **E9. Ordens do operador com os lugares do laboratório** (10/12): `missao/config/lab-lugares.yaml`, um lugar por setor, com o mesmo nome; a pose é o ponto de busca mais perto do centro do setor. Conferido no contêiner: os 6 passam na validação que o coordenador faz ao iniciar (área livre, folga, alcançável das docas); "robot2, vá até a junção", "robot1, vá para a sala leste", "dois robôs vão ao corredor meio" e a pista "a bola está no corredor perto" são reconhecidos.
   - [x] **Limite resolvido (14/12 e 16/12):** os apelidos de `lab-lugares.yaml` cobrem "fundo do corredor", "fim do corredor", "lab oeste" e, desde 16/12, "meio do corredor" (teste em `test_comandos.py`). Outras variações ainda dependem da LLM; os nomes finais seguem com o trio (C2).
   - [ ] Testar uma ordem dessas com um robô real.
10. [ ] **E10. Pendências da simulação que ainda valem**:
    - [ ] relato alternativo de um objeto já `localizado`;
    - [ ] robô encostando em objeto baixo (o cone de 03/12): conferir se o lidar e o costmap o veem;
    - [ ] modelo de LLM maior (o 4B erra ~1,5 ação por cenário, barrada pelo código).
11. [ ] **E11. `scripts/falar.sh` não serve no laboratório** (09/12). Ele confere o container `isac-sim` e sai com "Simulação fora do ar"; no laboratório o container é o `isac-lab`, então o operador não consegue falar com o coordenador por ele.
    - [x] Decidido e feito (10/12): `falar.sh`, `rodada.sh` e `estado.sh` usam o container que estiver no ar, o `isac-lab` primeiro.
    - [ ] Testar com o coordenador no laboratório (precisa de uma rodada real; depende de B1 e A6).

13. [ ] **E13. Rodadas reais com 2 robôs, 10/12** ([registro](../registros/2026-12-10-rodadas-reais/README.md)): nenhuma terminou com objeto concluído. Corrigido na `main`: nova volta sem pontos, `falar.sh` espera 30 s, no máximo 3 falhas de confirmação por robô e objeto, `rodada.sh` confere os quadros da câmera, saída e acoplamento pelo `dock_status`, esquema da LLM sem `enum` vazio, espera de 45 s pelas ações.
    - [x] Saída e acoplamento lentos (até 153 s e 143 s; normal 11 s e 24 s): o `dock_status` conclui sem a resposta da ação; prazos de reserva 40 s e 90 s (`2e986c2`, só testes de unidade).
    - [ ] Ver em rodada real os eventos `desacoplar_sem_resposta` e `acoplar_sem_resposta` com `por: dock_status`.
    - [ ] Varredura de ±35° no ponto de confirmação (`cc06283`): nunca exercitada.
    - [ ] Fila de saída: com docas vizinhas, só um robô desacopla por vez; medir se isso atrasa o 2º robô além do necessário.
    - [ ] Repetir a rodada de 2 robôs, sala e corredor, só depois do D11. Critério: ao menos um objeto concluído por confirmação cruzada.
12. [ ] **E12. Ensaio 1.5: um robô acha dois objetos e volta sozinho** (decidido em 10/12; [roteiro](../laboratorio/ensaio-1-5/README.md)). `robot1`, com visão e LLM, só na `sala_leste` e sem os pontos 3 e 5 (objeto novo do laboratório ali). Pedido: cubo mágico e bola de vôlei; garrafa e urso ficam na sala e não podem contar como achados. Configuração própria, `missao/config/ensaio-1-5.yaml`, com a seção `ensaio`, que só existe nela:
    - `sem_confirmacao`: o achado do único robô já conclui o objeto, e a LLM recebe o aviso `SOZINHO` de que está com um robô só. Com os dois concluídos, o robô volta à doca pela regra que já existia.
    - `pontos_fora`: tira pontos de uma área da busca.
    - **O desafio não muda:** sem a seção `ensaio`, tudo fica como antes (testes em `test_config.py`, `test_logica.py`, `test_orquestrador.py` e `test_ciclo.py`). 170 testes passam no container; a falha antiga de `test_percepcao.py` é de módulo ausente.
    - `repetir_pontos`: visitou todos e falta objeto pedido, os pontos voltam à busca (evento `nova_volta`), até achar ou o prazo mandar voltar. No desafio continua como antes: sem pontos, o robô para e espera.
    - Fotos: o `no_camera.py` com `fotos` já grava uma por aviso, de qualquer objeto reconhecido (pedido ou não), sem mudar a lógica. O roteiro diz como guardar a primeira de cada objeto no registro.
    - [x] Rodado em 10/12, às 16:05, com o robot1 ([registro](../registros/2026-12-10-ensaio-1-5/README.md)): `FIM valido=True`, bola aos 103 s, cubo aos 186 s, garrafa só `avistado` e acoplado aos 228 s. Nunca foi aos pontos 3 e 5 e fez uma `nova_volta`. O urso não foi reconhecido.
    - [ ] **Saída da doca em 90 s** (o `Undock` só respondeu aos 90,6 s; robot2: 6,8 s). Por isso a volta saiu por **prazo** aos 182 s, e o cubo apareceu já voltando. A volta por "todos concluídos" ainda não foi vista no robô. Repetir e observar se o robô fica parado na doca.
    - [ ] Conferir com o operador a posição da bola: (-20,22; -5,91) cai fora da sala no mapa.
    - [ ] `sim/localizacao-camera-lab.rviz` tem o tópico da câmera do robot2 fixo. Para outro robô, hoje é preciso uma cópia com o tópico trocado.

14. [ ] **E14. Remover um objeto da busca** (apresentação de 11/12; **feito em 14/12, conferido só nos testes**, falta numa rodada; **15/12:** variações como "deixa o cubo pra lá" e "desencana do cubo" agora passam pela LLM, 13/13 fim a fim): "esqueca o urso e encontre so a garrafa" virou pedido de **adicionar**. "Parem de procurar o urso" hoje para **todos** os robôs (conferido no interpretador em 14/12).
15. [ ] **E15. Recusar objeto fora do catálogo** (11/12; **feito em 14/12, conferido só nos testes**): "busque o cachorrinho" foi aceito pela LLM ("o robô 3 busca o cachorrinho"). A recusa deve vir do código, citando o catálogo.
16. [ ] **E16. Resposta ao operador fiel ao que foi feito** (11/12; **feito em 14/12, conferido só nos testes**: resposta montada das ações, "Não fiz:" quando todas são recusadas, e apelidos de lugar como "lab oeste" em `lab-lugares.yaml`): "mande os robos para o lab oeste" teve as 3 ações recusadas, e a resposta disse que iam. "Lab oeste" virou corredor fundo, e não sala oeste.
17. [ ] **E17. LLM menor** ❓ decidir com medida ([ADR-002](../decisoes/ADR-002-comandos-codigo-antes-da-llm.md)): o grupo adversário usou um modelo de ~1,5B e foi melhor. Ampliar o banco do `testar_llm.py` com as frases do Victor e medir o 4B, o Qwen3.5-2B e o Qwen2.5-1.5B. **Medido em 14/12** ([registro](../registros/2026-12-14-comandos-llm/README.md)): nenhum chega a 95 %; ficam o código-primeiro e o 4B. O 2B empata com o 4B no código-primeiro (88,9 %), mas falta medir o orquestrador com ele. Falta também um 2º banco escrito pelo trio. **Troca pelo 2B medida (14/12, LL14): reprovada.** Com a visão no PC, o YOLO e a LLM dividem a CPU. O YOLO manteve 15 quadros/s com os dois modelos, mas o 2B recusou 3,4 ações por decisão (o 4B, 0,8). Fica o 4B ([registro](../registros/2026-12-14-comandos-llm/README.md)).
18. [ ] **E18. Classificador da LLM ligado ao ciclo** (ADR-002, item 1; 15/12, [registro](../registros/2026-12-15-comandos-fim-a-fim/README.md)): frase que as regras não entendem é classificada pela LLM e executada pelo código; `outro` e falha seguem ao orquestrador.
    - [x] Ligar `classificar_comando` ao `Ciclo.comando`, numa thread (15/12).
    - [x] Conferências do código: lugar com apoio na frase, parar → doca, "só X", negação (15/12).
    - [x] Medir fim a fim no notebook: 59,8 % → 96,6 %; controle 11 → 21 de 22; máx. 3,2 s (15/12).
    - [x] **Tempo medido em 16/12 no PC do laboratório** (`missao/medir_comandos.py`, 87 frases, LLM no ar; acerto 84/87 = 96,6 % nas duas condições). Só as 39 a 41 frases que foram à LLM (as outras 46 o código responde em 0 s): **sem carga** mediana 2,81 s, p90 3,64 s, máx 3,98 s, 18 de 41 acima de 3 s; **com o YOLO a 15 quadros/s** (`fase1_ep30`, 250 px, `imgsz` 640, igual ao LL14) mediana 3,26 s, p90 4,13 s, máx 4,40 s, 34 de 39 acima de 3 s. **O limite de 3 s não se cumpre nem sem carga.** Falta o Nav2 de robôs no ar.
    - [x] **⚠️⚠️ PRECISA SER REVISADO. Decidido em 16/12 (Roberto): aceita até 4,5 s por enquanto** (ver a seção ⚠️ no topo). O limite de 3 s do LL11 não é cumprido. Rever depois da primeira rodada real, medindo com o Nav2 de 3 robôs no ar.
    - **Encurtar o prompt não ajuda (diagnóstico de 16/12, sem carga):** os ~712 tokens do prompt de sistema ficam no cache do servidor; cada chamada lê só ~19 tokens novos (0,8 s) e gera 14 a 22 tokens (1,4 a 2,2 s, ~10 tokens/s). Menos prompt não muda isso. O que cortaria tempo é gerar menos tokens (nomes de campo e de lugar menores), ganho de ~1 s, a custo de refazer o esquema e o acerto.
    - [ ] **Risco real, achado no diagnóstico: o cache do classificador se perde.** O servidor tem 2 slots (`-np 2`). Com 2 prompts de sistema **diferentes** entre duas chamadas do classificador (o orquestrador e o `interpretar_pedido` do pedido do painel), a próxima frase relê o prompt todo: **6,7 s** (medido, `cache_n=0`). Só o orquestrador é aquecido (`ciclo.py:937`). Proposta: aquecer também o classificador depois do pedido e do aquecimento do orquestrador. Pequeno; falta a sua decisão.
    - [ ] Comandos com robôs confirmando, voltando ou parados, e dois comandos seguidos.
    - [ ] Uma rodada real com as frases do Victor.
19. [x] **E19. Frase não entendida fica sem resposta fora da `estrategia: llm`** (**feito em 16/12, sem robô:** opção B, a resposta "Não entendi. Tente, por exemplo: …"; teste `test_comandos.py::test_frase_nao_entendida_sem_llm_recebe_resposta`, que falha sem a mudança em `ciclo.py`. Ligar o classificador também na simulação (opção A) fica para se a demonstração for lá, H7) (achado no ensaio de 15/12, [registro](../registros/2026-12-15-ensaio-simulacao/README.md)).
    - **O que acontece:** com `corredor` (o `lab-sim.yaml`), `proxima`, `gulosa` ou `particao`, não há classificador nem orquestrador. Uma frase que as regras não reconhecem ("deixa o cubo pra lá") entra no registro como `comando` e nada mais: o operador fica sem resposta.
    - **Antes de 15/12 já era assim.** O laboratório real usa `estrategia: llm` (`lab.yaml`) e não é afetado.
    - [x] Decidido em 16/12 (Roberto): responder "Não entendi; …" com exemplos. Ligar o classificador sempre que a LLM estiver no ar ficou de fora: só se a demonstração final for na simulação.
    - **Para ensaiar o caminho do laboratório na simulação:** `rodada.sh … --config missao/config/lab-sim.yaml --estrategia llm`.
20. [x] **E20. Um Nav2 fora do ar apaga a busca de todos** (achado no ensaio de 15/12, [registro](../registros/2026-12-15-ensaio-simulacao/README.md); o código é anterior a 15/12).
    - **O que aconteceu:** o Nav2 do robot2 foi desativado e reiniciado pelo próprio `lifecycle_manager`, com a máquina sobrecarregada. Ele **rejeitou** cada meta, e o ciclo contou cada rejeição como falha do ponto (`logica.falhou_ponto`). Na 2ª falha, o ponto sai da busca **para todos os robôs**.
    - **Efeito:** em 4 s, 36 dos 37 pontos ficaram desistidos, com cobertura 0. O chat repetiu 7 vezes "robot2 não tem mais pontos por visitar".
    - **Por que importa no laboratório:** é o cenário do B6, com partes do robô caindo e o Nav2 recusando metas, e do `status 6` de 14/12.
    - [ ] Proposta, a validar antes de mudar: uma meta `rejeitada`, ou uma série de falhas seguidas do mesmo robô, aponta para o robô e não para o ponto. O robô vai para `falha` com o aviso de reiniciar o Nav2, como na chegada falsa (11/12), e o ponto volta livre para os outros.
    - **Medida de 15/12: o número de falhas seguidas não basta para separar robô doente de ponto ruim** ([`falhas_seguidas.py`](../registros/2026-12-15-ensaio-simulacao/falhas_seguidas.py), 36 rodadas na simulação e o ensaio 1.5 real).
      - **Robôs saudáveis também falham em série:** no laboratório simulado de 09/12, houve 4, 5, 5 e 7 falhas seguidas (`status 6`, pontos apertados). Um limite de 2 ou de 3 tiraria esses robôs da busca. O ensaio 1.5 real não teve nenhuma sequência.
      - **O que separa os dois casos é o tipo e a duração da falha:**
        - doente: 72 de 72 `rejeitada`, em 0,1 s cada;
        - saudáveis: 38 de 38 `status 6` (abortada depois de tentar), com mediana de 23,9 s, e só 4 abaixo de 2 s.
      - O doente de 14/12 (robô parado, `status 6`) não está neste notebook; o registro ficou no PC do laboratório.
      - **Regra a decidir:** uma falha aponta para o robô se for `rejeitada` ou se o robô quase não se mexeu durante a meta; com 2 seguidas desse tipo, o robô vai para `falha`. Uma falha depois de andar continua contando contra o ponto, como hoje.
    - [x] **Feito em 15/12, versão básica, sem robô** (decisão do Isac: na rodada com o Victor ninguém reinicia robô; o que morrer fica parado e os outros seguem).
      - **A regra:** uma meta de busca **recusada** não conta contra o ponto, que volta livre. Com 2 recusas seguidas (`ciclo.RECUSAS_FORA`), o robô vai para `falha`, e a conversa diz "robotN saiu da rodada: o Nav2 dele não aceita metas. Os outros robôs seguem a busca."
      - **Uma meta abortada,** em que o robô tentou e desistiu, segue como antes: conta contra o ponto.
      - **Conferido:**
        - `missao/test_falhas_nav2.py`: 4 testes. Os 2 do bug falham no código antigo, e os 2 do comportamento normal passam nos dois;
        - suíte inteira: 268 passam (falha só a antiga do `test_config`);
        - avaliador sem Gazebo, `lab.yaml`, 30 cenários: resultado idêntico antes e depois, 30/30 válidas em `gulosa` e `plano`.
    - [x] **Pendências da revisão, feitas em 15/12, sem robô** (pedido do Isac: cumprir as pendências do E20):
      - **Robô travado** (o robot1 de 14/12, metas abortadas sem sair do lugar): uma meta abortada depois de ≥ 10 s (`ciclo.PARADO_SEGUNDOS`) com o robô a menos de 0,3 m (`PARADO_METROS`) de onde começou também aponta para o robô. A desistência rápida (planejador sem caminho, ~0,1 s) continua sendo do ponto: nos registros ela aparece em robôs saudáveis, sempre isolada. A falha depois de andar também continua sendo do ponto. A conversa diz "robotN saiu da rodada: ele não sai do lugar."
      - **Fora da busca:** a mesma regra vale **ao confirmar** (o objeto volta a `localizado`, sem esse robô como verificador) e **ao cumprir uma ordem**. A volta à doca fica de fora de propósito: o `Dock` é da Create 3, outro serviço, que pode funcionar mesmo com o Nav2 morto.
      - **Série seguida:** qualquer chegada ou falha do destino zera a contagem (`FALHAS_DO_ROBO_FORA` = 2, renomeado de `RECUSAS_FORA`).
      - **Dados para ajustar depois:** cada evento `falha` de busca registra `andou` (m) e `segundos`, e cada falha atribuída ao robô gera `falha_do_robo`, com `acao`, `status` e `seguidas`.
      - **Aviso repetido:** "robotN não tem mais pontos por visitar" sai uma vez, e de novo só depois de o robô receber um ponto. No ensaio, cada rota nova do orquestrador para o robô parado repetia o aviso, 7 vezes.
      - **Robô em `falha` não volta à doca:** a rodada termina com `fim valido=false`. Registrado como limitação no [esqueleto do relatório](relatorio-final-esqueleto.md) e nos [requisitos](../sistema/requisitos-do-enunciado.md) (requisito 6).
      - **Conferido:**
        - `missao/test_falhas_nav2.py`: 11 testes. Contra a versão do E20 básico, 4 falham pelo comportamento que mudou (robô travado, confirmação, ordem, aviso único) e 2 de "comportamento mantido" falham só por lerem o contador novo;
        - suíte inteira: 275 passam (falha só a antiga do `test_config`);
        - avaliador `lab.yaml`, 30 cenários: idêntico.

        O avaliador **não simula falhas de navegação**: ele mostra só que as rodadas normais não mudaram.
    - [ ] **Ainda para revisar, com robô:**
      - **Os limites 10 s e 0,3 m** vêm do caso de 14/12 e da duração das falhas saudáveis, sem medida de quanto os robôs saudáveis andam antes de desistir: os registros antigos não têm a pose na falha. Os campos `andou` e `segundos` passam a medir isso. Rever com as próximas rodadas, com `falhas_seguidas.py` ou lendo os eventos.
      - **Pose congelada:** se o `amcl_pose` de um robô parar de chegar (o B6), ele parece parado e sai da rodada depois de 2 metas. Para nós é o certo, porque sem localização ele não serve, mas a mensagem diria "não sai do lugar".
      - **Volta à doca com o Nav2 morto:** o robô tenta o `Dock` de onde estiver. Conferir no robô real o que acontece.
21. [x] **E21. Meta repetida em laço com um só ponto restante** (mesmo ensaio; consequência do E20).
    - **O que aconteceu** (causa corrigida em 15/12; a 1ª versão falava em "a 1,7 m, dentro do alcance de visão", o que estava errado): o E20 deixou um só ponto, o 4, e o robot1 tinha acabado de chegar nele, ficando parado em cima (0,23 m). A partir de ~63 s, o robô recebia o ponto, chegava na hora, a `nova_volta` devolvia o ponto, e tudo recomeçava.
    - **Efeito:** 2.393 eventos `busca` para o mesmo ponto em 177 s de missão, quase uma meta nova do Nav2 a cada passo.
    - [x] **Feito em 15/12, sem robô:** a `nova_volta` não devolve um ponto com um robô a menos de 0,5 m (`logica.PASSAGEM`, o mesmo raio que marca um ponto como visto ao passar). Sem ponto para devolver, o robô fica `parado` esperando ordem, com um aviso só.
22. [x] **E22. O robô trava entre pés de cadeira que estão no mapa: o Nav2 não sai do lugar** (15/12, [registro](../registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md); rodadas 3 e 4 de 4, com o robot1). **Corrigido em 16/12 e verificado com o robô no mesmo dia** ([registro](../registros/2026-12-16-e22-e-rodadas-um-robo/README.md)).
    - **O que acontece:** na ida do ponto 2 ao ponto 0 da `sala_leste`, o robô para em (-23,89; -2,35) e (-24,01; -2,16). A falha seguinte, no ponto 1, é o mesmo travamento: o robô já estava preso (andou 0 e 0,04 m). O coordenador encerra com "Nav2: ele não sai do lugar", e a rodada fica **inválida, com o robô fora da doca**.
    - **Causa (16/12, pelos logs):** o mapa de 07/12 tem pés de cadeira em (-23,67; -2,3) e (-24,17; -2,2), com 0,5 m entre eles. O `nav2.yaml` do TurtleBot 4 põe o mapa (`static_layer`) também no costmap **local**. Na rodada 4, o centro do robô ficou a **0,17 m** de um pixel ocupado (raio do robô 0,175 m), e o laser via o mais próximo a 0,36 m. Então o DWB ("Trajectory Hits Obstacle" 357 vezes), o giro e a ré ("Collision Ahead" 12 e 11 vezes) recusaram tudo. Limpar o costmap não resolve, porque a camada volta do mapa. **A hipótese das docas vazias estava errada:** as docas ficam 2 m a leste.
    - [x] **Correção (16/12):** `missao/nav2_lab.launch.py` passa ao `nav2.launch.py` o `nav2.yaml` oficial com o costmap local sem o `static_layer`: só o laser e a inflação, como no `nav2_params.yaml` do `nav2_bringup`. O global continua com o mapa. Conferido sem robô: `plugins` do local e do global pelo `ros2 param get`.
    - [x] **Com o robô (16/12):** 4 passagens pela fresta com a localização certa (3 em metas manuais, 1 na rodada 3), nenhuma travou; a rodada 2 (válida, 35 metas) teve **0** "Trajectory Hits Obstacle" e **0** "Collision Ahead". A única tentativa sem caminho tinha pessoas no trecho: sem o mapa no local, "Collision Ahead" agora é obstáculo real. Critério aceito pelo operador.
    - **Descartado (16/12):** limpar o mapa (as cadeiras mudam de lugar e o problema volta), afastar os pontos (tapa um lugar só), mudar a inflação (não tira o obstáculo do mapa) e voltar à doca ao travar (preso assim, nem o giro nem a ré funcionam).
    - **Também feito em 15/12 (commitado em `f226ff0`; 231 testes passam no container em 16/12):** correção do TF em `missao/percepcao_camera.py` (quadros descartados por "extrapolation into the future"; a rodada 1 teve 0 observações, a 2 teve 16 e 3 de 3 objetos) e a config `missao/config/lab-sala-um-robo.yaml` (um robô, só a sala, sem confirmação).
    - [ ] **Conferir se é a mesma causa da saída da doca** (item 2 das maiores pendências, 15/12 14:20): a meta de 1,2 m à frente da doca foi abortada com "Trajectory Hits Obstacle", com o "costmap local com obstáculo colado ao robô". Pode ser o mapa no costmap local (a doca fica no mapa como parede). **Hipótese, não confirmada:** no robô, undock e meta de 1,2 m com o `nav2_lab.launch.py` novo.
    - [ ] **Efeito colateral a olhar:** sem o mapa no local, o robô só evita o que o laser vê (A5: a doca é invisível ao laser; vidro e objeto baixo também). O global ainda desvia do mapa. **Medido em 16/12:** o laser fica a ~19 cm do chão (TF `base_link → rplidar_link`, z = 0,193 m): o cubo e um robô cachorro deitado ficam abaixo dele. E um robô **mal localizado** não trava mais nas paredes do mapa: vai calmo ao lugar errado (rodada 1 de 16/12, com a doca fora do lugar).
    - [ ] Voltar à doca (ou avisar) antes de encerrar uma rodada inválida continua aberto: ligado ao E20 e ao E21 ([registro](../registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md), "O que melhorar", item 2).

## F. Ferramenta de visualização da task (mapa e chat)

Feita em 10/12 na branch `dashboard`, a pedido do usuário, antes dos testes reais completos: **[guia do painel](../guias/painel.md)**. Uma página no navegador (http://127.0.0.1:8090) com mapa, conversa, decisões, tabelas e as três câmeras; `./scripts/painel.sh <robôs>` sobe tudo e deixa a rodada esperando o pedido no chat. Referência visual: `physical_ai/image.png` (fora do repo).

1. [x] **F1. Escolher a tecnologia** (10/12, decisão do usuário): página web própria (`painel/`, só biblioteca padrão e `yaml`, sem rosbridge nem Foxglove). O Wi-Fi pesa igual nas opções; a página repassa o JPEG da câmera sem decodificar. LLM ou regras só na subida, sem troca ao vivo.
2. [x] **F2. Mapa** (10/12): robôs com nome, fase, direção e alvo; docas; porta; setores com cobertura; pontos buscados, por buscar e fora da busca; objetos e avistados. Os limites dos setores vêm de `Config.limites_setores()`, a mesma função do `desenhar_setores.py`.
3. [x] **F3. Objetos** (10/12): estado, quem achou, quem confirmou, "sem confirmação (um robô)" e os vistos fora do pedido.
4. [x] **F4. Painel** (10/12): tempo restante, concluídos sobre o total, coordenador, modelo da LLM e faixa de fim (válida ou não).
5. [x] **F5. Decisões** (10/12): gatilho, latência, **justificativa** (novo campo da LLM, commit `7102e1a`), ações e recusas, com filtro por robô e "só LLM".
   - [ ] Medir o custo da justificativa na latência com o avaliador (mesmos comandos de [latência da LLM](../registros/2026-12-10-latencia-llm/README.md)). Estimado em ~2 s por decisão no PC do lab; aceito pelo usuário, que pretende trocar por um Qwen menor (2B ou 1,7B).
6. [x] **F6. Chat** (10/12): o primeiro texto vira o pedido (rodada `--aguardar`); depois, as mesmas ordens e perguntas do `falar.sh`; botões Parar e Nova rodada.
7. [x] **F7. Rodar no PC do laboratório** sem o RViz: medido no notebook (10/12), painel ~1% de um núcleo, mais ~20% do Chrome, contra ~15% de 3 × `ver_deteccoes` + RViz ([registro](../registros/2026-12-10-painel-carga/README.md)). A suspeita "RViz trava o VS Code" não foi confirmada; a lentidão com dois RViz segue sem causa conhecida.
   - [ ] Repetir a medida no PC do laboratório, com Nav2 e LLM no ar.
8. [x] **F8. Câmeras na tela** (10/12, decisão do usuário): as três sempre ligadas, ~0,7 MB/s por robô no Wi-Fi. Não rodar o `ver_deteccoes.py` junto (duplicaria o JPEG no Wi-Fi).
9. [x] **F9. Guia de uso** (10/12): [painel.md](../guias/painel.md). Falta a captura para o vídeo (H2).
10. [ ] **F10. Conferir com os robôs**:
    - [ ] `./scripts/painel.sh robot2` (um robô), depois os três. Até aqui só revisão estática.
    - [ ] Tópicos reais das câmeras (`ros2 topic list | grep -e passthrough -e visao`) e caixas sobre a imagem.
    - [ ] Wi-Fi com as três câmeras ligadas (junto do B2).
11. [ ] **F11. `painel.sh` nunca sobe a rodada** (achado em 14/12; **corrigido em 14/12, conferido só sem robô**, falta com robô): o script passa `--sem-rodada --ambiente`, e o `painel.py:344` só lê a prontidão com `ambiente and not sem_rodada`. Nas 4 tentativas de 11/12, nenhuma chegou a `pronto` (`ssh` da visão sem timeout, "Nav2 caiu").
12. [ ] **F12. Painel só com o mapa e as poses, sem câmeras** (pedido de 14/12). **Feito em 14/12, sem robô:** `painel.sh` sobe com `--sem-cameras` (sem assinatura de imagem, sem cartão), e cada robô mostra a idade da pose, com aviso em movimento acima de 3 s. Falta: conferir com robô.
13. [ ] **F13. Histórico da conversa** (14/12; **feito em 15/12, sem robô**, [registro](../registros/2026-12-15-painel-conversa-e-subida/README.md)): a conversa não recomeça a cada rodada; mensagem não entregue fica com o motivo e volta à caixa; a resposta diz se o código ou a LLM entendeu; tudo em `logs/painel-conversa-*.jsonl`.
    - [x] `Conversa` em `painel/estado.py`, testes em `painel/test_conversa.py` (15/12).
    - [x] Ao vivo com ROS e coordenador falso: não entregue, entregue, duas rodadas (15/12).
    - [ ] Numa rodada real, com o Victor falando.
14. [ ] **F14. Nova subida pelo terminal** (14/12; **feito em 15/12, sem robô**): o painel segue o `logs/ambiente-*.jsonl` mais novo; subida pronta sobe a rodada com os aprovados se a missão não começou; missão em andamento não é mexida.
    - [x] `acompanhar_ambiente` e `decidir_rodada` em `painel/painel.py`, com testes (15/12).
    - [x] Ao vivo: subida com ❌ mostrada; subida pronta subindo a rodada (15/12).
    - [ ] Com robôs: um `subir.sh --lab` de novo depois de um ❌ do Nav2.

## G. Diagrama dos agentes, ferramentas e comunicação

O diagrama de 02/12 ([`arquitetura.png`](../sistema/arquitetura.png), fonte [`arquitetura.svg`](../sistema/arquitetura.svg)) mostra a simulação.

1. [ ] **G1. Visão dentro da OAK-D** de cada robô, no lugar da percepção no PC.
2. [ ] **G2. Onde roda cada processo**: PC, Raspberry Pi e câmera. B1 decidido (10/12): **no PC**, localização, Nav2, coordenador, LLM e os vigias (um processo por robô, subido pelo `rodada.sh`); **na Raspberry**, o bringup do TurtleBot 4 e o `no_camera.py`; **na OAK-D**, o YOLO. Rodar o vigia na Raspberry, para ele sobreviver à queda do PC, segue em aberto (E6, E8).
3. [ ] **G3. Ferramentas da LLM contra regras fixas**: planejador e ações permitidas de um lado; semáforo da porta, fila das docas e vigia do outro.
4. [ ] **G4. Comunicação**: tópicos, ações, Wi-Fi e Discovery Server.
5. [ ] **G5. Ferramenta de visualização e chat.** Depende de F1.
6. [ ] **G6. Atualizar o texto de [arquitetura.md](../sistema/arquitetura.md)** junto com o diagrama.

## H. Demonstração, registro e relatório

1. [ ] **H1. Rodada completa no laboratório**: docas → busca → confirmação → docas, em até 10 min. Depende de A a E.
   - [ ] Um robô só.
   - [ ] Três robôs.
2. [ ] **H2. Vídeo da demonstração**: laboratório e tela de supervisão lado a lado. Depende de H1 e F.
3. [ ] **H3. Escolher a rodada que vai como prova** e anotar o commit, o log e a configuração.
4. [ ] **H4. Registro (`.jsonl`) de cada rodada**: observações, decisões, objetos e tempos. Já existe na simulação; conferir no real.
5. [ ] **H5. Guia "rodar a missão no laboratório" do zero**, testado por outra pessoa do trio.
   - [x] Rascunho e scripts (10/12): [rodada no laboratório](../laboratorio/rodada-no-laboratorio.md), `missao/subir_lab.sh` (AMCL e Nav2 dos robôs no PC) e `missao/rodada.sh` (antigo `rodada_sim.sh`), que no `isac-lab` usa o `lab.yaml`, confere a visão dos robôs e aceita `--sem-visao` (objetos virtuais) e `--robos`. Conferido só sem robôs.
   - [ ] Primeira rodada real, na ordem dos ensaios do guia.
6. [ ] **H6. Relatório final**: resultados, intervenções do operador, falhas e limitações. Partir da [entrega 1](entrega-1-relatorio.md).
7. [ ] **H7. Perguntas ao professor** ❓: tolerância (E7), LLM aceita, demonstração no robô real ou na simulação, data formal.

## I. Infraestrutura e repositório

1. [x] **I1. Juntar `multi_agentes` na `main`** (09/12, merge `2580368`).
2. [x] **I2. Refazer a imagem Docker quando o Dockerfile mudar** (`./scripts/build.sh`). Conferido em 16/12: o Dockerfile mudou 3 vezes em 07/12 depois das 15:41 (teleop, `ros-humble-compressed-image-transport` e um comentário); o container tem o pacote, então a imagem local (`isac-tb4:humble`, 07/12) já o inclui e não precisa refazer. Refazer só quando o Dockerfile mudar de novo.
3. [x] **I3. Testes (`missao/test_*.py`) passando** depois das mudanças do laboratório. Conferido em 16/12 no container: `missao`, `painel` e `visao` juntos, 316 passam, 5 pulados.
4. [ ] **I4. Memória e CPU do PC numa rodada com os três robôs** ([PC do laboratório](../laboratorio/pc-do-laboratorio.md)).
5. [ ] **I5. Enxugar o código depois da entrega** ([plano](../sistema/arquitetura.md#tamanho-do-código)).
