# ADR-002: Comandos do operador: código e LLM, com a ordem decidida por medida

**Status:** Aceito em 2026-12-14, com experimento; item 1 ligado ao ciclo em 2026-12-15 (adendo abaixo) · **Data:** 2026-12-14 · **Spec:** [correção pós-apresentação](../../specs/correcao-pos-apresentacao/DESIGN.md)

## Contexto

Em 11/12, frases que o código não reconhecia caíram no orquestrador ("obedeça", `resposta` livre, enviada mesmo com ações recusadas). Ele aceitou o "cachorrinho", tratou "esqueça o urso" como adicionar e disse que os robôs iam ao "lab oeste" sem nada feito.

## Decisão

1. Começa com o **código primeiro**: as regras de `missao/ordem.py` (remover, catálogo, lugares) e, se não entenderem, a LLM classifica a intenção com `json_schema` fechado.
2. Em qualquer caminho, o código **verifica e executa**: catálogo, robôs, lugares, ações. A resposta ao operador é montada pelo código.
3. **Experimento** no banco ampliado: a LLM sozinha classificando tudo, com o código só como verificador e segunda opção. Se atingir o LL11 do DEFINE, ela vira o padrão.

## Alternativas Consideradas

| Alternativa | Razão da rejeição |
|---|---|
| Melhorar o prompt do orquestrador | Não impede uma resposta falsa |
| Trocar só o modelo | O roteamento explica as falhas |

## Consequências

### Positivas
- Respostas verdadeiras, e um modelo de 1,5–2B pode bastar.

### Negativas
- Com a LLM primeiro, "parem todos" espera a LLM (até ~3 s).

### Mitigação
- O experimento mede essa espera.

## Adendo de 2026-12-15

O item 1 só existia no `testar_llm.py`: no ciclo, a frase não reconhecida ainda ia ao orquestrador. Foi ligado e ajustado, medido fim a fim ([registro](../registros/2026-12-15-comandos-fim-a-fim/README.md)). A ordem, o modelo e o papel do orquestrador ficam.
