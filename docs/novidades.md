# O que mudou recentemente

Leia esta página ao voltar ao projeto, ou peça a um agente "me atualize com o que foi alterado recentemente".
- **Ordem:** a mais nova primeiro. Cada entrada diz o que mudou, como foi conferido e onde está o detalhe.
- **Fontes:** o estado das tarefas está nas [pendências](entregas/entrega-final-pendencias.md); o histórico completo, em `git log`.
- **Ao terminar uma tarefa:** acrescente uma entrada aqui, no mesmo commit da documentação.

**Legenda de conferência:**
- **com robô:** visto nos robôs físicos;
- **simulação:** visto no Gazebo;
- **sem robô:** testes e execução sem hardware;
- **estática:** só leitura do código.

---

## 18/12/2026 (Isac, com Claude), com robô: rodada no mapa inteiro com a câmera nova

| O que mudou | Conferido | Onde |
|---|---|---|
| **Rodada robot1 + robot3** ("cubo, garrafa e urso"): válida, 520 s, cubo e garrafa concluídos, urso não; robot2 fora da rede. Quatro subidas até dois robôs aprovados (B6 no robot1; Nav2 do 2º robô a subir falhou por bond) | **com robô** | [registro](registros/2026-12-18-driver-camera-e-quadros/README.md) |
| **Profundidade emparelhada pelo carimbo** (`visao/no_pc.py`): a profundidade chega ~240 ms atrás da prévia e era descartada quase sempre; agora cada profundidade nova vai com a prévia mais próxima das 12 últimas (até 60 ms) | **com robô**, só a premissa (robot1 parado na doca: 108/109 a até 60 ms); o nó corrigido ainda não rodou | idem |
| **Confirmação no setor do objeto** (`missao/logica.py`): a garrafa encostada na parede deixava a visada falhar e o recuo de 1 m mandava o verificador para o outro lado da parede; agora só pontos do setor do objeto | **sem robô** (teste novo; mapa real: ponto passa de (−2,86; 0,04) na sala para (−2,59; −2,00) na junção) | idem |
| **Urso não visto:** câmera sem imagem nos ~14 s depois do undock (o ponto perto do urso ficou sem quadro) e o modelo não reconhece este urso de longe ou borrado (`person` 0,27–0,40). Sem correção | **sem robô** (quadros da rodada) | idem |

---

## 18/12/2026 (Isac, com Claude), com robô: lidar do robot3

| O que mudou | Conferido | Onde |
|---|---|---|
| **Lidar do robot3: motor normal parado; subtensão do Pi só antes do reinício.** A outra equipe suspeitou do motor (tensão medida por eles). `scan_time` 0,1221 s no robot3, 0,1220 no robot1, 0,1219 no robot2 (~8 Hz, normal no modo Sensitivity). O robot3 tinha `get_throttled = 0x50000` (subtensão e limitação de CPU desde o boot); depois do `reboot`, `0x0` em 5 partidas do motor, scan 15 s e OAK-D ligada. Não reproduzi a falha; falta testar com o robô andando e obter a medição da outra equipe. Nada mudou no código | **com robô** (robot3 + robot1 e robot2 de comparação, por ssh; robô parado, 45% de bateria) | [registro](registros/2026-12-18-lidar-robot3/README.md) |

---

## 18/12/2026 (Isac, com Claude), com robô: driver de fábrica da câmera

