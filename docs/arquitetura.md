# Agentes, ferramentas e comunicação

Visão da arquitetura em 30/11/2026, com a orquestração pela LLM (detalhes em [missão completa](missao.md#orquestração-pela-llm-em-andamento-desde-30112026-à-noite)). O que está marcado como **simulado** tem substituto real previsto, com a mesma interface.

```mermaid
flowchart TB
    U["Operador: pedido e comandos<br/>/missao/comando (falar.sh)"] --> LLM
    subgraph Central["PC central"]
        LLM["LLM central<br/>Qwen3.5-4B no llama.cpp<br/>scripts/llm.sh"]
        C["Coordenador<br/>missao/coordenador.py<br/>ciclo.py + logica.py"]
        LLM -- "ações: buscar, confirmar, voltar, parar<br/>+ resposta (JSON validado)" --> C
        C -- "/missao/resposta" --> U
        C -- "estado da frota + sugestão do otimizador<br/>a cada evento e comando" --> LLM
        P["Percepção<br/>simulada: percepcao_simulada.py<br/>real: câmera OAK-D (a fazer)"]
        V["RViz único<br/>mapa, poses, pontos, objetos, tempo"]
        R[("Registro<br/>logs/missao-*.jsonl")]
    end
    subgraph R1["robot1"]
        N1["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    subgraph R2["robot2"]
        N2["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    subgraph R3["robot3"]
        N3["Nav2 + AMCL<br/>Create 3 (undock/dock)"]
    end
    C -- "ações /robotN/undock · navigate_to_pose · dock" --> N1 & N2 & N3
    N1 & N2 & N3 -- "/robotN/amcl_pose" --> C
    N1 & N2 & N3 -- "/robotN/amcl_pose" --> P
    P -- "/missao/observacao<br/>{robo, objeto, x, y}" --> C
    C -- "/missao/marcadores · /missao/estado" --> V
    C --> R
```

## Papéis

| Agente | Decide | Não decide |
| --- | --- | --- |
| LLM central (orquestrador) | Os alvos do pedido. A área de cada robô, quem confirma cada objeto, quem volta e quando, e as respostas ao operador. Recebe a sugestão do otimizador (distâncias reais no mapa) como ferramenta | O prazo final e a validade das ações: o código recusa ações impossíveis e chama de volta quem encostar no prazo |
| Coordenador | Valida e executa as ações da LLM, mantém a memória da missão, aplica a regra de reserva se a LLM não decidir em 20 s, e mantém a fila de docas e o prazo | Planejamento de trajetória e desvio de obstáculos, que ficam com o Nav2 |
| Agente por robô | Executa a ação recebida: percorre os pontos da área (do mais próximo ao mais distante), confirma, volta e acopla, com ações próprias (`Undock`, `NavigateToPose`, `Dock`). Relata eventos ao orquestrador | Qual área buscar |
| Percepção | Publica o que cada robô vê, com posição no mapa | Estado dos objetos |

## Memória e estados

O coordenador guarda a única memória da missão:
- pontos de observação visitados e reservados;
- estado de cada objeto (`nao_encontrado` → `localizado` → `em_confirmacao` → `concluido`), com o relato e a confirmação;
- fase de cada robô (`saindo`, `buscando`, `confirmando`, `retornando`, `acoplando`, `acoplado`).

Tudo vai para o registro `.jsonl`, com o tempo desde o início.

## Garantias que não dependem da LLM

- A confirmação exige outro robô, o mesmo objeto e posição dentro da tolerância.
- Uma tarefa só é atribuída se ida, volta e acoplamento couberem no tempo restante com margem.
- A cada ciclo, o robô cuja volta encosta no prazo é chamado de volta.
- Uma consulta lenta à LLM nunca para um robô: ela roda em paralelo e a regra determinística vale enquanto não há resposta.
