# ADR-001: Visão no PC como opção (`--visao pc|robo`)

**Status:** Aceito em 2026-12-14 · **Data:** 2026-12-14 · **Spec:** [correção pós-apresentação](../../specs/correcao-pos-apresentacao/DESIGN.md)

## Contexto

Implantar a visão nos robôs é o passo mais lento e frágil da subida: `scp`, recarga do driver (até ~4 min por robô), ~5 min de espera depois de religar, e o nosso container da câmera cai a cada acoplamento. Em 11/12 o painel travou três vezes nesse passo.

## Decisão

1. Novo `visao/no_pc.py`. O PC assina `oakd/rgb/preview/image_raw/compressed`, publicada pelo **driver de fábrica**, e roda o YOLO11n (`fase1_ep30.pt`) + HSV + projeção no chão, reaproveitando as funções do `no_camera.py`.
2. A opção é `--visao pc|robo`, também escolhida no painel antes da rodada. O padrão é decidido pela medida M1.
3. O caminho no robô continua.

## Alternativas Consideradas

| Alternativa | Razão da rejeição |
|---|---|
| Manter só a visão no robô, carregada antes | Continua caindo a cada acoplamento e com o `ssh` na subida |
| Imagem de 640 px pelo Wi-Fi | ~4 quadros/s medidos em 07/12; não cabe para 3 robôs |

## Consequências

### Positivas
- Subida sem nada implantado nos robôs, e sem processo nosso no Pi.

### Negativas
- A prévia de fábrica tem 250 px, então o alcance pode cair. Também pesa a CPU do PC.

### Mitigação
- Medidas M1, M2 e M4 antes de virar padrão.
