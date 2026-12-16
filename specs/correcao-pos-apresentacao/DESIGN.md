# Design: correção pós-apresentação

**Status:** Aprovado em 2026-12-14, com os ajustes do portão · **Data:** 2026-12-14 · **Define:** [DEFINE.md](DEFINE.md) · **ADRs:** [001](../../docs/decisoes/ADR-001-visao-no-pc.md), [002](../../docs/decisoes/ADR-002-comandos-codigo-antes-da-llm.md), [003](../../docs/decisoes/ADR-003-ambiente-antes-e-quatro-comandos.md)

## Visão geral

```
Antes da avaliação                      Na avaliação
./scripts/subir.sh --lab r1 r2 r3  ──►  ./scripts/rodada.sh '<pedido>'   (destacada; Ctrl+C só para de acompanhar)
  container · LLM · Nav2 por robô        pose inicial em paralelo → vigias → coordenador → `inicio`
  (visão no robô, se --visao robo)      ./scripts/falar.sh '…'  ·  ./scripts/estado.sh
  conferência (1 nó, bateria, B6)       ./scripts/descer.sh --rodada | --lab [--tudo]
  → logs/ambiente-*.jsonl {"pronto"}
./scripts/painel.sh r1 r2 r3  =  subir.sh --lab + painel (sem câmeras por padrão)
```

## Passos de implementação

Cada passo tem até ~400 linhas de diff e um commit, e pode ser verificado sem o passo seguinte. Os passos 1 e 2 não precisam de robô e vêm primeiro: são os que falharam diante do Victor.

### Passo 1: painel (PA1 a PA7) ✅

**`painel/painel.py`:**
- `--sem-cameras`: não cria `Cameras`, a rota `/camera/<r>` devolve 404 e `/stream` sai sem a chave `cameras`.
- A condição da linha 344 passa a ser `if args.ambiente:`, e o `--sem-rodada` deixa de anular a prontidão.

**`painel/ponte_ros.py`:**
- Assina as imagens só quando há câmeras.
- Já guarda `ultima_pose` (linha 62). Passa a enviar `idade` e calcula `pose_antiga` com a fase vinda de `/missao/estado`.
- Tira o item "visão dos robôs" da prontidão quando a visão é `pc`.

**`painel/web/`:**
- Esconde `#cameras` sem a chave.
- Classe `robo-sem-pose` (contorno tracejado cinza) e a idade na tabela.

**`scripts/painel.sh`:** `--sem-cameras` por padrão. Os passos do ambiente saem no passo 3.

**Testes:** `painel/test_estado.py`, mais um teste do cálculo de `pose_antiga`. O modo de reprodução com `logs/missao-20261211-210734.jsonl` serve para conferir a página.

### Passo 2: comandos do operador (LL1 a LL10, LL12), no modo `codigo-primeiro` ✅

O código verificador (catálogo, remoção, resposta montada das ações, apelidos) serve aos dois modos do ADR-002. Por isso vem primeiro, e o experimento do passo 2b só troca quem classifica.

**`missao/ordem.py`:**
- Lista `REMOVER` e `interpretar_remocao(texto, catalogo)`. **Ela é chamada antes de `interpretar`**, para "parem de procurar o urso" não virar `parar`.
- `objeto_fora_do_catalogo(texto, catalogo)`: verbo de `BUSCAR` seguido de um substantivo sem casamento no catálogo.
- `interpretar_pedido` passa a devolver também os termos não reconhecidos (LL2).
- Apelidos de lugar: `lugares` aceita `apelidos`, e o casamento é sem acento e sem maiúsculas.

**`missao/ciclo.py` (`comando`, linhas 202-243):**
- Ordem nova: remoção → fora do catálogo → ordem → pergunta → pedido → LLM.
- `_remover(objeto)`: evento `alvo_removido`. Um objeto concluído é mantido (LL6). Quem estava confirmando volta à busca (LL5).
- Evento `comando_interpretado` em toda saída (LL12).

**`missao/ciclo.py`, nas linhas 614-626:**
- Para comando do operador, a resposta passa a ser **montada pelo código** a partir das ações aceitas e recusadas (LL7, LL8).
- A `resposta` da LLM só vale para perguntas abertas, como "qual a cor da garrafa?".

