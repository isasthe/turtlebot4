# Relatório de implementação: visão na simulação e ordem do operador

**Data:** 2026-12-01 · **Branch:** `feat_visao_ordem` · **Spec:** [DEFINE](DEFINE.md) · [DESIGN](DESIGN.md) · [ORDEM](ORDEM.md)
**Estado:** implementado e testado sem o simulador (103 testes); validado **em parte** no Gazebo. A sessão foi encerrada no meio da quarta rodada, a pedido do usuário (desligar o PC).

## Resumo

1. **Ordem do operador** (`robotN, vá até X`): sem LLM, por regras. Lugares em arquivo, coordenadas validadas no mapa, vários robôs, quantidade, cancelamento, retomada da rota. Validada no Gazebo: ordem aceita, cumprida e rota retomada.
2. **Pedido novo durante a missão** e **memória de avistamentos**, com substituição de objeto e limite de 4. Só testes sem simulador.
3. **Câmeras na simulação** (`subir.sh --visao`), imagens dos três robôs no RViz, **detector por cor (HSV)** e `rodada.sh --visao`. Validada no Gazebo: 4 de 4 objetos concluídos só por imagem.
4. **Retirada de relato falso** (`retratado`). Só testes sem simulador.
5. Dois defeitos achados nas rodadas e corrigidos: o objeto cortado pela borda da imagem (distrator concluído como alvo) e o **sucesso falso do Nav2**, a causa do E5 (acoplamento que travava).

## Commits (do mais antigo ao mais novo)

| Commit | O quê |
| --- | --- |
| `9caba0f`, `110cbce` | spec: Brainstorm, Define, Design, ORDEM e a emenda 1 |
| `6cba042` | ordem do operador a robôs nomeados, fase `em_ordem`, rota guardada |
| `0d570dc` | ordem por quantidade de robôs (`mande dois robôs…`) |
| `594367f` | pedido novo, avistamentos e substituição de objeto |
| `d23e038` | `--visao`, `--camera-hz`, imagens no RViz, correções do `percepcao_camera.py` |
| `b0d5367`, `1a57d0b` | detector por cor e sua calibração com quadros reais |
| `3e7c6ad`, `ff79ede` | nó de câmera integrado e `rodada.sh --visao` com distratores |
| `166caa9` | `retratar` e `docs/visao.md` |
| `0d2b9a9` | descarta objeto cortado pela borda; guarda do `rodada.sh` |
| `e8e5d8c` | docas a 2,5 m ou mais e layout das câmeras no RViz |
| `66fb149` | não aceita sucesso do Nav2 com o robô longe do destino |

## Rodadas no Gazebo (`evidencias/`)

| # | Configuração | Resultado |
| --- | --- | --- |
| 1 | `--visao`, docas a 0,96 m | 4 de 4 aos 138 s, `FIM valido=True`. **Mas a garrafa foi concluída com a posição de uma caixa amarela distratora** (1,2 m de erro): a ponta da caixa, cortada pela borda, tinha 13 px de largura e passou como cilindro |
| 2 | após `descartar_borda` | 4 de 4 em 107 s; garrafa na posição certa. Interrompida; a caixa teve confirmação divergente de 0,6 a 0,8 m |
| 3 | docas a 2,5 m | 4 de 4 aos 107 s, **`FIM valido=False`**: o `robot2` falhou ao acoplar (3 tentativas) |
| 4 | com a correção do sucesso falso | Ordem aceita aos 10 s e cumprida aos 31,6 s. Um evento `chegada_falsa` (robot1, 11,4 m de distância) mostra a correção agindo. **Interrompida antes do fim** |

### Causa do acoplamento que falhava (E5)
`evidencias/nav2-sucesso-falso-robot2.txt`: ao mandar o `robot2` de volta, o Nav2 registra "goal preemption request" e, **0,16 s depois**, "Reached the goal! Goal succeeded", com o robô a 4,7 m da doca. O término do caminho anterior, já dentro da tolerância, foi dado como o da meta nova. O coordenador mandou o `Dock` de longe, o comportamento ficou preso na Create 3 e as tentativas seguintes foram recusadas ("A docking behavior is already running"). O espaçamento das docas (0,96 m → 2,5 m) **não resolveu**: a hipótese inicial estava errada. A correção é o `_chegada_falsa` em `ciclo.py`.

## Medições

