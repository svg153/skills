# Inventario multi-tool (read-only)

Detalle para ejecutar la **Fase 0e** y la **Fase 0e-ALT** de `SKILL.md`. Todo lo de este documento es lectura: no crea, poda ni borra nada. `~` = `%USERPROFILE%`; `%LOCALAPPDATA%`/`%APPDATA%` se resuelven con `[Environment]::GetFolderPath(...)`.

## 1. Raíces por tool

| Tool | Worktrees / clones | Sesiones / actividad | Ficheros candidatos (solo informe) |
|---|---|---|---|
| Copilot | `~\.copilot\copilot-worktrees\<proyecto>\<slug>`, `~\.copilot\worktrees\<slug>` | `~\.copilot\session-state\<id>\workspace.yaml` + `events.jsonl` | `~\.copilot\session-state`, `chats`, `attachments`, `media-cache`, `logs` |
| Codex | `~\.codex\worktrees\<slug>` (puede haber subrutas `<slug>\<subdir>`) | `~\.codex\sessions\AAAA\MM\DD\rollout-*.jsonl`; `~\.codex\archived_sessions\*.jsonl.zst` | `~\.codex\thread_history_*.sqlite`, `state_*.sqlite`, `logs_*.sqlite`, `cache`, `.tmp`, `generated_images`, `attachments`, `sessions`, `archived_sessions` |
| Orca dev | `~\orca\workspaces\<proyecto>\<workspace>` (worktrees); `~\orca\projects\<repo>` (clones activos) | `~\.orca\threads\`, `%APPDATA%\orca\agent-session-runtimes`, `chat-scratch`, `terminal-history`, `logs` | `%APPDATA%\orca\Cache`, `Code Cache`, `GPUCache`, `ShaderCache`, `orcad-artifacts`; `%LOCALAPPDATA%\Orca` |
| Pi | No tiene raíz propia de worktrees: usa el cwd donde corre (Orca, Copilot, Open Design) | `~\.pi\agent\sessions\<cwd-codificado>\*.jsonl` | `~\.pi\agent\npm`, `sessions`, `*.jsonl` de admisión |
| Hermes | No tiene raíz propia de worktrees: trabaja sobre repos/workspaces existentes | `%LOCALAPPDATA%\hermes\sessions`, `orca-sessions`, `profiles\<perfil>\sessions`, `logs`; estado `~\.local\state\hermes` | `%LOCALAPPDATA%\hermes\cache`, `image_cache`, `audio_cache`, `backups`, `logs`, `installs`, `tools`, `hermes-agent` (código: no borrar) |
| Claude | `~\.claude\projects` / `~\.claude\sessions` si existen | `~\.claude\projects\<cwd>\*.jsonl`, `~\.claude\sessions` | `~\.claude\backups`, `ide` |
| Docker / WSL | Contenedores, imágenes, volúmenes, build cache (no son worktrees git) | `docker ps -a`, `docker system df -v`, `docker volume ls` | VHDX: `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx`, `%LOCALAPPDATA%\Docker\wsl\main\ext4.vhdx`, `%LOCALAPPDATA%\wsl\{GUID}\ext4.vhdx` |
| Otras | `~\.<tool>`, `%LOCALAPPDATA%\<tool>`, `%APPDATA%\<tool>` (OpenCode, VS Code, Windsurf, LM Studio, …) | `*.jsonl`/`*.json` con `cwd`, `workspace` o `project` | Solo mapa; borrar solo con allowlist explícita |

## 2. Formatos de sesión (para extraer fecha y cwd)

- **Copilot**: `workspace.yaml` con `cwd`, `git_root`, `created_at`, `updated_at` (ISO-8601). `events.jsonl` con una línea JSON por evento; usar `timestamp` de la primera y de la última línea, y el mtime como respaldo.
- **Codex**: `rollout-*.jsonl`. Primera línea `{"type":"session_meta","timestamp":"...","payload":{"cwd":"...","runtime_workspace_roots":["..."]}}`. Los eventos siguientes traen `timestamp`. Los archivados son `rollout-*.jsonl.zst` (comprimidos: si no hay descompresor, usar mtime y marcar la evidencia como parcial).
- **Pi**: primera línea `{"type":"session","version":3,"id":"...","timestamp":"...","cwd":"C:\\..."}`. La carpeta `sessions\<cwd-codificado>` codifica el cwd: `--C--Users-...--` (se puede usar como pista, pero la fuente fiable es `cwd` de la primera línea).
- **Hermes**: revisar `sessions`, `orca-sessions`, `profiles\<perfil>\sessions` y `logs`; si no hay ficheros de sesión legibles, usar mtime y marcar como no concluyente (fail-closed).
- **Orca**: `~\.orca\threads\...` y `%APPDATA%\orca\agent-session-runtimes`, `chat-scratch`, `terminal-history`, `logs`; cruzar por cwd/workspace si el JSON lo expone.
- **Claude**: `~\.claude\projects\<cwd>\*.jsonl` (si existe) con `timestamp` en eventos; `~\.claude\sessions`.

## 3. Descubrir worktrees y asociarlos a su repo padre

```powershell
# .git FICHERO = worktree → "gitdir: <padre>/.git/worktrees/<nombre>"
# .git DIRECTORIO = clon normal
Get-Content (Join-Path $dir '.git') -EA SilentlyContinue

