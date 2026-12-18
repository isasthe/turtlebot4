# A vida de uma rodada, do pedido ao último acoplamento

Este documento segue **uma rodada no tempo** e, em cada etapa, diz quem age, por qual tópico ou ação, e em que arquivo está. Serve para ligar as caixas do [diagrama](../../entregaveis/2-diagrama/README.md) ao código. As etapas seguem o enunciado: saída dos docks → busca distribuída → detecção e aviso → confirmação por outro robô → retorno.

Valores como 5 Hz, 25 s e 0,5 m estão nas constantes de `missao/ciclo.py` e em `missao/config/*.yaml`; se mudarem lá, este texto fica velho.

## 0. Quem roda onde

| Processo | O que é | Conversa com |
| --- | --- | --- |
| `coordenador.py` | Nó ROS 2 único. Dentro dele vive o `Ciclo` (`ciclo.py`) com a memória (`Missao`, `logica.py`) e um **agente lógico por robô** | Ações `undock`, `navigate_to_pose`, `dock` de cada robô; `amcl_pose`; `/missao/*` |
| `visao/no_pc.py` (laboratório) ou `percepcao_camera.py`/`percepcao_simulada.py` (simulação) | Um nó para os três robôs | Câmera, profundidade e TF de cada robô → `/missao/observacao` |
| `llama-server` (container `isac-llm`) | A LLM, por HTTP | O coordenador (`llm.py`, `orquestrador.py`) |
| `vigia.py` × 3 | Um por robô, independente | Ouve `/missao/estado`; age só se o coordenador calar |
| `falar.py` | Cliente do operador | `/missao/comando` → `/missao/resposta` |
| painel (`painel/`) | A tela do operador no laboratório: mapa, conversa e decisões | `/missao/comando`, `/missao/estado` e o `.jsonl` da rodada |

O coordenador decide a **5 Hz** (`ciclo.passo()`); o ROS acorda o laço mais vezes (o `/clock` simulado chega centenas de vezes por segundo), mas o passo só roda a cada 0,2 s. A consulta à LLM roda numa **thread separada**: enquanto ela não responde, os robôs seguem a última rota e a regra determinística vale.

## 1. Preparação: mapa único e localização

Requisito 1. O que garante "três robôs no mesmo referencial":

1. Os três carregam **o mesmo arquivo de mapa** (`mapa:` no YAML da missão; na simulação o argumento `map` do `sim.launch.py`), cada um no seu namespace (`/robot1`, `/robot2`, `/robot3`), com o próprio AMCL e o próprio Nav2.
2. A **pose inicial** de cada AMCL é a pose da doca, lida do YAML (`robos[].doca`). `missao/preparar.sh` confere que o robô está acoplado (`dock_status`), chama o serviço `/robotN/set_initial_pose` e ativa o Nav2.
3. Tudo o que o coordenador recebe (`amcl_pose`, observações) e envia (metas) está no frame `map`.

Consequência importante: **os robôs não se localizam uns aos outros**. Se o AMCL de um robô derivar, a posição que ele relata de um objeto sai deslocada. É por isso que a confirmação compara posições com uma tolerância (0,5 m) e usa **outro** robô, com outro erro de localização.

Os **pontos de observação** vêm do mapa: `gerar_pontos.py` gera os pontos alcançáveis e os agrupa em áreas (no `maze`, por direção: norte, sul, nordeste...). O `mapa.py` calcula distâncias **pelo caminho livre**, não em linha reta, e a visada (há parede entre o ponto e o objeto?).

## 2. Início: do pedido à primeira rota

1. O operador fala (`scripts/falar.sh` ou `--pedido`). `llm.interpretar_pedido` devolve ids do **catálogo** do YAML (a LLM escolhe, não inventa); sem servidor, `alvos_por_palavras` casa palavras. Evento `interpretacao`.
2. `criar_missao` monta a `Missao` e pré-calcula as distâncias pelo mapa ("Calculando distâncias pelo mapa..."). `iniciar()` marca o instante zero. Evento `inicio`.
3. **Saída das docas.** Com docas a menos de `docas_coladas` (1 m) uma da outra, os robôs desacoplam **um por vez** (`fila_saida`, evento `fila_saida`): cada um sai, afasta-se 1,2 m (`SAIDA`) e só então o próximo desacopla. Fase `saindo` → `livre`.
4. **Primeira consulta à LLM** (motivo "início da missão"). Ela recebe `MISSAO` e `ESTADO`, vê o `plano_sugerido` do planejador e normalmente responde `seguir_plano(todos)`. O coordenador **expande** essa ação nas rotas do planejador (`ciclo._aplicar_orquestrador`) e valida cada uma (`orquestrador.validar`).

   Enquanto a LLM pensa (4 a 60 s, conforme a máquina), os robôs que já saíram escolhem pontos pela regra local (evento `busca`).

## 3. Percepção: da imagem ao ponto no mapa

Requisito 2. Cada robô tem uma câmera OAK-D (RGB + profundidade).

**No laboratório** (`visao/no_pc.py`): o PC recebe a prévia 640×640 (10 Hz) e a profundidade 640×360 (5 Hz) de cada robô e roda o YOLO11n ajustado com o cubo. Cada caixa vira um ponto no `map` pela profundidade, emparelhada com a prévia de carimbo mais próximo, ou pelo chão (linha do horizonte) quando a profundidade não serve. Depois vêm os descartes: limiar por classe, alcance de **2,5 m**, largura (garrafa até 0,30 m), cor pedida e 3 quadros seguidos. O que passa vai para `/missao/observacao` com `{robo, objeto, x, y, confianca, distancia, cor}`, e todas as detecções, com o motivo, vão para `/robotN/visao/deteccoes`.

