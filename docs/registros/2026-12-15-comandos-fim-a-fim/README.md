# 15/12/2026: comandos do operador medidos fim a fim, e o classificador ligado ao ciclo

**Pergunta:** o sistema obedece aos comandos no estilo do Victor? Os testes foram:
- tirar um objeto da busca;
- pedir um objeto impossível;
- mandar a um lugar que não existe ou com outro nome ("lab", "laboratório");
- mandar voltar à doca;
- perguntar o estado.

Também se o desenho do Roberto ([ADR-002](../../decisoes/ADR-002-comandos-codigo-antes-da-llm.md)) basta, ou se é preciso a LLM orquestradora interpretar tudo.

**Resposta curta:**
- O caminho que rodava acertou **59,8 %** das frases. O item 1 do ADR-002 (regras e, se elas não entendem, o classificador da LLM) **não estava ligado ao ciclo**: a frase sem regra ainda ia ao orquestrador, como em 11/12.
- Ligado e ajustado, o acerto foi para **96,6 % (84/87)**. No conjunto de controle (frases escritas antes da correção), foi de 11 para **21 de 22**.
- Os 3 erros que restam não movem robô nenhum para o lugar errado.

## Como foi medido

- **Script:** [`missao/medir_comandos.py`](../../../missao/medir_comandos.py).
- **A missão:** a do laboratório (`lab.yaml`, 3 robôs, mapa real), com garrafa, bola e cubo. Roda pelo planejador até 90 s simulados. Nesse ponto os três robôs estão buscando e a bola já foi confirmada.
- **O que é conferido:** cada frase entra numa cópia nova da missão. O script confere o **efeito**: objetos na busca, fases, ordens, docas, robôs mexidos sem pedido e se a resposta cita o robô perguntado. Não confere o rótulo da LLM.
- **Os dois conjuntos:**
  - **ajuste:** 65 frases. Inclui as 7 do Victor de 11/12 e variações. As falhas delas guiaram a correção;
  - **controle:** 22 frases, escritas **antes** de mexer no prompt e nas regras. Não serviram de exemplo nem de ajuste. Mostram se a correção generaliza.
- **Ambiente:**
  - notebook do Isac (Ryzen 7 7735HS, Radeon integrada pelo Vulkan), **não o PC do laboratório**;
  - LLM: Qwen3.5-4B Q4_K_M pelo `scripts/llm.sh` (imagem `d95adef96c40`), temperatura 0;
  - container `isac-tb4:humble` (`f289b735f8ba`);
  - código de partida `1fe94f1`.
- **Repetições:** uma por frase. Com temperatura 0, repetir dá a mesma resposta: 2 repetições no ensaio da manhã deram respostas iguais.

```bash
ISAC_DESTACADO=1 ./scripts/llm.sh
docker run --rm --network host -v "$PWD:/repo" -w /repo isac-tb4:humble \
  python3 missao/medir_comandos.py --caminhos atual novo --saida logs/comandos-fim-a-fim.json
docker stop isac-llm
```

### Os caminhos

| Caminho | O que é |
|---|---|
| `atual` | O `Ciclo` sem classificador. As regras do `ordem.py` vêm primeiro, e o que elas não entendem vai ao **orquestrador**. Era o caminho em uso até `1fe94f1` |
| `adr002` | O ADR-002 como escrito, montado só no script: regras, e o resto vai ao `classificar_comando`, que o código executa |
| `llm1` | "LLM primeiro": o `classificar_comando` em tudo, e o código executa. As regras só entram se a LLM falhar |
| `novo` | O `Ciclo` com o classificador ligado (esta mudança), como o `coordenador.py` sobe com a estratégia `llm` |

## Resultado

| | `atual` (antes) | `adr002` (antes) | `llm1` (antes) | **`novo` (depois)** | `llm1` (depois) |
|---|---|---|---|---|---|
| Ajuste (65) | 41 | 46 | 47 | **63** | 60 |
| Controle (22) | 11 | 15 | 13 | **21** | 21 |
| Total (87) | 59,8 % | 70,1 % | 69,0 % | **96,6 %** | 93,1 % |
| Mediana / p90 / máximo | 0 / 10,8 / 21,5 s | 0 / 1,7 / 3,2 s | 1,5 / 1,8 / 2,1 s | **0 / 2,8 / 3,2 s** | 2,0 / 2,6 / 4,1 s |

No `atual`, as 38 frases que foram ao orquestrador tiveram mediana de 8,1 s. No `novo`, as 41 que foram ao classificador tiveram mediana de 2,2 s e máximo de 3,2 s. As demais o código responde em 0 s.

Por tipo de frase, em frases certas por total:

| Tipo | `atual` | `novo` |
|---|---|---|
| Tirar objeto | 4/13 | 13/13 |
| "Só X" | 3/6 | 5/6 |
| Acrescentar / trocar | 5/7 | 7/7 |
| Objeto fora do catálogo | 8/8 | 8/8 |
| Ir a um lugar (com outro nome: "lab", "corredor", "porta") | 5/16 | 14/16 |
| Lugar que não existe (auditório, cozinha, biblioteca…) | 4/6 | 6/6 |
| Voltar à doca | 10/14 | 14/14 |
| Parar | 4/7 | 7/7 |
| Pergunta | 9/10 | 10/10 |

