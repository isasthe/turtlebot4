# Usar o Codex sem gastar mais que o necessário

Um subagente é outro assistente que recebe uma tarefa específica. As chamadas dele contam no uso do Codex, e o agente principal ainda precisa ler o resultado. GPT-6 Luna foi escolhido para checagens curtas por ter tarifa menor quando disponível no plano. Delegar pode elevar o total de tokens, especialmente se dois agentes repetirem a mesma tarefa. Confira a tabela do seu plano e o painel de uso para acompanhar a cobrança. [Subagentes](https://learn.chatgpt.com/docs/agent-configuration/subagents) · [Planos e limites do Codex](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) · [Tarifas](https://learn.chatgpt.com/docs/pricing)

| Situação | Como executar |
| --- | --- |
| Conferir a imagem, validar JSON ou checar sintaxe | Rode o script ou comando direto. O resultado tem um critério objetivo. |
| Revisar um guia curto, resumir um log específico ou checar duas entradas e saídas | Use `testador` com GPT-6 Luna e esforço baixo. Dê uma tarefa que possa terminar independentemente do restante. |
| Alterar a arquitetura, decidir entre fontes conflitantes ou diagnosticar falha intermitente de TF, rede ou movimento | O agente principal investiga e confere a evidência. Ele pode atribuir ao `testador` uma checagem específica, como localizar a primeira falha em um log. |

## Como pedir

Abra `physical_ai/isac` como projeto, para o Codex encontrar a configuração versionada do [testador](../../.codex/agents/testador.toml). Em um cliente compatível, você pode pedir:

> Use o subagente testador para ler apenas `logs/base-etapas-nav2.log`, dentro de equipe_t7. Localize a primeira falha de ativação do Nav2. Traga a linha e até duas linhas de contexto. Preserve os arquivos e os processos. Se o log não existir, avise e encerre.

Para qualidade, cada pedido deve dizer **onde olhar, o que fazer, o que conta como sucesso e o que devolver**. Se a revisão depende de saber como funciona a rede ou o container, confirme a afirmação com um comando curto antes de alterar a arquitetura. Use janelas e simulação quando o teste precisar observar vídeo, sensores ou movimento. A LLM Qwen da patrulha roda localmente e tem configuração própria, independente dos subagentes do Codex. [Patrulha e LLM](../guias/4-patrulha-e-llm.md)
