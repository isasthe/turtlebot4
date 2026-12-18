# Mapa do código

O código fica onde roda, fora de `entregaveis/`. Cada pasta tem um `README.md` com o papel de cada arquivo.

## O que roda numa rodada no laboratório

O comando `./scripts/painel.sh robot1 robot2 robot3` chama, nesta ordem:

| Etapa | Arquivo | O que faz |
| --- | --- | --- |
| Container e painel | [`scripts/painel.sh`](../../scripts/painel.sh), [`scripts/lab.sh`](../../scripts/lab.sh), [`painel/painel.py`](../../painel/painel.py) | Sobe o container `isac-lab` (imagem `isac-tb4:humble`, rede do PC, cliente do servidor de descoberta de cada robô) e o painel web |
| Ambiente | [`scripts/ambiente_lab.sh`](../../scripts/ambiente_lab.sh) | Passos idempotentes, com ✅/❌ por robô em `logs/ambiente-*.jsonl` |
| LLM | [`scripts/llm.sh`](../../scripts/llm.sh) | `llama-server` com o Qwen3.5-4B (Q4_K_M) no container `isac-llm`, em `127.0.0.1:8080` |
| Câmera | `ambiente_lab.sh`, passo `camera` | Ajusta em memória, por `ssh`, o driver de fábrica da OAK-D: prévia 640 a 10 Hz e profundidade 640×360 a 5 Hz |
| Localização e Nav2 | [`missao/subir_lab.sh`](../../missao/subir_lab.sh), [`missao/nav2_lab.launch.py`](../../missao/nav2_lab.launch.py) | AMCL e Nav2 de cada robô no PC, com os launches oficiais do TurtleBot 4 e o mapa do `lab.yaml` |
| Conferência | [`scripts/conferir_robos.sh`](../../scripts/conferir_robos.sh), [`missao/conferir.py`](../../missao/conferir.py) | `odom`, `dock_status` e TF de cada robô chegando ao PC; coleta B6 de quem falha |
| Rodada | [`missao/rodada.sh`](../../missao/rodada.sh) | Sobe o resto e espera o pedido |
| Preparação | [`missao/preparar.sh`](../../missao/preparar.sh), [`sim/retomar_nav2.py`](../../sim/retomar_nav2.py) | Confere os robôs acoplados, dá a pose inicial pela doca e ativa o Nav2; quem não ativa fica fora |
| Visão | [`visao/no_pc.py`](../../visao/no_pc.py), [`visao/comum.py`](../../visao/comum.py) | YOLO no PC sobre a prévia de cada robô, posição no mapa pela profundidade (ou pelo chão) e filtros por classe, largura e cor |
| Vigias | [`missao/vigia.py`](../../missao/vigia.py) | Um por robô: leva o robô à doca se o coordenador calar |
| Coordenador | [`missao/coordenador.py`](../../missao/coordenador.py) | Nó ROS 2: as ações de cada robô, as observações, os comandos, o estado e o registro |
| Decisão | [`missao/ciclo.py`](../../missao/ciclo.py), [`missao/logica.py`](../../missao/logica.py) | O ciclo a 5 Hz e a memória da missão (objetos, pontos, fases, confirmação no setor) |
| LLM | [`missao/orquestrador.py`](../../missao/orquestrador.py), [`missao/llm.py`](../../missao/llm.py), [`missao/ordem.py`](../../missao/ordem.py) | O orquestrador (ações e planejador de rotas), o classificador de frases e as ordens resolvidas pelo código |
| Pedido de cores e tipos | [`missao/detectores.py`](../../missao/detectores.py) | Cores pedidas por objeto |
| Configuração | [`missao/config.py`](../../missao/config.py), [`missao/config/lab.yaml`](../../missao/config/lab.yaml), [`missao/config/lab-pontos.yaml`](../../missao/config/lab-pontos.yaml), [`missao/config/lab-lugares.yaml`](../../missao/config/lab-lugares.yaml) | Mapa, docas, setores, pontos de busca, lugares com nome, catálogo, tempos, tolerância e alcance |
| Mapa | [`mapas/lab_20261217_editado.yaml`](../../mapas/lab_20261217_editado.yaml) | O mapa único dos três robôs ([como foi feito](../../docs/laboratorio/mapa-do-laboratorio.md)) |

## Pastas

| Pasta | Conteúdo |
| --- | --- |
| [`missao/`](../../missao/README.md) | Coordenador, lógica, LLM, vigias, configurações e testes. O mesmo código roda na simulação e no laboratório; muda só o YAML |
| [`visao/`](../../visao/README.md) | Visão no PC (`no_pc.py`), as medições no robô real (`visao.md`) e o caminho legado da visão na câmera (`--visao robo`) |
| [`painel/`](../../painel/painel.py) | Painel web: mapa, conversa, decisões e reprodução de rodadas gravadas ([guia](../../docs/guias/painel.md)) |
| [`scripts/`](../../scripts/README.md) | Subir, descer, conversar, conferir; IPs e calibração dos robôs (`robos.sh`) |
| [`sim/`](../../sim/README.md) | Simulação no Gazebo, com o mesmo coordenador; o `retomar_nav2.py` também serve ao laboratório |
| [`mapas/`](../../mapas/README.md) | O mapa do laboratório: o do SLAM e o editado que a missão usa |
| [`treino_visao/`](../../treino_visao/huggingface/README.md) | O ajuste fino do YOLO11n com o cubo mágico: código, resultados e o cartão do modelo |
| [`docker/`](../../docker/Dockerfile) | A imagem ROS 2 Humble do PC |
| [`config/`](../../config/) | DDS da simulação e parâmetros do SLAM |
| [`docs/`](../../docs/README.md) | Apoio: decisões (ADRs), sistema, guias, laboratório e registros citados no relatório |
| [`specs/`](../../specs/README.md) | Especificações das correções depois da apresentação de 11/12 e da investigação das quedas na subida |

## Testes

```bash
docker run --rm --network none -v $PWD:/w -w /w -e PYTHONDONTWRITEBYTECODE=1 isac-tb4:humble \
  bash -c "source /opt/ros/humble/setup.bash && python3 -m pytest -q -p no:cacheprovider"
```

São 20 arquivos `test_*.py` em `missao/`, `painel/` e `visao/`. Os testes sem ROS cobrem a lógica, o ciclo com executores falsos, o orquestrador com uma LLM falsa, as ordens, a visão, o painel e as configurações.
