# Pontos provisórios das docas

Coordenadas no referencial `map`, em metros; orientação `yaw` em graus. Registro feito em 08/12/2026 a partir das leituras de `scripts/pose_atual.py` fornecidas pelo operador.

| Doca | Leitura atribuída | Pose `[x, y, yaw]` | Incerteza da posição |
| --- | --- | --- | --- |
| Doca 1 | Primeiro ponto | `[-21.99, -3.96, -6.0]` | `~0.40 m` |
| Doca 2 | Terceiro ponto | `[-22.02, -3.17, -6.9]` | `~0.29 m` |
| Doca 3 | Ponto do meio (segunda leitura) | `[-22.12, -2.61, 7.0]` | `~0.31 m` |

## Observação sobre as leituras

Esses pontos foram atribuídos às docas conforme solicitado: primeiro ponto como Doca 1, terceiro ponto como Doca 2 e ponto do meio como Doca 3. As leituras são estimativas AMCL do mesmo robô em momentos diferentes, enquanto ele se movimentava; não confirmam, por si só, a pose física de cada doca nem que o robô estivesse acoplado nela ao medir.

As incertezas registradas (`~0.29–0.40 m`) são maiores que a referência de aproximadamente `0.1 m` indicada no roteiro de medição. Portanto, mantenha as coordenadas como provisórias até medir cada doca com o robô acoplado e a localização convergida.