### Os 3 erros que restam no `novo`

- **"foquem só na bola":** a bola já estava confirmada. O sistema tirou garrafa e cubo, ficou sem objeto por buscar e mandou os robôs à doca. Pela regra da missão, isso está certo. O verificador conta como erro porque os robôs se mexeram.
- **"robot1, vá até a porta":** a LLM deixou o lugar vazio. O código recusou e listou os lugares conhecidos, e ninguém se moveu. Antes da correção, ela escolhia a `juncao`. A regra nova ("lugar fora da lista: vazio") a deixou mais cautelosa.
- **"robot1, dá uma olhada no fim do corredor"** (controle): a LLM classificou como acrescentar objeto. O código respondeu "Não reconheci objetos do catálogo no comando", e ninguém se moveu.

## O que estava errado e o que mudou

1. **O classificador não estava ligado ao ciclo** (`ciclo.py`, `coordenador.py`).
   - Antes: frase sem regra ia ao orquestrador. Ele não tem ação para tirar objeto nem para ir a um lugar com nome, e respondia "Não mudei nada".
   - Agora: a frase vai ao `classificar_comando`, numa thread (o laço segue), e o código executa a intenção no passo seguinte, com o código de sempre (`_remover`, `_pedido_novo`, `_ordem`, `estado_texto`).
   - `outro` (pista, pedido de estratégia) e falha da LLM seguem para o orquestrador, como antes.
2. **Regra que reconhece "ir" sem achar o destino** ("robot1, vá para o lab") recusava a frase. Agora a frase passa à LLM, que resolve pelas descrições dos lugares. Isso dispensa novos apelidos.
3. **A LLM inventava um lugar:** "auditório" virava `sala_oeste`.
   - O prompt diz para deixar o lugar vazio quando ele não está na lista.
   - O código (`llm.lugar_apoiado`) só aceita o lugar se a frase citar uma palavra do nome, da descrição ou dos apelidos dele, ou o começo dela ("lab" → laboratório). Sem isso, o código recusa o destino.
4. **Voltar virava parar:** "volta pra base" deixava o robô parado no corredor, nas 20 frases do ensaio da manhã.
   - O prompt separa `parar` de `doca`.
   - O código troca `parar` por `doca` quando a frase diz volta, base, casa ou doca.
   - As regras de doca aceitam também "base", "casa", "robô dois", "todos para a doca" e "recolham os robôs".
5. **"Só X" invertia:** "agora só a garrafa" tirava a garrafa.
   - Com "só", "somente" ou "apenas" na frase, o código põe o objeto em `manter`.
   - Sem essa palavra, `manter` não vale. **Esta correção veio de uma regressão que eu mesmo causei:** o exemplo de "só X" no prompt fez a LLM pôr em `manter` o objeto de "pode esquecer o cubo", e a garrafa saía no lugar do cubo (tirar objeto caiu de 12/13 para 8/13). A medida pegou o erro.
6. **"não procurem mais o cubo"** virava pedido de acrescentar. A regra de pedido agora ignora frases com "não", e a LLM fica com elas.

Os exemplos novos do prompt foram escritos fora dos dois conjuntos ("ginásio", "regresse à base", "o urso, só ele"), para não decorar as frases medidas.

## Limites

- **Tempo:** as frases medidas no notebook levaram até 3,2 s. O prompt ficou maior, e a mediana do classificador passou de ~1,1–1,5 s para ~2,2 s neste notebook. No [registro de 14/12](../2026-12-14-comandos-llm/README.md) a mediana do classificador foi de 2,2 s com o prompt antigo. **A espera no PC do laboratório pode passar de 3 s.** Falta medir lá, com o YOLO e o Nav2 no ar.
- **As frases são minhas:** o controle mostra que a correção generaliza para frases minhas, não para as do Victor. Um 3º banco escrito pelo trio ainda falta (E17).
- **A situação é uma só:** 90 s, os três buscando. Não foram medidos comandos com robô confirmando, voltando ou parado, nem dois comandos seguidos.
- **Sem robô:** o `Ciclo` é o real, mas os robôs são os virtuais do `avaliar.py`.
- Resultados por frase: [`resultado-antes.json`](resultado-antes.json) e [`resultado-depois.json`](resultado-depois.json), cada linha com o caminho, o conjunto, a via (código, LLM ou orquestrador), o tempo e a resposta.

## Testes de unidade

`missao/test_comandos.py` ganhou 11 testes, sem LLM:
- regras de doca;
- "ir" sem destino;
- execução da intenção classificada;
- `outro` e falha seguindo para o orquestrador;
- a thread que não trava o passo;
- conferência do lugar, de parar → doca, de "só X" e da negação.

Resultado no container: 256 passaram. Falha só `test_config.py::test_robo_sem_doca_pega_doca_extra_ou_recusa`, que já falhava antes: ele grava no repositório montado só para leitura (anotado no DESIGN, passo 2).