**Na simulação** (`percepcao_camera.py`), para cada quadro de cada robô (`taxa_hz`, 3 quadros/s):

1. O detector devolve caixas por objeto do catálogo (ver [Visão](../../visao/README.md)); cada uma com `confianca`.
2. A **profundidade** na caixa (ou na máscara) dá a distância em metros; `ponto_na_camera` transforma pixel + profundidade em (x, y, z) no frame óptico, usando a matriz intrínseca do `camera_info`.
3. O **TF** do robô leva esse ponto do frame da câmera para `map`.
4. Descartes, todos registrados com motivo em `logs/percepcao-*.jsonl`: confiança abaixo de `confianca_minima`; profundidade além do `alcance` (2 m); leitura de profundidade inválida.
5. O que passa vira JSON em `/missao/observacao`: `{robo, objeto, x, y, confianca}`.

O **alcance de 2 m** é deliberado: um objeto de 30 cm a mais que isso ocupa poucos pixels (a imagem tem 320×240) e o detector erra. Ele força os robôs a **se deslocarem** até perto de cada região, que é o que faz a busca valer a pena. O mesmo alcance é usado pelo planejador, pelo avaliador e pela percepção simulada.

Há dois modos, com o mesmo contrato de saída: câmera (padrão) e `percepcao_simulada.py`, que lê a posição real dos alvos do YAML e finge ver (só para testar a coordenação).

## 4. A vida de um objeto

Requisitos 5 e 7. Cada objeto pedido tem um estado em `Objeto.estado` (`logica.py`), guardado só no coordenador:

```text
nao_encontrado ──(1ª observação de um robô)──► localizado
localizado ──(coordenador designa outro robô)──► em_confirmacao
em_confirmacao ──(2ª observação, OUTRO robô, a ≤ 0,5 m do relato)──► concluido
em_confirmacao ──(10 s no ponto sem ver o objeto)──► localizado   (outro verificador; evento retratado se dois não o veem)
```

Passo a passo:

1. **Detecção e aviso.** Um robô que está buscando vê o objeto. A percepção publica; `Ciclo.observacao` chama `Missao.observar`: o estado vira `localizado` e o relato `{robo, x, y, t}` fica guardado. Evento `localizado`. O motivo "objeto localizado" entra na fila de consultas à LLM.
2. **Escolha do verificador.** `escolher_verificador` pega, entre os robôs que não relataram e estão `livre`, `buscando` ou `aguardando`, o de **menor tempo de ida** ao ponto de verificação, desde que ida, volta à doca e acoplamento caibam no prazo (`Missao.cabe`). A LLM pode indicar (`confirmar(robo, objeto)`, entre os de `pode_confirmar`); se ela não decidir em 25 s, a **regra de reserva** designa o mesmo critério.
3. **A busca continua.** Os outros dois robôs não param. Só o verificador interrompe a rota (que fica guardada).
4. **Confirmação.** O verificador vai a `pose_de_verificacao`: um ponto com visada para o objeto, virado para ele. Chegando, espera até 10 s (`ESPERA_CONFIRMACAO`) a observação.
5. **Resultado.** Observação de outro robô a ≤ tolerância → `concluido` (evento `concluido`, com a distância). A mais que a tolerância → evento `divergente`. Sem observação → volta a `localizado`, com o verificador marcado como "já falhou" para tentar outro.
6. **Fim da rodada.** Com todos os objetos concluídos, os três voltam (menos quem o operador segura); senão, voltam pelo prazo ou por ordem do operador (prazo religado em 09/12).

Objetos do catálogo que **não** foram pedidos também geram avistamento (`avistado`): o coordenador guarda a posição, e um pedido novo do operador pode usá-lo sem buscar de novo.

## 5. Retorno e acoplamento

Requisito 6. O robô volta quando todos os objetos foram concluídos ou quando o operador manda (a LLM só pode mandar `voltar` nesses dois casos). **O prazo também manda voltar** (religado em 09/12, depois de desligado de 02/12 a 09/12): o código chama de volta quem tiver custo de retorno + `margem` ≥ tempo restante (`precisa_voltar`), até no meio de uma ordem do operador.

1. Fase `retornando`: meta de navegação à **pose de aproximação** (a `aproximacao` metros da doca, na frente dela).
2. O `Dock` só começa a até 0,75 m dessa pose (`APROXIMACAO_MAXIMA`). Se o Nav2 diz "cheguei" e o robô está longe, é `chegada_falsa` e a meta é reenviada.
3. Com docas vizinhas (3 m), **um robô acopla por vez** (`fila_doca`, `vez_de_acoplar`).
4. `Dock` falhou: cancela qualquer `Dock` preso na Create 3, espera, volta à aproximação e tenta de novo (até 3×). Fase `acoplando` → `acoplado`.
5. Quando os três estão `acoplado`, o `fim` é registrado com `valido: true` se o tempo restante é ≥ 0.

## 6. O que roda por baixo, sempre

| Mecanismo | Frequência | Efeito |
| --- | --- | --- |
| `ciclo.passo()` | 5 Hz | Aplica a decisão da LLM, trata resultados de ações, filas, espera da confirmação, **prazo**, regra de reserva |
| `/missao/estado` | 1 Hz | Resumo JSON; é o **pulso** que os vigias ouvem |
| `/missao/marcadores` | 1 Hz | O que o RViz desenha |
| Consulta à LLM | início, objeto localizado/concluído, robô sem rota, ordem do operador, a cada 60 s | Uma por vez; motivos que falharam voltam para a fila |
| Vigia | contínuo | Só age se `/missao/estado` calar em duas checagens de 15 s (30 s) ou o prazo encostar |

Para o formato do registro e dos tópicos, veja [Registro e supervisão](../../entregaveis/4-registro/eventos.md). Para os termos, o [glossário](glossario.md).
