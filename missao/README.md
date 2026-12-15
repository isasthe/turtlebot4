# missao/

A missão do desafio: docas → busca → confirmação por outro robô → docas. O mesmo código roda na simulação e no laboratório; muda só o YAML de `config/`. Como rodar e como decide: [missão completa](../docs/sistema/missao-completa.md). Visão geral: [arquitetura](../docs/sistema/arquitetura.md).

Os arquivos sem ROS (lógica, ciclo, orquestrador, ordens, mapa, detectores) são testados com `pytest`. Os arquivos com ROS são finos e só ligam tópicos e ações a eles.

## Nós ROS (processos que rodam na missão)

| Arquivo | O que faz |
| --- | --- |
| [`coordenador.py`](coordenador.py) | Nó central. Liga o ciclo de decisão ao ROS: ações `undock`, `navigate_to_pose` e `dock` de cada robô, `amcl_pose`, `/missao/observacao`, `/missao/comando`. Publica `/missao/resposta`, `/missao/estado` (1 Hz) e os marcadores do RViz |
| [`vigia.py`](vigia.py) | Um processo por robô, independente do coordenador. Se `/missao/estado` calar em duas checagens de 15 s (30 s) ou o prazo encostar, leva o robô à doca |
| [`percepcao_camera.py`](percepcao_camera.py) | Percepção pela câmera dos três robôs: detector, profundidade e TF → posição no mapa, em `/missao/observacao`. Descarta além de `percepcao.alcance` |
| [`percepcao_simulada.py`](percepcao_simulada.py) | Substitui a câmera na simulação: publica um alvo quando ele está ao alcance e à vista. Cria os alvos (sorteados ou fixos) e os distratores no Gazebo |
| [`falar.py`](falar.py) | Envia um comando em português a `/missao/comando` e mostra a resposta. Use por `scripts/falar.sh` |

## Lógica (sem ROS)

| Arquivo | O que faz |
| --- | --- |
| [`logica.py`](logica.py) | Memória da missão: robôs e fases, pontos, objetos (não encontrado → localizado → concluído), confirmação por outro robô, estimativas de tempo e prazo de retorno |
| [`ciclo.py`](ciclo.py) | Ciclo de decisão (5 Hz no coordenador): aplica as decisões da LLM, executa as ordens do operador, conduz cada robô (busca, confirmação, volta), filas de saída e de acoplamento, chegada falsa do Nav2, regra de reserva |
| [`orquestrador.py`](orquestrador.py) | A LLM orquestradora: monta o contexto (`MISSAO` + `ESTADO`), restringe as ações possíveis, valida o que ela devolve. Inclui o planejador conjunto de rotas, que é a ferramenta da LLM |
| [`ordem.py`](ordem.py) | Interpreta, sem LLM, as ordens diretas do operador: doca, parar, ir a um lugar, perguntas de estado, pedido novo, troca e remoção de objeto. O que as regras não resolvem vai ao `llm.classificar_comando` (ADR-002) |
| [`llm.py`](llm.py) | Chamada ao servidor `llama.cpp` (JSON com esquema), interpretação do pedido inicial em ids do catálogo e classificação dos comandos que as regras não entendem, com a saída conferida pelo código |
| [`mapa.py`](mapa.py) | Mapa de ocupação: área livre com a folga do robô, alcançabilidade, distâncias pelo caminho, visada, validação de pontos e sorteio de posições |
| [`detectores.py`](detectores.py) | Detectores de imagem, em três modos: `hsv` (ou `cor`, só cor, para as primitivas), `yoloe` (só a classe) e `yoloe_hsv` (classe pelo YOLOE e cor por HSV na máscara); e `nenhum` |
| [`medir_detector.py`](medir_detector.py) | Mede os detectores sobre quadros gravados por `percepcao_camera.py --salvar-quadros`: o que acharam e a latência |
| [`config.py`](config.py) | Lê e valida o YAML da missão: robôs e docas, tempo, catálogo, lugares, percepção, acoplamento |

## Ferramentas

