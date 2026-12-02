# Agentes, ferramentas e comunicação

Visão da arquitetura em 30/11/2026, com a orquestração pela LLM (detalhes em [missão completa](missao.md#orquestração-pela-llm-em-andamento-desde-30112026-à-noite)). O que está marcado como **simulado** tem substituto real previsto, com a mesma interface.

```mermaid
flowchart TB
    U["Operador: pedido e comandos<br/>/missao/comando (falar.sh)"] --> C
    subgraph Central["PC central"]
        LLM["LLM central<br/>Qwen3.5-4B no llama.cpp<br/>scripts/llm.sh"]
        C["Coordenador<br/>missao/coordenador.py<br/>ciclo.py + logica.py"]
        LLM -- "ações: buscar, confirmar, voltar, parar<br/>+ resposta (JSON validado)" --> C
        C -- "/missao/resposta" --> U
        C -- "estado da frota + sugestão do otimizador<br/>a cada evento e comando<br/>(doca, parar, ir e perguntas de estado:<br/>o código cumpre e só avisa a LLM)" --> LLM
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
| Coordenador | Valida e executa as ações da LLM, mantém a memória da missão, aplica a regra de reserva se a LLM não decidir em 20 s, e mantém a fila de docas e o prazo. Cumpre na hora as ordens diretas do operador (doca, parar, ir a um lugar) e responde perguntas de estado; a LLM é avisada e não pode desfazê-las (`missao/ordem.py`) | Planejamento de trajetória e desvio de obstáculos, que ficam com o Nav2 |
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

## Da simulação para o mundo real

A arquitetura é a mesma nos dois casos. O que muda está na configuração e em duas peças com contrato já definido. Ordem sugerida depois da entrega da semana 1:

| Camada | Simulação (hoje) | Mundo real | O que fazer |
| --- | --- | --- | --- |
| Mapa e áreas | `maze` oficial, áreas nomeadas por direção | `mapa_lab_novo` ampliado: sala, porta no canto e corredor longo para os dois lados | Escanear o mapa, apontar `mapa` em `missao/config/lab.yaml`, rodar `missao/gerar_pontos.py` e conferir a imagem. **Trocar `nome` e `descricao` das áreas** pelos lugares reais (por exemplo "corredor esquerdo", "bancada da janela"): é disso que a LLM tira o raciocínio semântico |
| Docas e tempos | Spawn do launch; `velocidade`, `por_ponto` e `acoplar` medidos no Gazebo | Docas físicas | Medir a pose de cada robô acoplado e apagar `provisorio`. Rodar `missao/testar_docas.sh` com um robô por vez e calibrar `velocidade`, `acoplar` e `por_ponto` |
| Relógio | `use_sim_time:=true` | Relógio do sistema | Rodar o coordenador sem `use_sim_time` |
| Rede | Rede Docker `isac` | Wi-Fi do laboratório com Discovery Server | [Rede e docas da frota](rede-frota.md). O coordenador já não assina o feedback das ações, o que poupa ~300 mensagens/s no Wi-Fi |
| Subida dos robôs | `sim/sim.launch.py` + `scripts/subir.sh` | Cada robô sobe o próprio bringup; o PC sobe localização e Nav2 por namespace | **A fazer:** um `scripts/subir_lab.sh` no padrão do `up.sh` de Vidal, para três robôs (localização → pose da doca → Nav2, com repetição em `Aborting bringup`) |
| Percepção | `missao/percepcao_simulada.py` | `missao/percepcao_camera.py` | Contrato, tópicos (`percepcao.topicos`), geometria pixel → mapa e TF prontos e testados. **A fazer:** o detector (classe com `detectar(imagem, alvos)`): YOLO-World ou YOLOE para a classe e verificação de cor e atributo por recorte, ou um VLM. O Qwen3.5-4B já lê imagens (`ISAC_LLM_VISAO=1`) e pode servir para conferir recortes |
| LLM | Qwen3.5-4B local, na GPU do notebook pelo Vulkan | A mesma, no PC que ficar com o coordenador | Medir a latência no PC do laboratório. O banco `missao/testar_llm.py` compara modelos com os mesmos pedidos |
| Coordenador e orquestração | `missao/coordenador.py`, `estrategia: llm` | Igual | Nada muda. Comandos pelo `scripts/falar.sh`; "mande robô 2 para a doca", "parem todos" e perguntas de estado são cumpridos pelo código, sem esperar a LLM. Docas próximas: fila em `acoplamento.docas_vizinhas` |

Riscos que só aparecem no real e já têm onde ser medidos: a rede com três robôs (`rede-frota.md`), o tempo de acoplamento (`testar_docas.sh`), o erro de localização na confirmação (a tolerância em `confirmacao.tolerancia`) e a latência da LLM no PC do laboratório.
