# 10/12: giro em cada ponto e espaçamento, com o alcance de 2,5 m

**Pergunta.** Em 09/12 o alcance medido subiu de 1,5 para 2,5 m (D4). Isso muda duas escolhas:
- Vale aumentar o espaçamento dos pontos de busca (C3), hoje 1,8 m?
- O giro de 360° em cada ponto (C6) cabe no prazo, ou faz a busca não terminar?

**Resposta curta.**
- Fica 1,8 m: espaçamento maior não ajuda.
- O giro custa ~10 s em média com objetos visíveis e ~35–45 s com objetos escondidos, e ninguém perdeu o prazo.
- O ganho do giro no avaliador é pequeno: +0,1 a 0,2 objeto, só com objetos escondidos.
- **A decisão do giro depende do teste de hoje com o robô andando (D7)**, porque o avaliador supõe que a câmera detecta andando tão bem quanto parada.

## Como foi medido

Avaliador sem Gazebo (`hipoteses.py` do [estudo de 09/12](../2026-12-09-ronda-e-visao/README.md)), com:
- a volta obrigatória (`PRAZO=1`) e a divisão "os três ao corredor primeiro" (`todos-corr-1o`, a do `ciclo.py`);
- as docas medidas em 09/12, alcance de 2,5 m e 30 cenários por linha;
- dois tipos de objeto: `ideal` (espalhados, sempre detectados quando à vista) e `cadeira` (junto de móveis, metade do entorno bloqueada, 50% de chance por olhada).

Giro de 8 s: o Nav2 do TurtleBot 4 gira a no máximo 1 rad/s (`behavior_server`, `max_rotational_vel`), ou seja, ~6,3 s por volta mais a aceleração. Ainda não foi medido no robô.

```bash
R=docs/registros/2026-12-09-ronda-e-visao; D=docs/registros/2026-12-10-giro-e-espacamento
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -e PRAZO=1 -e GIRO=8 \
  -v "$PWD:/work" -w /work isac-tb4:humble python3 $R/hipoteses.py $D/cfg-1.8.yaml todos-corr-1o cadeira 30
```

Troque `GIRO` (0 ou 8), o `cfg-*.yaml` (espaçamento 1,8, 2,2 ou 2,6 m) e o objeto (`ideal` ou `cadeira`). Cada linha leva ~1 min. A saída completa está em [`resultado.txt`](resultado.txt).

## Resultado

| Giro | Espaçamento | Objetos visíveis: achados / fim médio | Atrás de cadeira: achados / fim médio | Acoplados até 600 s |
| --- | --- | --- | --- | --- |
| 0 s | 1,8 m | 4,00 / 404 s | 2,97 / 502 s | 30/30 |
| 0 s | 2,2 m | 4,00 / 404 s | 2,83 / 490 s | 30/30 |
| 0 s | 2,6 m | 3,97 / 392 s | 2,67 / 466 s | 30/30 |
| 8 s | 1,8 m | 4,00 / 415 s | **3,07** / 545 s | 30/30 |
| 8 s | 2,2 m | 4,00 / 413 s | 3,00 / 535 s | 30/30 |
| 8 s | 2,6 m | 4,00 / 398 s | 2,87 / 499 s | 30/30 |

## O que isso quer dizer

- **O giro não faz perder o prazo.** Quem garante isso é a volta obrigatória (`logica.cabe`): um robô só aceita um ponto se a ida, o tempo no ponto (`tempo.por_ponto`), a volta e a margem cabem no tempo restante. O giro custa **pontos visitados**, não o prazo.
- **Espaçamento maior não compensa:** a 2,6 m sobra tempo, mas acham-se menos objetos escondidos. Fica 1,8 m.
- **O ganho do giro aqui é pequeno porque o avaliador é otimista:** ele conta tudo o que entra no campo de visão com o robô andando. Na câmera real, com o robô em movimento, a detecção pode cair (borrão, poucos quadros seguidos; o `no_camera.py` exige 3). Se cair, ver parado e girando vale muito mais.

## Limites

- Os pontos do avaliador saem do `pontos_de_observacao` com `raio_robo` 0,20, sem a `folga_pontos` de 0,45 m e sem o `longe_das_docas` do `lab-pontos.yaml` (37 pontos). A contagem de pontos difere da missão; a comparação entre linhas vale.
- O giro de 8 s é uma conta, não uma medida.

## Para decidir no laboratório (hoje)

1. Medir o tempo de uma volta e a detecção durante ela, com um objeto a ~1,5 m:
   ```bash
   ros2 action send_goal /robot2/spin nav2_msgs/action/Spin "{target_yaw: 6.28, time_allowance: {sec: 20}}"
   ```
   O `visao/medir.py` (ou o `ros2 topic echo /robot2/visao/deteccoes`) diz se o objeto aparece em 3 quadros seguidos enquanto gira.
2. Andando a ~0,2 m/s, passar pelos objetos a 1–2 m e contar os quadros com detecção (D7).
3. Regra prática:
   - se a detecção andando for boa, o giro é opcional;
   - se for fraca, o giro entra, e a volta obrigatória continua segurando o prazo.

## Complemento: dois robôs no corredor indo "ao mesmo lugar"?

**Preocupação (Isac, 10/12):** com 1 robô na sala e 2 no corredor, a estratégia `corredor` do código manda os dois do corredor ao ponto livre mais longe da porta. Os dois vão juntos ao fundo?

**Como o código faz:** o primeiro a sair pega o ponto mais longe da porta, e o segundo, o mais longe que ainda está livre. Os dois vêm do fundo para a porta **alternando pontos**, a ~2 m um do outro. Não repetem ponto, mas andam próximos o tempo todo.

**Comparação no avaliador:**
- `corredor`: a estratégia do código (`cfg-corredor.yaml`, `robos: 2`);
- `2corr-fundo`: o corredor dividido em x = −38, com robot1 do fundo até −38 e robot2 de −38 até a junção, os dois varrendo do oeste para a porta; o robot3 fica na sala.

Alcance de 2,5 m, pontos a 1,8 m, volta obrigatória, 30 cenários. Saída completa em [`resultado-divisao.txt`](resultado-divisao.txt).

```bash
docker run --rm --user "$(id -u):$(id -g)" -e PYTHONDONTWRITEBYTECODE=1 -e PRAZO=1 -e GIRO=8 \
  -v "$PWD:/work" -w /work isac-tb4:humble python3 $R/hipoteses.py $D/cfg-corredor.yaml corredor cadeira 30
```

| Giro | Divisão | Visíveis: achados / fim | Escondidos: achados / fim |
| --- | --- | --- | --- |
| 0 s | `corredor` (código) | 4,00 / 381 s | 2,87 / 457 s |
| 0 s | `2corr-fundo` (2 trechos) | 3,97 / 391 s | 2,97 / 457 s |
| 8 s | `corredor` (código) | 4,00 / 406 s | 3,07 / 502 s |
| 8 s | `2corr-fundo` (2 trechos) | 3,90 / 411 s | 2,70 / 503 s |

**Leitura:**
- No tempo e nos objetos, as duas empatam, com vantagem leve para a do código.
- **O avaliador não simula um robô atrapalhando o outro.** No Gazebo de 09/12, os robôs juntos no corredor não causaram falhas, mas o corredor real, com móveis e pessoas, não foi testado.
- A divisão em dois trechos mantém os robôs longe um do outro, ao custo de nada no avaliador. **Decisão do trio (C5).**
