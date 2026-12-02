# Spec leve: ordem do operador "robotN, vá até X"

**Status:** Implementado em 2026-12-01, validação parcial no Gazebo: ver [BUILD_REPORT.md](BUILD_REPORT.md) · **Data:** 2026-12-01 · **Branch:** `feat_visao_ordem`
Critérios de aceite: O1 a O14, R1, R2 e Q1 a Q10 em [DEFINE.md](DEFINE.md).

# Objetivo

No meio da missão, o operador manda um robô largar o que faz e ir a um ponto. O robô só volta à operação quando chegar, quando a ordem for cancelada ou quando falhar ou estourar o tempo. Os outros robôs seguem a missão.

# Contexto

Hoje o `falar.sh` envia a frase à LLM (3 a 30 s) e o orquestrador só tem as ações `seguir_plano`, `planejar`, `buscar`, `confirmar`, `voltar` e `parar` (`missao/orquestrador.py`). Não existe "ir a um ponto", e `parar` apaga a rota do robô (`ciclo.py`, `_executar`), então ele não consegue retomá-la. Uma ordem do operador não pode depender do tempo e dos erros do modelo de 4B.

## Decisão de desenho

A ordem segue um **caminho rápido por regras**, sem LLM. A LLM continua para perguntas e para o resto. O robô ganha uma fase própria, `em_ordem`, e uma "gaveta" com a rota que ele tinha. O prazo de retorno continua mandando.

```text
falar.sh ─► /missao/comando ─► Ciclo.comando()
                                 ├─ ordem.interpretar() reconhece "robotN … vá …" ─► _ordem()   (sem LLM)
                                 └─ caso contrário ─► orquestrador (como hoje)
```

## Lugares

Ficam num **arquivo próprio**, `missao/config/maze-lugares.yaml` (e `lab-lugares.yaml` para a sala), indicado pela chave `lugares:` do YAML da missão, como já acontece com `pontos:`. Cada lugar tem pose `[x, y, yaw em graus]` no referencial `map`:

```yaml
# missao/config/maze-lugares.yaml
lugares:
  ponto_noroeste: {descricao: região noroeste do mapa, pose: [-2.2, 5.32, 60.0]}
  ponto_leste:    {descricao: região leste do mapa,    pose: [7.37, -2.64, 0.0]}
  ponto_sudoeste: {descricao: região sudoeste do mapa, pose: [-5.34, -5.82, 60.0]}
```

Os três exemplos saem de pontos de observação já alcançáveis em `maze-pontos.yaml`. Na sala, os nomes serão os reais (por exemplo `geladeira`). O `config.py` valida cada pose ao carregar (R1): dentro do mapa, em célula livre com a folga `geracao.raio_robo` e alcançável a partir das docas (reuso de `mapa.folga` e `mapa.alcancaveis`). A mesma validação vale para coordenadas ditas pelo operador (R2). Os lugares servem a três usos: destino de ordem, pista de busca e nome do local de um avistamento.

## Interpretação (`missao/ordem.py`, novo, sem ROS)

`interpretar(texto, robos, lugares)` devolve `Ordem(tipo, robo, destino)` ou `None`:

- **ir:** um nome de robô (`robot1`) e um verbo de movimento (`vá`, `ir`, `mande`, `leve`, `siga`), mais um lugar pelo nome ou coordenadas (`x=3 y=5`, `(3, 5)`). "Pare tudo e vá até X" é uma ordem de ir.
- **cancelar:** o nome do robô e `cancele a ordem`, `volte à operação` ou `retome`.
- **vários robôs:** `robot1 e robot2`, ou uma quantidade (`dois robôs`, `todos`, `um robô`) sem nomes (O13, O14).
- **trocar objeto:** `troque a garrafa pela caneca` ou `no lugar da garrafa` (Q3).
- Frase com ordem mas sem destino reconhecido: resposta com os lugares conhecidos, sem mover ninguém (O8).

## Estados e fluxo

