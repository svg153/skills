---
name: issue-implementation
description: "Trigger: implementar issue, implementar spec, handoff de triaje, continuar el backlog, implementar la siguiente ola, small model implementation. Cierra el flujo triaje→implementación: consume specs GSD decision-complete dejados por el triaje (marcador [triage-plan]) y los implementa uno a uno con puerta de frescura, gates de CI y PR que cierra la issue. Diseñado para que un modelo pequeño solo implemente sin improvisar decisiones."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.0"
---

# Issue implementation (handoff GSD)

Tercera pieza del flujo `issue-creation` → `triage-planning` → **implementación**.
El triaje deja specs decision-complete; esta skill las consume. Regla de oro: **el spec
es la fuente de verdad; si una decisión está abierta, se para y se reporta, no se
improvisa.**

## Cuándo usar

- Al recibir una lista de issues con marcador `[triage-plan] estado=spec` y orden por
  olas (`[triage-plan] orden`).
- Al pedir "implementa la issue #N" de un backlog ya triado.
- En repos que adopten el flujo GSD (Goal→Spec→Deliverables); en otros, adapta las
  convenciones de rama/PR a las del repo destino (lee su `AGENTS.md`/`CONTRIBUTING.md`).

## Flujo por issue (uno a la vez, en orden topológico)

1. **Leer el spec**: cuerpo de la issue + comentario `[triage-plan]`. Verificar que
   `estado=spec` y que no está `bloqueado`.
2. **Puerta de frescura**: comparar el `sha=` del marcador con el HEAD actual del repo.
   Si los ficheros citados en "Archivos afectados" cambiaron desde ese SHA
   (`git diff <sha>..HEAD -- <ficheros>`), re-leer el código afectado y, si el spec ya
   no aplica, **detenerse y reportar** (pedir re-triaje de esa issue) en vez de
   implementar sobre un spec viejo.
3. **Rama**: `task/issue-<n>` desde la base objetivo refrescada (`git fetch origin`).
   Una issue = una rama = un PR. Sin PRs apiladas salvo petición expresa.
4. **Implementar** siguiendo exactamente el spec: tareas, contratos, archivos, test
   cases y criterios medibles. Convenciones del repo destino (p. ej. en
   `ghspain/octo-charlas-hub`: patrones de `.github/copilot-instructions.md`,
   Prisma v7 adapter, AppError, requireRole, transacciones para operaciones atómicas).
5. **Tests**: añadir/actualizar solo los tests que el spec pide o que cubran el cambio;
   nada de tests de relleno.
6. **Gates** (todos verdes antes de abrir el PR; en octo-charlas-hub):
   - backend: `npm run build`, `npm run test:unit`, `npm run lint`, `npm run format:check`
   - frontend tocado: `cd frontend && npm test`, `npm run lint`, `npm run format:check`
   - schema tocado: `npm run prisma:generate` antes del build.
7. **Commit**: Conventional Commits (`feat:`/`fix:`/`test:`/`refactor:`/`chore:`/`docs:`),
   con el trailer Co-authored-by si aplica.
8. **PR**: referencia `Closes #<n>`; board a `In Review` (octo-charlas-hub: Project 5);
   describir qué hace el spec y cómo se verificó. **Nunca mergear**: el merge lo decide
   la revisión humana salvo instrucción explícita.
9. **Board a `Done`** solo al mergear (lo hace quien mergea o el automatismo de
   verificación, no esta skill).

## Reglas para modelos pequeños

- El spec debe ser ejecutable sin preguntas. Si falta una decisión (API ambigua,
  archivo inexistente, criterio no medible): **PARar**, comentar en la issue con la
  pregunta concreta y marcar `[triage-plan] estado=bloqueado` (o reportar al orquestador).
- No amplíes el alcance del issue: un issue = un resultado verificable.
- No toques ficheros que el spec no cite sin justificarlo en el PR.
- Si CI falla tras el push, arregla en la misma rama; no abras otro PR.

## Interfaces

- **Entrada**: outputs de `triage-planning` (marcadores `[triage-plan]`, olas, specs) y
  de `issue-creation` (issues nuevas con dependencias).
- **Orquestación**: el automatismo `Triaje y plan de issues (octo-charlas-hub)`
  (backup canónico en la skill `issue-triage-automation`) produce el handoff; un
  automatismo futuro de implementación puede consumir `[triage-plan] orden` y lanzar
  esta skill issue a issue, respetando dependencias y olas.