**`missao/orquestrador.py`:**
- A regra "obedeça" muda para "obedeça só com ações válidas; a resposta ao operador é do código".

**`missao/config/lab-lugares.yaml`:** `apelidos: ["lab oeste", "laboratório oeste"]` em `sala_oeste`, e equivalentes nos outros lugares.

**`missao/config.py`:** recusa apelido duplicado (LL10).

**Testes** em `missao/test_ordem.py` e `missao/test_ciclo.py`, com as frases reais do Victor e as variações do Brainstorm.

**Feito em 14/12 (sem robô), com três desvios do desenho:**
- O nome ficou `fora_do_catalogo(texto, catalogo, lugares)`, e ele substitui a mudança no `interpretar_pedido`: o `comando` junta a recusa à resposta do pedido (LL2), e o `interpretar_pedido` ficou como estava.
- Os testes ficaram num arquivo só, `missao/test_comandos.py`, para as frases do Victor não se espalharem.
- "Mande **os** robôs para…" passou a valer como todos (`_quantidade`): sem isso, o "lab oeste" casava, mas a ordem ia à LLM.
- Falha antiga, fora deste passo: `missao/test_config.py::test_robo_sem_doca_pega_doca_extra_ou_recusa` grava `missao/config/teste-extras.yaml` e falha com o repositório montado só para leitura (`-v "$PWD:/repo:ro"`). Já falhava antes do passo 2 (conferido com `git stash`); deve usar `tmp_path`.

### Passo 2b: experimento `llm-primeiro` × `codigo-primeiro` (LL11, LL13; antecipa parte do passo 5) ✅

**`missao/llm.py`:** `classificar_comando`, com o esquema do passo 5. A opção `ISAC_COMANDOS=codigo-primeiro|llm-primeiro` vale no `ciclo.comando`. No `llm-primeiro`, toda frase vai à LLM; o código só verifica (catálogo, robôs, lugares) e entra como segunda opção quando a LLM falha, estoura o tempo ou devolve algo inválido.

**Banco ampliado:** `missao/config/banco-comandos.yaml` (≥ 30 casos com gabarito) e `missao/testar_llm.py --comandos` medindo os dois modos e os 3 modelos. Roda no PC, sem robô.

**Decisão pelo LL13:** se o `llm-primeiro` passar, vira o padrão, e as regras ficam como segunda opção. O resultado vai para `docs/registros/` com data.

**Medido em 14/12** ([registro](../../docs/registros/2026-12-14-comandos-llm/README.md)): LLM-primeiro 80,6 % (4B), 77,8 % (2B), 58,3 % (1,5B); código-primeiro 88,9 % (4B e 2B). Nenhum atinge 95 %: **fica o código-primeiro e o 4B**. A opção `ISAC_COMANDOS` no `ciclo` não foi implementada, porque o modo perdedor não precisa dela.

**15/12: o item 1 do ADR-002 não estava ligado** ([registro](../../docs/registros/2026-12-15-comandos-fim-a-fim/README.md)). O `classificar_comando` só rodava no `testar_llm.py`. No `Ciclo.comando`, a frase sem regra ia ao orquestrador. Medido fim a fim (efeito no estado, 87 frases, 22 delas de controle): o caminho em uso acertava 59,8 %. Ligado ao ciclo e ajustado, acerta 96,6 % (controle: 21/22). Mudou:
- o classificador roda numa thread, e o código executa a intenção no passo seguinte;
- `outro` e falha seguem ao orquestrador;
- `ir` sem destino reconhecido pelas regras passa à LLM;
- lugar só com apoio na frase (`llm.lugar_apoiado`);
- `parar` com volta/base/casa/doca vira `doca`;
- `manter` só com "só/somente/apenas";
- regras de doca com base, casa e número por extenso;
- pedido com "não" fica com a LLM.

Ferramenta: `missao/medir_comandos.py`. A ordem (código primeiro) e o modelo (4B) não mudam.

### Passo 3: um terminal e subida (CM1 a CM9, SB1 a SB5, QD2 a QD5) 🟡 feito; `conferir.py` feito em 15/12 (SB1 medido com 1 robô: 27,7 s; falta 3 robôs)