| O que mudou | Conferido | Onde |
|---|---|---|
| **O driver de fábrica liga a profundidade sozinho.** `param set camera.i_pipeline_type RGBD` + `stop_camera`/`start_camera`: profundidade em 28 a 30 s (o `carregar_modelo.sh` leva ~80 s), ~29 Hz, 0 `over-current`, 57 °C em 5 min; sobrevive ao dock; o reinício volta a `RGB`. A prévia de fábrica é 250×250, então o 640×360 de 17/12 não é do driver de fábrica. Falta a banda no PC | **com robô** (robot1: 4 testes; robot2: o teste 2), taxas medidas dentro do robô; nada mudou no código | [registro](registros/2026-12-18-driver-camera-e-quadros/README.md), [roteiro](laboratorio/roteiro-2026-12-18-driver-camera.md) |
| **Cubo identificável até ~2 m na prévia de 250 px; o driver nosso não é mais necessário.** Gabarito à vista: às 22:27 o cubo aparece em 1 quadro (borda, de quina, girando: 0,12); parado, 0,91–0,94; encolhido, mediana ≥ 0,80 até 2 m e 0,47 a 2,5 m. Comparação dos drivers: a fábrica dá a imagem; a profundidade (opcional, para não depender do horizonte) sai por `param set` em 30 s. `skateboard` ≥ 0,50 nunca 2 quadros seguidos (D13 segue aberto) | sem robô (YOLO no container sem rede, gabarito à vista) | mesmo registro |
| **Prévia 640 e profundidade barata pelo driver de fábrica, com trena (cubo novo).** A 2,5 m a prévia 250 dá cubo 0,39 (0/30 ≥ 0,50) e urso 0,49; a 640 a 10 Hz dá 0,74 e 0,88. Profundidade 640×360 a 5 Hz: 0,73 MB/s, ~35 % de CPU, mesma distância da cheia; calibrada no robot1 (`c` = 0,051), erra ≤ 3,5 cm; o chão, com horizonte 326 (era 316), ≤ 4 cm. O tamanho da prévia muda por `rgb.i_preview_width/height`, não por `i_preview_size` | **com robô** (robot1, trena "mais ou menos da câmera") | mesmo registro, teste A/B 2 |
| **Roteiro encurtado e corrigido:** um robô basta; `param dump` pede `--spin-time 5`; na doca a câmera fica desligada, mas os parâmetros respondem | com robô | roteiro |

---

## 18/12/2026 (Isac, com Claude), sem robô

| O que mudou | Conferido | Onde |
|---|---|---|
| **Pista repetida vale por robô.** Em 17/12 a vista nítida do cubo pelo robot3 caiu a 0,67 m de uma pista que o robot1 olhou atrás de uma cadeira, e o `PISTA_REPETIDA` (0,7 m) da frota a descartou sem evento | sem robô (teste falha sem a mudança); a causa vem da leitura do código, não do log | `missao/ciclo.py`, `c33d13b` |
| **"Vá para o teatro"** recebe "Não há lugar chamado "teatro". Lugares conhecidos: …", pelo código e na hora. **Classificador que estoura os 10 s** responde na hora ("A LLM não respondeu…"), sem o orquestrador (em 17/12 foram 31 s) | sem robô | `missao/ordem.py` (`lugar_inexistente`), `missao/ciclo.py`, `383f66e` |
| **Frases sem acento e sem vírgula:** as regras dão o mesmo resultado nas 87 frases do banco | sem robô (só as regras; a LLM não) | `missao/test_frases_simples.py` |
| **Driver de fábrica da câmera:** pesquisa nas fontes oficiais. Parâmetros `i_` mudam com `stop`/`start` da câmera, sem recarregar o driver; a doca só faz `stop`/`start` | estática; **testes obrigatórios com robô** no [roteiro](laboratorio/roteiro-2026-12-18-driver-camera.md) | [driver de fábrica da OAK-D](referencias/driver-oakd-de-fabrica.md) |
| Anotados para depois: limiar do cubo (só com medida de falsos positivos) e D13 | — | [pendências](entregas/entrega-final-pendencias.md) |

Testes no container `isac-tb4:humble`: `missao`, `visao` e `painel`, 314 passam (1 pulado).

## 16/12/2026, rede: os três robôs de volta ao `Robotica_Deco`

