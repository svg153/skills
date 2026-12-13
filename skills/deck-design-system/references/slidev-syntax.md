# Slidev syntax cheat-sheet (curated)

> Adaptado de [yoanbernabeu/slidev-skills](https://github.com/yoanbernabeu/slidev-skills) (MIT, © 2025 Yoan Bernabeu).
> Solo incluye lo no-obvio; complementa `gotchas.md` (Slidev v51).

## Magic Move — animar transformaciones de código

Sintaxis: 5 backticks envolventes + bloque `md magic-move`. Cada bloque de código interno es un paso animado por click; Slidev difiere tokens vía Shiki.

`````markdown
````md magic-move
```js
function add(a, b) { return a + b }
```
```ts
const add = (a: number, b: number): number => a + b
```
````
`````

Opciones en el bloque contenedor:

- `{at: N}` — el paso empieza en el click N.
- `{lines: true|false}` — resalta líneas (por defecto true).
- Highlights dentro de cada paso: ````js {*|1|2}` `` (`*` = todas, números = líneas).

Casos de uso fuertes en charlas técnicas: evolución de un refactor, class → function component, antes/después de una API.

## Clicks / fragmentos (v-click)

- `<v-click>` o `<div v-click>` — aparece en el click siguiente.
- Posiciones explícitas: `v-click="3"`; relativas: `v-click="'+1'"`, `v-click="'+2'"` (relativo al anterior).
- `<v-after>` y `v-click="'+0'"` — mismo click que el anterior.
- Listas: `<v-clicks>` anima cada item; `<v-clicks depth="2">` (anidamiento); `<v-clicks every="2">` (2 por click).
- Ocultar: `<v-click-hide>` invierte el comportamiento.
- El contador de clicks se declara en frontmatter de la slide: `click: 3` (nº máximo de clicks).

## Export (v0.50+: browser exporter)

- Browser: `http://localhost:3030/export` (panel Export en la navbar) — recomendado.
- CLI: `npm install -D playwright-chromium` + `npx slidev export`.
- Formatos: `--format pdf|pptx|png|md`; PPTX exporta slides como imágenes e incluye notas del presentador.
- Flags útiles:
  - `--with-clicks` — cada paso de animación es una página (ideal para handouts).
  - `--range 1,4-5,8` — slides concretas.
  - `--scale 2` — PDF de mayor resolución.
  - `--timeout 60000` / `--wait 10000` / `--wait-until networkidle` — slides con animaciones pesadas.
  - `--omit-background` — PNG transparente.
  - `--with-toc` — outline del PDF con títulos.
  - `--dark` — modo oscuro.
- Frontmatter: `exportFilename: mi-deck`, `download: true` (botón de descarga), `download: '<url>'` (link a PDF pre-generado).

## Notas de integración

- Deployment a GitHub Pages con `--base /<repo>/` ya está cubierto en `references/pipeline.md` (fase 9); no duplicar.
- Mermaid/PlantUML/LaTeX y layouts básicos son sintaxis estándar; omitidos a propósito.