**`scripts/ambiente_lab.sh` (novo):** os passos que hoje estão no `painel.sh:66-142`, reescritos para:
- **idempotência:** cada passo confere antes de agir. Container no ar com os mesmos robôs: ✅ sem recriar. LLM com `/health`: ✅. Nav2 no ar: ✅;
- Nav2 **em paralelo** por robô, com `missao/subir_lab.sh <robô>` destacado e espera pelo lifecycle (SB3), no lugar do `sleep 10*N+50`;
- `ssh`/`scp` dentro de `timeout 30` com `-o ConnectTimeout=5 -o BatchMode=yes` (SB2);
- uma linha ✅/❌ por passo com a duração, `logs/ambiente-*.jsonl` com `inicio`/`fim`/`ok` por passo, e o código de saída (CM3, CM4, SB4).

**Ligações com os outros scripts:**
- `scripts/subir.sh`: `--lab <robôs>` chama `ambiente_lab.sh`. Sem `--lab`, segue igual (simulação).
- `scripts/painel.sh`: chama `ambiente_lab.sh` (CM9) e fica só com a parte do painel.

**`missao/conferir.py` (novo, substitui o `conferir_robos.sh`):**
- Um nó `rclpy` que assina, por robô, `odom`, `dock_status`, `battery_state` e `tf_static` por até 20 s, e imprime a tabela (QD2, QD3).
- No ❌ de `odom`/`dock_status`, chama a coleta do B6 por `ssh` com timeout (QD4).

**`missao/preparar.sh`:** cada robô num subprocesso, e `wait` por todos (SB5).

**`scripts/rodada.sh`:**
- Sobe `missao/rodada.sh` com `docker exec -d`, com a saída em `logs/missao-rodada-*.log`.
- O terminal faz `tail -f` desse log, e um `trap INT` imprime os comandos de CM7.
- `--acompanhar` volta a seguir o log mais novo.

**`scripts/descer.sh`:**
- `--rodada`: `kill -INT` no PID do `coordenador.py`, depois nos `vigia.py`, com espera de até 10 s (CM8). Os padrões levam `[x]`, para o `pkill` não se matar.
- `--lab`: Nav2 e painel.
- `--tudo`: também a LLM e o container.

**Guia:** `docs/guias/como-rodar-real.md` reescrito para um terminal e os comandos acima (CM1, CM2). O `ssh` do `no_camera.py` sai do guia e entra no `ambiente_lab.sh` (modo `--visao robo`).

**Feito em 14/12, sem robô:**
- `scripts/ambiente_lab.sh`, chamado pelo `subir.sh --lab` e pelo `painel.sh` (CM9):
  - Nav2 por robô em paralelo, com espera do `bt_navigator` `active` até 120 s;
  - idempotente por `pgrep` do launch do robô e pelo lifecycle;
  - `ssh` com `timeout 30`, `ConnectTimeout=5` e `BatchMode`;
  - ✅/❌ com a duração em segundos; `segundos` no `.jsonl`.
- `scripts/rodada.sh` destacado (`docker exec -d`, `logs/rodada-*.out`, `--acompanhar`, `Ctrl+C` só sai do acompanhamento); `scripts/descer.sh --rodada|--lab|--tudo`; `missao/preparar.sh` em paralelo.
- **Verificado em 14/12, sem robô:**
  - `subir.sh --lab robot1 --sem-llm --visao pc` com o robot1 fora da rede: ❌ `nav2` em 122 s (SB3), ❌ `conferir` em 24 s, saída 1, sem travar. Total 2 min 26 s.
  - Na simulação (`subir.sh --sem-llm --sem-janela`, `rodada.sh '…' --sem-llm`): SIGINT no `rodada.sh` aos 90 s deixou o `coordenador.py` e os 3 `vigia.py` no container e imprimiu os comandos (CM7). `--acompanhar` voltou ao log.
  - `descer.sh --rodada` gravou `interrompido` e não deixou processo em 3 s (CM8). As poses iniciais saíram ao mesmo tempo (SB5).
  - Observação: a simulação de 3 robôs com câmeras andou a ~0,17× o tempo real (`/clock`: 2 s em 12 s; `gz sim` a 130 % de CPU). Não depende do passo 3.
