# Contexto para continuar a conversa: setores do mapa e divisão dos robôs (07/12)

> Nota (10/12): os arquivos intermediários citados abaixo (`config/`, `resultados/`, `estudo2/`, `estudo3/`) foram removidos para enxugar o repositório; ficam no histórico do Git (commit anterior a esta nota).

Resumo da conversa de 07/12 à tarde, para retomar em outro dispositivo (com uma pessoa ou com outra sessão do Claude). O detalhe dos números está no [README desta pasta](README.md). Aqui está **o porquê de cada escolha** e o que falta decidir.

## 1. Onde estamos

- **Mapa final** pronto e editado: `mapas/lab_final_editado.{pgm,yaml}`. Ele tem uma sala (~6 × 7 m) ligada a um corredor (~20 m × 2,3 m) por **uma porta estreita (~0,70 m livres)**.
- **Docas:** a posição real ainda depende do Victor. O que a equipe já sabe:
  - **obrigatoriamente juntas**, lado a lado, a ~60 cm uma da outra;
  - **na sala** (o cômodo grande, em cima à direita no mapa), provavelmente **na parede direita**.
- **Objetivo desta etapa:** decidir como dividir o mapa em setores (áreas de busca) e como repartir os três robôs entre eles.

### Estado do Git, no PC do laboratório

| Item | Estado |
| --- | --- |
| `881fc8c` mapa: `free_thresh` 0.196 (correção) | Commit local, **sem push** |
| `f73e67e` estudo 1 dos setores | Commit local, **sem push** |
| `d55ae9a` estudo 2 dos setores | Commit local, **sem push** |
| Este arquivo | Commit local, **sem push** |
| `missao/config/lab.yaml` e `lab-pontos.{yaml,png}` | **Modificados sem commit** (proposta para revisão; o diff está na seção 4) |
| `logs/setores*/` (rascunhos dos experimentos) | Só no PC: `logs/` não vai para o Git. Cópias organizadas estão nesta pasta |

**Para ver isto em casa pelo repositório, é preciso dar push no PC do laboratório antes.** O `lab.yaml` modificado só existe no PC.

## 2. Como os estudos foram feitos

Tudo rodou no **avaliador** (`missao/avaliar.py`), sem robô e sem Gazebo. É uma simulação simplificada:
- os robôs andam pelo caminho mais curto do mapa a 0,2 m/s;
- levam tempos fixos para desacoplar (11 s) e acoplar (40 s);
- "veem" um objeto quando ele está a até 2 m, dentro de um cone de 70° à frente, sem parede no meio.

Cada configuração rodou **20 cenários** com 4 objetos em lugares sorteados. Leva segundos, não os ~8 min de uma rodada no Gazebo.

**Para que serve:** comparar alternativas entre si (A é melhor que B?).
**Para que não serve:** prever o tempo real. Velocidade, alcance da câmera e tempo por ponto não foram medidos no laboratório.

### Termos usados

| Termo | Significado |
| --- | --- |
| **Ponto de observação** | Lugar aonde o robô vai para olhar, com uma direção. Gerado em grade pelo `missao/gerar_pontos.py` |
| **Espaçamento** | Distância entre pontos vizinhos na grade |
| **Setor / área** | Grupo de pontos tratado como uma unidade de trabalho. A LLM e o planejador mandam robôs para áreas, não para pontos soltos |
| **Estratégia `gulosa`** | Cada robô livre vai ao ponto não visitado mais próximo, evitando os destinos dos outros. Ignora os setores |
| **Estratégia `particao`** | Divide os pontos em uma região fixa por robô no início. Quem termina a sua ajuda os outros |
| **Estratégia `plano`** | Planejador conjunto: monta uma rota de setores para cada robô. É o que a LLM usa como ferramenta; sem a LLM, serve de linha de base |
| **Estratégia `llm`** | A LLM orquestra usando o planejador. Não foi testada nestes estudos: precisa do servidor da LLM no ar e é muito mais lenta |
| **Cobertura** | Fração dos pontos "resolvidos". Atenção à seção 5: hoje inclui pontos desistidos |