| O quê | Valor |
| --- | --- |
| Tempo real com 3 câmeras a 10 Hz, ociosa | 65% (a documentação dá 85 a 96% sem câmeras); com a missão rodando, cerca de 75% |
| Taxa das câmeras | 29,4 Hz sem `ISAC_CAMERA_HZ`; com 10 Hz, 6,3 a 8,7 Hz em tempo de parede (consistente com 10 Hz simulados) |
| Simulação do usuário antes de reiniciar | 10% do tempo real (sensores a 62 Hz, sem `--lidar-hz` e `--create3-hz`) |
| LLM sob carga (sim, câmeras e detector) | 40 a 51 s por decisão (a documentação dá 2 a 4 s) |
| Erro de posição das detecções (rodada 4) | mediana 0,17 m; p90 0,31 m; garrafa máx. 0,46 m; um outlier do cone a 2,42 m |
| Detecções mais perto de um distrator que do alvo | 4 de 215 na rodada 4 (não investigadas) |
| Cores renderizadas pelo Gazebo (H, S, V) | amarelo 28, 255, 100–130; laranja 22, 255, 100–130; vermelho 0, 163, 151–170; azul 108, 166, 155–174; verde 68, 164, 84; parede 109, 255, 42 |

## Situação dos critérios do DEFINE

| Critérios | Situação |
| --- | --- |
| C1, C2, C4, C6 | Verificados no Gazebo (tópicos, RViz com as 3 câmeras, taxa, TF por robô) |
| C3, C5 | Verificados sem simulador (xacro e testes) |
| C7 (sem `--visao` nada muda) | Implementado, **não comparado** com a linha de base |
| P1, P2, P5, P6, P7 | Implementados; P1, P2, P6 e P7 vistos no Gazebo. P1 sem a prova de remover a seção `simulacao`; P5 nunca disparou (todas as detecções passaram) |
| P3 (erro ≤ 0,25 m em 90%) | **Não atingido no p90**: mediana 0,17 m, p90 0,31 m |
| P4 (distrator não conclui alvo) | Violado na rodada 1, corrigido; sem violação nas rodadas 2 a 4, que não terminaram todas |
| P8 (`retratado`) | Só testes sem simulador |
| P9 (`percepcao_indisponivel`) | **Não implementado** |
| P10 (tempo real ≥ 70%) | **Não atingido ocioso** (65%); ~75% com a missão |
| P11 (`FIM valido=True` em 4 de 5) | **Não atingido**: 1 válida de 3 completas, por causa do E5 (corrigido, não reconfirmado) |
| O1, O4, O11 | Verificados no Gazebo |
| O2 a O3, O5 a O10, O12 a O14 | Só testes sem simulador |
| R1, R2 | Verificados no mapa real: `(3, 5)` é recusado por estar perto de um obstáculo |
| Q1 a Q10 | Só testes sem simulador |

## Não implementado ou adiado
- **P9** e os recortes PNG de evidência por evento.
- **YOLOE, YOLO-World e Qwen com visão:** a comparação foi só de pesquisa e documentação. O detector por cor foi escolhido para os cilindros do Gazebo, que esses modelos não distinguem pela cor. O PyTorch (CPU) está em `.cache/visao/pylibs` (929 MB, fora do Git); a instalação do Ultralytics não terminou (cuidado: instalar com `--no-deps` para não puxar o PyTorch com CUDA).
- **Ação `ir_ate` pela LLM** para frases livres (passo 2 da ordem) e lugares em `lab.yaml`.
- **Mudança no prompt do orquestrador:** nenhuma. Os campos novos (`em_ordem`, `ordem_do_operador`, `avistados_fora_do_pedido`) não estão explicados no prompt; decidir só se os logs mostrarem recusas por isso.

## Limites conhecidos
- A **caneca branca** não é detectável por HSV: renderiza em V 159–178, mais escura que o chão (198) e o teto (218). Travado por um teste. Trocar a cor desse alvo se for preciso.
- O detector só serve a objetos de cor lisa e forma de cilindro em pé (`deteccao.proporcao`).
- O acerto no Gazebo não comprova acerto na sala: falta testar com imagens reais da OAK-D.
- Uma pergunta ao orquestrador pode ficar sem resposta por mais de 90 s com a simulação carregada (LLM lenta).

## Como retomar
1. `./scripts/subir.sh --lidar-hz 10 --create3-hz 10 --visao --camera-hz 10` (sem as taxas, a simulação roda a ~10% do tempo real).
2. Rodar `./scripts/rodada.sh 'Encontre a garrafa amarela, a caixa vermelha, a mochila azul e o cone laranja' --visao` e conferir o acoplamento dos três com a correção do sucesso falso.
3. No meio da rodada, testar `falar.sh`: cancelar uma ordem, vários robôs, `procure também a bola` (avistamento), `troque o cone pela bola`.
4. Repetir 5 rodadas para medir o P11 e calcular o P3 por encontro.
5. Decidir sobre o prompt do orquestrador e sobre trocar a cor da caneca.

## Como ver o que foi feito
- Código: `missao/ordem.py`, `missao/detectores.py`, `missao/ciclo.py`, `missao/logica.py`, `missao/percepcao_camera.py`, `missao/percepcao_simulada.py`.
- Testes: `docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:/work" -w /work isac-tb4:humble python3 -m pytest -q -p no:cacheprovider missao`
- Guias: [visão na simulação](../../../visao/visao.md) e [comandos do operador](../../sistema/missao-completa.md#comandos-do-operador-durante-a-missão).
