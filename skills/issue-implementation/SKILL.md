---
name: issue-implementation
description: "Trigger: implementar issue, implementar spec, handoff de triaje, siguiente ola del backlog, small model implementation. Consume specs GSD ([triage-plan]) y las implementa una a una con puerta de frescura, gates y PR que cierra la issue."
license: Apache-2.0
metadata:
  author: svg153
  version: "2.0"
---

# Issue implementation (handoff GSD)

Tercera pieza del flujo `issue-creation` → `triage-planning` → **implementación**.
Consume los specs decision-complete que dejó el triaje. Regla de oro: **el spec es
la fuente de verdad; si una decisión está abierta, se para y se reporta.**

## Activation Contract

Usar al: recibir una lista de issues con `[triage-plan] estado=spec` y olas
(`[triage-plan] orden`); al pedir "implementa la issue #N" de un backlog ya
triaado; o al orquestar una ola completa respetando dependencias.

## Hard Rules

- **Puerta de frescura** antes de implementar: compara el `sha=` del marcador con
  HEAD; si los ficheros de "Archivos afectados" cambiaron, re-lee el código y, si
  el spec ya no aplica, **detente** y pide re-triaje (`estado=bloqueado`).
- Sin decisiones abiertas no se improvisa: API ambigua, archivo inexistente o
  criterio no medible → comentar la pregunta concreta en la issue y PARar.
- Una issue = una rama `task/issue-<n>` = un PR con `Closes #<n>`. Sin PRs
  apiladas salvo petición expresa. No ampliar el alcance.
- **Nunca mergear**: el merge lo decide la revisión humana.
- Si CI falla tras el push, arreglar en la misma rama; no abrir otro PR.

## Execution Steps

1. Leer el spec: cuerpo de la issue + comentario `[triage-plan]`; confirmar
   `estado=spec` y no bloqueado.
2. Puerta de frescura (`git diff <sha>..HEAD -- <ficheros>`).
3. Rama `task/issue-<n>` desde la base objetivo refrescada (`git fetch origin`).
4. Implementar exactamente el spec: tareas, contratos, archivos, test cases y
   criterios medibles, siguiendo las convenciones del repo destino
   (`AGENTS.md`, `.github/copilot-instructions.md`).
5. Solo los tests que el spec pide o cubran el cambio; nada de relleno.
6. Gates verdes antes del PR (en `ghspain/octo-charlas-hub`: backend
   `npm run build`, `test:unit`, `lint`, `format:check`; frontend tocado:
   `cd frontend && npm test`, `lint`, `format:check`; schema tocado:
   `npm run prisma:generate` antes del build).
7. Conventional Commits (+ trailer Co-authored-by si aplica); PR `Closes #<n>`,
   board a `In Review`; `Done` solo al mergear.

## Output Contract

Por issue: PR que referencia y cierra la issue, gates verdes, board actualizado.
Por bloqueo: comentario con la pregunta concreta y `estado=bloqueado`.

## References

- Productor del handoff: skills `triage-planning` e `issue-creation` del repo
  destino; patrón del automatismo: skill `issue-triage-automation` (este catálogo).
- Backup canónico de la instancia concreta:
  `ghspain/octo-charlas-hub/.github/skills/issue-triage-automation/`.