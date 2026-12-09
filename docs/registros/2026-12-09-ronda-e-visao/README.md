# 09/12: ronda, campo de visão, alcance, setores e plano da porta

Estudo sem robô. Mapa `lab_final_editado`; docas provisórias de 08/12 (`mapas/pontos_doca.md`): (−21,99, −3,96), (−22,02, −3,17) e (−22,12, −2,61). Continua os [estudos de setores de 07/12](../2026-12-07-setores-do-mapa/README.md).

**Pergunta:** a que distância o robô precisa enxergar um objeto para achá-lo em qualquer canto, e como isso muda os pontos, os setores e o tempo?

## 1. O que o robô enxerga parado nos pontos (`visibilidade.py`)

Para cada célula do chão livre (107 m²), o script calcula a menor distância até um ponto de observação que a vê sem parede no meio. A câmera tem 70° de campo de visão. Três modos de olhar em cada ponto:
- **1 vista:** só a direção do ponto, como a missão faz hoje;
- **3 vistas:** −60°, 0° e +60°;
- **volta:** 360°.

Resultado completo em `visibilidade.txt`.

| Espaçamento | Pontos | Modo | Chão visto a ≤ 1,0 m | ≤ 1,5 m | ≤ 2,0 m | 95% do chão a até |
| --- | --- | --- | --- | --- | --- | --- |
| 1,2 m | 103 | 1 vista | 49% | 73% | 84% | nunca (sobra canto cego) |
| 1,2 m | 103 | 3 vistas | 83% | 93% | 96% | 1,8 m |
| 1,2 m | 103 | volta | 97% | 99% | 99% | **0,9 m** |
| 1,5 m | 65 | volta | 93% | 97% | 99% | 1,1 m |
| 1,8 m | 48 | 1 vista | 26% | 48% | 66% | nunca |
| 1,8 m | 48 | 3 vistas | 55% | 80% | 91% | 3,0 m |
| 1,8 m | 48 | volta | 88% | 96% | 98% | **1,4 m** |

- **Olhando numa direção só, o robô parado não vê boa parte do chão:** 48–73% a 1,5 m, conforme o espaçamento. Sobram cantos cegos que nenhum alcance resolve.
- **Com uma volta em cada ponto**, pontos a 1,8 m cobrem 95% do chão a até 1,4 m. Ou seja: **o detector precisa reconhecer cada objeto a ~1,5 m**.
- **Onde ficam os cegos:** atrás da bancada da sala, no canto da sala perto da porta, colados às paredes e em faixas entre os pontos do corredor (imagem `cegos-1.8m-3vistas-1.5m.png`, vermelho = não visto a ≤ 1,5 m com 3 vistas).

## 2. Efeito no tempo da missão (`ronda.py`)

Avaliador com 20 cenários, 4 objetos, 0,2 m/s, docas medidas e 5 setores à mão. O `ronda.py` acrescenta ao avaliador o que ele não tinha: **parar e girar 360° em cada ponto de busca** (10 s; sem giro, o robô segue direto). O avaliador continua contando o que o robô vê andando, o que é otimista para a câmera real. Resultado completo em `resultados/ronda.txt`.

Tempo médio até os três reacoplarem com os 4 objetos concluídos (o limite é 600 s), e em quantos cenários os 4 foram concluídos:

| Espaçamento | Alcance | Giro | `particao` | `plano` |
| --- | --- | --- | --- | --- |
| 1,8 m | 1,0 m | não | 582 s, 11/20 | 580 s, 10/20 |
| 1,8 m | 1,0 m | sim | 593 s, 11/20 | 632 s, 11/20 |
| 1,8 m | 1,5 m | não | 439 s, 18/20 | 491 s, 16/20 |
| 1,8 m | **1,5 m** | **sim** | **454 s, 20/20** | 545 s, 19/20 |
| 1,8 m | 2,0 m | não | 397 s, 20/20 | 439 s, 20/20 |
| 1,8 m | 2,0 m | sim | 415 s, 20/20 | 530 s, 19/20 |
| 1,2 m | 1,5 m | não | 467 s, 20/20 | 505 s, 19/20 |
| 1,2 m | 1,5 m | sim | 572 s, 19/20 | 669 s, 20/20 |
| 1,2 m | 1,0 m | sim | 635 s, 17/20 | 700 s, 16/20 |

