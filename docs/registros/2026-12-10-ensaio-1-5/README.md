# Ensaio 1.5, 10/12/2026 às 16:05: robot1 acha cubo e bola e volta à doca

Roteiro: [Ensaio 1.5](../../laboratorio/ensaio-1-5/README.md). Execução verificada no laboratório, com o robô real.

## Ambiente

- **Commit:** `8621a0e`. PC: notebook do Isac (`192.168.68.50`), container `isac-lab` (`isac-tb4:humble`), Discovery Server do robot1 (`192.168.68.59`).
- **Robô:** `robot1`, ligado de novo às 17:33 UTC (B6), na doca, bateria em 100%.
- **Nav2:** `missao/subir_lab.sh robot1` desde 14:49. A pose inicial veio da doca do `lab.yaml`, pelo `preparar.sh`.
- **LLM:** `ISAC_DESTACADO=1 ./scripts/llm.sh`.
- **Visão:** `ep30` carregado com `carregar_modelo.sh ep30` e `no_camera.py` com `fotos`, horizonte padrão 313.
  - O `ep30.blob` já estava no robô desde 09/12 (20:48 UTC). Os pesos não existem neste notebook (`treino_visao/pesos/` fica fora do git), então foi atualizado só o código da visão.
  - Não foi conferido se é o mesmo `ep30` usado pelo robot2 no ensaio 2.
- **Objetos:** cubo mágico, bola de vôlei, garrafa e urso de pelúcia na sala leste, em posições surpresa escolhidas pelo operador.

```bash
./scripts/rodada.sh 'Encontre o cubo mágico e a bola de vôlei' --config missao/config/ensaio-1-5.yaml --robos robot1 --limite 300
```

## Resultado: `FIM valido=True concluidos=['cubo', 'bola'] acoplados=['robot1'] duracao=228.0`

| Tempo | Evento |
|---|---|
| 0,0 s | A LLM entende o pedido: `alvos=['cubo', 'bola']` |
| 0,1 s | Começa a sair da doca |
| 11,9 s | 1ª decisão da LLM (11,7 s): rota `sala_leste` |
| 90,6 s | Livre, fora da doca. **A saída levou 90 s** (ver abaixo) |
| 90,6 s | Ponto 3 do log (4 do mapa) |
| **103,0 s** | **Bola concluída** (`sem_confirmacao=True`), em (-20,22; -5,91) |
| 106,0 s | Ponto 4 do log (6 do mapa) |
| 123,5 s | Ponto 2 |
| 133,4 s | **Garrafa: só `avistado`**, em (-23,30; -2,61) |
| 155,3 s | Ponto 1 |
| 174,2 s | Ponto 0 |
| 178,6 s | `nova_volta`: recomeça pelos 5 pontos |
| 182,2 s | Volta à doca, **motivo `prazo`** (volta estimada em 57,9 s, mais a margem de 60 s) |
| **185,9 s** | **Cubo concluído** no caminho da volta, em (-21,85; -1,51) |
| 190,2 s | A LLM manda buscar de novo, e o código recusa 6 vezes: "todos os objetos já foram concluídos" |
| 205,3 s | Acoplando |
| 228,0 s | Acoplado, 72 s antes do limite |

Tempos (`analisar.py`): volta real de 46 s contra 58 s estimados (navegar 23 s, acoplar 23 s), razão 0,79.

![rodada no mapa](rodada.png)

No mapa: em azul, os pontos da busca; em cinza, os que ficaram fora; `#n`, a ordem das buscas; estrelas vermelhas, os objetos.

## Critérios do roteiro

| Critério | Resultado |
|---|---|
| Pedido entendido | ✅ `interpretacao` e `inicio` com `alvos=['cubo', 'bola']` |
| Pontos | ✅ Só `ponto` 0 a 4 (0, 1, 2, 4 e 6 do mapa). Nunca foi aos pontos 3 e 5 |
| Cubo e bola achados | ✅ Dois `concluido` com `sem_confirmacao=True`, uma foto de cada. ❓ Posição da bola: (-20,22; -5,91) cai a leste da parede do mapa, fora da sala (estrela vermelha à direita); conferir com o operador |
| Garrafa e urso ignorados | ✅ Garrafa: um `avistado` e 3 fotos, nunca `concluido`. ➖ O urso não foi reconhecido em nenhum momento: sem evento e sem foto |
| Sem pedido de confirmação | ✅ Nenhuma ação `confirmar` e nenhuma recusa por falta de outro robô |
| Volta automática | ⚠️ Não testada: a volta foi pelo **prazo** (182,2 s). O cubo foi achado 3,7 s depois, já voltando. A volta por "todos concluídos" não chegou a acontecer |
| Nova volta nos pontos | ✅ `nova_volta pontos=5` aos 178,6 s, depois dos 5 pontos, com o cubo pendente |
| Prazo | ✅ Acoplado aos 228 s, com `FIM valido=True` |

## Fotos (a primeira de cada objeto)

| Objeto | Foto | Confiança | Posição no mapa |
|---|---|---|---|
| Bola (pedida) | [bola-190647.jpg](bola-190647.jpg) | 0,42 | (-20,22; -5,91) |
| Cubo (pedido) | [cubo-190810.jpg](cubo-190810.jpg) | 0,23 | (-21,85; -1,51) |
| Garrafa (não pedida) | [garrafa-190717.jpg](garrafa-190717.jpg) | 0,86 | (-23,30; -2,61) |

Os nomes trazem o horário do robô, em UTC: 19:06:47 UTC = 16:06:47 no laboratório. Todas as fotos ficam em `logs/fotos-ensaio-1-5/`, fora do git: 1 da bola, 1 do cubo e 3 da garrafa. O log da rodada está em [missao-20261210-190500.jsonl](missao-20261210-190500.jsonl).

## Problemas e primeiro sintoma

1. **Saída da doca em 90 s** (o `robot2` levou 6,8 s no ensaio 1). A ação `Undock` só respondeu aos 90,6 s, com a pose do AMCL ainda a ~10 cm da doca (-21,92; -4,30). Com um robô só, nenhuma fila segura a saída: o tempo é da própria ação. Não se sabe se o robô ficou parado ou se a resposta demorou a chegar ao PC (resposta perdida, como no erro 2 de B1). Esses 90 s fizeram a volta sair por prazo antes de achar o cubo.
2. **A LLM repete a mesma ação até 6 vezes** numa decisão (`planejar(robot1)` ×3, `buscar(robot1, sala_leste)` ×6). Não atrapalhou: o código aplica a mesma rota.
3. **Motivo da 1ª consulta:** "distribua os três robôs pelas áreas", mesmo com um robô. É o texto fixo do coordenador, fora do aviso `SOZINHO`.
4. **RViz da câmera:** `sim/localizacao-camera-lab.rviz` tem `/missao/robot2/deteccoes_imagem` fixo no painel da câmera. Para o robot1, foi usada uma cópia com o tópico trocado (`logs/rviz-ensaio15-robot1.rviz`).
5. **Ao subir a visão:** `pkill -f visao/no_camera.py` dentro do mesmo `ssh` encerrou o próprio comando, porque o texto do comando contém o padrão, e o nó não subiu. Foi subido de novo sem o `pkill`.
