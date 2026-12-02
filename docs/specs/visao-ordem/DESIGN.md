# Design: visão na simulação e ordem do operador

**Status:** Implementado em 2026-12-01, validação parcial no Gazebo: ver [BUILD_REPORT.md](BUILD_REPORT.md) · **Data:** 2026-12-01 · **Branch:** `feat_visao_ordem`
Requisitos em [DEFINE.md](DEFINE.md). A ordem do operador tem a [spec leve](ORDEM.md). Este documento cobre a visão e as peças compartilhadas com a ordem (avistamentos e lugares).

## Decisões

| # | Decisão | Motivo |
| --- | --- | --- |
| D1 | O nó de percepção roda **dentro do `isac-sim`** (`docker exec`), como o coordenador | `config/cyclonedds-sim.xml` usa só a interface `lo`: outro container não enxerga os tópicos |
| D2 | O detector é plugável e **escolhido por medição** (M3), não por preferência. O primeiro entregue é o `cor` (HSV + forma) | É a única opção sem dependência nova e valida o caminho inteiro (câmera → mapa → dupla checagem) enquanto os modelos são medidos |
| D3 | Tudo novo fica atrás de `--visao`; sem a opção, nada muda | Protege a rodada que já passou (C5) |
| D4 | O contrato `/missao/observacao` se mantém; o campo `confianca` é opcional | O coordenador, o avaliador e a percepção simulada continuam valendo |
| D5 | Dependência pesada (ONNX Runtime ou outra) só entra depois de M3, com ADR | Sem PyTorch na imagem; cada GB pesa no build e no notebook |

## Arquitetura

```text
Gazebo (3 câmeras 320×240)
   │  /robotN/oakd/rgb/preview/{image_raw, depth, camera_info}     (ponte oficial)
   ▼
percepcao_camera.py  (1 processo, dentro do isac-sim)
   ├─ por robô: sincroniza RGB+profundidade, limita a percepcao.taxa_hz†
   ├─ detector.detectar(imagem, alvos) → caixa, objeto, confiança     ← plugável
   ├─ profundidade (32FC1 m ou 16UC1 mm) → ponto 3D → TF do robô → map
   ├─ /missao/observacao {robo, objeto, x, y, confianca}
   ├─ /missao/deteccoes (JSON) e /missao/<robô>/deteccoes_imagem (caixas desenhadas)
   └─ logs/percepcao-<data>.jsonl  +  recortes PNG nos eventos localizado/concluido
        │
        ▼
coordenador.py  →  Missao.observar  (localizado → em_confirmacao → concluido | retratado)
```

## Componentes e arquivos

| Etapa | Arquivo | Mudança |
| --- | --- | --- |
| Câmera | `scripts/subir.sh`, `scripts/rodada.sh`, `missao/rodada_sim.sh` | `--visao`: `cameras:=true`, `ISAC_CAMERA_HZ`, e percepção por câmera em vez da simulada |
| Câmera | `docker/Dockerfile` | `sed` no `oakd.urdf.xacro` para `update_rate="$(optenv ISAC_CAMERA_HZ 30)"` (mesmo padrão do lidar). A nuvem de pontos da ponte é desligada se M1 mostrar custo relevante |
| Exibição | `sim/frota.rviz` | Três displays `Image` das câmeras e três das imagens anotadas |
| Percepção | `missao/percepcao_camera.py` | Corrige B1 (TF por robô: assina `/robotN/tf` e `/robotN/tf_static` e alimenta o `Buffer`), B2 (profundidade pela codificação) e B3 (tópicos no YAML); limite de taxa; registro; imagem anotada |
| Percepção | `missao/detectores.py` (novo) | `Deteccao`, interface `detectar(imagem, alvos)` e o detector `cor`. Outros só depois de M3 |
| Mundo | `missao/mundo_alvos.py` (novo), `missao/config/maze.yaml` | Cria no Gazebo os alvos e os **distratores** (`simulacao.distratores`) com o modelo indicado em `modelo:` (primitivas SDF ou Fuel). A `percepcao_simulada.py --gazebo` continua existindo |
| Coordenador | `missao/logica.py`, `missao/ciclo.py`, `missao/coordenador.py` | Ignora observação abaixo de `percepcao.confianca_minima`; `retratar` (P7): duas verificações sem detecção, por robôs diferentes, devolvem o objeto a `nao_encontrado` com o evento `retratado`; marcador no RViz |
| Medição | `missao/capturar_quadros.py`, `missao/avaliar_percepcao.py` (novos) | Grava quadros com pose e verdade (M2) e compara detectores (M3): acertos, falsos positivos, erro de posição, latência |
| Avistamentos | `missao/logica.py`, `missao/ciclo.py`, `missao/coordenador.py` | `Missao.avistamentos` (guarda o que foi visto fora do pedido), `acrescentar`, `escolher_robos` e substituição de objeto; `Ciclo.comando` ganha ordem e pedido novo antes da LLM. A percepção por câmera e a simulada já publicam todo o catálogo |
| Lugares | `missao/config.py`, `missao/config/maze-lugares.yaml` (novo) | Arquivo próprio com validação de área livre e alcançável; usado por ordens, pistas de busca e nome do local de um avistamento |
| Docs | `docs/visao.md` (novo), `docs/missao.md`, `README.md` | Como ligar, onde ver, medições |