- **Com robôs, 14/12 (PixelLab-2.4GHz; `robot1` e `robot3`; o `robot2` sem rede).** Três erros meus, corrigidos:
  1. O passo `nav2` esperava o `bt_navigator` `active`. A navegação só ativa depois da pose inicial: sem ela o AMCL não publica o frame `map`, e o costmap fica em `StaticLayer: "map" ... does not exist`. Agora o pronto é a localização ativa (`lifecycle_manager_localization: Managed nodes are active` no log, ou `amcl` `active`), com o `retomar_nav2.py ... localizacao` como contorno. A navegação continua ativando no `preparar.sh`, depois da pose.
  2. Recriar o launch de um robô matava só o `ros2 launch`, e os nós dele ficavam órfãos. A subida seguinte duplicava os nós (3 `amcl` e 8 `lifecycle_manager` vistos). Agora o `pkill` pega também o `__ns:=/robotN`.
  3. O limite de 90 s da conferência cortava o `conferir_robos.sh` com 2 robôs. Passou para 180 s.
- **CM5 ✅ com o `robot3`:** a 2ª execução deu ✅ em tudo em 36 s, com saída 0, e os PIDs do container, do `llama-server`, do launch e do `amcl` ficaram iguais. Na 1ª subida, a localização ativou em ~3 s.
- **`robot1`, aberto:** o PC lista os tópicos dele, mas não recebe `odom` nem `scan`, mesmo sem o Nav2. No robô, o `odom` sai a 20 Hz. Visto do robô, o `odom` só tem o publicador, e o assinante do PC não aparece. O Discovery Server dele (`-i 1`) está `active`, e um UDP de teste do robô chegou ao PC. O sinal é igual ao do `robot3` (−38 dBm).
- **15/12, com o robot1:** o painel ao vivo chamou o `ambiente_lab.sh` e a subida ficou pronta em 27,7 s (SB1 ✅ com 1 robô); a conferência passou de 56 s para 3 s com o `missao/conferir.py` (um nó só, sai quando tudo chegou; testado com publicador falso e com o robô). Não verificado: CM6 e SB1 com 3 robôs.
- `missao/conferir.py` feito em 15/12 (QD2): o `conferir_robos.sh` virou um envelope dele, e o `ambiente_lab.sh` o chama dentro de `timeout 180`. **QD3, QD4 e QD5 feitos em 16/12, sem robô:** o `conferir.py` lê também a bateria (< 30 % reprova com `bateria_18%`; sem bateria, só `AVISO`); o `ambiente_lab.sh` salva em `logs/b6-<data>-<robô>/` (`robo.txt`: `uptime`, `ss -ulpn` e o fim do `journalctl -u discovery`; `create3.txt`: `logs-raw`) quando falta `odom` ou `dock_status`, e o `.jsonl` leva o evento `coleta_b6`; `missao/test_sem_reinicio.py` falha se um script passar a reiniciar o robô.
- O guia ainda tem o passo a passo manual com `ssh`, marcado como depuração. O caminho principal não tem `ssh` (CM2 só no caminho principal).

### Passo 4: visão no PC (VP1 a VP5, QD1) 🟡 feito sem robô; M1 e M2 com robô

**Reaproveitar** o que já existe:
- `missao/percepcao_camera.py` já roda o YOLO no PC (simulação);
- `visao/no_camera.py` tem `NOMES`, `LIMIARES`, o filtro de cor e `ponto_no_chao` com `horizonte` por robô.

**Nó novo `visao/no_pc.py`:**
- Um processo para todos os robôs listados.
- Assina `/robotN/oakd/rgb/preview/image_raw/compressed`, decodifica com `cv2.imdecode` e roda `ultralytics.YOLO('fase1_ep30.pt')` (já na imagem `isac-tb4:visao`, `docker/Dockerfile:69`).
- Monta o equivalente às caixas da OAK-D e chama a mesma rotina de cor e de projeção.
- Publica em `/missao/observacao`.
- Para não duplicar, extrair do `no_camera.py` uma função pura `observacoes(caixas, imagem, tf, cfg)` em `visao/comum.py`, que os dois usam.

**Painel (PA8):** um seletor "Visão: PC | Robô" na conversa, antes do pedido e na "Nova rodada". A escolha vai como `--visao` ao `rodada.sh --aguardar`. "Robô" fica desabilitado se o passo `visao` do robô não estiver ✅.

