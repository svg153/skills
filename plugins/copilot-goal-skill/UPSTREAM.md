# copilot-goal-skill — Adaptación local (NaN Builders)

## Origen (procedencia)

| Concepto | Valor |
|---|---|
| Repo original | https://github.com/gsemet/copilot-goal-skill |
| Autor original | Gaetan Semet (gsemet) |
| Licencia | MIT |
| Versión base copiada | **1.2.0** |
| Commit base (tag 1.2.0) | `70412754043ccb7ea81a13e749677aca86c6e377` |
| Fecha de adaptación | 2026-12-05 |
| Motivo | El original fija modelos GPT en el frontmatter de los agentes (`model: GPT-5.6 Luna`, `model: GPT-6.1 Sol`), lo que viola la política local de usar solo proveedores NaN Builders / modelos permitidos. Ver incidente: sesión CLI "ai-sdlc" 2026-12-05 01:35 y 01:48 lanzaron gpt-5.6-luna y gpt-5.6-sol por este pin. |

## Qué cambia respecto al original

Adaptación completa en `patches/001-nan-builders-models.patch`. Patrones aplicados:

1. **Eliminar pines `model:`** del frontmatter de `goal-builder.agent.md` y `goal-inspector.agent.md` → los subagentes heredan el modelo de la sesión (que respeta el routing NaN Builders).
2. **Eliminar `recommended-models:`** del frontmatter de `SKILL.md`.
3. **Generalizar ejemplos `Assisted-by:`** (trailer de commits): de `OpenAI:GPT-5.6 Luna` / `GPT:5.6-Luna` a `<PROVIDER>:<model>` o `<actual model>`.
4. **Generalizar tablas y docs** que mencionan GPT como modelos por defecto → "Session default".
5. **Generalizar ejemplo `status.json`** (`builder_model`/`inspector_model`) → `<actual ... model>`.
6. **Exigir honestidad de modelo en `Assisted-by:`** (añadido 2026-12-05 tras smoke test donde el Builder alucinó `claude-fable-5`): los subagentes no pueden introspeccionar su propio modelo; las instrucciones exigen usar el nombre que el orquestador nombró en el task prompt y, si no existe, `Copilot:runtime-default`. Nunca inventar nombres de modelo. Aplica a `SKILL.md` (Phase 4 squash + Commit Convention regla 5), `goal-builder.agent.md` (Step 5), `goal-inspector.agent.md` (Step 6 + campos `status.json`) y `goal-template.md`.

**NO se toca**: textos de ejemplo en `.github/guidelines/git-commit-message.guideline.md` y labels del diagrama `images/goal-loop.svg` (solo ilustrativos, no disparan modelos).

## Cómo actualizar desde upstream

### Opción A — Manual (con ayuda del agente)
1. Ver si hay versión nueva: `git ls-remote --tags https://github.com/gsemet/copilot-goal-skill.git` (o mirar releases en GitHub).
2. Descargar la nueva versión: `git clone --depth 1 --branch <TAG> https://github.com/gsemet/copilot-goal-skill.git`
3. Aplicar el patch: `git apply --3way patches/<ÚLTIMO>.patch` dentro del clon nuevo.
   - Si aplica limpio → copiar el árbol `plugins/copilot-goal-skill/` aquí y regenerar el patch.
   - Si choca → entender qué cambió upstream en las líneas del patch, re-aplicar el patrón a mano y regenerar.
4. **Sanidad obligatoria**: comprobar que no queda ningún pin de modelo:
   `Select-String -Path plugins -Recurse -Pattern '^model:'` debe no devolver nada; revisar `Select-String -Pattern 'GPT'` para confirmar que solo quedan en ejemplos/labels ilustrativos.
5. **Regenerar el patch** (el nuevo patch es la entrada de la siguiente iteración):
   ```powershell
   git clone --depth 1 --branch <TAG> https://github.com/gsemet/copilot-goal-skill.git tmp-new
   # sobrescribir tmp-new con el árbol adaptado actual (plugins/copilot-goal-skill)
   cd tmp-new; git add -A; git diff --cached > patches/002-<TAG>-nan-builders-models.patch
   ```
6. Actualizar `UPSTREAM_VERSION` (tag + commit sha) y este fichero (commit base).

### Opción B — Script helper
Ejecutar `tools/update-from-upstream.ps1 -Tag <TAG>` desde la raíz de este directorio. Hace clone, aplica el patch, corre la sanitización y regenera el patch. Si el patch falla, aborta y reporta.

## Concepto de patch como patrón

El fichero `patches/` siempre contiene el **último** patch acumulado (original-nueva → adaptada-nuestra).
- Al actualizar: el patch viejo se aplica sobre el árbol upstream nuevo.
- Si aplica al 100% → listo, regenerar patch y continuar.
- Si falla → el agente/humano entiende los hunks que chocan, decide si el patrón sigue siendo necesario tal cual o si hay que añadir/quitar cambios, y **regenera el patch completo** contra la nueva versión. Así el patch siempre describe "qué queremos nosotros" y no crece indefinidamente.
- Nunca se compara la skill entera a mano: solo el patch + las líneas que choca.

## Estado de la adaptación

- [x] Adaptación inicial desde 1.2.0 (2026-12-05)
- [x] Patch regenerado el 2026-12-05 con el patrón de honestidad de modelo (`Assisted-by: ... runtime-default`, patrón 6) tras smoke test con alucinación de modelo por el Builder. Verificado: `git apply` limpio sobre clon fresco de 1.2.0 y árbol resultante idéntico (tree hash) al adaptado.
- [ ] Próxima revisión de upstream: cuando salga una versión > 1.2.0