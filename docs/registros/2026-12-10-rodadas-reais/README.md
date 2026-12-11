# Rodadas reais de 10/12/2026 (robot1 + robot2): nenhum objeto confirmado

Execução verificada no laboratório, com os dois robôs reais, de 20:09 a 22:42 (horário dos nomes dos registros). Os registros estão em `logs/` (nomes abaixo). Pedido em todas: `Encontre o urso de pelúcia, a garrafa transparente, a bola de vôlei e o cubo mágico`, limite de 600 s, LLM Qwen3.5-4B no PC e visão `ep30` nos robôs.

## Ambiente

- **PC:** container `isac-lab`, Nav2 e AMCL no PC (`missao/subir_lab.sh robot1 robot2`), LLM `isac-llm`. Só um RViz aberto: com dois, um travou.
- **Robôs:** `robot1` (`192.168.68.59`, `horizonte` 313, **não calibrado**) e `robot2` (`192.168.68.60`, `horizonte` 270).
- **Visão:** `implantar_visao.sh robotN ep30` e `no_camera.py` com `fotos`.
- **Objetos:** urso, garrafa transparente, bola de vôlei e cubo mágico. Entre as rodadas, o operador mexeu pouco nos objetos e o cubo não saiu do lugar.

## Resultado

| Início | Área | Registro | Fim | Achados (`localizado`) |
|---|---|---|---|---|
| 20:09 | sala | `missao-20261210-200931.jsonl` | encerrada à mão | robot2: bola, cubo, garrafa |
| 20:30 | sala | `missao-20261210-203037.jsonl` | 538 s, `concluidos=[]` | robot2: bola, cubo, garrafa, urso |
| 21:07 | corredor | `missao-20261210-210706.jsonl` | 596 s, `concluidos=[]` | robot1: garrafa; robot2: cubo |
| 21:25 | corredor | `missao-20261210-212501.jsonl` | 476 s, `concluidos=[]` | robot2: urso, cubo |
| 22:26 | corredor | `missao-20261210-222638.jsonl` | não começou: `Ações de robot1 indisponíveis` (espera de 15 s) | — |
| 22:31 | corredor | `missao-20261210-223141.jsonl` | 641 s, `concluidos=[]`, terminou pelo `falar.sh` "DOCAR OS DOIS ROBOS" | **nenhum** |

Nenhuma confirmação cruzada em todo o dia: quem ia confirmar não via o objeto, ou ninguém via nada.

## Problemas e o que foi feito

| # | Sintoma | Causa | Commit |
|---|---|---|---|
| 1 | `falar.sh`: `Coordenador fora do ar` | Descoberta do Discovery Server levou mais de 10 s | `afed097`: espera 30 s |
| 2 | Robô sem ponto ficava parado | Sem novos pontos, ficava esperando ordem | `afed097`: refaz a volta (`repetir_pontos` padrão) |
| 3 | robot1 mandado 13 vezes ao mesmo ponto de confirmação | Regra de reserva e LLM repetiam a confirmação | `d83b10a`, `2585985`: no máximo 3 falhas por verificador e objeto |
| 4 | Câmera do robot1 a 0 Hz | O `implantar_visao.sh` das 19:45 travou | `090e158`: o `rodada.sh` recusa câmera sem quadros |
| 5 | robot2 parado em `saindo` (21:07, 152 s) | Resposta do Undock perdida | `4622e13`: prazo de 40 s |
| 6 | `Ações de robot1 indisponíveis` | Espera de 15 s pelas ações | `c98bf1e`: 45 s |
| 7 | LLM com HTTP 500 | Esquema JSON com `enum` vazio | `381172e` |
| 8 | Saída e acoplamento lentos (ver abaixo) | Resposta das ações da Create 3 perdida ou atrasada | `2e986c2`: `dock_status` decide |
| 9 | Câmera cai a cada acoplamento | `Segmentation fault` no `~/isac_visao/container.log` logo depois de `Stopping camera`. Provável: `power_saver: True` em `turtlebot4_bringup/config/turtlebot4.yaml`, que desliga a câmera na doca | Nenhum. Contorno: `implantar_visao.sh` antes de cada rodada |
| 10 | Última rodada sem nenhum achado, sem rastro no log | O `no_camera.py` não registrava detecções descartadas | `1b48d37`: uma linha por detecção com o destino; `4003a0c`: o `rodada.sh` traz o log |