**`rodada.sh` e `ambiente_lab.sh` com `--visao pc|robo`:**
- Com `pc`, o passo `visao` sai da subida.
- Ao sair da doca, chamar `/robotN/oakd/start_camera`, porque o `power_saver` desliga a câmera na doca (`docs/laboratorio/rede-e-docas-da-frota.md`).

**Feito em 14/12, sem robô:**
- `visao/comum.py` (classe `Visao`) com as regras do `no_camera.py`; o `no_camera.py` passou a usá-la (os 6 testes de bancada seguem passando).
- `visao/no_pc.py`: K da prévia de 640 px escalado para a largura recebida (250 px), YOLO a `imgsz` 640 (~37 ms por quadro na CPU do PC), 5 Hz por robô, último quadro só.
- `rodada.sh --visao pc|robo` (padrão `robo`, ou `ISAC_VISAO`); com `pc`, recusa se houver `no_camera.py` publicando e não reprova robô sem quadro na doca (power_saver). `painel.sh --visao pc` pula a implantação. **Erro corrigido no passo 3:** o item `camera` da conferência é o tópico `oakd/nn/detections` (a rede na OAK-D), não o TF. Com `--visao pc` ele não existe, e o `987f040` reprovaria todo robô; o `ambiente_lab.sh` o tira junto com o `no_camera`, e o TF fica no item `TF_do_corpo`.
- Seletor na página (PA8), feito em 14/12, sem robô:
  - um "Visão: PC | Robô" antes do pedido e na "Nova rodada";
  - trocar a visão antes do pedido sobe de novo a rodada que esperava;
  - "Robô" fica desabilitado sem o passo `visao: robotN` ✅ de cada robô;
  - `painel/test_rodada.py`.
- Não feito: `start_camera` ao sair da doca (esperar a medida VP4 antes), M1 e M2.
- **M2, primeira medida (14/12, `robot3`, PixelLab-2.4GHz, robô na doca, câmera ligada por `start_camera`):** o preview comprimido chega ao PC a 34–37 quadros/s, com 23,6 KB por quadro, ~0,6–0,9 MB/s (5 a 7 Mbit/s) por robô. O robô publica a ~35 Hz mesmo que o `no_pc.py` use 5. Com 3 robôs seriam ~20 Mbit/s num enlace de 72 Mbit/s compartilhado. Falta medir com 2 ou 3 robôs e o Nav2 rodando (B2).

**Medidas M1 (detecção parada) e M2 (banda) antes de mudar o padrão (VP5).** A prévia de fábrica tem 250 px: se M1 reprovar, `--visao robo` segue como padrão e o passo 4 fica como opção.

### Passo 5: LLM menor (LL11), o que sobrar depois do passo 2b ✅ medido (LL14): fica o 4B

**`missao/llm.py`:**
- Nova `classificar_comando(texto, catalogo, robos, lugares)`.
- O `json_schema` tem `intencao` (enum do LL12), `objetos` (enum do catálogo), `objeto_desconhecido` (string ou nulo), `robos` (enum) e `lugar` (enum ou "").
- O prompt é curto e com poucos exemplos: remover, objeto desconhecido, negação e lugar.
- Usada só quando o passo 2 não resolve. O código executa a intenção.

**`missao/testar_llm.py`:**
- O banco ampliado num YAML (`missao/config/banco-comandos.yaml`).
- Mede o acerto pelo gabarito inteiro e a mediana em 3 repetições.

**Rodar** com `ISAC_LLM_MODELO` para Qwen3.5-4B, Qwen3.5-2B e Qwen2.5-1.5B. Pelo LL11, troca o padrão no `scripts/llm.sh` e registra a medida em `docs/registros/`.

**O planejador da missão continua** como hoje (`seguir_plano` determinístico). Medir se o modelo menor mantém as decisões do orquestrador é outro passo, fora desta spec.

### Passo 6: quedas (QD1, B2) 🟡 servidor de descoberta no PC (`ISAC_DESCOBERTA=pc`): passou com 1 robô limpo em 15/12; falta 2 robôs

