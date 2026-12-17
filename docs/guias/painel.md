# Painel da missão (mapa, conversa, decisões, câmeras)

Uma página no navegador para acompanhar e comandar a rodada (requisito 8, bloco F das [pendências](../entregas/entrega-final-pendencias.md#f-ferramenta-de-visualização-da-task-mapa-e-chat)). Ela mostra:
- o mapa com robôs, setores, pontos, docas e objetos;
- a conversa com o coordenador, onde se dá o pedido inicial e as ordens;
- as decisões da LLM, com a justificativa e as ações recusadas;
- as tabelas de robôs e objetos;
- as câmeras com as caixas do YOLO, só com `--cameras` (desde 14/12 o `painel.sh` sobe **sem câmeras**: mapa, poses e conversa).

Cada robô mostra a idade da última pose do AMCL. Em movimento (saindo, buscando, confirmando, retornando ou em ordem) e sem pose há mais de 3 s, ele fica cinza e tracejado no mapa e em itálico na tabela: a posição na tela é velha.

> **14/12: corrigido o bug que impedia o `painel.sh` de subir a rodada** (F11; na apresentação de 11/12 o painel não funcionou, [registro](../registros/2026-12-11-apresentacao-victor/README.md)). Conferido só sem robô (reprodução). Os passos de visão do `painel.sh` seguem sem timeout até o passo 3 da [spec](../../specs/correcao-pos-apresentacao/DESIGN.md); na dúvida, suba a rodada pelo terminal e abra o painel só para acompanhar ([seção abaixo](#painel-com-a-rodada-subida-pelo-terminal)).

Endereço: **http://127.0.0.1:8090** (a 8080 é da LLM). O código está em [`painel/`](../../painel/).

## No laboratório: um comando sobe tudo

Na raiz de equipe_t7, no PC, com os robôs **acoplados** e ligados:

```bash
./scripts/painel.sh robot2                    # um robô
./scripts/painel.sh robot1 robot2 robot3      # a frota (qualquer quantidade com IP em scripts/robos.sh)
./scripts/painel.sh robot1 robot2 robot3 --visao pc   # visão no PC: nada implantado nos robôs (ADR-001; ainda sem teste com robô)
```

**Visão PC | Robô (PA8, 14/12, sem robô):** antes do pedido e na "Nova rodada", a conversa mostra o seletor da visão. Trocar antes do pedido sobe de novo a rodada que esperava. "Robô" só fica disponível quando o passo `visao` de cada robô está ✅; com `--visao pc` ele nem é implantado. Os passos 3 a 6 abaixo são o mesmo `./scripts/subir.sh --lab` do terminal (`scripts/ambiente_lab.sh`): rodar de novo só refaz o que está ❌.

O navegador abre **logo depois do container**, e a lista de prontidão da conversa mostra cada passo andando (⏳ em andamento, ✅ pronto, ❌ falhou). O script faz os passos do [como rodar no mundo real](como-rodar-real.md), na mesma ordem, e anota cada um em `logs/ambiente-<data>.jsonl`, que o painel lê:

1. Container `isac-lab` ligado aos robôs listados (`lab.sh`, sem limite de 3).
2. Painel no ar, sem rodada ainda.
3. LLM (`llm.sh`), se ainda não responde em `/health`.
4. Localização e Nav2 no PC (`missao/subir_lab.sh`). Só reaproveita se já estão no ar **para os mesmos robôs**; senão reinicia (robô religado pede Nav2 novo, lição de 11/12).
5. Visão em cada robô (`implantar_visao.sh` e `no_camera.py`). Falha de um robô marca só ele.
6. `conferir_robos.sh`: `odom`, `dock_status`, TF do corpo e visão. **Só os robôs aprovados entram na rodada**; os reprovados ficam ❌ com o motivo. Nenhum aprovado: a rodada não sobe.

Com o ambiente pronto, o painel sobe sozinho a rodada (`missao/rodada.sh --aguardar`): pose inicial de cada robô **pela doca dele** (`robos[].doca` do YAML; robô sem entrada pega a próxima de `docas_extras`, medida com `scripts/pose_atual.py`), vigias e coordenador esperando o pedido. Quando tudo estiver ✅, escreva só os objetos, por exemplo **"encontre a garrafa vermelha"**, e clique em **Enviar**.

| Opção | Para quê |
| --- | --- |
| `--config missao/config/<yaml>` | Outra config, como `lab-sala.yaml`. Padrão: `lab.yaml` |
| `--sem-llm`, `--sem-visao` | Como no `rodada.sh`. Também saem da prontidão |
| `--visao-pronta` | Não recarrega o modelo na câmera, só reinicia o nó (o modelo já foi carregado desde que o robô ligou) |
| `--modelo final` | Outro modelo da OAK-D (padrão `ep30`) |

**Durante a rodada:**
- A conversa aceita as mesmas frases do `falar.sh`: "quanto tempo falta?", "robot2, vá até a sala leste", "voltem para as docas".
- **Histórico (15/12):** a conversa não some ao trocar de rodada. Uma linha "Nova rodada (missao-…)" separa as rodadas.
  - Cada mensagem tem a hora. A resposta diz quem entendeu a frase: "coordenador · código" ou "coordenador · LLM".
  - Uma mensagem que não chega ao coordenador (por exemplo, enviada antes de ele subir) fica marcada como **não entregue**, com o motivo. O texto volta para a caixa: basta Enter para reenviar.
  - Tudo também vai para `logs/painel-conversa-<data>.jsonl`.
- **Parar** encerra a rodada, como o Ctrl+C: o coordenador e os vigias cancelam as metas e os robôs param onde estão. Para seguir, "Nova rodada". "parem todos" digitado no chat continua sendo ordem por robô, e o prazo a desfaz (17/12: 7 cliques, todos desfeitos em 0,2 s).
- **Desligar** (pede confirmação) faz o `./scripts/painel.sh --descer` de dentro do container: fecha a rodada e encerra o `sleep infinity` que segura o `isac-lab`, levando o Nav2 e o painel; a página cai junto. A LLM e a câmera no robô ficam: para elas, `./scripts/painel.sh --descer` no terminal.
- No fim, ou se a rodada falhar, aparece **Nova rodada**. Ela sobe outro coordenador esperando pedido, com Nav2, LLM e visão ainda no ar.

**Nova subida pelo terminal (15/12):** se algum passo der ❌, rode de novo o `./scripts/subir.sh --lab <robôs> …` que o `painel.sh` sugere, sem fechar o painel. O painel passa a seguir o `logs/ambiente-*.jsonl` mais novo e mostra os passos dessa subida. Quando ela termina pronta:
- sem rodada no ar (ou a anterior acabou), sobe a rodada com os robôs aprovados;
- com a rodada esperando o pedido e outros robôs aprovados, sobe de novo com os novos;
- com a missão em andamento, não mexe: só avisa que a nova subida vale para a próxima rodada.

**Encerrar:** `./scripts/painel.sh --descer` (painel e rodada, visão dos robôs, Nav2 e LLM). Os robôs param onde estão; peça "voltem para as docas" antes.

**Câmeras:** o `painel.sh` sobe sem nenhuma. `--cameras 'robot1 robot2'` liga as desses robôs. No `painel.py` direto, o padrão segue sendo todas, e `--sem-cameras` desliga. Cada câmera puxa um JPEG pelo Wi-Fi; os outros robôs seguem no mapa e na tabela, só sem a imagem. Com `--sem-rodada`, o painel ignora registros anteriores à sua abertura: não mostra a rodada de ontem.

**Robô em `falha`** (saída da doca sem prova, chegada falsa em série e, desde 15/12, Nav2 que recusa metas) aparece em vermelho na tabela, com o aviso na conversa. Durante a rodada ele fica parado, e os outros seguem; reinicie o Nav2 dele só depois.

**Não rode o `visao/ver_deteccoes.py` junto:** ele assina o mesmo JPEG da câmera, que passaria duas vezes pelo Wi-Fi.

## Painel com a rodada subida pelo terminal

Se a rodada já roda pelo [guia do mundo real](como-rodar-real.md), o painel só acompanha. Ele recebe o pedido e as ordens pelo chat, mas não sobe nem reinicia a rodada:

```bash
docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c "python3 painel/painel.py --robos 'robot1 robot2' --sem-rodada > logs/painel.log 2>&1"
```

## Rever uma rodada gravada (sem robô e sem ROS)

O painel lê o registro `logs/missao-<data>.jsonl`, o mesmo que a rodada grava, no ritmo do tempo da rodada, `--velocidade` vezes mais rápido. Roda no host:

```bash
python3 painel/painel.py --reproduzir docs/registros/2026-12-10-ensaio-1-5/missao-20261210-190500.jsonl \
  --config missao/config/ensaio-1-5.yaml --robos robot1 --velocidade 10
```

- **Config:** os registros a partir de 10/12 gravam a config no evento `inicio`, e aí o `--config` é dispensável. Nos antigos, informe a config da rodada.
- **Registros do maze:** o mapa do maze só existe no container. Rode lá:

  ```bash
  docker run --rm --network host -v "$PWD:/work" -w /work isac-tb4:humble python3 painel/painel.py --reproduzir logs/<registro>.jsonl --config missao/config/maze.yaml --velocidade 15
  ```

- **Limitação:** o registro só tem a pose nas trocas de fase, então os robôs andam aos saltos na reprodução. Ao vivo, a pose vem do `amcl_pose`.

## Como funciona

| Parte | De onde vem |
| --- | --- |
| Eventos: pedido, fases, buscas, objetos, decisões, conversa | O `.jsonl` mais novo em `logs/`, lido como um `tail -f`. O painel aberto no meio da rodada recupera tudo |
| Pose contínua dos robôs | `/robotN/amcl_pose` |
| Fase, estado dos objetos, tempo restante | `/missao/estado` (a palavra final ao vivo) |
| Pedido e ordens | O painel publica em `/missao/comando`, como o `falar.sh` |
| Conversa | Eventos `comando`, `comando_interpretado` e `resposta` dos registros, mais o que o painel não conseguiu entregar. Não recomeça a cada rodada |
| Passos do ambiente | O `logs/ambiente-*.jsonl` mais novo (o do `painel.sh` e os de cada `subir.sh --lab` depois dele) |
| Câmeras | Real: `/robotN/oakd/nn/passthrough/image_raw/compressed`, repassado sem decodificar, mais as caixas de `/robotN/visao/deteccoes`, desenhadas pelo navegador. Simulação: `/missao/robotN/deteccoes_imagem` |
| Modelo da LLM | `127.0.0.1:8080/v1/models`. Trocar o modelo muda o nome sozinho |
| Justificativa | Campo `justificativa` da resposta da LLM, primeiro do JSON, gravado em `decisao_llm` |

Arquivos em `painel/`:

| Arquivo | O que faz |
| --- | --- |
| `painel.py` | Servidor (biblioteca padrão e `yaml`) |
| `estado.py` | Reconstrói o estado a partir dos eventos (função pura, com `test_estado.py`) e guarda a conversa entre rodadas (`Conversa`, com `test_conversa.py`) |
| `ponte_ros.py` | Lado ROS do modo ao vivo |
| `rodada.py` | A rodada como processo filho |
| `cameras.py` | Último quadro e últimas caixas de cada robô |
| `simular_cameras.py` | Câmeras falsas, para testar sem robô |
| `web/` | A página, em JS puro e sem build |

## O que foi conferido (10/12/2026)

| Conferência | Onde | Resultado |
| --- | --- | --- |
| Testes | Container | `python3 -m pytest missao/ painel/`: 207 passaram (commit `7102e1a`). `test_estado.py` reconstrói os 27 registros e confere o ensaio 1.5 |
| Reprodução | Host | Ensaio 1.5: bola e cubo "sem confirmação (um robô)", garrafa vista fora do pedido, as 6 recusas e o fim válido aos 3:48 |
| Reprodução | Container | Uma rodada de três robôs no maze: confirmação por outro robô, ordem do operador na conversa e erros 500 da LLM nas decisões |
| Modo ao vivo, sem robô | Container isolado (domínio 77, só localhost) | Prontidão; falha do `preparar.sh` ("Sem /robot2/dock_status") mostrada na página; texto do chat publicado em `/missao/comando`; aviso com o coordenador fora do ar; SIGTERM encerrando painel e rodada |
| Carga das 3 câmeras | Notebook, não o PC do lab | Painel ~1% de um núcleo, mais o Chrome ~20%; 3 × `ver_deteccoes` + RViz ~15%. Os dois são leves. [Registro](../registros/2026-12-10-painel-carga/README.md) |

**15/12 (sem robô; [registro](../registros/2026-12-15-painel-conversa-e-subida/README.md)):** histórico da conversa e nova subida pelo terminal. 262 testes passam no container (falha só a antiga do `test_config`). Ao vivo, com ROS e um coordenador falso: pedido não entregue, entregue, duas rodadas com separador, nova subida com ❌ e nova subida pronta subindo a rodada.

**Ainda não conferido:**
- o `scripts/painel.sh` com robôs, inclusive o fluxo novo de 11/12 (ambiente na página, conferência, rodada automática): só revisão estática e testes sem robô;
- as câmeras e caixas reais;
- a carga no PC do laboratório;
- o custo da justificativa na latência da LLM.