- **O que mudou:** `robot1` (trocado por ssh, prioridade do PixelLab de volta a −10), `robot3` (por um colega) e `robot2` estão no Deco. IPs em `scripts/robos.sh`: `.54`, `.60`, `.57`. Conferência: **com robô**, só ping e leitura do namespace por ssh (nada subido ainda).
- **Falta:** medir a latência do Deco com o `robot1` (primeiro ping: média 55 ms, esperado 3 a 5 ms) e rodar a conferência/subida com os robôs na rede nova. Detalhe: [rede e docas](laboratorio/rede-e-docas-da-frota.md).
- **17/12, primeira subida com os 3 (sem mover robô):** ping 4 a 9 ms (a latência do Deco voltou ao normal). Conferência dos 3 `ok` com o container `isac-lab` aberto por `ISAC_DESTACADO=1 ./scripts/lab.sh robot1 robot2 robot3` (sem o container, a conferência dá "sem resposta" nos 3: o `2>/dev/null` esconde o erro do `docker exec`). `subir.sh --lab ... --visao pc --config missao/config/lab-corredor.yaml`: **localização dos 3 não ficou active em 120 s**; robot1 e robot3 com "map_server was unable to be reached after 4.00s by bond / Aborting bringup" (3 Nav2 subindo juntos), robot2 com "Managed nodes are active" no log mas reprovado pelo script. Logo depois, `conferir_robos.sh`: robot1 e robot2 ok, **robot3 sem odom, dock_status e TF** (ping 4 ms, ssh ok, Discovery Server e nós do robô no ar). Logs: `logs/ambiente-20261217-113648.jsonl`, `logs/lab-robot*-nav2-20261217-143655.log`. Causa ainda não achada.
- **17/12, depois (sem mover robô):** reiniciar o `discovery.service` do **robot3** (ssh) devolveu `odom`, `dock_status` e TF. Com os 3 juntos e a descoberta pelo servidor de cada robô, o Nav2 não ativou (bond de 4 s estourou). **Com `ISAC_DESCOBERTA=pc` a localização dos 3 ativou em 11 s** (antes, mais de 120 s). Depois disso o **robot1** ficou sem `odom`, `dock_status` e TF (B6) e **reiniciar o `discovery.service` dele não resolveu**: o PC vê 51 tópicos `/robot1/*` (só os dos nós do PC) contra 70 dos outros; o `create3.txt` da coleta mostra o `create-platform` vivo (CPU 41 a 48 %). Ping 3,5 ms, ssh ok, `turtlebot4.service` ativo. Coleta: `logs/b6-20261217-115859-robot1/`.

---

## ⚠️ Precisa de revisão ou de teste com robô (atualizado em 16/12)

**⚠️⚠️ Duas decisões provisórias PRECISAM SER REVISADAS** (detalhe na [seção ⚠️ das pendências](entregas/entrega-final-pendencias.md), no topo):
- **E18, LLM lenta aceita:** o classificador leva mediana de 3,3 s, p90 de 4,1 s e 6,7 s quando o cache se perde. O limite de 3 s (LL11) foi afrouxado para 4,5 s sem medir com o Nav2 de 3 robôs no ar.
- **D13, garrafa `skateboard` sem cor vale a partir de 0,50:** o limiar foi medido em 09/12 com o modelo na câmera a 640 px, não na prévia de 250 px da visão no PC. No teste com o Victor a garrafa deve ser fácil (`bottle`), e uma garrafa fácil não prova esta regra.

O que foi feito sem robô e ainda pode estar errado na vida real. Ao conferir um item, risque-o aqui e anote nas pendências. **E22 conferido com o robô em 16/12 e tirado daqui** ([registro](registros/2026-12-16-e22-e-rodadas-um-robo/README.md)).

