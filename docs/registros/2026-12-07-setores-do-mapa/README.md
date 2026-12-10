# 07/12: setores do mapa e divisão entre os três robôs

> Nota (10/12): os arquivos intermediários citados abaixo (`config/`, `resultados/`, `estudo2/`, `estudo3/`) foram removidos para enxugar o repositório; ficam no histórico do Git (commit anterior a esta nota).

Primeiro estudo sobre como dividir o mapa final (`mapas/lab_final_editado`) em setores e repartir a busca entre os três robôs. Foi feito **sem robô e sem Gazebo**, no avaliador (`missao/avaliar.py`). **As docas são hipotéticas:** a posição real depende da confirmação do Victor. O estudo serve para comparar alternativas, não para prever tempos reais.

![Setores propostos](setores-propostos.png)

## O espaço

| Região | Medida | Observação |
| --- | --- | --- |
| Sala | ~6 × 7 m, x −27,6 a −21,5 e y −7,6 a −0,5 | Uma bancada no meio, de norte a sul (x ≈ −24,6), divide a sala em dois corredores |
| Porta da sala | **~0,70 m livres**, x ≈ −27,1 e y ≈ −7,8 | **Única ligação** entre a sala e o corredor. O raio do TurtleBot 4 no Nav2 é 0,175 m: passa um robô por vez |
| Junção | ~6 × 3,5 m, x −29 a −22 | Trecho largo do corredor na frente da porta |
| Corredor | ~20 m × 2,3 m, x −48,5 a −29 | Termina no limite marcado na edição do mapa |

Área livre: 108 m². Distâncias pelo caminho, a 0,2 m/s:

| De → para | Distância | Tempo |
| --- | --- | --- |
| Meio da sala → fim oeste | 27,6 m | ~140 s só de ida |
| Junção → fim oeste | 22,7 m | ~115 s |
| Junção → porta da sala | 2,7 m | ~14 s |

## O que foi comparado

- **Docas**, três hipóteses (configurações em `config/`):
  - `sala`: as três na parede leste da sala;
  - `espalhadas`: uma no fim oeste do corredor, uma no meio do corredor, uma na sala;
  - `juncao`: as três na parede sul da junção.
- **Espaçamento dos pontos:** 1,2 m (103 pontos) e 1,8 m (48 pontos).
- **Divisão em áreas:** k-means do `gerar_pontos.py` (4 áreas) ou cinco setores desenhados à mão (`setorizar.py`): sala oeste, sala leste, junção, corredor centro e corredor oeste.
- **Estratégias:**
  - `gulosa`: cada robô vai ao ponto mais próximo;
  - `particao`: uma região fixa por robô;
  - `plano`: o planejador de rotas de áreas, sem LLM.

**Parâmetros comuns:** 20 cenários com 4 objetos sorteados, 0,2 m/s, 40 s para acoplar, alcance de 2 m, 70° de campo de visão, `raio_robo` 0,20 m e prazo de 600 s.

## Resultados

Mediu-se o tempo médio para concluir os 4 objetos (achar e confirmar); menor é melhor. Todas as linhas concluíram 4,00 ou 3,95 objetos em média. O detalhe está em `resultados/`.

| Docas | Espaçamento | `gulosa` | `particao` | `plano` (k-means) | `plano` (setores à mão) |
| --- | --- | --- | --- | --- | --- |
| `espalhadas` | 1,8 m | 314 s | 331 s | 325 s | **324 s** |
| `espalhadas` | 1,2 m | 341 s | 335 s | 338 s | |
| `juncao` | 1,8 m | 367 s | 359 s | 367 s | |
| `juncao` | 1,2 m | 421 s | 398 s | 383 s | |
| `sala` | 1,8 m | 410 s | 367 s | 421 s | 403 s |
| `sala` | 1,2 m | 446 s | 414 s | 459 s | |

## O que os números dizem

1. **O lugar das docas pesa mais que a estratégia.** Docas espalhadas terminam ~90 s antes de docas todas na sala. Entre estratégias, a diferença fica em ~30 s e muda de sinal de uma hipótese para outra.
2. **Pontos a 1,8 m são melhores que a 1,2 m** em todas as hipóteses: 30 a 50 s a menos e cobertura igual ou maior. No corredor de 2,3 m, uma câmera com 2 m de alcance não precisa de três fileiras de pontos.
3. **Setores à mão empatam com o k-means** em tempo. O ganho deles está no **nome**: "sala leste" e "corredor oeste" servem ao operador e à LLM; "sudoeste-2" não.
4. **A porta é o ponto crítico, e o avaliador não o mede.** Ele não simula um robô esperando o outro. Com as docas na sala, os três precisam cruzar a porta para chegar ao corredor. Isso favorece uma divisão em que **um robô fica com a sala** e os outros dois com o corredor.

## Proposta (para discutir)

- **Setores:** os cinco da imagem.
- **Divisão inicial:** um robô na sala (os dois setores da sala), um na junção e no corredor centro, um no corredor oeste. Quem esgotar o seu ajuda o vizinho. Só o robô da sala cruza a porta.
- **Docas:** quanto mais espalhadas, melhor. Se precisarem ficar juntas, a junção ganha da sala, porque fica fora da porta e no meio do caminho.
- **Pontos:** espaçamento de 1,8 m e `raio_robo` 0,20 m.

## Problemas encontrados no caminho