**14/12:** as quedas e o Nav2 parado vêm da descoberta (ver o B6 nas pendências).
- Os nós do PC se descobrem pelo servidor do robô, pelo Wi-Fi.
- Todo processo se registra em todos os robôs.

A correção escrita: um servidor no PC (ID 0), ligado aos dos robôs servidor a servidor. Os processos do container ficam clientes só dele (`scripts/lab.sh`, `scripts/sim.sh`, passo `descoberta` do `ambiente_lab.sh`). Ela fica opcional até a medida com robôs. Se resolver, vira o padrão e o B2 (whitelist DDS) é medido de novo em cima dela.

**15/12, com o robot1 (única amostra, ver o B6 nas pendências):** com o robô limpo (container descido e Raspberry reiniciado, `erros=0`), a subida ficou pronta em 92 s e 3 ciclos de undock, meta de 1,2 m e dock deram 0 erros no servidor do robô e `odom` ~20 Hz. O modo atual caiu na 1ª navegação. Uma rodada anterior, com o robô **sujo** (6.340 erros de um container esquecido), falhou e **não vale** como reprovação. Falta com 2 robôs e o 5 GHz; o dock abortou 1 vez por alinhamento, não por descoberta.


- **QD1:** com `--visao pc`, `ambiente_lab.sh` confere por `ssh` (com timeout) que não há processo nosso e oferece removê-los.
- **B2 (pacotes em dobro para a ponte do Docker):** perfil Fast DDS do container com `interfaceWhiteList` só da interface Wi-Fi. É uma hipótese: medir com `tcpdump` no robô antes e depois, e só manter se o tráfego cair.
- **Roteiro no guia** do que fazer quando a Create 3 sumir: conferência → coleta B6 automática → `--reiniciar-robo` explícito.

## Os três pilares

| Pilar | Como fica |
|---|---|
| Identidade | Cada `.jsonl` de rodada e de ambiente grava o commit (`git rev-parse --short HEAD`), o modelo da LLM, o modo de visão e a lista de robôs |
| Observabilidade | `logs/ambiente-*.jsonl` com a duração de cada passo por robô (SB4); `comando_interpretado` com intenção, origem e resposta (LL12); a idade da pose no painel (PA4) |
| Rastreabilidade | Os critérios do DEFINE viram testes com as frases reais do Victor; os ADRs 001 a 003 explicam o porquê; as medidas M1 a M5 vão para `docs/registros/` com data |

**Débito consciente:** a coleta do B6 registra, mas não explica, a queda da Create 3. A causa continua aberta.

## Não perder (comportamentos que já custaram depuração)

- `ROS_SUPER_CLIENT=False` nos processos do Nav2 (`missao/subir_lab.sh:20-24`): o Wi-Fi com 3 Nav2.
- Remap do `/parameter_events` (`missao/nav2_lab.launch.py:3-5`).
- Pose inicial antes de ativar a navegação, e conferida no `amcl_pose` quando a resposta se perde (`missao/preparar.sh`, commit `3aac289`).
- Saída da doca só com prova, prazo da SAIR, chegada falsa que não consome ponto (commit `a2b6c10`).
- Container recriado só se a lista de robôs mudar (memória "do zero = descer e subir").
- `pkill` com `[x]` no padrão.
- Um só `no_camera.py` por robô, conferido por `pgrep` (modo `--visao robo`).

## Orçamento (/basico-bem-feito)

**Referência:** os scripts da simulação (`subir.sh` 89, `rodada.sh` 37, `descer.sh` 7 linhas) mostram o tamanho de um fluxo de 4 comandos.

| Passo | Estimativa de diff | Observação |
|---|---|---|
| 1 Painel | ~120 | Mais remove do que adiciona (câmeras opcionais) |
| 2 Comandos | ~300 | ~60% testes |
| 3 Um terminal | ~350 | `ambiente_lab.sh` substitui ~75 linhas do `painel.sh`, `conferir.py` substitui o `conferir_robos.sh` |
| 4 Visão no PC | ~250 | A função comum reduz o `no_camera.py` |
| 5 LLM | ~200 | Mais o banco em YAML |
| 6 Quedas | ~80 | Perfil DDS e roteiro |