1. **E20, robô que sai da rodada** (`missao/ciclo.py`, commits `f9f4e7e` e `e2c6801`). Mudou como o coordenador reage a um Nav2 que morre: o robô sai, os pontos ficam para os outros.
   - Os limites de "travado" (≥ 10 s, < 0,3 m) e de 2 falhas seguidas **não foram medidos em robô saudável real**.
   - **Como revisar:** depois de cada rodada real, ler os eventos `falha` (campos `andou` e `segundos`) e `falha_do_robo` do `logs/missao-*.jsonl`. Um robô saudável que saiu da rodada indica limite errado.
   - **Detalhe:** [pendências, E20](entregas/entrega-final-pendencias.md), "ainda para revisar, com robô".
2. **Painel: conversa e nova subida** (F13, F14): conferidos ao vivo sem robô e numa rodada simulada. Falta com o `painel.sh` real.
3. **Não houve ensaio completo depois das correções E20 e E21.** O notebook não aguenta três robôs com a LLM no Gazebo. Um ensaio no PC do laboratório fecharia isso.
4. **Conferência com bateria e coleta do B6** (QD3, QD4; `conferir.py`, `ambiente_lab.sh`, 16/12). A espera extra de 3 s pela bateria é palpite: a taxa do `battery_state` não foi medida. **Como revisar:** numa subida real, ver se a linha `✅ conferir` traz o aviso de bateria sem motivo; numa queda do B6, abrir `logs/b6-*/` e ver se `robo.txt` e `create3.txt` vieram completos.
5. **Olhar a candidata** (C6, `af6df84`): cada objeto real visto custa 2 a 4 s de parada, e uma pista falsa até 8 s. **Como revisar:** numa rodada, contar os eventos `olhar_pista` e `pista_olhada` (`achado`) do `logs/missao-*.jsonl`; o cubo onde estava em 16/12 (perto de (-24,7; -3,25)) deve ser concluído.
6. **Subida (B9, `20e103e`) e docas no mapa (A5, `7c7316b`).** **Como revisar:** `python3 scripts/tempos_subida.py` depois da subida (passo nav2 perto de 5 a 20 s); o robô sai e volta à doca com o mapa novo.

## 16/12/2026 (Isac, com Claude)