## 3. As escolhas e o porquê

### 3.1 Espaçamento de 1,8 m em vez de 1,2 m

- **O que se observou:** em todas as hipóteses de docas, 1,8 m (48 pontos) terminou 30 a 50 s antes de 1,2 m (103 pontos), com cobertura igual ou maior.
- **Por quê:** cada ponto custa ~10 s parado, mais o deslocamento. No corredor de 2,3 m, uma câmera de 2 m de alcance enxerga quase a largura toda. Três fileiras de pontos repetem o que já foi visto.
- **Ressalva importante:** isso **depende do alcance real da detecção**, que não foi medido. Se o modelo só reconhece um objeto a 1 m, 1,8 m deixa buracos e o espaçamento precisa cair. **Medir o alcance vem antes de fixar o espaçamento.**

### 3.2 Raio do robô de 0,20 m em vez de 0,30 m

- **O que é:** a folga que o gerador de pontos e o avaliador deixam entre o centro do robô e as paredes.
- **O problema:** a porta tem ~0,70 m livres. Com 0,30 m de cada lado, sobram 0,10 m para o centro passar. A grade de 10 cm do avaliador perdia essa passagem, e os robôs ficavam presos na sala.
- **Por que 0,20 m:** o Nav2 oficial do TurtleBot 4 usa `robot_radius: 0.175`. Com 0,20 m fica um pouco mais conservador que o Nav2, e a porta continua aberta.

### 3.3 Coordenadas das docas na proposta

- **Escolha:** `(-22.3, -1.0)`, `(-22.3, -1.6)` e `(-22.3, -2.2)`, todas voltadas para a parede (ângulo 0°).
- **Como foram escolhidas:** a parede direita da sala é irregular (móveis). O trecho reto mais longo fica no alto à direita (x ≈ −22,3, y entre −1,0 e −1,9). Conferi que o ponto de aproximação de cada uma, 0,6 m à frente da doca, cai na área conectada do mapa.
- **São hipotéticas** e continuam `provisorio: true`: a missão recusa rodar até serem medidas com o robô (guia `docs/laboratorio/docas-no-mapa.md`).

### 3.4 O lugar das docas pesa mais que a estratégia

- **Estudo 1:** comparando docas espalhadas, na junção ou na sala, a diferença chegou a ~90 s. Entre estratégias, ficou em ~30 s, e a melhor mudava de uma hipótese para outra.
- **Consequência:** como as docas **vão ficar na sala** (decisão da equipe), o tempo é dominado pela ida e volta pela porta. Dois dos três robôs precisam cruzar a porta para sair e de novo para voltar.

### 3.5 Quantos setores? (a pergunta principal)

- **O que se observou (estudo 2, docas na sala):** 3, 5, 8 e 11 setores deram o mesmo tempo (423 a 438 s, dentro do ruído de 20 cenários). O número de decisões do planejador também não mudou (~15).
- **Por que não mudou:** o avaliador mede tempo total. Nele, o que pesa é o deslocamento entre a sala e o corredor, igual em qualquer divisão. Também não há disputa pela porta nem pistas do operador.
- **Então a escolha vem de outros critérios:**
  1. **Nenhum setor atravessa a porta.** Se atravessar, o robô daquele setor cruza a porta várias vezes no próprio trabalho.
  2. **Equilibrar por tempo, não por área.** Tempo = ida até o setor + pontos × 10 s + volta. O fim do corredor custa ~140 s só de ida a partir da sala, então quem vai lá deve ir uma vez e ficar.
  3. **Nomes de lugar.** "Sala leste" e "corredor oeste" servem ao operador ("procure no corredor") e à LLM. "sudoeste-2" não serve a ninguém.
  4. **Mais setores ajudam quando:**
     - há informação: "a garrafa está perto da bancada" leva o robô a um setor pequeno, não a meia sala;
     - é o fim da missão: sobram pedaços pequenos que um robô livre pega para ajudar.
  5. **Mais setores atrapalham quando:** geram mais decisões (cada chamada da LLM custa segundos) e mais idas e vindas entre setores.
