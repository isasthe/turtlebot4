# PC do laboratório: configuração

O PC que comanda os robôs físicos e roda a simulação no laboratório. Esta página serve para decidir **o que roda onde** (CPU, GPU, NPU, Wi-Fi). Dados lidos no próprio PC em **07/12/2026**; o que não foi medido está marcado.

## Resumo

| Item | Valor |
| --- | --- |
| Máquina | ASUS NUC 14 Pro (`NUC14RVK-B`), hostname `NUC14RVK-B` |
| Sistema | Ubuntu 24.04.4 LTS, kernel 7.0.0-44, sessão **Wayland** (GNOME 46) |
| CPU | Intel Core Ultra 7 155H: 16 núcleos / 22 threads (6 P, 8 E, 2 E de baixo consumo), até 4,8 GHz, AVX2 (sem AVX-512) |
| RAM | 15 GiB + 15 GiB de swap |
| GPU | Intel Arc integrada (Meteor Lake), driver `i915`. **Sem NVIDIA/CUDA** |
| NPU | Intel AI Boost (Meteor Lake NPU), em `/dev/accel/accel0`. **Nunca usada no projeto** |
| Disco | NVMe SanDisk 1 TB, btrfs; 870 GB livres |
| Rede | Wi-Fi Intel (CNVi) e Ethernet Intel I226-V (2,5 GbE), cabo desconectado |
| Tela | Um monitor HDMI, 1600 × 900 |

## Acesso pelo notebook

Com o notebook no Wi-Fi `Robotica_Deco`, use o nome da máquina em vez do IP. O roteador troca o IP: o PC estava em `192.168.68.55` e, em 11/12, apareceu em `.58`. O `.55` passou a ser de outro aparelho, que responde ao ping e recusa a porta 22.

```bash
ssh robotica@NUC14RVK-B.local                       # entrar
getent hosts NUC14RVK-B.local                       # ver o IP atual
scp arquivo robotica@NUC14RVK-B.local:~/physical_ai/isac/turtlebot4/   # copiar para o clone do PC
sudo date -s "$(ssh robotica@NUC14RVK-B.local 'date -u +%FT%TZ')"     # acertar o relógio do notebook pelo PC
```

- Na primeira conexão por um nome ou IP novo, o SSH pergunta se você confia na chave. Responda `yes`.
- `Connection refused` com ping respondendo: o IP é de outro aparelho ou o SSH do PC está parado. Confira o IP com `getent`. Se for mesmo o PC, rode nele `sudo systemctl enable --now ssh`.
- Não use `sudo ssh`: ele usa as chaves e o `known_hosts` do root do notebook.

## Software

| Item | Valor |
| --- | --- |
| ROS | **Não instalado no host.** Tudo roda em Docker (`isac-tb4:humble`: Ubuntu 22.04, ROS 2 Humble, Gazebo Fortress) |
| Docker | 29.1.3, Compose 2.40.3, cgroup v2. Usuário `robotica` (UID 1000) no grupo `docker` |
| Imagens | `isac-tb4:humble` e `isac-tb4:visao` (6,4 GB cada), `llama.cpp` (CPU e Vulkan, ~1,2 GB cada), `physical-ai:*` da task 1. Ao todo 20,5 GB, 7,3 GB recuperáveis |
| LLM | `scripts/llm.sh`: `llama.cpp` em Docker, na GPU Intel pelo Vulkan quando há `/dev/dri` (padrão). O Ollama 0.40.18 também está instalado e ativo no host, da task 1 |
| Python do host | 3.12.3 (os scripts da missão usam o Python do container) |
| Editor | VS Code 1.146 pelo **snap** |

## O que isso implica nas decisões

