# Painel da missão (mapa, conversa, decisões)

É uma página no navegador para acompanhar e comandar a rodada (requisito 8: "mapa, objetos, tempo restante e decisões numa só visão"). Ela mostra:
- o mapa com os robôs, os setores, os pontos de busca, as docas e os objetos;
- a conversa com o coordenador, onde vão o pedido inicial, as ordens e as perguntas;
- as decisões da LLM, com a justificativa e as ações recusadas;
- as tabelas de robôs e objetos e o tempo restante.

O endereço é **http://127.0.0.1:8090**; a porta 8080 é da LLM. O código está em [`painel/`](../../painel/).

Cada robô mostra a idade da última pose do AMCL. Em movimento e sem pose há mais de 3 s, ele fica cinza e tracejado no mapa: a posição na tela é velha.

## No laboratório: um comando sobe tudo

```bash
./scripts/painel.sh robot1 robot2 robot3
```

O passo a passo completo, com os requisitos e o que fazer quando algo falha, está nas [instruções de execução](../../entregaveis/1-codigo-e-instrucoes/README.md). Resumo:

1. O navegador abre logo depois do container. A lista de prontidão da conversa mostra cada passo andando (⏳ em andamento, ✅ pronto, ❌ falhou). Os passos vêm de `logs/ambiente-<data>.jsonl`, que o `scripts/ambiente_lab.sh` grava.
2. Com o ambiente pronto, o painel sobe sozinho a rodada (`missao/rodada.sh --aguardar`) com os **robôs aprovados**. A pose inicial de cada robô vem da doca dele.
3. Quando a conversa mostrar que a rodada espera o pedido, escreva os objetos, por exemplo **"encontre duas garrafas e o cubo mágico"**, e clique em **Enviar**.

**Visão PC | Robô:** antes do pedido e na "Nova rodada", a conversa mostra o seletor da visão. O padrão é **PC** (testado com 2 e 3 robôs em 17 e 18/12). "Robô" é o caminho legado e só fica disponível quando o passo `visao` de cada robô está ✅, o que só acontece com `--visao robo`.

**Durante a rodada:**
- A conversa aceita as mesmas frases do `scripts/falar.sh`: "quanto tempo falta?", "robot2, vá até a sala leste", "voltem para as docas".
- Cada mensagem tem a hora. A resposta diz quem entendeu a frase: "coordenador · código" ou "coordenador · LLM".
- Uma mensagem que não chega ao coordenador fica marcada como **não entregue**, e o texto volta para a caixa: basta Enter para reenviar.
- A conversa não some ao trocar de rodada; uma linha separa as rodadas. Ela também vai para `logs/painel-conversa-<data>.jsonl`.
- Um robô em `falha` (saída sem prova, chegadas falsas em série, Nav2 que recusa metas) aparece em vermelho, com o aviso na conversa. Ele fica parado, e os outros seguem.

**Botões:**
- **Parar** encerra a rodada, como o Ctrl+C. Os robôs param onde estão, então peça antes "voltem para as docas". "parem todos" digitado no chat é uma ordem por robô, e o prazo a desfaz.
- **Nova rodada** sobe outro coordenador esperando o pedido, com o Nav2, a LLM e a visão ainda no ar.
- **Desligar** (pede confirmação) encerra também o Nav2 e o painel. A LLM fica: `./scripts/painel.sh --descer` no terminal desce tudo.

**Nova subida pelo terminal:** se algum passo der ❌, rode de novo o `./scripts/subir.sh --lab <robôs> …` que o painel sugere, sem fechar o painel. O painel passa a seguir o `logs/ambiente-*.jsonl` mais novo. Quando essa subida termina pronta:
- sem rodada no ar, ele sobe a rodada com os robôs aprovados;
- com a rodada esperando o pedido, ele sobe de novo com os novos aprovados;
- com a missão em andamento, não mexe e avisa que a nova subida vale para a próxima rodada.

**Câmeras:** o `painel.sh` sobe sem nenhuma, para poupar o Wi-Fi. `--cameras 'robot1 robot2'` liga as desses robôs.

## Painel com a rodada subida pelo terminal

Se a rodada já roda pelo `./scripts/rodada.sh`, o painel só acompanha. Ele recebe o pedido e as ordens pelo chat, mas não sobe nem reinicia a rodada:

```bash
docker exec -d -w /work isac-lab /ros_entrypoint.sh bash -c "python3 painel/painel.py --robos 'robot1 robot2 robot3' --sem-rodada > logs/painel.log 2>&1"
```

## Rever uma rodada gravada (sem robô e sem ROS)

O painel lê o registro `.jsonl`, o mesmo que a rodada grava, no ritmo do tempo da rodada, `--velocidade` vezes mais rápido. O mapa do laboratório está no repositório; o do maze, só no container. Exemplo com a rodada de 3 robôs de 18/12, no host:

```bash
python3 painel/painel.py --reproduzir entregaveis/4-registro/rodada-3-robos/missao.jsonl \
  --robos 'robot1 robot2 robot3' --velocidade 10
```

Os registros gravam a config no evento `inicio`, então o `--config` é dispensável. A limitação é que o registro só tem a pose nas trocas de fase, então os robôs andam aos saltos na reprodução. Ao vivo, a pose vem do `amcl_pose`.

## Como funciona

| Parte | De onde vem |
| --- | --- |
| Eventos: pedido, fases, buscas, objetos, decisões, conversa | O `.jsonl` mais novo em `logs/`, lido como um `tail -f`. O painel aberto no meio da rodada recupera tudo |
| Pose contínua dos robôs | `/robotN/amcl_pose` |
| Fase, estado dos objetos, tempo restante | `/missao/estado` (a palavra final ao vivo) |
| Pedido e ordens | O painel publica em `/missao/comando`, como o `falar.sh` |
| Passos do ambiente | O `logs/ambiente-*.jsonl` mais novo |
| Caixas da visão | `/robotN/visao/deteccoes`, desenhadas pelo navegador |
| Modelo da LLM | `127.0.0.1:8080/v1/models` |
| Justificativa | O campo `justificativa` da resposta da LLM, gravado em `decisao_llm` |

| Arquivo em `painel/` | O que faz |
| --- | --- |
| `painel.py` | Servidor HTTP (biblioteca padrão e `yaml`) |
| `estado.py` | Reconstrói o estado a partir dos eventos e guarda a conversa entre rodadas |
| `ponte_ros.py` | O lado ROS do modo ao vivo |
| `rodada.py` | A rodada como processo filho |
| `cameras.py` | O último quadro e as últimas caixas de cada robô |
| `web/` | A página, em JS puro, sem build |
| `test_*.py`, `dados_teste/` | Testes sem ROS; o `dados_teste/ensaio-1-5.jsonl` é uma rodada real de um robô (10/12) |
