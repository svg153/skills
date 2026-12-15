---
name: disk-cleanup-forensics
description: "Trigger: análisis de disco, liberar espacio, disco lleno, disk full, cleanup, dónde se fue el espacio, qué ha borrado, reclaim. Metodología forense read-only para encontrar dónde crece el disco (Windows + WSL + Docker + VHDX + VSS) y proponer limpieza segura sin borrar nada hasta aprobación explícita. Basada en investigación real de una máquina dev con C: al 99%."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.2"
---

## Activation Contract

Activa cuando:
- El usuario pregunta dónde se fue el espacio / disco lleno / qué ha crecido
- Pide análisis de disco, limpieza o reclaim (incluso frases tipo "¿qué has borrado?")
- Hay sospecha de crecimiento inexplicado de una unidad
- Se menciona reclaimit, VHDX, VSS, pagefile o caches de dev tools

## Regla de oro (hard rule)

**FASE 0 = 100% READ-ONLY.** Nada de `Remove-Item`, `del`, `rm`, prune, purge, vacuum ni instalar herramientas. Los comandos de análisis JAMÁS escriben. Solo se borra con lista explícita confirmada por el usuario, elemento a elemento. Si el usuario pregunta "¿qué has borrado?", verificar primero que en toda la sesión no hubo ninguna escritura — re-mide todo y busca al responsable real en el log de eventos.

## Fase 0a — Medición Windows (read-only)

```powershell
# 1. Baseline de la unidad
Get-Volume -DriveLetter C | Select-Object @{n='FreeGB';e={[math]::Round($_.SizeRemaining/1GB,1)}}, @{n='TotalGB';e={[math]::Round($_.Size/1GB,1)}}

# 2. Archivos de sistema en raíz (pagefile/hiberfil/swapfile — Get-ChildItem NO los ve sin -Force)
Get-ChildItem C:\ -File -Force | Select-Object Name, @{n='GB';e={[math]::Round($_.Length/1GB,2)}}

# 3. Mapa top-level (robocopy /L = SOLO LISTA, cero escritura; mucho más rápido que Measure-Object recursivo)
function Get-DirSize([string]$path) {
  $out = & robocopy $path 'C:\__rcnull__' /L /S /BYTES /NFL /NDL /NJH /NP /R:0 /W:0 /XJ 2>$null
  ($out | Where-Object { $_ -match '^\s*Bytes\s*:' } | Select-Object -First 1) -match 'Bytes\s*:\s*(\d+)' | Out-Null
  [long]$Matches[1]
}
Get-ChildItem C:\ -Directory -Force | ForEach-Object { "{0,-30} {1,10:N1} GB" -f $_.Name, ((Get-DirSize $_.FullName)/1GB) }

# 4. Drill-down siempre top-down: cada nivel ordenado desc, y siguiente nivel de las 3-5 mayores
```

Trucos de medición:
- `robocopy /L /BYTES` es el caballo de batalla: lista sin copiar, multihilo, y la línea `Bytes:` del summary es el tamaño total de la ruta.
- `-Force` en Get-ChildItem SIEMPRE (muestra dotfolders y system files).
- Comparar SIEMPRE contra la medición anterior con tabla Δ — el crecimiento es el hallazgo, no el tamaño absoluto.
- Si el mapa suma ±2% de la unidad y aún faltan GB, hay capa invisible: VSS (System Volume Information), MFT, alternate streams.

## Fase 0b — Where disk ACTUALLY grows (top offenders, evidence-backed)

En orden de tamaño real encontrado (máquina dev real, C: 930 GB, noviembre 2026):

