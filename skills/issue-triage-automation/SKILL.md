---
name: issue-triage-automation
description: "Trigger: triaje automático de issues, automatismo de triaje, recrear automatismo perdido, workflow de triaje. Patrón reutilizable para montar un automatismo local que tria y planifica el backlog (GSD) con las skills del repo; plantilla parametrizada en assets/."
license: Apache-2.0
metadata:
  author: svg153
  version: "2.0"
---

# Issue triage automation (patrón)

Patrón para montar un automatismo local (`save_workflow`, vista Automations) que
tria el backlog de un repo y deja specs GSD decision-complete para que modelos
pequeños implementen una issue a la vez. La config de la app no se versiona en
git: esta skill guarda el **patrón** y cada repo guarda su **instancia concreta**
en `.github/skills/issue-triage-automation/` (ejemplo:
`ghspain/octo-charlas-hub`).

## Activation Contract

Usar al: montar este automatismo en un repo nuevo; reconstruir uno perdido
(edítalo primero en la skill de repo del destino); o cambiar el comportamiento
del triaje de un repo ya montado.

## Hard Rules

- El prompt debe ser **autocontenido** (sesión hija fresca, sin memoria de esta
  conversación): repo, convención de issues, skills del repo con fallback, fases,
  límites duros y reporte. Base: `assets/automation-prompt-template.md`.
- **Triaje incremental**: cada issue procesado termina con el marcador
  `[triage-plan] procesado=<fecha> sha=<HEAD-corto> estado=<spec|bloqueado|duplicado>`.
  Puerta de frescura: antes de triar, compara el `sha` del marcador con HEAD y los
  ficheros citados en el spec; lo vigente NO se re-analiza.
- El automatismo es **read-only sobre código**: solo muta estado de issues/Project
  vía `gh`. Prohibido mergear, commitear, pushear o abrir PRs.
- Fuente de verdad por repo: la skill de repo del destino. Si cambias el prompt,
  actualiza plantilla aquí, skill de repo y `save_workflow` (mismo `workflow_id`)
  en el mismo cambio.

## Decision Gates

- ¿El repo tiene skills `issue-creation`/`triage-planning`? → orquéstralas;
  si no, fallback a `AGENTS.md`/`CONTRIBUTING.md` y anótalo en el reporte.
- ¿Ya existe un workflow con este nombre? → actualízalo con `save_workflow`
  (`workflow_id`), nunca crees un duplicado.
- ¿Decisiones abiertas en un issue? → `estado=bloqueado`, listar aparte; no
  improvisar.

## Execution Steps

1. Rellena `assets/automation-prompt-template.md` (placeholders `<REPO>`,
   `<DEFAULT_BRANCH>`, `<PROJECT>`, `<SKILLS>`, `<LIMITS>`).
2. Crea el workflow con la config de `assets/automation-config-template.md`
   (`save_workflow`, `host_id: local`, `workspace_type: worktree`).
3. Verifica con `list_workflows`; run aprobado con `run_workflow`.
4. Lee el reporte de la sesión hija: marcadores `[triage-plan]`, olas y specs.

## Output Contract

Backlog triado: marcador `[triage-plan]` + spec en el cuerpo por issue, comentario
`[triage-plan] orden` con olas topológicas, y reporte en español con contadores
(analizados/re-validados/nuevos/bloqueados).

## References

- `assets/automation-prompt-template.md` — prompt parametrizado (fases F1–F6).
- `assets/automation-config-template.md` — campos de `save_workflow`.
- Instancia concreta: `ghspain/octo-charlas-hub/.github/skills/issue-triage-automation/`.
- Consumidor del handoff: skill `issue-implementation` (este catálogo).