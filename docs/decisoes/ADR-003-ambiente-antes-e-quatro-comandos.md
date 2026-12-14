# ADR-003: Ambiente preparado antes, rodada separada, os 4 comandos da simulação

**Status:** Aceito em 2026-12-14 · **Data:** 2026-12-14 · **Spec:** [correção pós-apresentação](../../specs/correcao-pos-apresentacao/DESIGN.md)

## Contexto

Em 11/12 o Victor contou a subida: ~8 min do Nav2 ao pedido, em 3 terminais e ~10 comandos com `ssh` à mão. O painel tinha um fluxo próprio, nunca testado com robôs.

## Decisão

1. O ambiente (container, LLM, Nav2) sobe e é conferido **antes** da avaliação, por `scripts/subir.sh --lab <robôs>`, idempotente: rodar de novo só refaz o que caiu.
2. A avaliação começa em `rodada.sh '<pedido>'`, com a pose inicial em paralelo. A rodada roda destacada; `Ctrl+C` só para de acompanhar.
3. Laboratório e simulação usam os mesmos comandos: `subir.sh`, `rodada.sh`, `falar.sh`, `estado.sh` e `descer.sh`.
4. O `painel.sh` passa a ser o `subir.sh --lab` mais o painel. Há um caminho só.

## Alternativas Consideradas

| Alternativa | Razão da rejeição |
|---|---|
| Só corrigir o `painel.sh` | Mantém dois fluxos; o do terminal segue com 3 terminais |
| Subir tudo na hora, mais rápido | A espera do robô religado (~5 min) e a do Nav2 não somem |

## Consequências

### Positivas
- Tempo contado em segundos, um terminal, e um fluxo testado que serve aos dois.

### Negativas
- O ambiente precisa ser deixado no ar e conferido antes.

### Mitigação
- Rodar `subir.sh --lab` logo antes só confere.