| O que mudou | Conferido | Onde |
|---|---|---|
| **⚠️ D13, garrafa sem cor pedida:** `skateboard` a partir de 0,50 vale como garrafa (a garrafa de tinta gasta saiu como `skateboard` 0,76 e era recusada). **Provisório, a revisar:** limiar medido a 640 px, não na prévia de 250 px | sem robô (teste novo; 324 passam) | `visao/comum.py` (`SKATEBOARD_SEM_COR`) |
| **⚠️ E18 marcado como decisão provisória a revisar** (4,5 s aceitos, sem medir com 3 robôs) | — | [pendências](entregas/entrega-final-pendencias.md) |
| **C6, olhar a candidata:** um objeto visto num quadro só vira pista; o robô que busca vira para ela, olha 2 s parado e retoma o ponto (16/12: o cubo apareceu num quadro e o robô seguiu) | sem robô (6 testes novos; 323 passam) | `visao/comum.py`, `missao/ciclo.py` (`pista`, `_olhar`) |
| **B9, subida:** o passo nav2 esperava o `ros2 lifecycle get` porque o grep do log nunca casou (linha com cor); agora casa, e o aborto da localização é retomado na hora. A subida de 94 s de 16/12 teria ~5 s nesse passo | sem robô (função testada com os logs de 16/12) | `scripts/ambiente_lab.sh` |
| **A5:** parede curta em cada doca do `lab.yaml` no mapa da missão | sem robô (mapa regerado e conferido) | `missao/config/lab-edicoes.yaml`, `mapas/lab_final_editado.pgm` |
| **E22 verificado no laboratório:** 4 passagens limpas pela fresta onde o robot1 travava; 0 "Trajectory Hits Obstacle" numa rodada válida de 467 s | **com robô** (robot1) | [registro de 16/12](registros/2026-12-16-e22-e-rodadas-um-robo/README.md) |
| **Rodadas reais de 16/12:** urso achado (36 e 45 s); garrafa de tinta gasta vista como `skateboard` 0,76 e recusada, porque sem cor no pedido só `bottle` vale (novo D13: o operador quer que valha); cubo visto em 1 quadro só a 1,6 m, sem chegar aos 3 seguidos (C6) | **com robô** | [registro](registros/2026-12-16-e22-e-rodadas-um-robo/README.md) |
| **Lições:** a doca da config tem de ser a real (senão o AMCL espelha); respostas de serviço e de ação se perdem para processos novos do PC (testes de metas num nó só); o passo "nav2" da subida leva ~90 s, mas o Nav2 ativa em ~4 s (novo B9); o laser fica a ~19 cm do chão | **com robô** | [registro](registros/2026-12-16-e22-e-rodadas-um-robo/README.md) |
| **E22: causa achada e corrigida.** O robô travava entre pés de cadeira **que estão no mapa de 07/12**: o `nav2.yaml` do TurtleBot 4 põe o mapa também no costmap local, e o centro do robô ficou a 0,17 m de um pixel ocupado (raio 0,175 m). A hipótese das docas vazias estava errada. `missao/nav2_lab.launch.py` agora tira o `static_layer` do local; o global segue com o mapa | sem robô (`plugins` pelo `ros2 param get`); **falta com robô** | [pendências, E22](entregas/entrega-final-pendencias.md), [registro](registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md) |
| Pendências reorganizadas: E22 saiu do bloco F para o E, e há uma seção "O que falta de mais próximo" | — | [pendências](entregas/entrega-final-pendencias.md) |
| **Conferência com bateria (QD3):** abaixo de 30 % o robô é reprovado (`bateria_18%`); se a bateria não chegar, só avisa. Espera até 3 s extras por ela | sem robô (testes + publicador falso: baixa, ausente, boa) | `missao/conferir.py` |
| **Coleta do B6 (QD4):** quando falta `odom` ou `dock_status`, a conferência salva `logs/b6-<data>-<robô>/` (`robo.txt`, `create3.txt`) antes de qualquer reinício; falha da coleta vai ao `.jsonl` (`coleta_b6`) | sem robô (função testada com `ssh` simulado e com IP inalcançável) | `scripts/ambiente_lab.sh` |
| **QD5:** `missao/test_sem_reinicio.py` falha se um script passar a reiniciar o robô (`restart-app`, `systemctl restart`, `reboot`) | sem robô | [DESIGN](../specs/correcao-pos-apresentacao/DESIGN.md) |
| **E19:** frase não entendida sem classificador nem orquestrador (`corredor`, `proxima`, `gulosa`, `particao`) agora recebe "Não entendi. Tente, por exemplo: …" | sem robô (teste falha sem a mudança) | `missao/ciclo.py` |
| **E18, tempo do classificador no PC do laboratório:** frases que vão à LLM levam mediana de 2,8 s sem carga e 3,3 s com o YOLO (p90 3,6 e 4,1 s; máx 4,0 e 4,4 s); o acerto fica em 96,6 % nas duas. **Roberto aceitou até 4,5 s por enquanto (LL11 pedia 3 s), a revisar.** Encurtar o prompt não ajuda (ele fica em cache); a 1ª frase depois de outros prompts pode levar 6,7 s | sem robô (LLM e YOLO reais, sem Nav2) | [pendências, E18](entregas/entrega-final-pendencias.md) |
| E9: apelido "meio do corredor"; E3, I2 e I3 conferidos (o teste do E3 e o apelido "fundo do corredor" já existiam; a imagem Docker não precisa refazer) | sem robô | `missao/config/lab-lugares.yaml` |
| Spec: `conferir.py` marcado como feito (QD2) | — | [DESIGN](../specs/correcao-pos-apresentacao/DESIGN.md) |

Testes em 16/12 no container: `missao`, `painel` e `visao` juntos, 316 passam (5 pulados).

## 15/12/2026, à noite (Isac, com Claude)

