# Balanço de 01/12/2026: orquestração pela LLM

Este documento resume o trabalho de 01/12, o estado em que o projeto ficou, os pontos que o trio deve revisar e os próximos passos. Os detalhes técnicos e as medições completas ficam em [Missão completa → Orquestração pela LLM](../sistema/missao-completa.md#orquestração-pela-llm-atualizado-em-01122026) e em [Arquitetura](../sistema/arquitetura.md).

## O que foi feito hoje

1. **Investigação dos problemas da rodada anterior e correções.** Cada problema tem causa medida e teste.

   | # | Sintoma | Causa | Correção |
   | --- | --- | --- | --- |
   | O1 | Pergunta do operador mudava o plano | A LLM respondia e agia na mesma decisão | Quando a consulta é só uma pergunta, o código descarta as ações |
   | O2 | `falar.sh` mostrava a resposta errada | Respostas sem destinatário | Campo `para` em `/missao/resposta` |
   | O4 | Confirmação reatribuída várias vezes ao mesmo robô | A ida ao ponto falhava sem registro, e a regra de reserva escolhia o mesmo robô | O robô que falhou é excluído para aquele objeto; todos os eventos vão para o registro |
   | O5 | LLM parava de responder no meio da rodada | O cache de prompts do `llama-server` chegou a 6,8 GB e o processo foi morto por falta de memória | `--cache-ram 512` em `scripts/llm.sh`; a memória ficou estável em ~950 MB |
   | O6 | Meta de busca abortada logo depois de uma confirmação | O cancelamento da meta antiga chegava depois da meta nova | Cancelamento adiado: a meta nova substitui a antiga pelo Nav2 |

2. **Orquestração em três níveis** (`missao/orquestrador.py`, `ciclo.py`, `logica.py`):
   - A **LLM** recebe o estado da missão inteira e decide com `seguir_plano`, `planejar(robô, rota, foco)`, `buscar`, `confirmar`, `voltar` e `parar`.
   - O **planejador conjunto** é uma ferramenta da LLM: monta rotas de áreas para os três robôs, cobrindo o máximo de pontos no prazo com o menor tempo total.
   - O **agente de cada robô** segue a rota, prefere a área atual e nunca fica parado esperando a LLM.
3. **Gramática restrita pelo estado.** A LLM só pode escolher ações possíveis naquele momento. Por exemplo, `voltar` só fica disponível com ordem do operador, com todos os objetos concluídos ou com prazo de fato apertado. Sem essa restrição, o modelo de 4B decidia pior que a própria ferramenta.
4. **Avaliador com a LLM de verdade** (`missao/avaliar.py --estrategias plano llm --atraso-llm 12 [--pista]`): mede objetos, cobertura, latência e ações recusadas sem abrir o Gazebo.
5. **Rodada orquestrada no Gazebo:** válida, com 3 de 4 objetos, os três robôs acoplados e 120 s de sobra. Uma pergunta do operador no meio da rodada não mudou o plano.
6. **Nó de percepção pela câmera** (`missao/percepcao_camera.py` + `test_percepcao.py`):
   - Publica no mesmo contrato da percepção simulada.
   - A conversão de pixel e profundidade para a posição no mapa está pronta e testada.
   - Falta plugar o detector.
7. **Roteiro da simulação para o real**, camada por camada, em [arquitetura.md](../sistema/arquitetura.md#da-simulação-para-o-mundo-real).
8. **Commits do dia,** de `4cf20fc` a `c0979fd`. Ao todo, 34 testes automáticos passam.

## Resultados medidos

| Onde | Estratégia | Objetos (de 4) | Cobertura | Observação |
| --- | --- | --- | --- | --- |
| Avaliador, 8 cenários, sem pista | `llm` | 3,50 | 87% | ~3,9 ações recusadas por cenário |
| Avaliador, 8 cenários, com pista | `plano` (sem LLM) | 3,62 | 88% | Referência |
| Avaliador, 8 cenários, com pista | `llm` | 3,62 | 92% | Usa a pista para cobrir mais |
| Avaliador, 30 cenários | `gulosa` / `plano` | 3,87 / 3,80 | — | Só para comparação |
| Gazebo, 01/12 | `llm` | 3 | — | Válida; voltou ~80 s cedo (limite já ajustado) |

**Leitura honesta:** no `maze`, as áreas são só posições, sem semântica. Ali a LLM de 4B empata com o planejador, mas não o supera. O ganho dela deve aparecer em três situações:
- áreas com nomes reais, como sala, corredor ou bancada;
- pistas no pedido;
- ordens do operador durante a rodada.

## Como repetir

```bash
./scripts/subir.sh --lidar-hz 10 --create3-hz 10          # Gazebo + 3 robôs + RViz, ~85–96% do tempo real
ISAC_LLM_GPU=1 ISAC_DESTACADO=1 ./scripts/llm.sh           # LLM local na GPU
./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja'
./scripts/falar.sh 'robot1, onde você está?'               # comandos a qualquer momento
./scripts/descer.sh --tudo
```

Avaliador sem Gazebo, com a LLM no ar, num container na rede `isac`:

```bash
python3 missao/avaliar.py missao/config/maze.yaml --cenarios 8 --estrategias plano llm --atraso-llm 12 --pista
```

Testes (34): `docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work isac-tb4:humble python3 -m pytest -q -p no:cacheprovider missao`

## Pontos de revisão para o trio

1. **Limite de "prazo apertado".** Em `missao/orquestrador.py` (`esquema`), `voltar` é oferecido quando `restante < pior_volta + 1,5 × margem`. O valor caiu de 3× para 1,5×, mas ainda não foi conferido no Gazebo. Se os robôs voltarem cedo ou tarde demais, ajuste aqui.
2. **Preferência de área.** O padrão é `foco: fraca`, com as penalidades `(0, 10)` em `Missao.PREFERENCIA`. Áreas exclusivas pioraram muito (2,60 objetos). Se alguém quiser testar outros valores, use o avaliador.
3. **Qualidade do modelo de 4B.** Recusa ~3,9 ações por cenário, às vezes lê errado o tempo e, ao responder perguntas, inventa detalhes (O3, ainda aberto). Decidir se vale trocar de modelo (ver próximos passos).
4. **`missao/config/lab.yaml`.** As docas estão marcadas `provisorio`, e o coordenador recusa rodar com elas até alguém medir as poses reais. Os tópicos da OAK-D em `percepcao.topicos` são suposições: conferir com `ros2 topic list` no robô.
5. **Constantes do ciclo** em `missao/ciclo.py`:

   | Constante | Valor |
   | --- | --- |
   | `ESPERA_ORQUESTRADOR` | 20 s |
   | `REVISAO_PERIODICA` | 60 s |
   | `PAUSA_ACOPLAR` | 5 s |
   | `DOCAS_VIZINHAS` | 2 m |

   Foram medidas no `maze` e podem precisar de ajuste no laboratório.
6. **`.gitignore`.** Tem uma linha local `ref_arquitetura.jpeg` que não foi commitada. Se for uma imagem de referência da arquitetura, vale colocá-la em `docs/` e me mostrar.

## Próximos passos

**Para fechar a semana 1 (simulação):**
1. Repetir a rodada orquestrada com o limite ajustado e **gravá-la**, com o Gazebo e o RViz lado a lado. A rodada válida com a `gulosa` (4/4, 30/11) também serve como prova.
2. Testar um modelo maior e gratuito na orquestração, por exemplo Qwen3-8B Q4: `ISAC_LLM_MODELO=<repo>:<quant> ./scripts/llm.sh`, nos mesmos 8 cenários do avaliador. No notebook, com o Gazebo aberto, pode faltar memória; sem Gazebo, cabe.
3. Fazer o código responder direto às perguntas de estado ("onde está", "o que faz", "quanto falta") com as coordenadas reais. A LLM fica com as ordens e decisões, e o O3 se resolve.

**Lacunas da simulação, levantadas depois deste balanço:** visão nos robôs simulados e comando de ida a um lugar nomeado. Requisitos e propostas em [lacunas de escopo](2026-12-01-lacunas-da-simulacao.md).

**Depois da entrega (a arquitetura já está pronta para receber):**
1. **Mapa do laboratório:** escanear o `mapa_lab_novo` ampliado, com o corredor, e rodar `gerar_pontos.py`. Depois, **dar às áreas os nomes reais** e repetir o avaliador nesse mapa.
2. **Robôs físicos:**
   - seguir o roteiro de [rede da frota](../laboratorio/rede-e-docas-da-frota.md);
   - medir as docas com `missao/testar_docas.sh`;
   - escrever `scripts/subir_lab.sh` no padrão do `up.sh` de Vidal;
   - rodar o coordenador sem `use_sim_time`.
3. **Visão:** implementar o detector em `percepcao_camera.py`, a classe com `detectar(imagem, alvos)`. As opções são YOLO-World/YOLOE com verificação de cor por recorte, ou um VLM. O Qwen3.5-4B já lê imagens com `ISAC_LLM_VISAO=1`.
4. **Latência da LLM no PC do laboratório,** medida com `missao/testar_llm.py`.