- **Ainda não medido:** o ganho do item 4 com pista. A pista só é lida pela LLM, e a estratégia `plano` a ignora. Medir exige rodar o avaliador com `--estrategias llm` e o `scripts/llm.sh` no ar: dezenas de minutos por configuração.
- **Proposta:** 6 a 8 setores com nomes de lugar:
  - **sala**, em 2 ou 3 setores divididos pela bancada central (x ≈ −24,6), com o canto das docas como setor próprio;
  - **junção**, o trecho largo em frente à porta;
  - **corredor**, em 3 trechos de ~6 m.

### 3.6 Por que não a divisão automática (k-means)

- O `gerar_pontos.py` agrupa os pontos por **distância em linha reta**. Ele não sabe que há uma parede entre a sala e o corredor.
- **No mapa real, uma das 5 áreas juntou o sul da sala com a junção, atravessando a porta.** Ver `estudo2/kmeans-atravessa-a-porta.png`: os pontos laranja aparecem dos dois lados da porta.
- No estudo, setores à mão e k-means deram o mesmo tempo. Os setores à mão ganham nos critérios 1 e 3 da seção anterior.
- **Proposta de implementação:** o `gerar_pontos.py` passa a aceitar `setores:` no YAML como polígonos com nome, do mesmo jeito que o `lab-edicoes.yaml` define as áreas apagadas no mapa. Os polígonos podem ser marcados com `scripts/marcar_mapa.py`.

### 3.7 Ordem de saída e a porta

- As docas estão coladas, então os robôs desacoplam e acoplam **um de cada vez** (`acoplamento.docas_vizinhas: 3.0` no `lab.yaml`).
- **Sugestão de ordem:** o primeiro a sair vai para o mais longe (corredor oeste), o segundo para a junção e o corredor centro, e o terceiro fica na sala, sem cruzar a porta. Na volta, os robôs do corredor passam pela porta um de cada vez.
- **No estudo 2, a porta foi cruzada ~6 vezes por missão**, com 3 a 5 s de dois robôs juntos perto dela. No avaliador eles se atravessam; no real, um espera ou o Nav2 falha.

### 3.8 Quem controla a porta: o código, não a LLM

- A equipe quer que a orquestração **nunca deixe dois robôs passarem pela porta ao mesmo tempo**.
- **Sugestão:** a LLM decide quem vai para qual setor; o **coordenador (código)** dá a passagem da porta a um robô por vez, como um semáforo.
- **Por quê:**
  - a LLM leva segundos para responder e pode errar ou inventar;
  - uma regra de segurança precisa valer sempre, inclusive quando a LLM está lenta ou fora do ar;
  - já existe um mecanismo parecido no `missao/ciclo.py`: a fila de acoplamento das docas vizinhas, com ponto de espera e vez na fila. A porta seria mais um recurso com fila.
- **Não implementado.**

## 4. A proposta do `lab.yaml` (modificado no PC, sem commit)

```diff
-# Missão no laboratório, sobre o mapa original da equipe (mapas/mapa_lab_novo.yaml).
+# Missão no laboratório, sobre o mapa final editado (mapas/lab_final_editado.yaml, 07/12).
-mapa: ../../mapas/mapa_lab_novo.yaml
+mapa: ../../mapas/lab_final_editado.yaml
 robos:
-  - {nome: robot1, doca: [-0.20, 0.10, 38.5], provisorio: true}   # (as três iguais, mapa antigo)
+  # HIPÓTESE (07/12): docas lado a lado na parede direita da sala, a 0,6 m. Não medidas.
+  - {nome: robot1, doca: [-22.3, -1.0, 0], provisorio: true}
+  - {nome: robot2, doca: [-22.3, -1.6, 0], provisorio: true}
+  - {nome: robot3, doca: [-22.3, -2.2, 0], provisorio: true}
 geracao:
-  espacamento: 1.2
-  raio_robo: 0.30
-  areas: 4
+  espacamento: 1.8
+  raio_robo: 0.20
+  areas: 5
```