# Enumerar SOLO worktrees registrados de un padre (no por nombre de carpeta)
git -C <padre> worktree list --porcelain

# Padre real de cualquier ruta (workspace de Orca, worktree de Codex, etc.)
git -C <ruta> rev-parse --path-format=absolute --git-common-dir

# Ramas remotas que contienen el HEAD (local; para a no confiar en refs caducadas)
git -C <ruta> branch -r --contains HEAD
git -C <padre> ls-remote --heads <remote> <branch>
git -C <padre> merge-base --is-ancestor <HEAD> <sha-del-remoto>
```

- Los workspaces pueden colgar de padres fuera de la carpeta de la tool: un workspace en `~\orca\workspaces\<proyecto>\<workspace>` puede ser worktree de un repo activo en `~`. Por eso se resuelve con `--git-common-dir`, no por convención de nombres.
- Los contenedores de primer nivel (`~\.copilot\copilot-worktrees\<proyecto>`, `~\.copilot\repos\<repo>`, `~\orca\projects\<repo>`, `~\orca\workspaces\<proyecto>`) nunca son worktrees ni huérfanos: no enumerarlos como candidatos.
- Para cada worktree: última fecha de fichero = max mtime recorriendo el árbol **sin seguir** junctions/symlinks ni saltos; si aparece un error de lectura, `inuse.*` o un enlace → SKIP (condición e).

## 4. Sondas read-only de ficheros de tools

```powershell
# Docker: imágenes, contenedores, volúmenes y build cache (no modifica nada)
docker ps -a --format '{{.Names}}|{{.Status}}|{{.Image}}'
docker system df -v
docker volume ls

# VHDX grandes (solo medir; nunca borrar)
Get-ChildItem -LiteralPath "$env:LOCALAPPDATA\Docker", "$env:LOCALAPPDATA\wsl" -Filter '*.vhdx' -File -Recurse -Depth 4 -Force -EA SilentlyContinue |
  Select-Object FullName, @{n='GB';e={[math]::Round($_.Length/1GB,2)}}

# Tamaños de estado de Codex / Pi / Hermes / Orca
foreach ($p in @("$env:USERPROFILE\.codex", "$env:USERPROFILE\.pi\agent", "$env:LOCALAPPDATA\hermes", "$env:APPDATA\orca")) {
  if (Test-Path -LiteralPath $p) {
    $bytes = (Get-ChildItem -LiteralPath $p -Recurse -File -Force -EA SilentlyContinue | Measure-Object Length -Sum).Sum
    '{0,-70} {1,10:N1} MB' -f $p, ($bytes/1MB)
  }
}
```

- `docker ps -a` y `docker system df -v` son solo lectura; sirven para reportar imágenes, contenedores parados, volúmenes y build cache. No ejecutar `prune`, `rm`, `volume rm` ni `wsl --shutdown` sin aprobación explícita por fase.
- En `%LOCALAPPDATA%\hermes` el código instalado (`hermes-agent`, `tools`, `installs`) no es caché: no borrar. Los candidatos de análisis son `cache`, `image_cache`, `audio_cache`, `backups`, `logs`, `sessions`.
- En `~\orca\projects` están los clones de trabajo de Orca: no son worktrees y no se borran; solo se informan si crecen.

## 5. Guard de actividad (Fase 0e-ALT, condición d)

Para cada worktree candidato, calcular `max` de:

1. `git show -s --format=%cI HEAD` (último commit).
2. mtime máximo de cualquier fichero del worktree (recorrido completo sin enlaces).
3. última sesión/chat asociada, coincidiendo por `cwd`/`git_root`/`runtime_workspace_roots` con la ruta del worktree (o subruta) en **todas** las fuentes de §1: Copilot, Codex (`sessions` + `archived_sessions`), Pi, Hermes, Orca, Claude.

Si el máximo cae dentro de los últimos 7 días → SKIP. Si una fuente no se pudo leer o hay un lock → SKIP (no asumir inactividad). Si no hay coincidencia en ninguna fuente, decirlo en el informe ("sin chat asociado") en vez de inventar una fecha.

## 6. Salida mínima del inventario

Tabla por worktree:

`tool | ruta | padre | HEAD (rama/commit) | una rama remota contiene HEAD (sí/no) | unpushed | dirty | último commit | último fichero | último chat (fuente + fecha) | veredicto | motivo`

Y secciones separadas para: Docker (tabla `system df -v` + VHDX), ficheros candidatos de tools (tamaño/ruta), y **Pendientes que requieren decisión del usuario** (unpushed, dirty, sesiones activas, remotas no confirmadas, bloqueos).