1. **O alcance real do detector manda em tudo.** A 1,0 m, nenhuma combinação acha os 4 objetos com segurança (10 a 18 de 20) e quase todas passam do prazo. De 1,5 m para cima, cabe. **Medir o alcance (D4) é a medição mais importante que falta.**
2. **1,8 m com giro** é a melhor combinação se o alcance for ≥ 1,5 m: 20/20 a 454 s. O giro custa ~15 s no total e compra a robustez do item 1 (sem ele, a cobertura parada cai para 48%).
3. **1,2 m com giro é lento demais:** 103 pontos × 10 s de giro levam a 572–700 s.
4. **A `particao` (uma região por robô) ganhou do `plano` em quase todas as linhas**, por 40 a 120 s. Confirma os estudos de 07/12.

## 3. Os setores, revistos

O `lab-pontos.yaml` da `main` **ainda é do mapa antigo** (`mapa_lab_novo`), e as docas do `lab.yaml` estão em (−0,2, 0,1), que é posição do mapa antigo. Antes de rodar no laboratório, os pontos precisam ser regerados (tarefa A4).

Os 5 setores à mão (sala oeste e leste, junção, corredor centro e oeste) fazem sentido pela geometria. O ponto fraco é o **equilíbrio entre robôs**. Estimativa com 1,8 m, giro de 10 s e 0,2 m/s (~19 s por ponto):

| Robô | Setores | Pontos | Ida + volta | Total (com saída e acoplamento, ~50 s) |
| --- | --- | --- | --- | --- |
| Sala | sala oeste + leste | 17 | ~0 | ~370 s |
| Meio | junção + corredor centro | 18 | ~100 s | ~490 s |
| Fundo | corredor oeste | 13 | ~275 s | ~575 s |

O robô do fundo é o gargalo: só a ida e a volta (27 m cada) levam ~275 s. **Proposta:** puxar a divisa do corredor oeste para x ≈ −42, deixando ~8–9 pontos para o robô do fundo e passando os outros ao do meio, e definir a divisão inicial **por setor nomeado** no YAML, não por k-means. O k-means da `particao` atual mede distância em linha reta e pode atravessar a porta. Conferir os números no avaliador quando o C1 existir.

## 4. Plano da porta (a implementar depois do C1)

**O problema:** a porta tem ~0,70 m livres e passa um robô por vez. Nos estudos, ela foi cruzada ~5,4 a 6 vezes por missão. O Nav2 não coordena robôs entre si: dois robôs de frente na porta abortam ou travam.

**De onde vêm as travessias, com a partição:**
- saída dos dois robôs do corredor (2): já saem um de cada vez, pela fila de desacoplar das docas coladas;
- volta dos dois (2): mesmo sentido, um atrás do outro;
- confirmações e ajuda entre lados (~1,4): **são as perigosas**, porque podem ser de frente.

**Proposta em duas fases, do mais simples ao necessário (lei de Gall):**

1. **Fase 1, sem mecanismo novo:**
   - partição sala × corredor por setor nomeado (C1): o robô da sala não sai;
   - o verificador já é escolhido pelo menor tempo de caminho (`logica.escolher_verificador`), então tende a ser do mesmo lado; deixar explícito que um robô do mesmo lado tem preferência;
   - a volta mantém a fila de acoplamento que já existe.
   - **Medir** no avaliador quantas travessias de frente sobram (métrica "2+ robôs na porta" do `estudo2.py`).
2. **Fase 2, só se a fase 1 deixar travessias de frente** (ou se aparecerem no laboratório): uma **trava da porta** no coordenador, no modelo da fila das docas:
   - um ponto de espera de cada lado da porta;
   - antes de mandar uma meta do outro lado, se a porta estiver ocupada, o robô vai ao ponto de espera do seu lado;
   - a trava é liberada quando o robô que passou está a mais de ~1 m da porta, do outro lado, ou quando a meta dele falha;
   - estimativa de 40 a 60 linhas em `ciclo.py`, mais um teste com executores falsos.