| Arquivo | O que faz |
| --- | --- |
| [`rodada.sh`](rodada.sh) | Uma rodada, dentro do container da simulação ou do laboratório: prepara a frota, liga a percepção (no lab, confere a visão de cada robô ou, com `--sem-visao`, sorteia objetos virtuais), sobe os vigias e roda o coordenador. Use por `scripts/rodada.sh` |
| [`preparar.sh`](preparar.sh) | Confere os robôs acoplados, informa a pose da doca ao AMCL e ativa o Nav2 |
| [`subir_lab.sh`](subir_lab.sh) | No laboratório: localização (AMCL) e Nav2 de cada robô físico no PC, com os launches oficiais ([rodada no laboratório](../docs/laboratorio/rodada-no-laboratorio.md)) |
| [`avaliar.py`](avaliar.py) | Avaliador rápido sem Gazebo: o mesmo ciclo em dezenas de cenários sorteados, para comparar estratégias, parâmetros e a LLM |
| [`desenhar_setores.py`](desenhar_setores.py) | Mapa ampliado com setores, pontos numerados e docas, para conferência humana (`mapas/<mapa>-setores.png`); com `--log`, desenha também uma rodada em `logs/` |
| [`gerar_pontos.py`](gerar_pontos.py) | Gera os pontos de observação e as áreas de busca a partir do mapa (`config/*-pontos.yaml` e a imagem de conferência). Áreas: os `geracao.setores` do YAML (retângulos com nome e descrição), ou k-means sem eles. `folga_pontos` afasta os pontos dos obstáculos e `longe_das_docas`, das docas |
| [`editar_mapa.py`](editar_mapa.py) | Aplica `config/lab-edicoes.yaml` a uma cópia do mapa: apaga polígonos e desenha paredes virtuais. Grava o mapa editado e uma imagem de conferência |
| [`testar_docas.sh`](testar_docas.sh) | Ciclos de undock → aproximação → dock, com tempos. Serve na simulação e no laboratório, um robô por vez |
| [`testar_llm.py`](testar_llm.py) | Banco de perguntas para comparar modelos de LLM na interpretação de pedidos |
| [`medir_comandos.py`](medir_comandos.py) | Comandos do operador fim a fim: cada frase no `Ciclo` real, com o mapa do lab, e o efeito conferido no estado ([registro de 15/12](../docs/registros/2026-12-15-comandos-fim-a-fim/README.md)) |

## Testes

`docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work isac-tb4:humble python3 -m pytest -q -p no:cacheprovider missao`

| Arquivo | Testa |
| --- | --- |
| [`test_logica.py`](test_logica.py) | Estados dos objetos, confirmação, prazo, avistamentos |
| [`test_falhas_nav2.py`](test_falhas_nav2.py) | Falha de navegação do robô (Nav2 que recusa, robô travado) na busca, na confirmação e na ordem: o robô sai da rodada, e os pontos e objetos ficam; aviso de "sem pontos" único; ponto com robô em cima na nova volta (E20, E21) |
| [`test_ciclo.py`](test_ciclo.py) | Ciclo com executores falsos: docas (filas, docas coladas, chegada falsa, ponto de saída) |
| [`test_orquestrador.py`](test_orquestrador.py) | Orquestração com uma LLM falsa: esquema, validação, comandos, perguntas |
| [`test_ordem.py`](test_ordem.py) | Ordens do operador: interpretação e execução |
| [`test_percepcao.py`](test_percepcao.py) | Geometria pixel → mapa da percepção pela câmera |
| [`test_detectores.py`](test_detectores.py) | Detectores com imagens sintéticas: por cor, e YOLOE com e sem cor (com um modelo falso, sem PyTorch) |
| [`test_config.py`](test_config.py) | Herança entre configurações (`base:`) e os dois modos do maze |
| [`test_llm.py`](test_llm.py) | Interpretação do pedido sem servidor: casamento por nome ou atributo e regra de reserva por palavras |
| [`test_vigia.py`](test_vigia.py) | Quando o vigia assume a volta |

## config/

| Arquivo | O que é |
| --- | --- |
| [`maze.yaml`](config/maze.yaml) | Missão na simulação: mapa, docas (a 0,5 m, na parede), tempos, percepção (YOLOE + cor), acoplamento, catálogo, alvos e distratores do Gazebo Fuel |
| [`maze-primitivas.yaml`](config/maze-primitivas.yaml) | Modo só HSV: herda do `maze.yaml` (`base:`) e troca o catálogo, o mundo (cilindros e caixas de cor lisa) e o detector |
| [`maze-pontos.yaml`](config/maze-pontos.yaml) / [`.png`](config/maze-pontos.png) | Pontos de observação e áreas do `maze`, gerados por `gerar_pontos.py` |
| [`maze-lugares.yaml`](config/maze-lugares.yaml) | Lugares com nome, para as ordens "vá até…" |
| [`lab-lugares.yaml`](config/lab-lugares.yaml) | Os mesmos lugares no laboratório: um por setor do `lab.yaml`, com o mesmo nome ("robot2, vá até a junção") |
| [`lab.yaml`](config/lab.yaml) | Missão no laboratório. As docas ainda são provisórias: o coordenador recusa rodar até medi-las ([docas no mapa](../docs/laboratorio/docas-no-mapa.md)) |
| [`lab-edicoes.yaml`](config/lab-edicoes.yaml) | Edições do mapa do laboratório (limite do corredor, áreas espúrias, docas), aplicadas por `editar_mapa.py` |
| [`lab-pontos.yaml`](config/lab-pontos.yaml) / [`.png`](config/lab-pontos.png) | Pontos de observação do laboratório: 37, a 1,8 m, em 6 setores com nome, a ≥ 0,45 m de obstáculos e 1,2 m das docas (09/12, com as docas medidas no `lab.yaml`) |
| [`lab-sim.yaml`](config/lab-sim.yaml) | O laboratório no Gazebo (mundo `lab`, gerado do mapa por `sim/mapa_para_mundo.py`): herda o `lab.yaml`, com as docas medidas em 08/12, a estratégia `corredor` (3 robôs no corredor, porta de um robô por vez) e objetos simulados |
| [`lab-sim-2corr.yaml`](config/lab-sim-2corr.yaml) | Variante do `lab-sim.yaml`: 2 robôs no corredor e 1 na sala |