- **Mapa (corrigido no commit `881fc8c`):** o `free_thresh` de 0,25 que o `map_saver_cli` grava fazia o cinza (desconhecido) do PGM contar como livre. A missão via 715 m² livres e o `map_server` do Nav2 carregava 0 células desconhecidas.
- **`raio_robo` 0,30 do `lab.yaml` fecha a porta no avaliador.** A grade de 10 cm do avaliador perde a passagem, e os robôs da sala ficavam presos (falhas com status 6). Com 0,20 a porta abre. O `lab.yaml` ainda não foi mudado.
- **O avaliador relata cobertura de 100% quando descarta pontos inalcançáveis.** Na primeira tentativa da hipótese `juncao`, docas mal colocadas (num bolsão e sobre a parede) deram "100% de cobertura" e menos de 1 objeto. Docas novas devem ser conferidas antes: o ponto de aproximação precisa cair na área conectada.

## Limites do estudo

- Docas, velocidade, alcance da câmera e 10 s por ponto **não foram medidos no laboratório**.
- O avaliador não simula a disputa pela porta nem a perda de Wi-Fi no fundo do corredor (a cobertura do Wi-Fi lá não foi medida).
- 20 cenários por linha: diferenças abaixo de ~20 s não são confiáveis.

## Reproduzir

Os caminhos em `config/` são relativos a esta pasta. No container (`isac-tb4:humble`), a partir da raiz do repo:

```bash
R=docs/registros/2026-12-07-setores-do-mapa
python3 missao/avaliar.py $R/config/espalhadas-e18.yaml --cenarios 20 --estrategias gulosa particao plano \
  --velocidade 0.2 --acoplar 40
python3 $R/setorizar.py $R/config/pontos-espalhadas-e18.yaml $R/config/pontos-espalhadas-manual.yaml
python3 $R/depurar.py $R/config/juncao-e18.yaml gulosa     # eventos de 1 cenário
```

O `gerar_pontos.py` com uma destas configurações **regrava** o `pontos-*.yaml` dela.

## Estudo 2: docas lado a lado na sala (07/12, tarde)

**Premissa nova da equipe:** as três docas ficam **juntas, na parede direita da sala**, a ~0,6 m uma da outra (ainda hipotético). Configuração em `estudo2/sala-lado.yaml`: docas em x −22,3 e y −1,0, −1,6 e −2,2. Mesmos 48 pontos (1,8 m), agrupados em 3, 5, 8 e 11 setores que seguem a geometria (`estudo2/estudo2.py`).

O script também mede o que o avaliador não mede:
- os segundos com **dois ou mais robôs a menos de 1 m da porta**;
- as **travessias** da porta por missão.

| Setores | Estratégia | Tempo para os 4 objetos | Cobertura | 2+ robôs na porta | Travessias | Decisões do plano |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | `plano` | 426 s | 82% | 3,9 s | 5,9 | 15 |
| 5 | `plano` | 423 s | 82% | 3,9 s | 5,9 | 15 |
| 8 | `plano` | 438 s | 81% | 3,3 s | 6,0 | 15 |
| 11 | `plano` | 423 s | 81% | 4,7 s | 5,8 | 15 |
| 5 | `gulosa` | 417 s | 81% | 4,8 s | 5,8 | 0 |
| 5 | `particao` | 401 s | 79% | 4,0 s | 5,4 | 0 |

- **O número de setores quase não muda o tempo** (423 a 438 s, dentro do ruído de 20 cenários). O tempo é dominado pela ida e volta até o corredor: com as docas na sala, dois robôs precisam cruzar a porta para sair e de novo para voltar.
- **A porta é cruzada ~6 vezes por missão**, com 3 a 5 s de robôs juntos perto dela. No avaliador eles se atravessam; no real, um teria de esperar ou o Nav2 falharia. O efeito real ainda não foi medido.
- **Com pista do operador** (`--pista`), nada muda com a estratégia `plano`, porque só a LLM lê a pista. Para medir se setores menores ajudam quando há informação, é preciso rodar com a LLM no ar.
- **O k-means atravessa a porta** (`estudo2/kmeans-atravessa-a-porta.png`). Ele usa distância em linha reta, e uma das 5 áreas juntou o sul da sala com a junção. Um robô nessa área cruza a porta várias vezes dentro do próprio setor. Setores desenhados à mão não têm esse defeito.
- **A cobertura inclui pontos descartados.** Um ponto que falha duas vezes vira `visitado = True` (`missao/logica.py`, `falhou_ponto`) e conta como coberto. Vale para a missão real também.

## Estudo 3: com as docas medidas em 08/12 (09/12)

Mesmo script do estudo 2 (`estudo2/estudo2.py`), com as docas provisórias de `mapas/pontos_doca.md`: (−21,99, −3,96), (−22,02, −3,17) e (−22,12, −2,61). Também ficam na parede direita da sala, ~1,5 m mais ao sul que a hipótese do estudo 2. Configuração e resultados em `estudo3/`.

| Setores | Estratégia | Tempo para os 4 objetos | 2+ robôs na porta | Travessias |
| --- | --- | --- | --- | --- |
| 3 | `plano` | 443 s | 6,0 s | 5,9 |
| 5 | `plano` | 438 s | 5,6 s | 6,0 |
| 8 | `plano` | 430 s | 4,8 s | 6,1 |
| 5 | `gulosa` | 432 s | 4,8 s | 6,0 |
| 5 | `particao` | **386 s** | **3,2 s** | **5,4** |

- **As conclusões do estudo 2 se mantêm:** o número de setores não muda o tempo além do ruído.
- **A `particao` (uma região fixa por robô) foi a mais rápida nos dois estudos com as docas na sala** (401 s e 386 s), e com menos tempo de robôs juntos na porta. Reforça a proposta de um robô para a sala e dois para o corredor, cada um com a sua parte. O `plano` (o que a LLM usa) pode ganhar isso com uma divisão inicial fixa por robô.