### Saída e acoplamento: tempos de 10/12

Tempo em `saindo` (do pedido de Undock até livre) e em `acoplando` (do pedido de Dock até acoplado), tirado dos registros acima:

| Rodada | robot1 saindo | robot2 saindo | robot1 acoplando | robot2 acoplando |
|---|---|---|---|---|
| 20:09 | 11 s | 11 s | — | — |
| 20:30 | 11 s | **40 s** | 25 s | **50 s** |
| 21:07 | 10 s | **153 s** | 25 s | **104 s** |
| 21:25 | **48 s** | 20 s | 22 s | 17 s |
| 22:31 | 11 s | **47 s** | 24 s | **143 s** |

O normal é 10 a 11 s para sair e 22 a 25 s para acoplar. Nas 7 vezes acima disso não houve evento de falha: o coordenador só esperava a resposta. Em 22:31:

- **Saída do robot2.** Começou aos 11 s, quando o robot1 já estava livre: a fila de saída deixa só um robô desacoplar por vez, porque as docas são vizinhas. A resposta do Undock não veio, e ele só seguiu aos 51 s, pelo prazo. Ficou parecendo que ele esperava o robot1 passar pela porta (30 a 40 s), mas a porta não teve papel nisso.
- **Acoplamento do robot2.** Levou de 498 a 641 s. As linhas `revisão periódica do plano` no log são a LLM consultada a cada 60 s enquanto o coordenador esperava; ela respondia `seguir_plano`.

Não dá para provar, só pelos registros, se a resposta se perdeu ou se o robô demorou de verdade: o `dock_status` não era gravado. Desde o `2e986c2`, o registro diz `por: dock_status` ou `por: prazo`.

## Filtro de borda: em análise, não ligue antes de medir

**O que é.** Uma caixa que encosta na borda da imagem (3 px) não vira observação.

**Por que entrou** (`cc06283`, logo antes da rodada das 22:31, sem teste parado). As duas fotos de "cubo" do robot2 eram o piso tátil amarelo e vermelho (0,75) e um móvel branco (0,13), as duas no canto da imagem, e o robot1 foi mandado confirmar objetos que não existiam.

**O que aconteceu.** O filtro só esteve ligado na rodada das 22:31, a única do dia sem nenhum achado. A causa não foi provada:

- o `no_camera.log` daquela versão não registrava descartes;
- nenhuma foto nova saiu depois das 21:30;
- as câmeras entregavam quadros (o `rodada.sh` conferiu e o `container.log` só tem o `Stopping camera` do fim).

**Análise estática.**

- A borda de baixo não muda nada: uma base cortada ali já ficava sem posição no chão (`ponto_no_chao` recusa `v1 >= 636`).
- O filtro age nas bordas laterais e na de cima. Ali estão um objeto que entra pelo lado enquanto o robô passa ou gira e um objeto alto muito perto.
- Para virar observação, ele precisa de 3 quadros seguidos fora da borda.
- Isso deveria reduzir as detecções, não zerá-las. Mas não foi medido.
- **Precedente:** o detector por cor da simulação já descarta objetos cortados pela borda (`0d2b9a9`, 01/12, em `missao/detectores.py`). Lá, uma ponta cortada de um objeto grande foi aceita como outro objeto, com a posição errada em 1,2 m. No robô real, em 09/12, a garrafa térmica vermelha cortada na borda virou `skateboard` 0,23 (registrado em `docs/estudo_task_real.md`). Ou seja: caixa cortada dá classe e posição piores, e o filtro tem motivo. A dúvida é só quanto ele custa em detecções reais.

**Estado agora** (`1b48d37`). O filtro está desligado por padrão (`-p borda:=0`; ligue com `-p borda:=3`). O log marca `na borda; filtro desligado` em cada caso, então dá para contar sem perder nada.

**Proposta para amanhã, antes de qualquer rodada, com o robô parado na doca ou no chão:**