**Fica de fora:** resolver a porta pela LLM. Ela é lenta (segundos) e pode errar, e uma regra de segurança precisa valer sempre ([ADR-007](../../../../docs/decisoes/ADR-007-llm-fora-do-laco-de-controle.md) no repositório do Roberto).

## Limites

- **Detecção ideal:** o avaliador e a análise de visibilidade supõem que um objeto ao alcance e no campo de visão é sempre detectado. O modelo real viu o cubo em 21–39% dos quadros.
- O giro de 10 s é estimado: o Nav2 `spin` do TurtleBot 4 não foi medido.
- Velocidade de 0,2 m/s e 40 s para acoplar: valores do `lab.yaml`, não medidos no laboratório.

## Reproduzir

No container `isac-tb4:humble`, a partir da raiz do repositório:

```bash
R=docs/registros/2026-12-09-ronda-e-visao
python3 $R/visibilidade.py                               # ~3 min
python3 $R/ronda.py $R/exemplo-cfg.yaml 10 particao plano  # 1,8 m, alcance 1,5 m, giro de 10 s
```

Para outras combinações, copie `exemplo-cfg.yaml` e mude `percepcao.alcance` e `geracao.espacamento`. O `ronda.py` grava o `pontos-k5.yaml` na pasta da configuração.

## 5. Quem fica com o quê: divisões comparadas (`divisoes.py`, 09/12, noite)

Mesmo avaliador da seção 2 (pontos a 1,8 m, alcance de 1,5 m, giro de 10 s), estratégia `particao` com a região de cada robô dada por regra. O robot1 sai primeiro e tem a doca mais perto da porta. Resultado completo em `resultados/divisoes.txt`.

| Divisão | Todos os 4 | Tempo médio | Pior | No prazo (≤ 600 s) | Travessias da porta |
| --- | --- | --- | --- | --- | --- |
| **k-means atual:** robot3 = sala + junção (25 pts); robot1 = corredor x −40 a −31 (12); robot2 = fundo, x < −42 (11) | 20/20 | **454 s** | 666 s | **19/20** | 5,0 |
| 1 na sala, 2 no corredor, divisa x = −42 | 19/20 | 480 s | 720 s | 18/20 | 6,0 |
| Igual, mas o primeiro a sair vai ao meio, não ao fundo | 18/20 | 495 s | 720 s | 17/20 | 5,0 |
| 1 na sala, 2 no corredor, divisa x = −39 | 18/20 | 499 s | 720 s | 16/20 | 5,0 |
| 1 na sala, 2 no corredor, divisa x = −35 | 20/20 | 490 s | 658 s | 16/20 | 6,0 |
| 2 na sala, 1 no corredor | 19/20 | 557 s | 720 s | 14/20 | 6,0 |
| **Só 2 robôs:** 1 na sala, 1 no corredor | 19/20 | 655 s | 720 s | **3/20** | 6,0 |

- **Dois robôs não dão conta** do laboratório em 10 min com giro e alcance de 1,5 m (3/20 no prazo).
- **Dois no corredor não é desperdício:** o lado do corredor tem 31 dos 48 pontos (65%) e toda a distância. Pôr dois na sala é ~100 s pior.
- **O melhor foi o robô da sala levar também a junção**, o trecho largo logo depois da porta (2,7 m). Ele termina a sala cedo, e a junção está ao lado. Os outros dois dividem o corredor perto de x ≈ −41.
- **A ordem de saída pesa pouco** (~15 s, dentro do ruído de 20 cenários): mandar o primeiro ao fundo é um pouco melhor.
- **Travessias:** 5 a 6 por missão em todas as divisões. Saídas e voltas dão 4; o resto vem de confirmação e ajuda entre lados. O robô que só tem a sala também cruza, quando vai ajudar ou confirmar no corredor.

## 6. A divisão da equipe × onde estão os objetos (`cenarios.py`, 09/12, noite)

**Ideia da equipe:**
- um robô (o primeiro a sair, robot1) vai **direto ao fim do corredor** e volta varrendo em direção à porta;
- os outros dois dividem a **sala**, um de cada lado da bancada;
- **quem sai da sala para confirmar um objeto no corredor fica ajudando ali**, com o trecho do corredor mais perto da porta, e o outro robô da sala herda os pontos que ele deixou;
- quem termina a sua parte ajuda os outros.

