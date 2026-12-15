# 15/12/2026: painel com histórico da conversa e acompanhando uma nova subida pelo terminal

As duas pendências do painel achadas em 14/12, na primeira subida com robôs na rede nova ([pendências](../../entregas/entrega-final-pendencias.md), itens 4 e 5 do topo; F13 e F14). **Feito e conferido sem robô.**

## O que estava errado

1. **A conversa não ficava como histórico.**
   - O chat vinha só do registro da rodada (`logs/missao-*.jsonl`). A cada rodada nova, o estado do painel recomeçava e a conversa anterior sumia.
   - Uma mensagem mandada antes de o coordenador subir era recusada ("Coordenador fora do ar"). O aviso piscava embaixo da conversa e era apagado no meio segundo seguinte. A mensagem não ficava em lugar nenhum, nem na tela nem no log do painel.
2. **O painel não acompanhava uma nova subida.**
   - O painel seguia só o `logs/ambiente-<data>.jsonl` com que abriu.
   - Quando um passo dava ❌ e o operador rodava de novo o `./scripts/subir.sh --lab …` sugerido, o script gravava outro arquivo e a página continuava mostrando o ❌ antigo. A rodada também não subia.
   - A dica do `painel.sh` mandava fechar o painel e abrir de novo.

## O que mudou

- **`painel/estado.py`, classe `Conversa`:** o histórico da conversa, separado do estado da rodada.
  - Não recomeça a cada registro: uma linha "Nova rodada (missao-…)" separa as rodadas.
  - Cada mensagem tem a hora do relógio. Na reprodução de um registro, a página usa o `t` do evento.
  - A resposta leva a origem do `comando_interpretado`: "código" ou "LLM", conforme quem entendeu a frase (ADR-002, [registro de hoje](../2026-12-15-comandos-fim-a-fim/README.md)).
  - Tudo é gravado em `logs/painel-conversa-<data>.jsonl`.
- **`painel/painel.py`:**
  - o `POST /comando` recusado entra na conversa como **não entregue**, com o motivo;
  - na página, o texto volta para a caixa, para reenviar com Enter;
  - `acompanhar_ambiente` passa ao `logs/ambiente-*.jsonl` mais novo. Os nomes têm data e hora, e só contam os arquivos mexidos depois de o painel abrir;
  - `decidir_rodada` decide o que fazer quando uma subida termina:

    | Situação | O painel |
    |---|---|
    | Subida pronta, sem rodada no ar (ou a anterior acabou) | Sobe a rodada com os aprovados |
    | Subida pronta, rodada esperando o pedido com outros robôs | Sobe de novo com os aprovados |
    | Subida pronta, mesma rodada no ar | Nada |
    | Missão em andamento | Não mexe; avisa que vale para a próxima rodada |
    | Subida com ❌ | Mostra; se houver rodada no ar, ela segue |

- **`painel/web/`:** a conversa mostra a hora, a origem da resposta, o "não entregue" tracejado em vermelho e o separador de rodada.
- **`scripts/painel.sh`:** a dica do ❌ não manda mais fechar o painel.

## Como foi conferido

**Ambiente:** notebook do Isac, container `isac-tb4:humble`, sem robôs, a partir do commit `b656f8e`.

**Testes de unidade** (`painel/test_conversa.py`, 6 testes novos):
- a origem da resposta e o arquivo da conversa;
- o "não entregue";
- a conversa entre duas rodadas;
- o `POST /comando` recusado pelo servidor HTTP de verdade;
- as cinco situações do `decidir_rodada`;
- a passagem para a subida mais nova, ignorando a de ontem, com um desfecho entregue por subida.

```bash
docker run --rm -v "$PWD:/repo:ro" -w /repo -e PYTHONPATH=/repo -e PYTHONDONTWRITEBYTECODE=1 isac-tb4:humble \
  python3 -m pytest -q -p no:cacheprovider missao painel
```

Resultado: 262 passaram. Falha só o `missao/test_config.py::test_robo_sem_doca_pega_doca_extra_ou_recusa`, que já falhava antes: ele grava no repositório montado só para leitura.

**Ao vivo, com ROS** ([`teste_ao_vivo.sh`](teste_ao_vivo.sh), domínio 77, só localhost). O painel sobe com `--ambiente`, e o script:
1. manda um pedido sem coordenador;
2. liga um `ros2 topic echo /missao/comando` como coordenador falso e manda de novo;
3. grava dois registros de rodada;
4. grava um novo `ambiente-*.jsonl`, como um `subir.sh --lab` rodado depois.

```bash
docker run --rm --network host -v "$PWD:/work" -w /work isac-tb4:humble bash docs/registros/2026-12-15-painel-conversa-e-subida/teste_ao_vivo.sh
```

Saída (a conversa que a página recebe):

```
[operador] 15:11:00  NAO ENTREGUE encontre a garrafa
[painel  ] 15:11:00  Não entregue: Coordenador fora do ar: nada ouve /missao/comando.
[painel  ] 15:11:05  --- Nova rodada (missao-20261215-151059-teste1.jsonl)
[operador] 15:11:05  encontre a garrafa
[sistema ] 15:11:05 código Missão iniciada. Alvos: garrafa.
[painel  ] 15:11:07  --- Nova rodada (missao-20261215-151059-teste2.jsonl)
[operador] 15:11:07  deixa o cubo pra lá
[sistema ] 15:11:07 LLM Removido da busca: cubo.
vivo.ambiente_arquivo = ambiente-20261215-151109.jsonl
vivo.ambiente = [{'item': 'nav2: robot1', 'ok': False, 'detalhe': 'teste: localização não ativou'}]
vivo.rodada_texto = Ambiente não ficou pronto: teste
```

- O coordenador falso recebeu `encontre a garrafa` uma vez: só a 2ª tentativa foi entregue.
- `logs/painel-conversa-*.jsonl` ficou com as 8 linhas.
- **Subida pronta:** a mesma execução, com `{"pronto": true, "robos": ["robot1"]}` no lugar do desfecho com ❌. O painel subiu a rodada sozinho: o `logs/painel-rodada-*.log` mostra o `missao/rodada.sh` iniciado. A rodada parou em seguida, como esperado, porque o teste roda fora do container do laboratório e sem robôs.
- **Na página** (`painel-conversa.png`, Chrome headless): hora, "coordenador · código" e "coordenador · LLM", e o separador de rodada. As duas primeiras linhas (o não entregue) ficaram acima, na parte rolada da caixa.
  - O selo "painel encerrado" no topo da captura não foi investigado. O servidor ainda estava no ar quando a página foi capturada; provavelmente é a conexão de eventos no Chrome headless.

![Conversa no painel](painel-conversa.png)

## Limites

- **Sem robôs:** falta a conferência com o `painel.sh` real e um `subir.sh --lab` de novo depois de um ❌ do Nav2 (F14).
- **"Reiniciar" (rodada esperando o pedido, outros robôs aprovados)** só foi conferido pelo `decidir_rodada`, nos testes de unidade, não ao vivo.
- **A mensagem não entregue não é reenviada sozinha:** ela volta para a caixa. Reenviar sozinho, quando o coordenador subir, poderia executar uma ordem velha sem o operador ver.
