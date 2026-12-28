---
name: disk-cleanup-forensics
description: "Trigger: análisis de disco, liberar espacio, disco lleno, disk full, cleanup, dónde se fue el espacio, qué ha borrado, reclaim. Metodología forense read-only para encontrar dónde crece el disco (Windows + WSL + Docker + VHDX + VSS + worktrees y ficheros de Copilot, Codex, Orca, Pi, Hermes, Claude) y proponer limpieza segura sin borrar nada hasta aprobación explícita. Basada en investigación real de una máquina dev con C: al 99%."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.3"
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

**Antes de limpiar: inventario de unidades y colocación de cargas.** A veces la mejor "limpieza" es no meter la carga nueva en la unidad llena:

```powershell
Get-PSDrive -PSProvider FileSystem | Format-Table Name,Used,Free
Get-Volume | Format-Table DriveLetter,FileSystemLabel,FileSystem,DriveType,HealthStatus,SizeRemaining,Size
```

- Unidad de sistema con **<5% libre = crítico**: los pulls de Docker fallan, WSL mete presión de memoria y Windows se vuelve inestable. Tratarlo como gate previo a desplegar cualquier carga contenedor nueva.
- Si otro disco **fijo NTFS healthy** tiene sitio, colocar ahí las cargas nuevas grandes (bibliotecas de medios, raíces de descarga, datasets) vía bind mounts, en vez de rascar solo la unidad de sistema. Caso real: sistema ~1 TB al 97,7% usado vs disco de datos secundario de 500 GB con ~72% libre → la raíz del stack de medios nuevo se puso en el disco de datos.
- Los datos en bind mounts de una unidad Windows viven **fuera del VHDX** de Docker: colocarlos en el disco de datos evita que el VHDX crezca, pero NO encoge el VHDX existente (para eso, compactar — ORDER OF OPERATIONS).

## Fase 0b — Where disk ACTUALLY grows (top offenders, evidence-backed)

En orden de tamaño real encontrado (máquina dev real, C: 930 GB, noviembre 2026):