**Objetos em quatro situações:**
- espalhados (como o avaliador);
- **cantos**: a até 0,3 m de parede ou móvel;
- 3 na sala e 1 no corredor;
- 1 na sala e 3 no corredor.

São 30 cenários por linha, com parada e giro de 10 s em cada ponto, alcance de 1,5 m e pontos a 1,8 m (salvo indicação). Resultado completo em `resultados/cenarios.txt`.

Os números são cenários **no prazo (≤ 600 s)** de 30, seguidos do tempo médio:

| Divisão | Espalhados | Cantos | 3 na sala | 3 no corredor |
| --- | --- | --- | --- | --- |
| k-means de hoje (sala + junção / meio / fundo) | **30**, 460 s | 13, 607 s | 26, 472 s | 29, **437 s** |
| Mesma divisão, por regra | 28, 475 s | 13, 616 s | 26, 470 s | 29, 448 s |
| Equipe, mas o robô do corredor começa pelo ponto mais perto | 24, 548 s | 11, 619 s | 23, 486 s | 20, 559 s |
| Equipe: robô do corredor vai ao fundo primeiro | 28, 479 s | 16, 610 s | 29, **426 s** | 29, 472 s |
| **Equipe: fundo primeiro + quem confirma fica ajudando** | **30**, 473 s | **16**, 605 s | **29**, 431 s | **30**, 457 s |

Com pontos mais juntos (só as duas melhores divisões; cenários no prazo / todos os 4 achados, de 30):

| Espaçamento | Divisão | Espalhados | Cantos |
| --- | --- | --- | --- |
| 1,8 m (48 pts) | equipe + ajuda | 30 / 30 | 16 / 16 |
| 1,8 m | k-means | 30 / 30 | 13 / 18 |
| **1,5 m (65 pts)** | **equipe + ajuda** | **30 / 30** | **20 / 21** |
| 1,5 m | k-means | 29 / 29 | 16 / 23 |
| 1,2 m (103 pts) | equipe + ajuda | 26 / 30 | 18 / 26 |
| 1,2 m | k-means | 11 / 30 | 7 / 26 |

1. **A divisão da equipe com "ir ao fundo primeiro" e "quem confirma fica ajudando" foi a mais robusta:** a melhor ou empatada em cenários no prazo nas quatro situações. O k-means ganha por 10–20 s quando os objetos estão espalhados ou no corredor (dentro do ruído), mas perde quando estão na sala (26 contra 29) e nos cantos.
2. **"Ir ao fundo primeiro" pesa muito:** começando pelo ponto mais perto, o robô do corredor perde 70–90 s. Indo ao fundo, a volta varrendo termina perto da porta e das docas.
3. **"Quem confirma fica ajudando" ganha pouco em tempo**, mas tira os cenários que estouravam (28 → 30 espalhados; 29 → 30 no corredor) e corta travessias da porta quando os objetos estão no corredor (média de 7 para 5).
4. **Cantos são o ponto fraco, para qualquer divisão:** com 1,8 m, ~13% dos objetos nunca são vistos (16 de 120 num diagnóstico), e só 4 de 120 foram vistos sem conseguir confirmação. É cobertura, não divisão. **1,5 m é o meio-termo:** melhora os cantos (16 → 20 no prazo) sem piorar os espalhados. Com 1,2 m o giro em 103 pontos estoura o tempo.
5. **Mais pontos derrubam o k-means** (1,2 m: 11/30 no prazo) e quase não afetam a divisão da equipe (26/30). Uma divisão fixa e com ordem planejada aguenta melhor o aumento de trabalho.

**O que este modelo não captura:**
- **Cadeiras:** o mapa do lidar só tem as pernas. Um objeto entre cadeiras, ou embaixo de uma, fica mais escondido do que o avaliador supõe.
- **Detecção ideal:** objeto ao alcance e no campo de visão é sempre detectado.
- A porta segue sem disputa real: os robôs se atravessam no avaliador.

