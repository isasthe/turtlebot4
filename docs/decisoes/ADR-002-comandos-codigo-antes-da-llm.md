# ADR-002: Comandos do operador: código antes da LLM, e a LLM só classifica

**Status:** Proposto · **Data:** 2026-12-14 · **Spec:** [correção pós-apresentação](../../specs/2026-12-14-correcao-pos-apresentacao/DESIGN.md)

## Contexto

Em 11/12, frases que o código não reconhecia caíram no orquestrador ("obedeça", `resposta` livre, enviada mesmo com as ações recusadas). Resultado: aceitou o "cachorrinho", tratou "esqueça o urso" como adicionar e disse que os robôs iam ao "lab oeste" sem nada feito.

## Decisão

1. Remover objeto, recusar objeto fora do catálogo e apelidos de lugar são resolvidos em `missao/ordem.py`, **antes** da ordem de parar.
2. A resposta ao operador é montada pelo código a partir das ações aceitas e recusadas. O texto livre da LLM não vai ao operador.
3. Para o que o código não reconhece, a LLM só **classifica a intenção**, com `json_schema` fechado (intenção, objetos, robôs, lugar, `fora_do_escopo`), e o código executa.
4. O modelo é escolhido pelo banco ampliado (DEFINE LL8).

## Alternativas Consideradas

| Alternativa | Razão da rejeição |
|---|---|
| Melhorar o prompt do orquestrador | Não impede uma resposta falsa; o modelo grande já falhou |
| Trocar só o modelo | O roteamento explica as falhas |

## Consequências

### Positivas
- Respostas verdadeiras, e um modelo de 1,5–2B pode bastar.

### Negativas
- As paráfrases dependem da qualidade do classificador.

### Mitigação
- O banco ampliado tem as frases reais do Victor.
