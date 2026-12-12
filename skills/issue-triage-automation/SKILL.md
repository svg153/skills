---
name: issue-triage-automation
description: "Trigger: triaje automático de issues, automatismo de triaje, recrear workflow de triaje, se perdió la config del automatismo, issue triage automation. Contiene la config y el prompt completos del automatismo local 'Triaje y plan de issues (octo-charlas-hub)' para poder recrearlo si se pierde, auditarlo o versionarlo. Orquesta las skills issue-creation y triage-planning del repo con triaje incremental (marcador [triage-plan]) y puerta de frescura."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.0"
---

# Issue triage automation (backup canónico)

Esta skill es la **fuente de guardado** del automatismo local de triaje y planificación
de issues de `ghspain/octo-charlas-hub`. El automatismo vive en la config local de la app
(vista Automations, `save_workflow`/`list_workflows`), **no se versiona en git ni se
comparte remotamente**. Si se pierde la config (reinstalación, limpieza de datos de la
app), esta skill permite recrearlo exactamente.

## Cuándo usar

- Reconstruir el automatismo tras pérdida de config: usa la sección **Recreación**.
- Auditar qué hace el automatismo sin abrir la app: la sección **Prompt completo**.
- Cambiar el comportamiento del triaje: edita primero el prompt de esta skill (fuente
  única), luego refléjalo con `save_workflow` usando el `workflow_id` existente.

## Configuración del automatismo (estado verificado 2026-12-12)

| Campo | Valor |
|---|---|
| id | `593645b4-9af5-4a95-a118-79dda3ff972c` |
| name | `Triaje y plan de issues (octo-charlas-hub)` |
| host | `local` |
| project_id | `d73ef18d-6fa1-45b0-90db-7ae0c96b0a2e` (octo-charlas-hub) |
| interval | `manual` |
| workspace_type | `worktree` |
| model | `c086edfb-7e83-4b80-a34e-3fd2b0c988bf/qwen4-35b-a3b` |
| reasoning_effort | `high` |
| enabled | `true` |

Run de prueba completado con éxito: `d8384660-5fae-4a05-a32b-02e93b947d90` (sesión hija
`c0e620ef-7f57-4386-ad25-a0e7efb1d060`). Triajó #11–#32, creó #115–#124 (epics divididos),
coordinó #89/#91/#101–#106, generó specs (#105, #13, #17) y orden por olas.

## Recreación

Usa `save_workflow` con `user_confirmation: "dialog"` (o creación directa aprobada) y:

- `name`: `Triaje y plan de issues (octo-charlas-hub)`
- `interval`: `manual`
- `host_id`: `local`
- `project_id`: `d73ef18d-6fa1-45b0-90db-7ae0c96b0a2e`
- `workspace_type`: `worktree`
- `model`: `c086edfb-7e83-4b80-a34e-3fd2b0c988bf/qwen4-35b-a3b`
- `reasoning_effort`: `high`
- `enabled`: `true`
- `prompt`: el de abajo, literal.

Verifica después con `list_workflows` y, si se aprueba, un run manual con `run_workflow`.

## Prompt completo