| O que mudou | Conferido | Onde |
|---|---|---|
| **`missao/conferir.py`**: conferência num nó só. Subida com 1 robô em 27,7 s (a conferência caiu de 56 s para 3 s) | com robô (robot1) | [registro](registros/2026-12-15-descoberta-pc-e-rodadas-um-robo/README.md) |
| **Visão: TF mais recente** quando a imagem chega à frente do TF (`f226ff0`). A rodada 1 teve 0 observações; depois, 16 | com robô (rodada 2: 3 de 3 objetos) | os mesmos |
| **`missao/config/lab-sala-um-robo.yaml`**: um robô, só a sala, sem confirmação | com robô | os mesmos |
| Descoberta no PC (`ISAC_DESCOBERTA=pc`) com o robô limpo: 0 erros; o B6 não está resolvido. **Robô sujo invalida o teste** | com robô (1 amostra) | [pendências, B6](entregas/entrega-final-pendencias.md) |

## 15/12/2026 (Isac, com Claude)

| O que mudou | Conferido | Onde |
|---|---|---|
| **Classificador da LLM ligado ao ciclo** (ADR-002). A frase do operador que as regras não reconhecem vai ao `llm.classificar_comando`, que devolve uma intenção de lista fechada; o código confere e executa. Antes, o classificador existia mas não estava ligado, e o caminho em uso acertava 59,8 % das frases no estilo do Victor. Agora acerta 96,6 %, até 3,2 s | sem robô (notebook, 87 frases, fim a fim) | [registro](registros/2026-12-15-comandos-fim-a-fim/README.md), commits `920d1f4`, `9ce70dc`, `b656f8e` |
| **`missao/medir_comandos.py`**: mede os comandos do operador fim a fim (frase → ação no ciclo) | sem robô | [missao/README](../missao/README.md) |
| **Painel: histórico da conversa** (F13). Não some entre rodadas; mostra a hora e quem entendeu (código ou LLM); a mensagem não entregue fica marcada, e o texto volta à caixa; tudo vai a `logs/painel-conversa-*.jsonl` | sem robô (testes e ao vivo com ROS e um coordenador falso) | [registro](registros/2026-12-15-painel-conversa-e-subida/README.md), [guia](guias/painel.md), commits `01c860b`, `a144b56` |
| **Painel acompanha uma nova subida pelo terminal** (F14). Depois de um ❌, rodar de novo o `subir.sh --lab` sem fechar o painel; a página segue a subida nova e, se a missão não começou, sobe a rodada | sem robô | os mesmos |
| **`scripts/tempos_subida.py`**: a duração de cada passo da subida, lida dos `logs/ambiente-*.jsonl`, contra a meta de 60 s. Serve para atacar a subida lenta pelo passo que mais pesa | sem robô (com um `.jsonl` montado) | [scripts/README](../scripts/README.md), [como rodar no real](guias/como-rodar-real.md), commit `cb8fb3c` |
| **Ensaio na simulação do laboratório** com o código de hoje. As 8 frases do operador, ditas pelo chat do painel durante a rodada, tiveram a resposta certa, e a conversa ficou completa. O ensaio achou três problemas anteriores a hoje: **E20, grave** (um Nav2 fora do ar apaga a busca dos três robôs), E21 (meta em laço) e E19 (frase sem resposta fora da `estrategia: llm`). A rodada não terminou: o notebook não aguenta três robôs com a LLM | simulação | [registro](registros/2026-12-15-ensaio-simulacao/README.md), [pendências](entregas/entrega-final-pendencias.md) (topo, item 7) |
| **E20 e E21 corrigidos, versão básica.** Uma meta que o Nav2 **recusa** não risca mais o ponto; com 2 recusas seguidas, o robô sai da rodada ("robotN saiu da rodada: o Nav2 dele não aceita metas") e os outros seguem. Na rodada ninguém reinicia robô. A nova volta não devolve um ponto com um robô parado em cima. Antes de escolher o limite, uma medida mostrou que contar falhas não basta: robôs saudáveis falharam até 7 vezes seguidas em pontos apertados, mas nunca com recusa | sem robô (4 testes novos, 268 passam, avaliador idêntico) | [pendências E20](entregas/entrega-final-pendencias.md), com a lista **para revisar juntos** |
| **Pendências do E20 cumpridas.** Também sai da rodada o robô **travado**: meta abortada depois de ≥ 10 s com o robô andando < 0,3 m, o caso do robot1 em 14/12. A regra vale na busca, na confirmação e na ordem. O aviso "sem pontos" sai uma vez só. As falhas passam a registrar `andou` e `segundos`, para ajustar os limites com dados reais. A limitação (robô fora não reacopla, `fim` inválido) está no relatório e nos requisitos | sem robô (11 testes, 275 passam; o avaliador não simula falhas de navegação) | [pendências E20](entregas/entrega-final-pendencias.md): o que falta conferir com robô |
| **Esqueleto do relatório final**: só a estrutura e os ponteiros; vai mudar muito | — | [esqueleto](entregas/relatorio-final-esqueleto.md) |
| Guias atualizados para o classificador: [como rodar no real](guias/como-rodar-real.md) (falar.sh) e [missão completa](sistema/missao-completa.md) | estática | — |

