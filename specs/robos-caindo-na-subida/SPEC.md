# Spec leve: robôs caindo na subida

**Status:** aprovada em 17/12/2026. S1 (Nav2 em sequência, descoberta pelos robôs), S2, S3 e S4 implementados em 17/12, sem robô; falta a verificação com robô (critério de pronto). Nível: spec leve.

# Objetivo

No dia do desafio, com os três robôs ligados e nas docas, **um comando** (`painel.sh`) deixa os três prontos em até ~2 min, **sem reinício manual**, e eles ficam com os dados chegando ao PC durante os 10 min da rodada.

# Contexto

Em 17/12 a subida dos três precisou de 5 tentativas, de um reinício do `discovery.service` (robot3) e de um reinício da base na mão (robot1). Depois disso, na rodada, o robot1 perdeu os dados de novo no fim do corredor. O horário no laboratório é contado: não dá para alguém religar robô a cada queda. Outras equipes usam os mesmos robôs sem isso, logo antes de nós, e por isso a suspeita é **algo que nós fazemos**.

## O sintoma (B6)

O robô continua ligado. O ping fica em 2 a 9 ms e o ssh responde. Mesmo assim, o PC deixa de receber `odom`, `dock_status` e TF, e às vezes também o `scan`. Às vezes o Nav2 nem ativa, porque o bond de 4 s estoura.

## Evidência

Ocorrências levantadas em 17/12. As fontes são as pendências (B6), os registros de 11 a 16/12, `logs/ambiente-2026121*.jsonl` e `logs/b6-*`.

| Data | Robô | Sintoma | O que rodava | O que resolveu |
|---|---|---|---|---|
| 11/12 | robot2 (3×) | sem `odom`, `dock_status` e bateria; o `scan` chega | visão no robô, vários Nav2 e `ros2` CLI no PC | `restart-app` da Create 3 (por dezenas de minutos) |
| 11/12 noite | robot1 | sem `odom`, depois sem `dock_status` | Wi-Fi limpo (2 a 3 Mbit/s) | voltou; causa não provada |
| 14/12 | robot1 | sem `odom` e `scan` no PC; no robô o `odom` estava a 20 Hz | 3 `amcl` e 8 `lifecycle_manager` órfãos no PC | reinício dos robôs |
| 14/12 | robot3 | sem `odom`, `dock_status` e TF; Nav2 não ativou | servidor do robô com 13.216 "Matching unexisting participant" em 18 min, 56 % do container do PC | reinício |
| 15/12 | robot1 | após ~25 min parado, somem `odom`, `scan`, `dock_status` e a ação `dock` | 1 robô só, descoberta pelo robô | reinício; 0 → 1.160 erros em 3 min, 83 % do PC |
| 17/12 | os 3 | Nav2 não ativou em 120 s (bond de 4 s) | 3 Nav2 juntos, descoberta pelos robôs | `ISAC_DESCOBERTA=pc`: ativou em 11 s |
| 17/12 | robot3 | sem `odom`, `dock_status` e TF | depois da subida abortada | reinício do `discovery.service` |
| 17/12 | robot1 | sem `odom`, `dock_status` e TF; o PC vê 51 tópicos `/robot1/*`, contra 70 dos outros | 5 subidas seguidas, `ISAC_DESCOBERTA=pc` | reinício do `discovery` **não** resolveu; resolveu reiniciar a base na mão |
| 17/12 rodada | robot1 | TF "too old" desde t≈116 s, pose congelada desde t≈200 s, nenhum quadro da câmera | 3 robôs, corredor, `ISAC_DESCOBERTA=pc` | (fora da rodada) |

O que separa as quedas das subidas boas:
- **Participantes mortos no servidor do robô.** Nas quedas medidas, 56 a 83 % vieram do container do PC. Cada `ros2` CLI, cada Nav2 e cada subida abortada cria um participante novo e deixa outro morto.
- **Subidas repetidas e abortadas vêm antes das quedas:** 7 em 14/12 e 5 em 17/12.
- **O Wi-Fi sozinho não explica.** Houve queda com ping de 4 a 9 ms.
- **A visão no robô não é necessária para cair.** O robot3 caiu em 17/12 com `--visao pc`, sem nada nosso no robô.
- **Relógio:** em 17/12 os Pis estavam sincronizados (NTP ativo). O relógio da Create 3 não foi conferido.

