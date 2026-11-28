# Desafio e escopo

Fonte dos requisitos: [imagem do desafio](../../nova%20task.png). Os documentos [análise geral](../../01_Analise_geral_Physical_AI.docx) e [referências iniciais](../../02_Referencias_papers_repositorios.docx) são material de trabalho sujeito a revisão. As datas de calendário que aparecem neles são estimativas.

## Regras

- Três TurtleBots 4, um mapa previamente construído e um referencial comum. Até quatro objetos por rodada, solicitados em linguagem natural, com posições desconhecidas.
- A rodada dura 10 minutos do comando de início ao reacoplamento dos três. Pontuação por objetos concluídos, com desempate pelo menor tempo. O retorno de todos no prazo é obrigatório.
- Um coordenador e um agente por robô usam a mesma LLM central para planejar, distribuir busca, revisar e decidir retorno. Nav2 executa metas válidas. A memória registra áreas visitadas, observações e o estado de cada alvo.
- Um robô localiza, outro confirma de forma independente dentro da tolerância da competição. A busca continua em paralelo. A tela final apresenta mapa, posições, objetos, tempo e decisões.

## Marcos

**Semana 1.** Três robôs simulados se localizam, navegam de forma individual e simultânea e aparecem na mesma tela. O trio demonstra isolamento de comandos, posição compartilhada e resposta a um encontro. Leva decisões e medições para a próxima etapa.

**Semana 2.** Rodada inteira de doca a doca. Entregar código, configurações e instruções de execução, diagrama de agentes/ferramentas/comunicação, demonstração, registro de observações/decisões/objetos/tempos e relatório de resultados/intervenções/falhas/limitações.

## Decisões para testar

- **Confirmação.** A observação registra ID do robô, horário, classe, atributos, posição estimada, incerteza e evidência. Outro robô vai a um ponto de observação livre e compatível com o alvo. Concluir só com evidência independente e associação dentro da tolerância. Medir erro de localização e profundidade antes de propor tolerância ao coordenador.
- **Retorno.** Medir tempo até cada doca, tempo de docking e margem. A LLM decide o retorno estratégico dentro do orçamento validado pelo coordenador. Um watchdog determinístico pode antecipar o retorno e bloquear novas tarefas. Registrar `is_docked` em cada robô. Confirmar se a aferição simulada usa tempo real ou tempo do simulador. Usar tempo ROS para associar dados de sensores e TF.
- **Visão.** Descrições como “garrafa amarela com tampa preta” viram classe e atributos estruturados. Um YOLO nano com classe `bottle` pode fornecer candidatos. Verificar atributos por análise do recorte ou modelo multimodal, conforme o teste. Estimar posição com profundidade e TF no timestamp da observação. Avaliar detector de vocabulário aberto se as classes pedidas excederem o catálogo do detector. Nenhum ajuste com fotos dos alvos específicos é pressuposto.
- **Onde rodar visão.** Na segunda semana, medir na Raspberry Pi 4 FPS, latência, CPU, RAM, temperatura, perda de frames e efeito sobre o restante do robô. Comparar com inferência central ou aceleração compatível na OAK-D se o desempenho exigir. Preservar o contrato da observação.