**Próximo, com robô:** o [roteiro do dia](laboratorio/roteiro-2026-12-15-robos.md) cobre o painel na vida real (sem câmeras, F12), a medida da subida, o `ISAC_DESCOBERTA=pc` e a checagem do E20.

## 14/12/2026 (Roberto)

Correções depois da apresentação ao Victor, no laboratório, com os robôs na rede nova (`PixelLab-2.4GHz`; o robot2 está fora). Resumo dos commits `08a0c3a`…`1fe94f1`:

| O que mudou | Onde |
|---|---|
| Spec da correção pós-apresentação e ADRs 001–003: visão no PC, comandos com o código antes da LLM, ambiente antes da rodada e quatro comandos | [specs](../specs/README.md), [decisões](decisoes/README.md) |
| `subir.sh --lab`: um terminal e subida idempotente (ADR-003) | [como rodar no real](guias/como-rodar-real.md) |
| Visão no PC como opção (`--visao pc\|robo`) e a escolha na conversa do painel | [ADR-001](decisoes/ADR-001-visao-no-pc.md), [painel](guias/painel.md) |
| Remover objeto, recusar fora do catálogo, resposta pelo código (E14–E16); "volte para a doca" no singular com um robô | [pendências](entregas/entrega-final-pendencias.md) |
| Banco de comandos e medida código × LLM em 3 modelos; o 2B foi reprovado e fica o 4B | [registro](registros/2026-12-14-comandos-llm/README.md) |
| `painel.sh` sobe a rodada (F11) e não sobe as câmeras por padrão (F12) | [painel](guias/painel.md) |
| Servidor de descoberta no PC, opcional (`ISAC_DESCOBERTA=pc`), ainda **sem teste com robô** | [pendências, B6](entregas/entrega-final-pendencias.md) |
| Quedas de partes dos robôs na rede nova (B6), e a rodada do robot1 parada pelo Nav2 do PC | [pendências](entregas/entrega-final-pendencias.md) |
| Renomeação de `isac` para `equipe_t7` nos textos | — |

## 11/12/2026 (Roberto)

Teste definitivo com três robôs e apresentação ao Victor. Painel que sobe tudo (`painel.sh`), conferência dos robôs antes da rodada (`conferir_robos.sh`) e saída da doca só com prova. Detalhe: [teste definitivo](registros/2026-12-11-teste-definitivo/README.md) e [apresentação](registros/2026-12-11-apresentacao-victor/README.md).

## Antes de 11/12

Veja o [sumário da documentação](README.md), a seção `registros`, e o [diário da semana 1](entregas/semana-1-plano-e-diario.md).