## Comparação com o oficial

Pesquisa feita em 17/12 nos repositórios oficiais e no manual:
- `turtlebot4_setup` (humble), `configure_discovery.sh`;
- manual, páginas *Discovery Server*, *Networking*, *Create 3*, *FAQ* e *Multiple robots*;
- documentação da Create 3, página *Discovery server*;
- issue turtlebot4 #378.

| Ponto | Oficial | Nós |
|---|---|---|
| Topologia | Um servidor por robô, no Pi. O PC é cliente de todos (`ROS_DISCOVERY_SERVER="ip1:11811;ip2:11811;"`). | Igual. |
| Servidor no PC | **Desaconselhado:** "would add significant load on all of the robots". | `ISAC_DESCOBERTA=pc`: um servidor no PC ligado aos dos robôs. |
| `ROS_SUPER_CLIENT` | `[ -t 0 ] && True \|\| False`: só em terminal interativo. | `True` no container inteiro (`lab.sh`); o Nav2 sobrescreve com `False`. |
| O que roda no robô | Só o serviço de fábrica, configurado uma vez com `turtlebot4-setup`. | Com `--visao pc`, nada. Com `--visao robo`, o nosso container da OAK-D e o `no_camera.py`. |
| Processos no PC | Não diz. | ~100 participantes (3 Nav2 de ~33 processos), coordenador, painel, visão, LLM e `ros2` CLI avulso. |
| Recuperação | `turtlebot4-daemon-restart`; reinício do app da Create 3 pelo portal web ou da base (tirar da doca e segurar o Power); "Reset Create3" no `turtlebot4-setup` quando somem os `_do_not_use`. | Reinício do `discovery.service` (não está no manual) e da base na mão. |
| Rede | Pi em 5 GHz; a Create 3 não precisa de Wi-Fi com Discovery Server. | 2,4 GHz (`Robotica_Deco`). |
| Relógio | Issue #378: TF e scan descartados por relógio dessincronizado. NTP da Create 3 apontando para o Pi. | Pis sincronizados em 17/12; a Create 3 não foi conferida. |

**Nenhuma issue oficial tem o nosso sintoma exato.** Não li o código das pastas de Vidal e Roberto, porque elas não estão neste disco. Usei só `docs/referencias/roberto-e-vidal.md`, que é uma revisão estática.

**O que é só nosso é o volume e a rotatividade:** muitos participantes do PC, nascendo e morrendo a cada subida, a cada `ros2` CLI e a cada Nav2 abortado. As outras equipes, pelo que temos, sobem uma vez e não ficam subindo e descendo.

## Achado de 17/12 (tarde): a base vê as outras bases no modo pelo PC

O log da Create 3 do robot3 (`logs/b6-20261217-125523-robot3/create3.txt`, 114 vezes, e `-130443-`) tem:

> `Found 3 publishers on topic _internal/wheels_command! Use namespaces or DOMAIN_ID if you have multiple robots on the same network!`

- Os tópicos internos da base não têm namespace. Com o servidor do PC ligado aos três servidores, a descoberta de uma base vaza para as outras, e o robot3 passou a ver o comando e a contagem de rodas dos três.
- Isso só aparece no robot3, nas coletas feitas depois de horas no modo `ISAC_DESCOBERTA=pc`. As do robot1 no mesmo modo dão 0. Então não explica todas as quedas.
- Depois disso, ao recriar o container no modo pc com só robot1 e robot2, nenhum dos dois entregou dados, nem o robot2, que estava bom.

**Decisão (17/12):** a descoberta pelo PC deixa de ser usada. O padrão volta a ser o oficial.

# Hipótese principal (não provada)

O PC sobrecarrega o servidor de descoberta de cada robô. Os participantes do container se registram e somem várias vezes, e o servidor do Pi acumula participantes mortos. Em algum momento, a ligação entre o Pi e a Create 3 (`create3_republisher` e o servidor) deixa de entregar `odom`, `dock_status` e TF ao PC.

Dois fatos apoiam isso: reiniciar só o servidor às vezes resolve, e às vezes só reiniciar a base resolve.

**Ainda sem prova:**
- se o modo `ISAC_DESCOBERTA=pc` alivia o robô ou piora; o manual diz que piora;
- se o problema está no Pi ou na Create 3.