## Os três pilares

| Pilar | Como este desenho resolve |
| --- | --- |
| **Identidade** | Cada linha de `percepcao-*.jsonl` e cada evento `localizado`/`concluido` leva `robo`, `detector` e a versão ou hash do modelo. O cabeçalho do registro guarda a configuração usada (fonte `camera` ou `simulada`, taxa, confiança mínima) |
| **Observabilidade** | Imagens anotadas no RViz, `/missao/deteccoes`, latência por quadro no registro, e o tempo real da simulação pelo `estado.sh` |
| **Rastreabilidade** | Os eventos do coordenador citam o horário do quadro e o recorte salvo; dá para voltar de "objeto concluído" à imagem que o originou. Débito consciente: a versão do prompt do modelo de visão, se a opção D entrar, ainda não é versionada |

## Plano de testes

| Nível | O quê |
| --- | --- |
| Unitário (sem ROS, na imagem) | Conversão pixel → mapa com as duas codificações de profundidade; roteamento do TF por robô; detector `cor` em imagens sintéticas (alvo, distrator, parede azul); `retratar` e confiança mínima em `logica`/`ciclo` |
| Simulação, 1 robô | C1 a C4: tópicos, RViz e uma detecção de posição conhecida |
| Simulação, 3 robôs | M1 (tempo real) e depois rodadas completas |
| Aceite | 5† rodadas com `--visao`, 4 alvos e 4† distratores: `FIM valido=True`, nenhum distrator concluído (P3), tempo real ≥ 70%† (P9) |

## Sequência e portões

1. **Ordem e pedido novo** (independentes da visão; ver `ORDEM.md`), em três commits: (a) ordem a um robô com lugares em arquivo; (b) vários robôs e quantidade; (c) pedido novo, avistamentos e substituição.
2. **V0, câmera:** `--visao`, `ISAC_CAMERA_HZ`, displays no RViz, correções B1 a B3 com testes. *Portão:* C1 a C5 verificados em 1 robô.
3. **M1:** tempo real com 3 câmeras (30, 10 e 5 Hz; com e sem nuvem). *Portão:* P9 é viável; senão, reduzir taxa ou resolução antes de seguir.
4. **V1, mundo:** `mundo_alvos.py` com primitivas e distratores. Avaliar os modelos do Fuel numa tentativa curta e registrar o resultado.
5. **M2 e detector `cor`:** gravar quadros, integrar P1 a P6 e P8, rodar a primeira rodada completa.
6. **M3:** comparar as opções B, C, D e E do Brainstorm nos mesmos quadros. *Portão:* decisão escrita num ADR (inclui o custo da dependência).
7. **P7 e aceite:** `retratar`, rodadas de aceite, `BUILD_REPORT.md`.

## Riscos

| Risco | Resposta |
| --- | --- |
| Três câmeras derrubam o tempo real, como os sensores da Create 3 | M1 antes de qualquer detector; taxa e resolução ajustáveis; plano B de 1 câmera por vez |
| Alvo azul confundido com a parede azul-escura | Distratores e a parede entram nos testes; a cor dos alvos pode ser ajustada no YAML |
| Detector "bom no Gazebo" não vale na sala real | O resultado é registrado como simulado; o teste com imagens reais da OAK-D continua pendente |
| Falso positivo marca um objeto como achado | Confiança mínima, dupla checagem e `retratar` |
| Latência de um modelo na CPU maior que `ESPERA_CONFIRMACAO` (10 s) | Medida em M3; a espera passa a configurável se necessário |
| Avistamento antigo ou falso leva um robô a confirmar o que não existe | A confirmação é de outro robô, e duas falhas retiram o relato (P8). Registro de `origem: avistamento` nos eventos |
| Redirecionar o robô errado e prejudicar a cobertura | Só os de menor custo, só os elegíveis, só o número pedido; os demais não mudam de tarefa (O14, Q8) |
