# Lacunas de escopo na simulação

Levantadas em 01/12/2026. São dois requisitos para a fase de simulação que os documentos anteriores não planejavam. **As duas foram implementadas depois** (ver "Estado" abaixo e o [BUILD_REPORT](2026-12-01-spec-visao-e-ordem/BUILD_REPORT.md)); o texto das seções L1 e L2 é o levantamento original. Os achados sobre o código vêm de leitura, sem execução, salvo indicação.

| # | Lacuna | Tamanho | Depende de |
| --- | --- | --- | --- |
| L1 | Percepção visual real nos robôs simulados | Grande | Câmeras no Gazebo, modelos 3D e detector |
| L2 | Mandar um robô a um lugar nomeado por comando à LLM | Pequeno | Cadastro de lugares |

A L2 não depende da L1. Sugestão: fazer a L2 primeiro.

**Especificadas em 01/12/2026** em [`specs/visao-ordem/`](2026-12-01-spec-visao-e-ordem/DEFINE.md): requisitos EARS, desenho, plano de medições e a spec leve da ordem. A branch de trabalho é `feat_visao_ordem`. A emenda 1 acrescenta ordem a vários robôs, pedido novo durante a missão, memória de avistamentos e lugares em arquivo.

**Estado em 02/12/2026:** L2 exercitada no Gazebo (ordem aceita, cumprida e rota retomada); além de "vá até X", o código agora cumpre "mande robô N para a doca", "pare" e responde perguntas de estado sem a LLM ([comandos do operador](../sistema/missao-completa.md#comandos-do-operador-durante-a-missão)). L1 validada no Gazebo com o detector por cor; falta limitar o alcance ([visão](../../visao/visao.md#alcance-da-câmera-revisão-de-0212)).

**Estado em 01/12/2026:** a L2 (ordem do operador, vários robôs, pedido novo e avistamentos) está implementada e testada sem o simulador, em [`missao/ordem.py`](../../missao/ordem.py) e [`missao/ciclo.py`](../../missao/ciclo.py); falta exercitá-la no Gazebo. A L1 (visão) tem a primeira versão por cor implementada (câmeras, detector HSV, `rodada.sh --visao`, `retratar`), descrita em [visão na simulação](../../visao/visao.md); falta a validação no Gazebo e o teste de modelos de aprendizado.

## L1. Percepção visual na simulação

### Situação

- O [enunciado](../../contexto/enunciado-desafio.png) pede identificar os objetos e estimar suas posições no mapa (requisito 2).
- A simulação usa [`percepcao_simulada.py`](../../missao/percepcao_simulada.py), que lê a posição real dos alvos no YAML. Nenhum modelo de visão está em uso nem escolhido.
- [`subir.sh`](../../scripts/subir.sh) sobe a frota com `cameras:=false`.
- O plano anterior levava a visão para o [mundo real](../sistema/arquitetura.md#da-simulação-para-o-mundo-real), testada em [imagens reais da OAK-D](../entregas/semana-1-plano-e-diario.md#revisão-da-rota-em-30112026), e pedia evitar novos contornos na simulação. Esta lacuna amplia esse plano.

### Requisito

Na simulação, cada robô deve identificar os alvos pela imagem da própria câmera e publicar a posição estimada em `/missao/observacao`, sem ler a posição real dos alvos. O contrato atual (`robo`, `objeto`, `x`, `y`) se mantém, para o coordenador não mudar.

### O que existe e o que falta

| Peça | Situação |
| --- | --- |
| Nó de câmera | [`percepcao_camera.py`](../../missao/percepcao_camera.py) converte caixa e profundidade em posição no mapa. Sem registro de execução com câmera, real ou simulada |
| Detector | Falta. Só existe `nenhum`. A interface é `detectar(imagem_rgb, alvos)` |
| Câmeras no Gazebo | Desligadas. Quando ligadas, o modelo publica 320×240 a 30 Hz. Não há opção para reduzir a taxa, como há para o lidar |
| Alvos | Cilindros coloridos, só com geometria visual. Faltam modelos reconhecíveis de cada objeto do catálogo |
| `bola` e `caneca` | Estão no catálogo, sem posição na simulação |
| Execução da rodada | [`rodada_sim.sh`](../../missao/rodada_sim.sh) só inicia a percepção simulada |
| Dependências | O detector pode pedir bibliotecas ou um servidor próprio. A orientação anterior é manter o modelo fora da imagem ROS |

### Problemas prováveis no nó de câmera

Conferir antes de ligar o detector:

1. **Tópico de profundidade.** O nó usa por padrão `oakd/stereo/image_raw`. A ponte do simulador publica `oakd/rgb/preview/depth` (conferido no launch dentro da imagem `isac-tb4:humble`). `maze.yaml` não define `percepcao.topicos`, então valeria o padrão.
2. **TF por robô.** O comentário no código cita `/robotN/tf`, mas o `TransformListener` do Humble assina `/tf` e `/tf_static` (conferido na biblioteca da imagem), e o nó não os redireciona por robô. Com a frota em namespaces, a transformação para `map` deve falhar.
3. **Referencial da imagem.** Conferir o `frame_id` publicado pelo Gazebo e a orientação do referencial óptico.
4. **Carga.** A detecção roda dentro do callback. Com três robôs, medir se a inferência atrasa o processamento.

### Opções de detector

| Opção | Ressalva |
| --- | --- |
| YOLO-World ou YOLOE, com verificação de cor no recorte | Vocabulário aberto não garante distinguir atributos, como a cor da tampa |
| Modelo que lê imagens (o Qwen3.5-4B com `ISAC_LLM_VISAO=1`) | O código só envia texto hoje. Divide o servidor com o orquestrador |
| YOLO nano treinado em COCO | Classes fixas, sem a descrição completa do objeto |

A escolha sai de medição: acertos, falsos positivos entre objetos parecidos, latência e memória, com a simulação aberta.

### Critérios de aceite propostos

- Quando um alvo do pedido estiver visível ao alcance da câmera, o robô deve publicar a observação com erro de posição dentro de `confirmacao.tolerancia` (0,5 m).
- Se houver um objeto parecido, mas diferente do descrito, o sistema não deve concluí-lo como alvo.
- Enquanto a percepção real estiver ativa, a percepção simulada deve ficar desligada.
- A percepção simulada deve continuar disponível como opção, para testar o coordenador e o avaliador.
- Uma rodada completa com três robôs deve registrar o fator de tempo real, a latência da detecção, os falsos positivos e o resultado `FIM`.

### Ordem sugerida

1. Um robô com a câmera ligada: conferir tópicos, TF e a posição de uma detecção conhecida.
2. Trocar os cilindros por modelos reconhecíveis.
3. Comparar os detectores em imagens gravadas da simulação.
4. Integrar com três robôs e medir o desempenho.

Acertar no Gazebo não comprova acerto na sala. O [teste com imagens reais](../entregas/semana-1-plano-e-diario.md#revisão-da-rota-em-30112026) continua necessário.

## L2. Ir a um lugar nomeado

### Situação

- A [orquestração](../sistema/missao-completa.md#orquestração-pela-llm-atualizado-em-01122026) aceita `seguir_plano`, `planejar`, `buscar`, `confirmar`, `voltar` e `parar`. Nenhuma ação leva um robô a um ponto.
- As [áreas](../../missao/config/maze-pontos.yaml) orientam a busca e não representam um lugar específico.
- A [patrulha](../guias/4-patrulha-e-llm.md) escolhe uma rota cadastrada por frase, num script separado do coordenador da frota.
- Antes de a missão começar, o `falar.sh` só aceita pedidos de busca.

### Requisito

O operador deve poder mandar um robô a um lugar cadastrado, por exemplo "mande o robot1 para a geladeira", e o robô deve navegar até lá.

### Proposta

Cadastro no YAML da missão, com a pose `[x, y, yaw em graus]` no referencial `map`:

```yaml
lugares:
  geladeira: {descricao: geladeira da copa, pose: [3.0, 5.0, 0.0]}
```

As coordenadas são ilustrativas. No mapa do `maze`, a célula `(3, 5)` está livre, mas só cerca de 75% do quadrado de 0,7 m ao redor está livre (conferido no mapa). Ela fica perto demais de um obstáculo para a folga de 0,35 m usada nos pontos de observação. Escolha cada pose como um ponto de parada em frente ao objeto.

Ação nova `ir_ate(robo, lugar)`. A LLM escolhe somente nomes cadastrados, e o código valida e envia a meta ao Nav2.

| Onde | Mudança |
| --- | --- |
| `missao/config.py` | Ler e validar `lugares` |
| `missao/orquestrador.py` | Ação no esquema, com os nomes como opções; lugares no contexto e nas instruções; validação |
| `missao/ciclo.py` e `missao/logica.py` | Executar a ação e acompanhar o resultado. Uma fase nova precisa entrar na regra de prazo, em `parar`, em `voltar` e no planejador |
| `missao/coordenador.py` | Marcador do lugar no RViz, se desejado |
| `missao/test_*.py` | Testes dos casos abaixo |

### Critérios de aceite propostos

- Quando o operador mandar um robô a um lugar cadastrado, o coordenador deve enviar a pose desse lugar ao Nav2 do robô indicado.
- Se o lugar não estiver cadastrado, o sistema deve responder que não o conhece e não mover nenhum robô.
- Se a ida, a volta e o acoplamento não couberem no prazo, o coordenador deve recusar a ação e registrar o motivo.
- Enquanto o robô vai ao lugar, a regra de prazo e as ordens `parar` e `voltar` devem continuar valendo.
- Quando o robô chegar ou a navegação falhar, o coordenador deve registrar o evento e informar o operador.
- A pose cadastrada deve ficar em área livre com a folga do robô; caso contrário, a configuração deve ser recusada.

### Decisões em aberto

| Pergunta | Sugestão |
| --- | --- |
| Vale fora de uma rodada de busca? | Começar só durante a rodada. Fora dela exige mudar o tratamento do primeiro comando e o fim da missão |
| O que o robô faz ao chegar? | Aguardar parado até nova ordem ou até o prazo de retorno |
| E se todos os objetos forem concluídos durante a ida? | Manter a regra atual: todos voltam |
| E se o robô estiver confirmando um objeto? | A ordem do operador tem prioridade, e a confirmação volta a ficar disponível |
| O operador pode ditar coordenadas livres? | Fora do escopo: somente lugares cadastrados |

## A confirmar com o coordenador da disciplina

- A rodada avaliada é no simulador ou no robô físico? A resposta define quanto investir na L1.
- O comando de ir a um lugar faz parte da avaliação? Ele não aparece no [enunciado](../../contexto/enunciado-desafio.png).