| # | Culprit | Tamaño típico | Cómo se verifica |
|---|---|---|---|
| 1 | **VHDX de WSL/Docker** (`%LocalAppData%\wsl\*\ext4.vhdx`, `%LocalAppData%\Docker\wsl\disk\docker_data.vhdx`) | 100-400 GB cada uno | Tamaño del fichero; el VHDX no encoge aunque borres dentro → recuperar = compactar (Optimize-VHD) tras `wsl --shutdown`, NO borrando ficheros |
| 2 | **Agent/CLI session-state** (`.copilot\session-state\<id>\`, codex, claude) | 1-20 GB por sesión larga | Drill-down de cada `<id>`; artifacts de workflows y `.software-factory` crecen sin límite |
| 3 | **Agent worktrees + clones de sesiones** (`.copilot\repos\<repo>-issue*`, `.copilot\copilot-worktrees`, `.codex\worktrees`) | +5-15 GB/mes si no se purgan (medido: ~15 GB en 100+ clones muertos de un `.copilot\repos` con 180 dirs) | Los duplicados `<repo>-<pr/issue/prefijo>` son descendientes de sesiones cerradas → clasificar y purgar con la **Fase 0e** |
| 4 | **pagefile.sys** | ≈ tamaño de la RAM (60-64 GB) | Windows lo auto-agranda con presión de memoria (WSL). Fix: tamaño manual 8-16 GB + reboot |
| 5 | **VSS / restore points** (System Volume Information) | 10-30 GB, invisible a du | SOLO con admin: `vssadmin list shadowstorage /for=C:` |
| 6 | **Docker build cache** | 20-40 GB (cientos de entradas, 0 activas) | `docker system df -v` |
| 7 | **Caches dev regenerables**: npm `_cacache`+`_npx` (18G), uv (10G), pip (4G), ms-playwright (5G), puppeteer (3G), go pkg/mod (9G), pnpm store, trivy, trunk, pre-commit | 0,5-18 GB c/u | Drill-down de `~/.cache` y dotfolders en WSL; `%LocalAppData%\npm-cache`, `%LocalAppData%\pnpm*`, `%LocalAppData%\uv`, `%LocalAppData%\ms-playwright` en Windows |
| 8 | **Caches de apps Electron**: `CapCut\User Data\Cache`, VS Code `CachedExtensionVSIXs` + `workspaceStorage`, Chrome `Service Worker` + `Code Cache` | 1-3 GB c/u | Drill-down por app |
| 9 | **Servidores remotos VS Code por versión** (`.vscode-server`, `.vscode-server-insiders`, `vscode-remote-wsl`) | 10-20 GB de versiones viejas | Se re-descargan solas al conectar |

## Fase 0c — Forense VSS (cuando "desaparecen" GB o "aparecen" sin causa)

```powershell
# Los GB que nadie borró suelen ser instantáneas VSS. Solo el log de eventos lo prueba:
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-72)} -EA SilentlyContinue |
  Where-Object ProviderName -eq 'volsnap' |
  Select-Object TimeCreated, Id, Message
# ID 33: borrada la más antigua (límite) · ID 24: sin espacio para crecer · ID 35: TODAS anuladas
```
- volsnap ID 35 libera de golpe 10-30 GB sin que nadie toque nada → explica saltos inexplicables de espacio libre (caso real: +12-14 GB a las 00:28 de madrugada).
- Consecuencia tras ID 35: cero restore points; con el disco al límite Windows los purgará en cuantos se regeneren. Priorizar liberar espacio.

## Fase 0d — WSL + Docker interno (read-only)

```bash
wsl -e bash -c "df -h / && du -x -d2 -h / 2>/dev/null | sort -rh | head -40"
wsl -e bash -c "du -x -d1 -h ~ 2>/dev/null | sort -rh | head -30"
docker system df && docker system df -v   # el build cache suele ser el mayor
```
- Si una CLI tipo reclaimit no está instalada dentro, NO instalarla (sería escritura); usar `du` fino.
- Nunca `wsl --shutdown` sin avisar: mata sesiones activas del usuario.

## Fase 0e — Purga de worktrees/clones de agentes muertos (`.copilot\repos`)

Los clones de sesiones y worktrees se acumulan sin purga (decenas de dirs, 10-15 GB). Clasificación read-only antes de tocar nada:

```powershell
# 1) Tipo de dir: worktree (.git es FICHERO que apunta al padre) vs clone standalone (.git dir) vs huérfano (sin .git)
Get-Content "$dir\.git" -EA SilentlyContinue   # fichero → "gitdir: <ruta-padre>/.git/worktrees/<nombre>"

# 2) ¿Mezclado? El head del worktree/clone contenido en origin/main = trabajo ya en remoto, SEGURO de borrar
git -C <repo-padre> branch -r --contains <head>   # si incluye origin/main → mezclado
git -C <clone> log --branches --not --remotes --oneline   # unpushed>0 y head NO en remotas → NUNCA borrar sin confirmar