1. Rode `implantar_visao.sh robotN ep30` (leva o `no_camera.py` novo) e o `no_camera.py` com o padrão, sem `borda`.
2. Ponha cada objeto a 0,5, 1, 1,5, 2 e 2,5 m, no centro e no canto da imagem. Leia `ssh ubuntu@<IP> tail -f ~/isac_visao/no_camera.log`. Para cada caso, anote o destino da linha. Em especial: o objeto real aparece com `na borda`? Com que frequência?
3. Aponte a câmera para o piso tátil e o móvel branco. Veja se as linhas `cubo … na borda` aparecem e se elas viram `OBSERVAÇÃO`.
4. **Decida.** Se os falsos ficam na borda e os reais não, ligue `borda:=3`. Se não, deixe desligado e ataque os falsos de outro jeito: um limiar maior para `rubiks_cube` ou conferir a cor do cubo.

## Não verificado

- A correção do `dock_status` (`2e986c2`), testada só em unidade. Falta uma rodada real com `desacoplar_sem_resposta por: dock_status`.
- O `no_camera.py` com o registro novo, testado só na bancada (`visao/test_no_camera.py`, detecções sintéticas). Ainda não foi copiado para os robôs.
- O `rodada.sh` trazer o `no_camera.log` (`scp`), conferido só com `bash -n`.
- A varredura de ±35° no ponto de confirmação (`cc06283`): nenhuma confirmação chegou a acontecer.
- O `horizonte` do robot1 continua sem calibrar (313 é o padrão), e a posição que ele dá pode estar errada a mais de 1 m.
- O `power_saver` como causa da queda da câmera.

## Medição parada do robot1, 11/12 (fora da doca, sem localização, `horizonte` 313, filtro de borda desligado)

Objetos a distâncias marcadas no chão, 10 s cada, lidos com `visao/resumir_log.py`. Nenhuma rodada, nenhum movimento do robô.

| Objeto | Marca | Reportado | Observação |
|---|---|---|---|
| Urso | 1,0 / 1,5 / 2,0 / 2,5 m | 0,91 / 1,41 / 1,87 / 2,39 m (medianas) | Confiança 0,5 a 0,9 |
| Garrafa (`bottle`) | 1,0 / 1,5 / 2,0 / 2,5 m | 0,93 / 1,38 / 1,91 / 2,39 m | Confiança 0,5 a 0,9 |
| Cubo | 1,0 / 1,5 e 2,0 / 2,5 m | 0,93 m (0,29 a 0,48) / 1,40 a 1,89 m (até 0,82) / **não detectado** | Alcance prático do cubo: ~2,0 m. As marcas de 1,5 e 2,0 m caíram no mesmo trecho (faltou a pausa) |

- **Horizonte do robot1: conferido.** Erro constante de ~0,1 m (reporta mais perto), dentro de ±0,3 m. O 313 serve; não precisa recalibrar.
- **Perto da borda lateral** (45 cm do centro a 1,5 m, objeto inteiro): urso 0,39 a 0,92 e garrafa até 0,94, distância certa.
- **Cortado pela borda** (55 cm do centro, urso pela metade): ainda `teddy bear` 0,27 a 0,73, com 1,45 a 1,48 m (real 1,5). As 7 detecções tocavam a borda e **o filtro de borda as teria descartado**.
- O campo de visão acaba a ~0,6 m do centro a 1,5 m (a primeira tentativa, a 0,9 m, ficou fora da imagem).
- **Falso persistente à esquerda:** `skateboard` (0,31 a 0,77) com a caixa colada na borda esquerda, a ~2,1 m (70 quadros). Só vira observação se a cor pedida conferir; sem cor ou com `transparente`, não passa.
- **Os falsos do cubo (piso tátil amarelo e vermelho; móvel branco)** estão no corredor e não foram reproduzidos com o robot1. Pela foto do robot2 (21:27) e pela geometria: o piso tátil sai como `cubo` 0,75 com a caixa de 154 × 225 px, ~0,69 m de distância e **~0,12 m de largura**, contra ~0,05 m do cubo real (conferido nos dados acima). Um limite de largura física por objeto (cubo ≤ ~0,09 m) o descartaria sem custar detecções de borda. Implementado no mesmo dia (`-p largura_cubo:=0.10`): o log passa a trazer `larg X m` em cada detecção e descarta o cubo largo demais. Falta validar nos robôs.
- Os `garrafa skateboard` de 0,3 a 0,8 a ~2,1 m, caixa colada à esquerda, são os pés da cadeira de rodinhas do laboratório. Só viram observação se a cor pedida conferir (garrafa preta, bege ou vermelha); com transparente ou sem cor, não passam.
