# Trabalho em Isac

- Use o [README](README.md) como visão geral e o guia da etapa que estiver testando. Consulte o [manual TurtleBot 4](https://turtlebot.github.io/turtlebot4-user-manual/software/overview.html), o índice [Resources](https://turtlebot.github.io/turtlebot4-user-manual/overview/resources.html) e os [tutoriais do ramo Humble](https://github.com/turtlebot/turtlebot4_tutorials/tree/humble).
- Use o exemplo oficial como referência e preserve o comando que reproduz o resultado. Coloque preparação repetitiva do ambiente em scripts pequenos, como em Vidal. Em falhas, registre o comando, o ambiente e o primeiro sintoma. Escolha a menor checagem que confirma o comportamento alterado.
- Para verificações repetitivas, execute o script direto. Quando a pessoa pedir delegação, use o [testador](.codex/agents/testador.toml) com uma tarefa e um critério de sucesso. Reserve simulações com janelas para checagens que dependam delas.
- Use commits pequenos. Registre como execução verificada apenas a prova observada, com commit, versões e resultado. Sintaxe e leitura do código contam como revisão estática.
- Mantenha mapa YAML e imagem juntos e preserve suas origens. Use no Gazebo um mundo e um mapa que representem a mesma geometria. O trio tem autorização para usar os robôs físicos.
