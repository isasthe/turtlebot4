# Agentes, ferramentas e comunicação

Visão da arquitetura em 30/11/2026. O que está marcado como **simulado** tem substituto real previsto, com a mesma interface.

```mermaid
flowchart TB
    U[Pedido em português] --> LLM
    subgraph Central["PC central"]
        LLM["LLM central<br/>Qwen3.5-4B no llama.cpp<br/>scripts/llm.sh"]
        C["Coordenador<br/>missao/coordenador.py<br/>ciclo.py + logica.py"]
        LLM -- "alvos do catálogo<br/>ordem das áreas (JSON validado)" --> C
        C -- "situação resumida<br/>a cada objeto concluído" --> LLM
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
| LLM central | Quais objetos do catálogo o pedido cita. Ordem de prioridade das áreas de busca | Movimento, prazo, quem confirma. As respostas passam por esquema JSON e validação no código, com alternativa determinística se falharem |
| Coordenador | Próximo ponto de cada robô, quem confirma cada achado, quando cada robô volta, se uma observação confirma o achado | Planejamento de trajetória e desvio de obstáculos, que ficam com o Nav2 |
| Agente por robô | Executa uma ação por vez (`Undock`, `NavigateToPose`, `Dock`) com cliente próprio, sem bloquear os outros | Escolha de tarefa |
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