**Fica para depois**, com a condição que o traria de volta:
- vigia na Raspberry (E8), se o PC cair numa rodada;
- `use_composition` do Nav2, se o M3 mostrar o Nav2 como o passo mais lento;
- câmeras no painel, se o M2 mostrar banda folgada com 3 robôs.

## Verificação por critério

Situação em 16/12: ✅ verificado · 🟡 feito, falta a verificação com robô · ⬜ não feito.

| Critérios | Como verificar | Robô? | Situação |
|---|---|---|---|
| PA1 a PA5, PA7 | Testes; reprodução da rodada de 11/12; `ros2 node info` do painel sem assinatura de imagem | Não | ✅ `ad9a00e` |
| PA6, CM9 | `painel.sh` com o ambiente de pé | Sim (1 robô basta) | 🟡 o `painel.sh` chama o `ambiente_lab.sh` |
| CM1, CM2 | Ler o guia `como-rodar-real.md` | Não | ✅ 4 comandos, sem `ssh` no caminho principal |
| CM3, CM4 | `subir.sh --lab` com um robô fora da rede | Não | ✅ ❌ por passo com a duração, saída 1 |
| CM5, CM6 | `subir.sh --lab` duas vezes, com os PIDs comparados; derrubar o Nav2 de um robô e rodar de novo | Sim | CM5 ✅ (`robot3`, 14/12); CM6 🟡 |
| CM7, CM8 | `rodada.sh` + `Ctrl+C` + `pgrep`; `descer.sh --rodada` | Não (simulação) ou Sim | ✅ na simulação: processos vivos depois do `Ctrl+C`; parada em 3 s |
| SB2 a SB4 | Leitura dos scripts; robô fora da rede | Não | ✅ `timeout 30` + `ConnectTimeout=5`; Nav2 ❌ em 122 s; `.jsonl` com `segundos` |
| SB1, SB5 | 3 execuções cronometradas pelo `.jsonl` | Sim (3 robôs) | 🟡 SB1 ✅ com 1 robô (27,7 s, 15/12); falta com 3; poses em paralelo já na simulação |
| VP1 a VP5, QD1 | M1 e M2 | Sim | 🟡 `987f040` |
| LL1 a LL10, LL12 | Testes de unidade com as frases do Victor | Não | ✅ `22b4765`, `2d69d6c` |
| LL11, LL13 | `testar_llm.py --comandos` nos dois modos, no PC do laboratório | Não | ✅ `a8eea15`: fica o `codigo-primeiro` |
| LL14 | `testar_llm.py`, `avaliar.py` e carga do YOLO, 2B × 4B | Não | ✅ reprovado: fica o 4B |
| LL1 a LL12 fim a fim | `medir_comandos.py`: efeito no `Ciclo` real, mapa do lab, 87 frases (22 de controle) | Não | ✅ 15/12, notebook: 96,6 %, máx. 3,2 s; tempo medido no PC do laboratório em 16/12: mediana 2,8 s (3,3 s com YOLO), máx 4,4 s, **acima dos 3 s do LL11; aceito até 4,5 s por decisão do Roberto, a revisar** |
| PA8 | Seletor no painel e a rodada subindo com a visão escolhida | Sim | 🟡 testes de unidade |
| QD2 | Conferência num nó só | Sim | 🟡 `conferir.py` (15/12): 3 s com 1 robô; falta com 3 |
| QD3 | Bateria lida; < 30 % reprova; ausente só avisa | Sim | 🟡 testes e publicador falso (16/12); falta a taxa real do `battery_state` |
| QD4 | Coleta do B6 salva no ❌ de `odom`/`dock_status` | Sim | 🟡 caminhos de sucesso e de falha da coleta testados com `ssh` simulado; falta um robô real caído |
| QD5 | Nenhum script reinicia o robô sem `--reiniciar-robo` | Não | ✅ `missao/test_sem_reinicio.py` (16/12); a flag ainda não existe porque nada reinicia |
| QD1, B2 (descoberta) | `ISAC_DESCOBERTA=pc` com robôs: `odom` no PC, Nav2 ativo, meta curta, erros por minuto no servidor do robô | Sim | 🟡 passou com 1 robô limpo (15/12); falta 2 robôs |

Toda ação no robô físico é autorizada na hora pelo operador. Aprovar esta spec não autoriza mover nem configurar robô.