O `lab-pontos.yaml` e o `.png` foram regenerados com isso: 48 pontos em 5 áreas de k-means. **Recomendação: não fazer commit com as áreas de k-means** (seção 3.6). Primeiro, implementar os setores à mão.

## 5. Dois cuidados com as medidas

### "Cobertura de 100%" pode ser falsa

- Um ponto aonde o robô não chega (duas falhas de navegação) é marcado `visitado = True` em `missao/logica.py` (`falhou_ponto`) e **conta como coberto**.
- Na primeira tentativa do estudo 1, docas mal colocadas deixaram os robôs presos. Eles desistiram de todos os pontos, e o relatório mostrou **100% de cobertura com menos de 1 objeto achado**.
- Isso vale também para a **missão real**: o coordenador imprime a mesma cobertura.
- **Correção possível:** separar "pontos vistos" de "pontos desistidos" no resumo.

### Passar olhando para frente não garante ver os objetos

- **O avaliador é otimista:** um objeto conta como visto sempre que está a até 2 m e dentro do cone, mesmo com o robô em movimento, e a detecção nunca falha.
- **No real:**
  - o modelo do Roberto viu o cubo em só 21–39% dos quadros;
  - a imagem borra com o robô andando;
  - o alcance de detecção por objeto não foi medido;
  - cada ponto tem **uma única direção** de olhar.
- **Ideias:**
  1. **Medir o alcance real** de cada objeto do catálogo, a 0,5, 1 e 2 m, parado e andando devagar. Já é pendência em `docs/sistema/visao.md`.
  2. **Girar em cada ponto:** três vistas (−60°, 0°, +60°) ou uma volta completa, ~6 a 10 s, dentro dos 10 s por ponto já previstos.
  3. **Usar o resultado** para recalibrar `percepcao.alcance` e o espaçamento, e só então rodar o avaliador de novo.

## 6. Decisões em aberto

| # | Pergunta | Recomendação |
| --- | --- | --- |
| 1 | Fazer commit do `lab.yaml` como está? | Não com k-means. Mapa, raio e espaçamento podem entrar já; as áreas, depois dos setores à mão |
| 2 | Implementar setores à mão (`setores:` com polígonos no YAML)? | Sim: evita a porta dentro de um setor e dá nomes úteis |
| 3 | Quantos setores e onde? | 6 a 8, com nomes de lugar (seção 3.5). Desenhar com `scripts/marcar_mapa.py` |
| 4 | Semáforo da porta no coordenador? | Sim, em código, reaproveitando a fila das docas (seção 3.8) |
| 5 | Medir o alcance real da detecção? | Sim, antes de fixar o espaçamento |
| 6 | Separar "visto" de "desistido" na cobertura? | Sim, mudança pequena |
| 7 | Push dos commits locais? | Pendente da autorização |
| 8 | Docas reais | Esperando o Victor |

## 7. Arquivos desta pasta

| Arquivo | Conteúdo |
| --- | --- |
| [`README.md`](README.md) | Os dois estudos, com tabelas, conclusões, limites e como reproduzir |
| `setores-propostos.png` | Os 5 setores à mão do estudo 1 |
| `config/`, `resultados/`, `setorizar.py`, `depurar.py` | Estudo 1: docas na sala, espalhadas ou na junção; espaçamento de 1,2 ou 1,8 m |
| `estudo2/` | Estudo 2: docas lado a lado na sala; 3, 5, 8 e 11 setores; medição da porta. Inclui `kmeans-atravessa-a-porta.png` |