Mudanças em `missao/logica.py` e `missao/ciclo.py`:

- Fase nova `EM_ORDEM = 'em_ordem'`; `EstadoRobo.suspenso` guarda `area`, `fila` e `foco`.
- `Missao.devolver_confirmacao(objeto)`: volta o objeto a `localizado`, sem `falharam` (O10).
- `Ciclo._ordem(ordem)`: valida e aceita ou recusa. Aceita só nas fases `livre`, `buscando`, `confirmando`, `aguardando`, `parado` e `em_ordem` (uma ordem nova substitui a anterior sem sobrescrever a rota guardada). Nas demais (`saindo`, `na_doca`, `acoplado`, `retornando`, `acoplando`, `falha`) recusa com o motivo (O12). Também recusa se `m.cabe(robo, destino, agora)` for falso (O7) ou se a missão ainda não começou.
- Ao aceitar: guarda `suspenso`; solta a tarefa (busca: `liberar_ponto`; confirmação: `devolver_confirmacao`); limpa `espera`, `esperando` e `na_fila`; cancela a meta; cria `Tarefa('ORDEM', …)`; envia a pose ao Nav2; fase `em_ordem`.
- `_resultados`: na fase `em_ordem`, meta concluída → `_retomar('concluida')` (O4); falha → `_retomar('falhou')` (O6).
- `_passo`: ordem que passa de `2 × estimativa + 30 s`† → `_retomar('expirada')`. A regra de prazo existente passa a incluir `em_ordem`: o robô volta à doca e o evento `ordem_abandonada` é registrado (O9).
- `_retomar(robo, motivo)`: restaura `area`, `fila` e `foco`, fase `livre`, informa o operador e chama `avisar` para a LLM saber que o robô voltou.
- `parar` e `voltar` do operador valem também em `em_ordem` (`parar` cancela a ordem e deixa o robô `parado`).

Mudanças em `missao/orquestrador.py`: `em_ordem` e o destino aparecem no contexto; o planejador não conta o robô em ordem (ele não está em `PARTICIPAM`); `validar` recusa `planejar`, `buscar` e `confirmar` para ele (O3). Eventos novos no registro: `ordem_recebida`, `ordem_aceita`, `ordem_recusada`, `ordem_concluida`, `ordem_cancelada`, `ordem_falhou`, `ordem_expirada`, `ordem_abandonada` (O11).

## Vários robôs (O13, O14)

`Missao.escolher_robos(n, destino, agora)` (novo, em `logica.py`) devolve os robôs **elegíveis para redirecionar** (`livre`, `buscando`, `aguardando`, `parado`) cuja ida e volta cabem no prazo (`cabe`), ordenados pelo custo de ida (`estimar`), e fica com os N primeiros. Quem confirma ou já cumpre ordem fica de fora, e os não escolhidos não mudam de tarefa. Com nomes explícitos, cada robô passa pela validação própria (O13): os elegíveis são aceitos e os demais recusados com o motivo, sem desfazer os aceitos.

## Pedido novo e avistamentos (Q1 a Q10)

Hoje os objetos da missão são fixados no início e uma observação de objeto fora do pedido é descartada (`Missao.observar`). A emenda muda isso:

- **Memória de avistamentos:** `Missao.avistamentos[objeto]` guarda o último avistamento de cada item do catálogo fora do pedido (robô, posição, horário e o lugar cadastrado mais próximo a até 2 m†). Registra `avistado` e não muda estado algum (Q5). A percepção já publica todos os itens do catálogo.
- **Interpretação:** depois de testar se é ordem, o `Ciclo.comando` testa se é pedido de busca (verbo `busque`, `procure`, `encontre`, `ache`, `localize` e nenhum sinal de pergunta). Perguntas como "onde está a garrafa?" continuam indo à LLM.
- **`Missao.acrescentar(objeto)`:** um objeto com avistamento entra `localizado` com `origem: avistamento`, e a confirmação sai pela regra de sempre, por um robô diferente do que avistou (Q6). Sem avistamento, entra `nao_encontrado` e `escolher_robos` define quem busca (padrão 1), com o lugar indicado como destino ou, sem indicação, a área com pontos sem visita mais próxima (Q7). Rota por `planejar` com `foco: forte`; ao esgotar a área, o robô volta ao fluxo normal e os outros não são tocados (Q8).
- **Limite de 4:** com a missão cheia, o objeto novo só entra com a indicação de qual `nao_encontrado` sai. Os outros estados não podem ser trocados (Q3, Q4).
- **Falso avistamento:** a confirmação por outro robô e a retirada do relato (P8) cobrem o caso. Se duas verificações falharem, o objeto volta a `nao_encontrado` e a busca segue normal.
- **Simulação:** `bola` e `caneca` estão no catálogo, mas só quatro alvos existem em `simulacao.alvos`. Para testar pedidos novos, `bola` e `caneca` entram no YAML da simulação, em pontos livres.

## Como verificar

```bash
./scripts/falar.sh 'robot1, pare tudo e vá até o ponto_noroeste'
./scripts/falar.sh 'robot1, cancele a ordem'
f=$(ls -t logs/missao-*.jsonl | head -1); grep -E '"evento": "ordem_' "$f"
```

# Passos para resolver (checklist)

- [ ] `config.py`: ler e validar o arquivo de `lugares` (R1, R2); `maze-lugares.yaml` (e `lab-lugares.yaml`, com nomes reais, quando houver mapa)
- [ ] `missao/ordem.py` + testes das frases (ir, cancelar, destino desconhecido, coordenadas)
- [ ] `logica.py`: fase, `suspenso`, `devolver_confirmacao` + testes
- [ ] `ciclo.py`: `_ordem`, `_retomar`, resultados, tempo máximo e prazo + testes com executores falsos (aceita, chega e retoma, cancela, falha, expira, prazo, recusa por prazo, recusa por fase, interrompe confirmação, resultado atrasado de meta cancelada não vaza para a tarefa seguinte)
- [ ] `orquestrador.py`: contexto, `validar`, instruções + atualizar `test_orquestrador.py`
- [ ] `logica.py`: `escolher_robos`, `avistamentos`, `acrescentar` e substituição + testes (inclui limite de 4 e estados não substituíveis)
- [ ] `ordem.py`: vários robôs, quantidade e `troque X por Y` + testes
- [ ] `ciclo.py`: pedido novo, avistamento guardado e confirmação a partir dele + testes com executores falsos
- [ ] `maze.yaml`: `bola` e `caneca` em `simulacao.alvos`
- [ ] Rodada no Gazebo: uma ordem concluída, uma cancelada e uma por prazo; um pedido novo com avistamento e outro sem; registrar os logs
- [ ] `docs/missao.md`, `README.md` e `docs/lacunas-simulacao.md` (L2 → implementada)
- [ ] Rodar os testes na imagem e o avaliador sem Gazebo (a missão sem ordens não pode mudar)

## Decisões tomadas em 01/12/2026

| # | Pergunta | Decisão |
| --- | --- | --- |
| 1 | Destinos | Lugares cadastrados **e** coordenadas ditas na frase, com a mesma validação de área livre e alcançável |
| 2 | Ao chegar | O robô volta sozinho à operação, na mesma rota. "E fique lá" fica para depois |
| 3 | Ordem antes de a missão começar | Recusar, explicando |
| 4 | Frases livres pela LLM com a ação `ir_ate` | Passo 2, depois que o caminho por regras estiver medido |
| 5 | Pedido novo sem quantidade de robôs | Um robô, o de menor custo. Se o operador disser um número ou `todos`, vale o dito |
| 6 | Memória de avistamentos | Entra no escopo, com os lugares num arquivo próprio |
| 7 | Missão já com 4 objetos | Substituir um objeto ainda `nao_encontrado`, indicado pelo operador; os demais estados não são trocados |
