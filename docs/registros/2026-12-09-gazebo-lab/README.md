# Laboratório no Gazebo: corredor primeiro, volta por prazo e porta (09/12)

> Nota (10/12): os arquivos intermediários citados abaixo (`rodadas-v1.txt`, `falhas-v1.txt`, `dados-v1/`) foram removidos para enxugar o repositório; ficam no histórico do Git (commit anterior a esta nota).

Primeiros testes da missão no **mundo do laboratório** (o mapa final extrudado, `sim/mapa_para_mundo.py`),
com três robôs, Nav2 completo e percepção simulada (posição real dos objetos, sem câmera nem LLM).
Objetivo: medir o que o avaliador 2D não vê (volta às docas, porta, robôs juntos no corredor) e
comparar **3 robôs no corredor** (`lab-sim.yaml`) com **2 no corredor e 1 na sala** (`lab-sim-2corr.yaml`).

## Como reproduzir

```bash
./scripts/sim.sh python3 /work/sim/mapa_para_mundo.py /work/mapas/lab_final_editado.yaml /work/sim/mundos/lab.sdf
bash docs/registros/2026-12-09-gazebo-lab/rodadas.sh 11 22 33     # sobe a frota se preciso; ~1 h
python3 docs/registros/2026-12-09-gazebo-lab/analisar.py docs/registros/2026-12-09-gazebo-lab/rodadas.txt
./scripts/sim.sh python3 /work/docs/registros/2026-12-09-gazebo-lab/comparar_avaliador.py docs/registros/2026-12-09-gazebo-lab/rodadas.txt
```

| Arquivo | O que é |
| --- | --- |
| `rodadas.sh` | As duas variantes com as mesmas sementes, uma rodada atrás da outra, sem reiniciar o Gazebo (o `preparar.sh` confere as docas e reinicia o AMCL); reinicia se uma rodada não começa ou termina inválida |
| `analisar.py` | Por rodada: resultado, ordem de saída, volta de cada robô (real × estimada, navegar, acoplar), esperas na porta, falhas, erro do AMCL |
| `comparar_avaliador.py` | Os mesmos cenários no avaliador |
| `margem.py` | Margem e tempo de acoplar da conta da volta, no avaliador calibrado |
| `rodadas-v1.txt`, `dados-v1/` | 1ª bateria (porta no lugar errado, sem prazo para o dono da porta) |
| `rodadas.txt`, `dados/` | 2ª bateria (porta corrigida, prazo da porta, erro do AMCL) |

## 1. Velocidade da simulação

| Mundo | Tempo real |
| --- | --- |
| 857 caixas, cada uma com seu visual | 30% |
| Sem as caixas (só para isolar) | 103% |
| Caixas só de colisão | 96% |
| **Colisão em caixas + visual numa malha só** | **100%** |
| Idem, `--tempo-real 3 --passo 0.006` | **146%** |

Os três lidares desenhando 857 objetos eram o gargalo. Com o passo de 0,006 s, o acoplamento funcionou em todas as rodadas.

## 2. Volta às docas (o que a margem precisa cobrir)

Medido nas rodadas da 1ª bateria e na de fumaça (`dados-v1/`):

| | Conta da missão | Gazebo |
| --- | --- | --- |
| Acoplar | 40 s × (1 + 2 docas coladas) = 120 s | **11–16 s** por robô; fila ≤ ~8 s |
| Navegar até a doca | 0,2 m/s × 1,1 | coerente com 0,2 m/s |
| Volta inteira | 85–270 s | **25–135 s** (0,4–0,5 da estimativa) |

No avaliador calibrado (0,2 m/s, acoplar 14 s; `margem.py`, 40 cenários), a folga que sobra quando o
prazo manda voltar é de 81 s com a conta de hoje, 37 s com **acoplar 20 s e margem 30 s**, e 2 s com
15/10. Recomendação: **`acoplar: 20`, `margem: 30`** na simulação. No `lab.yaml` dos robôs reais, o
acoplar fica em 40 até medir o real.

## 3. Avaliador × Gazebo nos mesmos cenários

Com a navegação limpa, o avaliador fica a ~10% do Gazebo (tempos e ordem dos objetos), um pouco
pessimista. Quando o Nav2 trava (porta, canto, três robôs juntos), o Gazebo é bem pior (504 × 432 s;
uma missão inválida de 1494 s × válida de 526 s) e o avaliador não vê. **Regra:** tempo e cobertura no
avaliador; riscos de navegação só no Gazebo (ou no real).