## 7. Hipóteses variadas, objetos atrás de cadeira e porta de um robô por vez (`hipoteses.py`, `vistas_cadeira.py`)

**O que mudou em relação à seção 6:**
- **Objeto atrás de cadeira:** fica a até 0,4 m de um móvel. Uma barra que o mapa não mostra bloqueia metade dos lados (180°; na versão "dura", 240°), e a câmera acerta só 50% das olhadas (30% na dura).
- **Porta de um robô por vez:** quem chega a 0,6 m da porta ocupada espera, e a espera é medida.
- **Segunda volta (`+2v`):** acabados os pontos e faltando objeto, os robôs refazem a busca por uma grade deslocada meio espaçamento, para olhar de outro lado.

**Hipóteses testadas** (66 combinações principais + 30 com a segunda volta, 30 cenários cada; os números estão em `resultados/hipoteses*.txt`):
- `equipe`: a da seção 6;
- `longe-sala`: o robô mais longe da porta sai primeiro e fica com a sala toda, sem atrapalhar a saída dos outros; robot1 no fundo, robot2 no meio;
- `2corr-fundo`: dois robôs no corredor, ambos do fundo para a porta;
- `sala-juncao` e `kmeans`;
- `gulosa`: sem divisão;
- duas extremas: **os três varrem a sala primeiro** (`todos-sala-1o`), ou **os três vão ao corredor primeiro** (`todos-corr-1o`);
- ordem de saída 1-2-3 (o mais perto da porta primeiro) contra 3-1-2 (o mais longe primeiro).

**Cenários no prazo, de 30 (objetos achados, média de 4):**

| Divisão (saída) | Ideal, 1,5 m | Ideal, 1,8 m | Cadeira, 1,5 m | Cadeira, 1,8 m | Cadeira dura, 1,5 m |
| --- | --- | --- | --- | --- | --- |
| equipe (1-2-3) | 26 | 29 | 4 (2,4) | 3 (2,1) | 2 (1,7) |
| equipe (3-1-2) | 27 | 29 | 5 (2,5) | 3 (2,1) | 1 (1,7) |
| longe-sala (3-1-2) | 28 | 28 | 6 (2,7) | 3 (2,2) | 0 (1,7) |
| 2corr-fundo (1-2-3) | 28 | 28 | 4 (2,6) | 4 (2,4) | 2 (1,8) |
| sala-juncao | 28 | 28 | 5 (2,8) | 3 (2,3) | 2 (2,0) |
| kmeans | 26 | 29 | 5 (2,8) | 4 (2,6) | 1 (2,0) |
| todos-corr-1o | 28 | **30** | 6 (2,6) | **7 (2,7)** | 1 (1,9) |
| gulosa | 19 | 27 | 2 (2,6) | 2 (2,3) | 0 (1,9) |
| todos-sala-1o | **17** | 28 | 3 (2,7) | 3 (2,4) | 0 (1,8) |

**De quantos pontos de busca dá para ver um objeto atrás de cadeira pelo lado livre** (`vistas_cadeira.py`, 400 objetos):

| Pontos a | Alcance 1,0 m | 1,5 m | 2,0 m | 2,5 m |
| --- | --- | --- | --- | --- |
| 1,8 m (48 pts) | 49% sem vista | 30% | 20% | 16% |
| 1,5 m (65 pts) | 40% | 22% | 15% | 12% |
| 1,2 m (103 pts) | 24% | 14% | 11% | 8% |