| Decisão | O que a máquina permite | Fonte |
| --- | --- | --- |
| Visão | Desde 07/12, o YOLO11n próprio roda **no chip da câmera OAK-D** de cada robô (~10 detecções/s) e só o resultado vem pelo Wi-Fi: não usa a CPU nem a GPU do PC. O YOLOE no PC roda na CPU (PyTorch sem CUDA); os tempos registrados (~150 ms por quadro a 640 px) **não dizem em que máquina** foram medidos. GPU Intel e NPU poderiam acelerar pelo OpenVINO: **não testado** | [visão](../../visao/visao.md#modelo-próprio-dentro-da-oak-d-do-robô-real-0712) |
| LLM | `llama.cpp` na GPU Intel pelo Vulkan (padrão do `llm.sh`). **Medido neste PC em 10/12:** leitura 259 tokens/s e geração ~10,5 tokens/s (na CPU, 85 e 11–12); por decisão, 5,0 s de mediana depois dos ajustes ([registro](../registros/2026-12-10-latencia-llm/README.md)) | `scripts/llm.sh` |
| SLAM e RViz | Sobram núcleos: o SLAM usa ~1 núcleo; o RViz sem GPU, ~0,7–0,9 núcleo | Medido em 07/12 |
| Memória | ~11 GiB disponíveis com o VS Code e o SLAM abertos. Simulação com 3 robôs + YOLOE + LLM: **não medido aqui** | Medido em 07/12 |
| Wi-Fi | Ver abaixo: é o gargalo, não a CPU | |

## Wi-Fi

- Conectado ao `Robotica_Deco` (rede em malha, um nome para 2,4 e 5 GHz). Em 07/12 o PC estava no **canal 48 (5 GHz)**, 270 Mbit/s, sinal 59/100. Outro ponto `Robotica_Deco` aparece no canal 4 (2,4 GHz).
- Em que banda cada robô está **não foi medido**. O `robot1` não se mantinha numa rede de 5 GHz (task 1).
- Medido em 07/12: câmera crua de um robô ~4 MB/s; comprimida ~0,7 MB/s; SLAM, RViz e teleop de um robô ~0,2 MB/s recebidos. Em 26/11 o Nav2 no PC fez o envio subir a 1–3,6 MB/s e derrubou a navegação. Causa achada em 10/12: o `/parameter_events` global; com o remap do `missao/nav2_lab.launch.py`, 0% de perda e o Nav2 fica no PC ([rede, seção 6](rede-e-docas-da-frota.md#6-nav2-no-pc-com-o-robot2-ensaio-de-10122026)).
- A Ethernet de 2,5 GbE existe, mas os robôs só têm Wi-Fi na operação.

## Cuidados conhecidos

- **Sessão Wayland e VS Code pelo snap.** O VS Code roda pelo Xwayland (`--ozone-platform=x11`), o mesmo servidor de tela do RViz do container. Em 07/12 ele congelou três vezes ao abrir janelas do RViz ([mapa do laboratório](mapa-do-laboratorio.md#problemas-conhecidos)).
- **Programas abertos pelo terminal do VS Code** herdam variáveis do snap; o visualizador de imagens (`eog`) fechou com erro por isso.
- **RViz sem GPU** (`ISAC_RENDER=software`) não desenha o mapa com as cores certas (erro de shader do Mesa).
- **Firewall:** em 14/12 o `ufw` estava **ativo**, com entrada `DROP` por padrão e regras de 07/12 (`/etc/ufw/user.rules`, legível só com `sudo`). Mesmo assim, um UDP enviado do `robot1` (192.168.7.6) chegou ao PC. Até 07/12 este guia dizia "inativo".
- **Rotas:** o perfil `Robotica_Deco` tem rotas para `192.168.185.0/24` e `192.168.186.0/24` pelo `robot3` (`.53`). O `robot2` funcionou sem elas.

## A medir neste PC antes de decidir

| Medição | Por quê | Como |
| --- | --- | --- |
| Latência da LLM com a missão real | Medida sozinha em 10/12 (5,0 s por decisão, [registro](../registros/2026-12-10-latencia-llm/README.md)); com a rodada, só antes dos ajustes (ensaio 2: 8–25 s) | `segundos`, `prompt_ms` e `geracao_ms` de cada `decisao_llm` no `logs/missao-*.jsonl` |
| Tráfego no Wi-Fi com os três robôs (scan, odom, TF, detecções) | O Wi-Fi é o gargalo conhecido | `cat /sys/class/net/wlo1/statistics/rx_bytes tx_bytes` a cada segundo |
| Banda (2,4 ou 5 GHz) de cada robô | O `robot1` não se manteve em 5 GHz na task 1 | `iwgetid -r` e `iw dev wlan0 link` no robô |
| Memória com localização dos três + Nav2 + LLM | Só há 15 GiB | `free -h` e `docker stats` durante a rodada |

## Como atualizar esta página

Rodar no host e comparar:
```bash
hostnamectl; LC_ALL=C lscpu | grep -E 'Model name|Core|Thread'; free -h
lspci | grep -i -E 'vga|npu|network|ethernet'; df -h /
nmcli -f IN-USE,SSID,CHAN,RATE,SIGNAL dev wifi | grep -E '^\*'
docker --version; docker system df; echo "$XDG_SESSION_TYPE"
```