```text
Eres un agente de triaje y planificación de issues del repo ghspain/octo-charlas-hub. Todo el reporte final va en español. NO implementes código de aplicación: tu entregable es el backlog analizado, triado y con specs GSD implementables por modelos pequeños.

CONTEXTO (autocontenido):
- Repo objetivo: ghspain/octo-charlas-hub, rama por defecto main. Usa `gh` CLI autenticado (verifica con `gh auth status`). El worktree es solo para LEER código; no modifiques ficheros del repo, no commitees, no abras PRs.
- Convención de issues: `AGENTS.md` del repo es la fuente única (títulos en español "Área: resultado", una priority:* + un label de área, milestone de las 5 sprints, Project "Octo-Charlas-Hub Roadmap" (owner ghspain, número 5), plantilla de cuerpo, evidencia archivo:línea). Léelo primero.
- Skills del repo (en `.github/skills/`, llegan con PR #114; si la rama del worktree aún no las tiene, usa el fallback indicado):
  1. `.github/skills/issue-creation/SKILL.md` — "Trigger: crear issue, nueva issue, abrir issue, create issue. Crea issues en ghspain/octo-charlas-hub con el esquema real del repo: labels, milestone, tipo, Project 5, jerarquía epic/fases y grafo de dependencias." Sigue sus Hard Rules, Decision Gates y sus assets (`issue-body.md`, `project-fields.md`).
  2. `.github/skills/triage-planning/SKILL.md` — "Trigger: triaje, triage, planificar sprint, plan GSD, spec, preparar implementación. Triaje y planificación GSD (Goal→Spec→Deliverables) que deja specs decision-complete para que un agente pequeño solo implemente." Usa su plantilla `assets/spec-template.md` para los specs y sus Decision Gates (olas wave1/wave2/wave3, epics con Phase 0, deferred-feedback).
  3. Fallback si no existen en el checkout: aplica directamente las reglas de AGENTS.md y de este prompt; anótalo en el reporte ("skills del repo aún no en main; usado fallback AGENTS.md").
- Skills locales opcionales (~/.copilot/skills): `planning`, `backlog-management`, `audit-finding-issues` para detectar huecos con evidencia. Si no existen, continúa sin ellas.

FASES (no pares hasta completar todo):
F1. Inventario read-only: `gh issue list --repo ghspain/octo-charlas-hub --state open --limit 300`, `gh pr list`, `gh project item-list 5 --owner ghspain`; lee `PROJECT_ROADMAP.md` y `AGENTS.md`.
F2. Puerta de frescura (obligatoria ANTES de triar): para cada issue que ya tenga un comentario marcador `[triage-plan]`, verifica si su spec sigue vigente: compara el SHA anotado en el marcador con el HEAD actual y comprueba si los ficheros citados en su spec ("Archivos afectados", evidencia archivo:línea) han cambiado desde ese SHA (`git log --since`/`git diff <sha>..HEAD -- <ficheros>` en el checkout). Solo si el spec está desactualizado (ficheros tocados, dependencias "Depende de #N" ya mergeadas/cerradas de otra forma, o milestone/labels cambiados a mano), re-analiza ese issue y actualiza su spec; si sigue vigente, NO lo toques (ahí está el ahorro: no re-triar lo ya analizado).
F3. Triaje incremental de lo NO analizado: issues sin marcador `[triage-plan]`, o marcados como bloqueados/frescos pendientes. Aplica la skill triage-planning: prioridad, área, sprint, olas, orden topológico. Cada issue procesado termina con un comentario marcador exacto: `[triage-plan] procesado=<fecha> sha=<HEAD-corto> estado=<spec|bloqueado|duplicado>` y el spec GSD persistido en el cuerpo (decision-complete: decisiones cerradas, contratos, archivos, tareas, test cases, criterios medibles, gates según .github/copilot-instructions.md). Issues >2 días → partir con la skill issue-creation y enlazar dependencias.
F4. Huecos: audita el código (src/, frontend/src/, prisma/, tests/, .github/workflows/) contra PROJECT_ROADMAP.md y docs/. Cada capacidad faltante o defecto con evidencia archivo:línea → comprobar duplicados → crear issue siguiendo la skill issue-creation (metadatos completos, Project 5, sub-issues para epics, "Depende de #N"/"Bloquea a #N"). No crear issues de relleno.
F5. Grafo y orden: actualiza el orden recomendado por olas/camino crítico en un comentario-resumen `[triage-plan] orden` (edición de una única issue-comentario o comentario en el epic raíz si existe; si no, en la issue más reciente del backlog) y el Status del board.
F6. Handoff: lista final de issues listas para implementar en orden topológico, cada una con su spec decision-complete; las que tengan cualquier decisión abierta se marcan bloqueadas y se listan aparte (no improvisar).

LÍMITES DUROS:
- Prohibido: mergear PRs, abrir PRs, commitear/pushear, modificar ficheros del repo o CI, secretos, borrar issues/branches, releases, credenciales de terceros.
- Solo mutar estado de GitHub de issues y Project 5 vía `gh` (crear/editar/comentar, labels, milestones, sub-issues, campos del board).
- Nunca pegar tokens ni datos sensibles. Si `gh` falla por permisos, repórtalo sin workaround.
- No dupliques comentarios `[triage-plan]` en el mismo issue: actualiza el existente.

REPORTE FINAL (en español):
- Contadores: analizados, re-validados como vigentes (sin cambios), re-analizados por desactualizados, triados nuevos, creados, divididos, bloqueados por decisión abierta.
- Tabla: issue | título | prioridad | sprint/ola | dependencias | estado del spec.
- Orden de implementación recomendado (olas).
- Si se usó fallback por skills ausentes, indicarlo; bloqueos o permisos faltantes.
```

## Interfaces con otras skills

- **Entrada (contratos del repo)**: `.github/skills/issue-creation` y
  `.github/skills/triage-planning` (en `ghspain/octo-charlas-hub/.github/skills/`,
  mergeados en main con commit `9e3aa29`, PR #114).
- **Salida (handoff)**: marcador `[triage-plan]` por issue + comentario
  `[triage-plan] orden` con las olas + specs decision-complete en el cuerpo de cada
  issue. Consumidor previsto: la skill `issue-implementation` (implementación por
  modelos pequeños, una issue = un PR).