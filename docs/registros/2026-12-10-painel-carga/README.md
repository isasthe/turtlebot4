# Carga das três câmeras no PC: painel web contra ver_deteccoes + RViz (10/12/2026)

Portão 2.5 do plano do painel (bloco F). Execução verificada **no notebook do Isac** (Ryzen, 16 núcleos, 12 GB, Radeon 680M), **não no PC do laboratório**. Sem robôs: câmeras falsas.

## Ambiente e comandos

- Container de teste isolado: `isac-tb4:humble`, rede do host, `ROS_DOMAIN_ID=77`, `ROS_LOCALHOST_ONLY=1`, Fast DDS, GPU montada (`/dev/dri`, confirmado o `radeonsi_dri.so` no RViz).
- Câmeras falsas: `python3 painel/simular_cameras.py logs/fotos-ensaio-1-5` publica 3 × JPEG 640×640 (média de 91 KB, qualidade 95) a 4 fps, mais caixas falsas.
- (a) `python3 painel/painel.py` com o Chrome aberto em `127.0.0.1:8090` (as 3 câmeras e as caixas conferidas por screenshot).
- (b) `python3 visao/ver_deteccoes.py robotN` para os 3 robôs, mais um `rviz2` com 3 displays Image (4,0 Hz conferidos no `/missao/robot2/deteccoes_imagem`).
- Medida: `pidstat` em 60 s; 100% = um núcleo.

## Resultado

| Cenário | Processo | CPU | RSS |
| --- | --- | --- | --- |
| (a) painel | `painel.py` | 1,0% | 76 MB |
| (a) painel | Chrome (todas as abas e processos do perfil) | 20,0% | ~1,2 GB (soma, conta memória compartilhada) |
| (a) | PC inteiro | 0,87 núcleo | |
| (b) hoje | 3 × `ver_deteccoes.py` | 6,0% | 273 MB |
| (b) hoje | RViz | 9,0% | 188 MB |
| (b) | PC inteiro | 0,99 núcleo | |

## Conclusão

- **As duas formas são leves neste notebook** (menos de um núcleo de 16). A hipótese de que o painel seria muito mais leve **não se confirmou**: o servidor quase não gasta, mas o navegador gasta mais que o RViz. Por isso o critério "bem menos CPU" não se aplica; vale o outro: o PC fica folgado.
- A lentidão com dois RViz **não foi reproduzida** aqui com imagens. Pode vir de outros displays (mapa, laser, costmaps), do PC do lab ou do tráfego real: falta medir lá.
- Falta repetir no PC do laboratório (NUC, GPU Intel) com Nav2 e LLM no ar.