1. **Com objetos visíveis, quase toda divisão por regra empata** (26–30 de 30; diferença de 1–2 cenários é ruído com 30 sorteios). Só perdem as sem divisão: `gulosa` e "os três na sala primeiro" (17–19 com 1,5 m). Robôs juntos no mesmo lugar é o que custa.
2. **A ordem de saída (o mais perto ou o mais longe da porta primeiro) não muda o resultado.** "O mais longe fica com a sala" (`longe-sala`) funciona tão bem quanto a divisão da equipe, mas não melhor.
3. **Com objetos atrás de cadeira, todas as divisões desabam juntas:** 2–7 de 30 no prazo, 2,1–2,8 de 4 objetos; com a cadeira dura, 0–2 de 30. A diferença entre divisões fica dentro do ruído. **O gargalo é de onde se olha, não quem vai aonde:** com pontos a 1,8 m e alcance de 1,5 m, 30% desses objetos não têm nenhum ponto que os veja pelo lado livre.
4. **O alcance da câmera vale tanto quanto adensar a grade:** passar o alcance de 1,5 para 2,0 m tem o efeito de ir de 1,8 para 1,5 m de espaçamento, sem custar pontos (tempo).
5. **A segunda volta por grade deslocada quase não ajuda no prazo:** quando a primeira acaba (~450 s), não sobra tempo. Melhora um pouco o total de objetos achados depois do prazo.
6. **Porta de um robô por vez custa quase nada:** de 0 a 1 s de espera média nas divisões por regra, e 2–3 s na `gulosa`. Uma trava simples sai barata em tempo. Ressalva: no real, dois robôs de frente na porta podem travar o Nav2, e isso o avaliador não mostra.
7. **O prazo não manda os robôs de volta** (decisão de 02/12, `logica.cabe`). Por isso, com objetos escondidos, a missão segue além dos 600 s.

**Próximos passos que os números sugerem:**
- medir no robô real o **alcance** de detecção do YOLOE e a taxa de acerto por olhada;
- **pontos extras junto a mesas e cadeiras**, olhando de mais de um lado, no lugar de adensar a grade toda;
- trava da porta simples.

## 8. Volta obrigatória até 600 s (09/12, noite)

**Decisão da equipe:** os três robôs têm de estar nas docas até 600 s, tenham ou não terminado a busca.

**Como o experimento modela isso** (`hipoteses.py` com `PRAZO=1`; o código da missão não foi alterado):
- volta a regra de antes de 02/12: um robô só aceita uma tarefa se a ida, o giro, a volta à doca (com a fila das docas coladas, 40 s por robô) e a margem cabem no tempo restante;
- sem tarefa que caiba, o robô volta.

São 80 combinações de 30 cenários. Os resultados completos estão em `resultados/prazo-obrigatorio.txt`.

**Achados:**
1. **Os três chegam a tempo** em 100% dos cenários com margem de 60 s e com margem de 30 s. Com margem 0, há falhas: 22 a 29 de 30.
2. **Revisitar pontos e fazer uma segunda volta não cabem no tempo:** a primeira passada nem termina antes da hora de voltar. Com e sem revisita, os números são idênticos.
3. **A margem de 60 s é conservadora demais.** A última doca fecha em ~460–540 s, e passar para 30 s devolve 2 a 6 cenários com os 4 objetos achados, sem perder nenhuma doca.
4. **Com a volta obrigatória, a melhor divisão passou a ser "os três ao corredor primeiro".** Cada robô pega o ponto livre mais a oeste do corredor; acabado o corredor, a sala, que fica perto das docas. A busca termina no caminho de casa.

Cenários com os 4 achados, de 30, com margem de 30 s:

| Divisão | Visíveis, 1,8 m | Visíveis, 1,5 m | Cadeira, 1,8 m (objetos) | Cadeira, 1,5 m (objetos) |
| --- | --- | --- | --- | --- |
| **Os três ao corredor primeiro** | **30** | **26** | 5 (**2,5**) | **8 (2,4)** |
| k-means | 26 | 24 | 4 (2,2) | 6 (2,5) |
| Equipe (fundo + sala em dois) | 27 | 22 | 4 (2,1) | 5 (2,2) |
| O mais longe da porta com a sala | 26 | 21 | 3 (2,0) | 3 (2,2) |

5. **Espaçamento:** com a volta obrigatória, 1,8 m rende mais que 1,5 m quando os objetos estão visíveis (30 contra 26), e empata quando estão atrás de cadeira. Fica 1,8 m, com pontos extras perto de mesas e cadeiras quando o alcance real for medido.

**Risco que o avaliador não mostra:** com a regra do ponto mais a oeste, os três andam juntos no corredor estreito, na mesma direção. É preciso testar no Gazebo ou no real se o Nav2 dos três convive bem ali; a espera na porta continua em ~0,5 s.