# 3) Cruzar contra sesiones vivas (list_sessions_and_chats) y repos configurados de la app: EXCLUIR ambos
```

Criterios de borrado (solo tras aprobación del usuario):
- **Mezclado en origin/main** y sin sesión viva → seguro (recuperable del remoto).
- **Clone fully-pushed** (HEAD en alguna rama remota, 0 unpushed) → seguro.
- **Huérfano sin `.git`** (worktree ya pruned por el padre) → seguro, es basura de metadatos.
- **HEAD no existe en NINGÚN remoto** (unpushed) → NO borrar: listar en el informe como "decisión del usuario: push o descartar". Borrarlo es pérdida irreversible.

Ejecución (con aprobación):
```powershell
git -C <padre> worktree remove --force <ruta-worktree>   # worktrees registrados
git -C <padre> worktree prune                            # limpiar metadatos huérfanos del padre
Remove-Item <clone-dead> -Recurse -Force                 # standalone; saltar los que fallen (en uso)
```
- El **padre** de worktrees candidatos NO se borra (es el repo primario, puede alojar worktrees vivos).
- Medir `Get-Volume` antes/después y registrar Δ. Caso real: 17 worktrees + 5 clones + 78 huérfanos = **+13,6 GB** en una pasada.
- `Remove-Item` falla en dirs con ficheros bloqueados por procesos vivos (code-review-graph, graphify-mcp, MCP servers) → reportarlos como "bloqueados, cerrar proceso primero".

## Fase 0e-ALT — Automatización de worktrees: DRY-RUN vs EXECUTE (lección 2026-12-14)

Sección operativa para automatismos que evalúan worktrees de agentes. Dos modos, misma lógica:

| Modo | Escrituras | Uso |
|---|---|---|
| **DRY-RUN** | CERO. Ni `git worktree remove`, ni `prune`, ni `Remove-Item` | Automatismo diario de análisis; cualquier sesión que quiera "ver qué se borraría" |
| **EXECUTE** | Solo lo listado y aprobado por las condiciones | Automatismo semanal de borrado (o lanzamiento manual del usuario) |

### Reglas de oro (learned the hard way, 2026-12-14)

1. **Los dirs de primer nivel bajo `~/.copilot/copilot-worktrees\` y `~/.copilot\repos\` son CONTENEDORES de proyecto**, no worktrees. Agrupan varios worktrees del mismo repo (p. ej. `copilot-worktrees\<repo>\<rama>`). JAMÁS tratarlos como "huérfanos sin .git" ni borrarlos/vaciarlos con `Remove-Item`. Un borrado recursivo a medio fallar puede destruir worktrees y sus sesiones en la app.
2. **Solo se borran worktrees con `git -C <repo-padre> worktree remove --force <ruta>`**, enumerados desde `git worktree list --porcelain` de cada repo padre (`.copilot\repos\*` con `.git` y los main_repo_path registrados en `data.db`). Nunca walking de directorios con Remove-Item.
3. Clones standalone (`.git` es directorio, no fichero gitfile): mismos criterios; `Remove-Item` solo del clon individual ya identificado, nunca de su contenedor.
4. `git worktree prune` al final por repo: seguro (solo limpia registros obsoletos). En DRY-RUN se reporta qué limpiaría prune sin ejecutarlo.

### Condiciones de borrado (TODAS juntas, en EXECUTE y evaluadas y reportadas en DRY-RUN)

- **a) Fusionado/publicado**: HEAD contenido en alguna rama remota (`git branch -r --contains HEAD`).
- **b) Cero commits sin push**: `git log --branches --not --remotes --oneline` vacío.
- **c) Working tree limpio**: `git status --porcelain` vacío.
- **d) GUARD DE ACTIVIDAD (7 días) — innegociable, revisar TODAS las fuentes**:
  1. Fecha del último commit: `git log -1 --format=%ct`.
  2. Ficheros: `LastWriteTime` más reciente dentro del worktree.
  3. **Actividad de chat/sesión asociada al worktree** (aunque no haya cambiado ningún fichero):
     - **Copilot App/CLI**: en `~/.copilot/session-state/*/workspace.yaml` buscar workspaces cuyo `path` apunte al worktree (o su contenedor/proyecto); leer el timestamp del último evento user/assistant en `events.jsonl` de esa sesión. Locks `inuse.*` presentes = sesión viva → SKIP.
     - **Codex**: `~/.codex/sessions/**/*.jsonl` — mtime del rollout y búsqueda del path/repo dentro.
     - **Claude Code**: `~/.claude/projects/<slug-proyecto>/*.jsonl` — mtime y búsqueda del path.
     - Cualquier otra fuente donde el worktree o su rama aparezcan como workspace de una sesión de agente.
     - **Última actividad de cualquiera de estas fuentes < 7 días → SKIP**, aunque los ficheros estén intactos: se está investigando/trabajando en esa rama por chat.
  4. Si una fuente no existe o no es legible, tratar como "sin actividad" pero anotarlo en el informe.
- **e) Directorio accesible** (lectura OK, sin locks que impidan evaluar).

### Informe obligatorio (idéntico en ambos modos)

Tabla por worktree evaluado:

| Worktree | Repo padre | Rama | Size | Veredicto | Motivo git (a/b/c) | Último commit | Último fichero | Último chat (fuente+fecha) |

- Veredicto: `DELETE` / `KEEP-condición-X` / `KEEP-sesión-activa` / `SKIP-prunable` / `SKIP-registro-muerto`.
- Sección "Contenedores y dirs vacíos detectados" (informativa, nunca accionable).
- Sección "Pendientes que requieren decisión del usuario" (unpushed, dirty, sesiones vivas).
- EXECUTE añade: Δ de espacio libre antes/después (`Get-Volume`) y lista real de borrados.
- DRY-RUN añade estimación total reclaimable y explícitamente: "no se ha borrado nada".

## ORDER OF OPERATIONS para limpieza futura (solo con aprobación explícita por fase)

1. Limpieza interna (caches, node_modules, session-state muertos, docker prune con lista revisada antes)
2. `wsl --shutdown` + cerrar Docker Desktop
3. Compactar VHDX: `Optimize-VHD -Path <vhdx> -Mode Full` (consola admin) o `wsl --manage <distro> --set-sparse true`
4. Pagefile manual 8-16 GB + reboot (hasta -47 GB si estaba en tamaño RAM)
5. Verificación: `Get-Volume` por fase, registrar Δ en el informe

## Ejecución de limpieza en Windows — quirks de cachés (aprendido en limpieza real, ~30 GB)

- **Re-medir SIEMPRE antes de borrar**: lo medido días antes puede haber crecido (Temp: 7,1 → 13,45 GB en una semana).
- `%LOCALAPPDATA%\Temp`: borrar el CONTENIDO con `Remove-Item -EA SilentlyContinue` y saltar bloqueados; nunca el dir raíz.
- **`uv cache clean` se cuelga** esperando procesos `uv` activos → usar `uv cache clean --force`; si aún falla (ficheros de `archive-v0` bloqueados por un proceso vivo, p.ej. un servidor MCP), completar con `Remove-Item` saltando bloqueados.
- `npm cache clean --force` y `pnpm store prune` pueden dejar restos → verificar tamaño tras el comando y completar con `Remove-Item`.
- Caches con locks de procesos vivos (MCP servers, language servers): ~1-3 GB quedan bloqueados; identificar el proceso (`Get-Process`) y cerrarlo desde la app dueña, NO forzar.
- Tras cada fase: `Get-Volume` para registrar el Δ real (caso real: 3,5 → 12,7 → 20,5 → 23,9 GB por fases).
- El disco liberado NO arregla la presión de **memoria/commit** (pagefile se agranda con Chrome/sesiones): informar aparte de Chrome (~40 GB commit) y pagefile manual 8-16 GB + reboot.

## NO TOCAR (salvaguardas)

- `.copilot\repos\<repo>` raíz (copias de trabajo activas de la app), `Packages`, drafts de editores de vídeo, `ms-playwright-mcp`, `Docker\wsl\main`, `System Volume Information` directamente.
- `docker volume prune` solo con la lista revisada antes (los volúmenes contienen datos).
- Toda carpeta con locks `inuse.*` activos → la sesión dueña está viva; cerrarla primero desde la app.

## Entrega

Informe con: mapa completo que cuadre ±2% + tabla Δ vs medición previa + lista priorizada de candidatos (GB, riesgo, comando de regeneración) + qué quedó aparcado para aprobación futura.