| # | Culprit | Tamaño típico | Cómo se verifica |
|---|---|---|---|
| 1 | **VHDX de WSL/Docker** (`%LocalAppData%\wsl\*\ext4.vhdx`, `%LocalAppData%\Docker\wsl\disk\docker_data.vhdx`) | 100-400 GB cada uno | Tamaño del fichero; el VHDX no encoge aunque borres dentro → recuperar = compactar (Optimize-VHD) tras `wsl --shutdown`, NO borrando ficheros |
| 2 | **Agent/CLI session-state y ficheros de tools** (`~\.copilot\session-state\<id>\`, Codex `*.sqlite`/`sessions`/`archived_sessions`, `~\.pi\agent\sessions`, `%LOCALAPPDATA%\hermes`, `~\.orca`/`%APPDATA%\orca`, `~\.claude`) | 1-20 GB por sesión larga | Drill-down de cada `<id>`/tool; `thread_history_*.sqlite` y `state_*.sqlite` de Codex, caches de Hermes, logs y artefactos de Orca crecen sin límite |
| 3 | **Agent worktrees + clones de sesiones** (`~\.copilot\repos\<repo>*`, `~\.copilot\copilot-worktrees`, `~\.copilot\worktrees`, `~\.codex\worktrees`, `~\orca\workspaces`, `~\orca\projects`) | +5-15 GB/mes si no se purgan (medido: ~15 GB en 100+ clones muertos de un `.copilot\repos` con 180 dirs) | Enumerar worktrees con `git worktree list --porcelain` y cruzar TODAS las tools de la **Fase 0e**; clasificar y purgar solo con **Fase 0e-ALT** |
| 4 | **pagefile.sys** | ≈ tamaño de la RAM (60-64 GB) | Windows lo auto-agranda con presión de memoria (WSL). Fix: tamaño manual 8-16 GB + reboot |
| 5 | **VSS / restore points** (System Volume Information) | 10-30 GB, invisible a du | SOLO con admin: `vssadmin list shadowstorage /for=C:` |
| 6 | **Docker build cache y datos Docker** | 20-40 GB de build cache; además imágenes, contenedores y volúmenes en el VHDX | `docker system df -v` (read-only; desglose reclaimable en Fase 0d); VHDX en `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx`; el prune no sube el libre de Windows hasta compactar el VHDX; nunca borrar volúmenes sin revisar la lista |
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

**Docker Desktop: reclaimable por categoría (engine compartido).** La columna RECLAIMABLE de `docker system df` es el mapa. En engines compartidos por muchos proyectos (contenedores dev + clusters kind + runners de CI self-hosted), las imágenes sin usar + el build cache suelen ser la mayor palanca SEGURA. Caso real: imágenes 81,7 GB (45 GB reclamables, 55%), build cache 42,8 GB (19,3 GB reclamables), volúmenes 29,6 GB (3,9 GB), contenedores 6,5 GB → ~64 GB recuperables sin tocar volúmenes.

```bash
# Sondas read-only
docker system df -v
docker image ls --filter dangling=true
docker ps -a          # cruzar contenedores EXITED con sus imágenes/volúmenes
docker volume ls
```

Ejecutar SOLO con aprobación explícita:
- `docker builder prune` (opcional `--filter until=24h` para conservar cache reciente).
- `docker image prune -a`: borra solo imágenes no referenciadas por NINGÚN contenedor (incluidos los exited); las imágenes de kind/runners referenciadas por contenedores existentes sobreviven, pero revisar la lista antes.
- 🔴 `docker volume prune` borra también volúmenes de contenedores EXITED → bases de datos y datos de proyectos dev parados. NUNCA sin cruzar `docker ps -a` + `docker volume ls` y aprobación elemento a elemento. `docker system prune -a --volumes` prohibido sin allowlist explícita.

**Interacción crítica con el VHDX**: el prune de Docker libera espacio DENTRO del VHDX; el libre de Windows puede NO crecer hasta compactar el VHDX (`Optimize-VHD` tras `wsl --shutdown` avisado, o modo sparse — ORDER OF OPERATIONS). Cadena correcta: prune (aprobado) → re-medir `docker system df` → compactar VHDX (aprobado, paso aparte, avisando de que mata sesiones) → `Get-Volume` Δ. Ver el libre de Windows sin cambios justo tras el prune es ESPERADO, no un prune fallido.

## Fase 0e — Inventario multi-tool de worktrees, clones y estado de agentes (read-only)

Inspeccionar TODAS las tools instaladas, no solo `.copilot`. Raíces por defecto (`~` = `%USERPROFILE%`; formatos y sondas en `references/multi-tool-inventory.md`):

| Tool | Worktrees / clones | Sesiones / actividad (fuente de fecha) | Ficheros candidatos (solo informar) |
|---|---|---|---|
| Copilot | `~\.copilot\copilot-worktrees\<proyecto>\<slug>`, `~\.copilot\worktrees\<slug>`, `~\.copilot\repos\<repo>` (repos/clones activos) | `~\.copilot\session-state\<id>\workspace.yaml` (`cwd`, `git_root`, `updated_at`) + `events.jsonl` (`timestamp`) | `session-state`, `chats`, `attachments`, `media-cache`, `logs` |
| Codex | `~\.codex\worktrees\<slug>` (puede incluir subrutas `<slug>\<subdir>`) | `~\.codex\sessions\AAAA\MM\DD\rollout-*.jsonl` (1ª línea `session_meta`: `payload.cwd`, `payload.runtime_workspace_roots`; `timestamp` por evento) y `~\.codex\archived_sessions\*.jsonl.zst` | `~\.codex\thread_history_*.sqlite`, `state_*.sqlite`, `logs_*.sqlite`, `cache`, `.tmp`, `generated_images`, `attachments`, `sessions`, `archived_sessions` |
| Orca dev | `~\orca\workspaces\<proyecto>\<workspace>` (worktrees); `~\orca\projects\<repo>` (clones de trabajo, NO borrar) | `~\.orca\threads\`, `%APPDATA%\orca` (`agent-session-runtimes`, `chat-scratch`, `terminal-history`, `logs`) | caches Electron de `%APPDATA%\orca` (`Cache`, `Code Cache`, `GPUCache`, `ShaderCache`), `orcad-artifacts`, `%LOCALAPPDATA%\Orca` |
| Pi | Sin worktrees propios: corre en el cwd de Orca/Copilot/Open Design | `~\.pi\agent\sessions\<cwd-codificado>\*.jsonl` (1ª línea `type:"session"` con `cwd` y `timestamp`; la carpeta codifica el cwd) | `~\.pi\agent\npm`, `sessions`, `*.jsonl` de admisión |
| Hermes | Sin worktrees propios: opera sobre repos/workspaces existentes (`~\.orca\bots\hermes`, etc.) | `%LOCALAPPDATA%\hermes\sessions`, `orca-sessions`, `profiles\<perfil>\sessions`, `logs`; estado `~\.local\state\hermes` | `%LOCALAPPDATA%\hermes\cache`, `image_cache`, `audio_cache`, `backups`, `logs`, `installs`, `tools`, `hermes-agent` (código instalado: no borrar) |
| Claude | `~\.claude\projects` (si existe) | `~\.claude\projects\<cwd>\*.jsonl`, `~\.claude\sessions` | `~\.claude\backups`, `ide` |
| Docker / WSL | No son worktrees git: contenedores, imágenes, volúmenes, build cache | `docker ps -a`, `docker system df -v`, `docker volume ls`; VHDX `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx`, `%LOCALAPPDATA%\Docker\wsl\main\ext4.vhdx`, `%LOCALAPPDATA%\wsl\{GUID}\ext4.vhdx` | Solo reportar / compactar con aprobación; `wsl --shutdown` solo avisado |
| Otras (OpenCode, VS Code, Windsurf, LM Studio...) | Probar `~\.<tool>`, `%LOCALAPPDATA%\<tool>`, `%APPDATA%\<tool>` | `*.jsonl` / `*.json` con `cwd`, `workspace` o `project` | Solo incluir en el mapa; borrar solo con allowlist explícita |

Reglas de descubrimiento:
- **Worktrees siempre por Git**: enumerar con `git worktree list --porcelain` desde cada repo padre; nunca deducir por nombre de carpeta. Padres a recorrer: cada `~\.copilot\repos\*` con `.git`, los `main_repo_path` registrados en `~\.copilot\data.db`, el resto de repos activos del perfil y cualquier padre resuelto desde worktrees de Codex/Orca/Pi/Hermes. Resolver el padre real con `git -C <ruta> rev-parse --path-format=absolute --git-common-dir` (un workspace de Orca puede colgar de un repo fuera de `~\orca`, p. ej. un repo activo en `~`).
- **Cruzar actividad con TODAS las fuentes**: emparejar cada worktree por `cwd`/`git_root`/`runtime_workspace_roots` en Copilot, Codex, Pi, Hermes, Orca y Claude; usar el `timestamp` embebido y el mtime. Si una fuente falla o no se puede leer → evidencia incompleta (fail-closed).
- **Contenedores de primer nivel = protegidos**: `~\.copilot\copilot-worktrees\<proyecto>`, `~\.copilot\repos\<repo>`, `~\orca\projects\<repo>`, `~\orca\workspaces\<proyecto>` NO son worktrees ni huérfanos; JAMÁS tratarlos como borrables.
- **Ficheros de tools**: incluirlos en el mapa/Δ (Codex sqlite, Pi sessions, Hermes caches, Orca caches/artifacts, Docker `system df -v`/VHDX); borrarlos exige allowlist explícita aparte, nunca en la misma pasada que `worktree remove`.

## Fase 0e-ALT — Automatización de worktrees: DRY-RUN vs EXECUTE

| Modo | Cuándo | Qué se permite |
|---|---|---|
| **DRY-RUN** (por defecto; p. ej. análisis diario) | Siempre que no haya pedido explícito de borrado | Solo lectura y medición: `git worktree list --porcelain`, `git status/log/ls-remote`, `Get-Item`/mtime, `Get-Volume`, recorrido de sesiones. Prohibido `git worktree remove`, `git worktree prune`, `Remove-Item` y cualquier `cache clean/prune`. Veredicto DELETE/KEEP/SKIP + estimación de reclaimable. |
| **EXECUTE** | Solo con pedido explícito de borrado real | Lo anterior + `git -C <padre> worktree remove --force <ruta>` de los elegibles a–e → `git worktree prune` por padre → `Get-Volume` antes/después y Δ. |

Aplica a worktrees registrados de cualquier tool (Copilot, Codex, Orca, Pi, Hermes, Claude). Única acción de borrado permitida en EXECUTE: `git -C <padre> worktree remove --force <ruta>`. No tocar clones, sesiones ni ficheros de estado de agentes.

Un worktree solo es elegible si cumple TODAS las condiciones a–e:
- a. **HEAD en rama remota**: confirmar contra el remoto con `git ls-remote --heads <remote>` y `git merge-base --is-ancestor <HEAD> <sha>`; una ref `origin/*` local no basta. Si no se confirma → SKIP.
- b. **Cero commits sin push**: `git rev-list --count HEAD --not --remotes` = 0.
- c. **Working tree limpio**: `git status --porcelain --untracked-files=all` vacío.
- d. **Guard de actividad multi-tool**: fecha más reciente entre último commit, último fichero (mtime) y sesión/chat asociada en Copilot (`workspace.yaml` + `events.jsonl`), Codex (`sessions` + `archived_sessions`), Pi (`~\.pi\agent\sessions`), Hermes (`%LOCALAPPDATA%\hermes\sessions` + `orca-sessions` + `profiles\*\sessions`), Orca (`~\.orca\threads` + `%APPDATA%\orca`), Claude (`~\.claude\projects`). Cualquier fuente <7 días → SKIP; lectura incompleta → SKIP. Sesión viva/existente en la app → SKIP.
- e. **Directorio accesible**: existe, se recorre completo sin errores, sin junctions/symlinks internos ni locks `inuse.*`; si no → SKIP.

Procedimiento: inventariar (Fase 0e) → revalidar justo antes de cada borrado (HEAD, unpushed, status, `ls-remote`, actividad/mtime) → `git worktree remove --force` solo de los que sigan cumpliendo a–e → `git worktree prune` al final de cada repo padre → `Get-Volume` antes/después por fase y Δ. Informe: tabla por worktree (tool, veredicto, motivo git, último commit, último fichero, último chat con fuente y fecha), espacio por categoría y **Pendientes que requieren decisión del usuario** (unpushed, dirty, sesiones activas, remotas no confirmadas).

## Fase 0e-legacy — Purga de clones standalone y huérfanos (solo con aprobación)

Los clones de sesiones y worktrees se acumulan sin purga (decenas de dirs, 10-15 GB). Clasificación read-only antes de tocar nada:

```powershell
# 1) Tipo de dir: worktree (.git es FICHERO que apunta al padre) vs clone standalone (.git dir) vs huérfano (sin .git)
Get-Content "$dir\.git" -EA SilentlyContinue   # fichero → "gitdir: <ruta-padre>/.git/worktrees/<nombre>"

# 2) ¿Mezclado? El head del worktree/clone contenido en origin/main = trabajo ya en remoto, SEGURO de borrar
git -C <repo-padre> branch -r --contains <head>   # si incluye origin/main → mezclado
git -C <clone> log --branches --not --remotes --oneline   # unpushed>0 y head NO en remotas → NUNCA borrar sin confirmar

# 3) Cruzar contra sesiones vivas de todas las tools (Fase 0e) y repos configurados: EXCLUIR ambos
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

## ORDER OF OPERATIONS para limpieza futura (solo con aprobación explícita por fase)

0. **Colocación de cargas** (Fase 0a): si hay disco de datos sano con sitio, mover ahí las cargas nuevas grandes antes de rascar la unidad de sistema — a menudo es más barato que limpiar.
1. Limpieza interna (caches, node_modules, session-state muertos, docker prune con lista revisada antes)
2. `wsl --shutdown` + cerrar Docker Desktop
3. Compactar VHDX: `Optimize-VHD -Path <vhdx> -Mode Full` (consola admin) o `wsl --manage <distro> --set-sparse true`
4. Pagefile manual 8-16 GB + reboot (hasta -47 GB si estaba en tamaño RAM)
5. Verificación: `Get-Volume` por fase, registrar Δ en el informe

Ojo: el paso 1 (docker prune) solo da espacio visible en Windows tras el paso 3 (compactar VHDX). Medir el libre de Windows entre 1 y 3 y no ver cambios es esperado (Fase 0d).

## Ejecución de limpieza en Windows — quirks de cachés (aprendido en limpieza real, ~30 GB)

- **Re-medir SIEMPRE antes de borrar**: lo medido días antes puede haber crecido (Temp: 7,1 → 13,45 GB en una semana).
- `%LOCALAPPDATA%\Temp`: borrar el CONTENIDO con `Remove-Item -EA SilentlyContinue` y saltar bloqueados; nunca el dir raíz.
- **`uv cache clean` se cuelga** esperando procesos `uv` activos → usar `uv cache clean --force`; si aún falla (ficheros de `archive-v0` bloqueados por un proceso vivo, p.ej. un servidor MCP), completar con `Remove-Item` saltando bloqueados.
- `npm cache clean --force` y `pnpm store prune` pueden dejar restos → verificar tamaño tras el comando y completar con `Remove-Item`.
- Caches con locks de procesos vivos (MCP servers, language servers): ~1-3 GB quedan bloqueados; identificar el proceso (`Get-Process`) y cerrarlo desde la app dueña, NO forzar.
- Tras cada fase: `Get-Volume` para registrar el Δ real (caso real: 3,5 → 12,7 → 20,5 → 23,9 GB por fases).
- El disco liberado NO arregla la presión de **memoria/commit** (pagefile se agranda con Chrome/sesiones): informar aparte de Chrome (~40 GB commit) y pagefile manual 8-16 GB + reboot.

## NO TOCAR (salvaguardas)

- `.copilot\repos\<repo>` raíz (copias de trabajo activas de la app), `~\orca\projects\<repo>`, `Packages`, drafts de editores de vídeo, `ms-playwright-mcp`, `System Volume Information` directamente.
- VHDX de WSL/Docker (`%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx`, `main\ext4.vhdx`, `%LOCALAPPDATA%\wsl\*\ext4.vhdx`): nunca borrar; compactar solo con aprobación y sin `wsl --shutdown` sin avisar. `pagefile.sys` fuera del borrado automático.
- `docker volume prune` solo con la lista revisada antes (los volúmenes contienen datos, **incluidos los de contenedores EXITED**: bases de datos de proyectos dev parados); tampoco `docker system prune` sin allowlist. Imágenes, contenedores y redes de Docker son datos del usuario salvo confirmación explícita.
- Ficheros de estado/sesión de otras tools (`~\.codex\*.sqlite`, `~\.pi\agent\sessions`, `%LOCALAPPDATA%\hermes`, `~\.orca`, `%APPDATA%\orca`, `~\.claude`, `~\.copilot\session-state`) NO se borran en EXECUTE de worktrees: solo se leen como evidencia y se informan como candidatos si el usuario lo pide.
- Toda carpeta con locks `inuse.*` activos → la sesión dueña está viva; cerrarla primero desde la app.
- Skills de este repo: el catálogo público no debe incluir rutas de usuario reales ni datos personales; usar `~`/`%LOCALAPPDATA%` en el texto.

## Entrega

Informe con: mapa completo que cuadre ±2% + tabla Δ vs medición previa + lista priorizada de candidatos (GB, riesgo, comando de regeneración) + qué quedó aparcado para aprobación futura. En modo EXECUTE de worktrees, añadir tabla por worktree con tool, veredicto, motivo git (y remoto confirmado), último commit, último fichero, último chat con fuente y fecha, y problemas bloqueados/permisos. Incluir siempre `Fase 0e` multi-tool (Copilot, Codex, Orca, Pi, Hermes, Claude, Docker/WSL) y no limitarse a `.copilot`.
