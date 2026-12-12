# Plantilla de configuración del automatismo

Campos para `save_workflow` (app-wide, sesión fresca por run). Resuelve el
`project_id` con `list_repositories` y usa `host_id: "local"`; sin `host_id` la
creación falla.

| Campo | Valor |
|---|---|
| `name` | `Triaje y plan de issues (<REPO-CORTO>)` |
| `interval` | `manual` (cambiar a `daily`/`cron` solo si se acuerda cadencia) |
| `host_id` | `local` |
| `project_id` | <PROJECT_ID del repo, vía list_repositories> |
| `workspace_type` | `worktree` |
| `model` | modelo de catálogo no premium asignado a la tarea |
| `reasoning_effort` | `high` |
| `enabled` | `true` si la activación está aprobada; si no, `false` |
| `prompt` | contenido de `automation-prompt-template.md` rellenado, literal |

Verificación obligatoria tras crear:
1. `list_workflows` → confirmar id, enabled y config.
2. Run aprobado: `run_workflow` con el `workflow_id`; leer el reporte de la
   sesión hija y confirmar marcadores `[triage-plan]` y olas.
3. Guardar la instancia concreta (config + prompt literal) en
   `<REPO>/.github/skills/issue-triage-automation/` para poder recrearla.