## 4. Problemas de navegação que o Gazebo revelou (1ª bateria)

1. **A porta dos estudos estava 1 m fora do lugar.** O (−27,1, −7,8) é a quina da parede; a abertura
   real tem **0,70 m entre x −26,40 e −25,75**, centro **(−26,07, −7,75)**. Corrigido nos YAMLs.
2. **Um robô travou dentro da porta** voltando à doca ("No valid trajectories", "Trajectory Hits
   Obstacle" no DWB) e, como dono da porta, segurou outro robô por ~12 min. Agora quem segura a porta
   por mais de 60 s a perde (`PORTA_MAX`).
3. **AMCL ~0,3 m fora** com os robôs parados nas docas (Gazebo: robôs exatamente nas docas). Numa porta
   com 17 cm de sobra por lado, isso basta para o planejador local recusar a passagem. Suspeito principal
   do travamento; medido em toda a 2ª bateria (`sim/erro_amcl.py`).
4. **Um robô preso num canto do fundo do corredor** (x −44,4, junto à parede, entre pés de mesa e
   cadeira): ponto de busca perto demais da bagunça. Os pontos usam folga de 0,20 m.

## 5. 3 × 2 robôs no corredor

1ª bateria (5 rodadas; `python3 analisar.py rodadas-v1.txt`):

| Variante | Válidas | Objetos | Falhas de navegação |
| --- | --- | --- | --- |
| 3 no corredor | 2/3 | 3,67 | 19, 7 e 0 |
| 2 no corredor + 1 na sala | 2/2 | 4,00 | 0 e 0 |

A 2ª bateria está na seção 6.

## 6. 2ª bateria (porta corrigida, prazo da porta) e a causa das falhas

`python3 analisar.py rodadas.txt` (6 rodadas, sementes 11, 22 e 33):

| Variante | Válidas | Objetos | Falhas de navegação por rodada |
| --- | --- | --- | --- |
| 3 no corredor | 1/3 | 3,67 | 10, 22 e 0 |
| 2 no corredor + 1 na sala | 1/3 | 3,33 | 17, 0 e 1 (com dois robôs levando ~10 min para voltar) |

Somando as duas baterias: **3 no corredor, 3/6 válidas; 2 no corredor, 3/5.** A porta não travou
mais ninguém (espera de 0 a 13 s por rodada).

**O erro do AMCL medido aqui não vale.** O `erro_amcl.py` lê a pose real com `ign model`, ~1 s por
robô e um depois do outro: compara a estimativa do AMCL com uma pose real tirada até ~2 s depois, o que
dá ~0,5 m de "erro" falso a 0,25 m/s (os `*-amcl.csv` têm a coluna `idade_s`; parado, o erro é de
0,01–0,09 m). **A localização não se perde andando.** Fica de pé só o erro de ~0,3 m depois de acoplar.

**A causa das falhas são os pontos de busca em lugares apertados.** Falhas de navegação ("No valid
trajectories", metas abortadas) por ponto, nas duas baterias:

| Ponto | Onde | Falhas |
| --- | --- | --- |
| 37 (−44,0, −11,5) | Fundo do corredor, junto à parede, entre pés de mesa | 4 |
| 21, 22, 28 (x −24 a −25,7, y −8,9 a −10) | Junção a leste da porta, entre móveis | 2 + 3 + 3 |
| 9, 10 (−26,6, −4,7) e (−25,5, −5,1) | Sala, perto da porta pelo lado de dentro | 3 + 3 |
| outros 6 pontos | — | 1–2 cada |

Os pontos são gerados com folga de 0,20 m (`geracao.raio_robo`), mas o Nav2 do TurtleBot 4 usa raio de
0,175 m e inflação de 0,45 m: o robô se encurrala para chegar a eles, ou não chega. É o mesmo
problema dos cantos com pés de cadeira no laboratório.

**Conclusões:**
1. **3 × 2 no corredor fica inconclusivo no Gazebo:** as falhas vêm dos pontos, não de robôs juntos. No
   tempo (avaliador), as duas empatam. **Padrão: 2 no corredor e 1 na sala** (menos robôs no
   corredor estreito, um perto das docas).
2. **Próxima correção (quando liberada): folga maior para os pontos de busca** (~0,35 m dos obstáculos),
   mantendo 0,20 m para o caminho, que precisa passar pela porta de 0,70 m. Depois, repetir esta bateria.
3. Para medir a localização de verdade, ler a pose real pelo `/world/lab/dynamic_pose/info` (todas de uma vez), não pelo `ign model`.
