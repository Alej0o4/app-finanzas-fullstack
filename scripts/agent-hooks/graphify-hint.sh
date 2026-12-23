#!/usr/bin/env bash
# Hook "antes de buscar/leer" (solo Claude Code): sugiere el grafo de graphify sin imponerlo.
#
# `graphify hook-guard <search|read>` decide cuándo avisar, pero su texto ("MANDATORY… You MUST")
# está fijo en el CLI y contradice AGENTS.md, donde el grafo es una ayuda opcional. Aquí solo se
# cambia ese texto; el resto de su salida (p. ej. el aviso de grafo desactualizado) pasa igual.
# Nunca bloquea por su cuenta: si falta graphify o jq, sale con 0 sin decir nada.
set -u

bin=$(command -v graphify || echo "$HOME/.local/bin/graphify")
[ -x "$bin" ] && command -v jq >/dev/null || exit 0

hint='graphify-out/graph.json existe: para preguntas sobre el código, `graphify query "<pregunta>"` suele responder con menos contexto que un grep amplio. Es opcional; buscar o leer directamente está bien.'

out=$("$bin" hook-guard "${1:-search}") || exit 0
[ -n "$out" ] || exit 0
printf '%s' "$out" | jq -c --arg hint "$hint" '
  if (.hookSpecificOutput.additionalContext // "" | test("MANDATORY|MUST"))
  then .hookSpecificOutput.additionalContext = $hint else . end' 2>/dev/null
exit 0