# Soluções possíveis, em ordem de custo

1. **S2, subir uma vez e não mexer** (procedimento e um ajuste pequeno).
   - Durante o dia, nada de `ros2` CLI avulso no PC: a conferência já é um nó só (`missao/conferir.py`).
   - Nada de subidas repetidas.
   - Quando um robô falha, o `ambiente_lab.sh` refaz só ele (já é idempotente).
   - O que muda: o `ambiente_lab.sh` não reinicia o Nav2 de quem passou.
2. **S3, `ROS_SUPER_CLIENT` como no script oficial.** Hoje é `True` no container inteiro. Passa a valer `True` só no terminal interativo e `False` nos processos sem terminal (coordenador, painel, visão, Nav2). A mudança é de uma linha em `scripts/lab.sh`. Um super client recebe a descoberta de todo mundo, e isso é tráfego que o servidor do robô envia a cada processo.
3. **S1, decidir o modo de descoberta com uma medida.** Os dois modos, com os 3 robôs, por 25 min parados mais uma rodada, contando os "Matching unexisting participant" no `journalctl -u discovery` de cada robô e as quedas.
   - Hoje o `ISAC_DESCOBERTA=pc` ativa o Nav2 em 11 s, mas o manual o desaconselha, e o robot1 caiu depois dele.
   - A alternativa oficial: descoberta pelos robôs, S3, e o Nav2 subindo **um robô de cada vez**, para o bond de 4 s não estourar.
4. **S4, procedimento do dia escrito**, em uma página:
   - ligar os robôs, esperar ~5 min (a câmera leva isso depois do boot) e rodar um `painel.sh`;
   - em falha, recuperar nesta ordem: `turtlebot4-daemon-restart`, depois `discovery.service`, depois o app da Create 3 pelo portal web, depois a base;
   - anotar o que resolveu.
5. **S0, relógio:** a conferência lê, por ssh e só leitura, a diferença de horário de cada Pi e reprova acima de 0,1 s. A Create 3 usa o Pi como NTP (issue #216). Isso só entra se a medida da S1 mostrar o relógio como causa.
6. **S6, se o resto não bastar:** Pi em 5 GHz (o manual recomenda), ou menos processos do Nav2 por robô.

A detecção durante a rodada **já foi feita** na frente A: um robô sem `odom` há 15 s sai da rodada e solta a doca. Assim, uma queda não trava os outros.

# Orçamento (basico-bem-feito)

A referência oficial não instala nada no robô além do `turtlebot4-setup`, e no PC só um `setup.bash` com 3 variáveis. S2, S3 e S4 mudam configuração e procedimento, com **zero arquivo novo de código**: uma linha no `lab.sh`, poucas linhas no `ambiente_lab.sh` e uma página de procedimento. S1 é uma medida, não código. Teto da primeira versão: ~100 linhas de diff.

# Critério de pronto

- 3 subidas do zero seguidas (robôs ligados e nas docas), cada uma com um `painel.sh`, os 3 `ok`, sem nenhum reinício manual.
- Depois, 25 min parados e uma rodada no corredor sem nenhum `sem dados` (frente A) e sem B6.
- O resultado, com commit, versões e logs, vai num registro de laboratório.

# Passos

- [x] S3 (17/12): `scripts/lab.sh` com `ROS_SUPER_CLIENT=False` no container e `True` só no terminal do `lab.sh`; `ros2 topic echo` dos scripts com o tipo explícito.
- [x] S2 (17/12): o `ambiente_lab.sh` já não refazia o Nav2 de quem passou; "sem `ros2` CLI avulso" está no [procedimento do dia](../../entregaveis/1-codigo-e-instrucoes/README.md).
- [x] S1, parte (17/12): Nav2 um robô por vez no `ambiente_lab.sh`; o modo pelo PC foi abandonado (achado acima), sem a medida de 25 min.
- [ ] S1, verificação: subida dos 3 sem `ISAC_DESCOBERTA=pc` e 25 min sem B6.
- [x] S4 (17/12): [procedimento do dia](../../entregaveis/1-codigo-e-instrucoes/README.md).
- [ ] S0 e S6: só se a medida da S1 apontar.
- [ ] Ver se a decisão de S1 merece um ADR (troca do modo de descoberta é difícil de reverter no dia).
