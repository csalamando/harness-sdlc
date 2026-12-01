# Changelog

Todas las novedades relevantes del arnés se documentan aquí. Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

**Regla de versionado del arnés:**
- **MAJOR** (x.0.0): cambios incompatibles en gates, recibos o formato de spec (rompen pipelines existentes).
- **MINOR** (2.x.0): skills nuevas, gates nuevos, features retrocompatibles.
- **PATCH** (2.1.x): correcciones en scripts, plantillas o documentación.

## [2.39.0] - 2026-12-01

**Vista "diseño vs observado" en el portal (revisión arquitectónica verificable).** `diagram_drift.py` compara el IR de diseño aprobado (D3) con el IR observado importado por `k8s_import.py` y emite una página del portal que responde la pregunta de revisión: *¿el despliegue real sigue reflejando el diseño aprobado?*

### Added
- **`diagram_drift.py emit|check|gate`** (sdlc-diagrams):
  - `emit`: página `paginas/diff-despliegue.html` — chips de resumen (conformes / a revisar / observados no aprobados), tabla de hallazgos con badge por clase y ambos diagramas interactivos lado a lado. Registrada en el portal; determinista y anti-drift con `check`.
  - Semántica de revisión: **VERDE** conforme · **ÁMBAR** en diseño sin desplegar o distinto (`tipo`/`ubicacion`) · **ROJO** observado no aprobado en diseño.
  - Emparejamiento por **título normalizado** (los ids difieren entre diseño y observado por construcción); recursos homónimos (Deployment+Service+Ingress con el mismo nombre) se emparejan por kind y los sobrantes quedan como hallazgos — nada desaparece de la comparación. Las aristas incluyen la etiqueta en la clave para no colapsar relaciones entre homónimos.
  - `gate`: exit 1 si hay elementos observados no aprobados — deriva desplegada sin pasar por el diseño (usable como gate informativo en CI).
  - Solo lectura sobre los dos IR fuente: la página es vista derivada sin recibo; la deriva se resuelve actualizando el diseño (nuevo recibo) o corrigiendo el despliegue.

### Self-test
- **8 checks nuevos** (sección 9c6): emparejamiento por título con homónimos, aristas rojas sin diseño, resumen por clase, página con chips/hallazgos/iframes, check OK y DRIFT por edición manual, gate rojo=1 y conforme=0. Suite: **409 checks OK** (408 sin kubediagrams/Graphviz: el import real se sustituye por la degradación).

## [2.38.0] - 2026-12-01

**KubeDiagrams como adaptador de entrada K8s→IR (Fase 4, propuesta 02).** `k8s_import.py` convierte manifiestos/kustomize/Helm — offline primero, ADR-005 regla 6 — en un IR `deployment` **observado**: recursos → nodos con iconos `k8s.*` canónicos, namespaces/aplicaciones → hulls anidados, relaciones → aristas etiquetadas. El IR sale separado del IR de diseño, marcado con su procedencia, y el diff diseño-vs-observado se vuelve insumo verificable de revisión arquitectónica.

### Added
- **`k8s_import.py import|transform`** (sdlc-diagrams):
  - `import --fuente FILE|DIR`: corre `kube-diagrams -f dot_json` sobre manifiestos/kustomize/Helm y transforma el grafo a IR gobernado. Exige `kubediagrams==0.9.0` + Graphviz; sin dependencias → exit 2 DEGRADADO con instrucciones (incluida la adaptación Windows: KubeDiagrams 0.9.0 instala su config en `bin/` pero la busca junto al script).
  - `transform --dot-json FILE`: stdlib puro sobre un `.dot_json` ya generado (CI sin la herramienta).
  - Traducción: clusters `Namespace:`/`Application:` → hulls `grupos` con `anidados`; recursos → nodos con `icono` canónico (mapa kind→`k8s.*` verificado por introspección), `tipo` semántico IR y `ubicacion` = namespace; aristas con etiqueta derivada (xlabel DOT o clave hoja del spec path, determinista). El IR resultante pasa `validate_ir` como `deployment` gobernado.
  - **Sello de observado**: `origen: {naturaleza: observado, herramienta, fuente exacta, generado}` — nunca sobrescribe el IR de diseño.
  - **Contrato pineado**: fixture dorado `tests/fixtures/k8s-app.dot_json` (generado con KubeDiagrams 0.9.0 real, `image` elidido por tamaño) + IR dorado; la suite falla ruidosamente si el esquema cambia al actualizar.
- **`harness_doctor.py`**: `pinned_deps_status()` reporta también `kubediagrams` (versión vs pin 0.9.0) — informativo, nunca bloquea.
- **`kubediagrams==0.9.0`** declarado en `harness-optional-deps` de `sdlc-diagrams` (manifiesto regenerado).

### Self-test
- **7 checks nuevos** (sección 9c5): fixture dorado dot_json→IR idéntico, hulls anidados + iconos canónicos + ubicaciones, IR dorado pasa `validate_ir`, aristas siempre etiquetadas, dot_json fuera de contrato = exit 1 claro, import real condicional (IR idéntico al dorado + sello observado + diseño intacto) y degradación exit 2 sin dependencias. Suite: **400 checks OK** (con kubediagrams+Graphviz presentes; 399 sin el import real).

### Documentación
- **`sdlc-diagrams`**: `k8s_import.py` documentado con la adaptación Windows; Fase 4 marcada como implementada.
- **Propuesta 02**: versión 1.4 — las 4 fases offline completadas; clúster vivo queda como fase posterior opt-in con sanitización.

## [2.37.0] - 2026-11-30

**Playground IR en el portal del arnés (Fase 3, propuesta 02).** `diagram_playground.py` emite una página del portal donde el `diagram_ir.py` **real** corre en Pyodide (Python 3.14 WASM): validación y render en vivo del IR editado, paleta buscable de los iconos cacheados del proyecto, export SVG/PNG client-side con Graphviz WASM y enlaces compartibles sin backend — complemento del portal, sin ceder gobierno: los exports llevan marca "BORRADOR — sin recibo" y la vista gobernada sigue derivándose del IR con su cadena de auditoría.

### Added
- **`diagram_playground.py emit|vendor|check`** (sdlc-diagrams):
  - `emit`: genera `spec/portal/paginas/playground.html` determinista (mismo harness + mismos iconos ⇒ mismo HTML) y la registra en el portal (`playground`, categoría Arquitectura). La página embebe el **source real** de `diagram_ir.py`/`diagram_export.py` (derivación en emit, nunca copia a mano) y los iconos de `spec/diagrams/icons/` como base64 (paleta + render con iconos).
  - `vendor`: descarga los runtimes pineados a `spec/portal/vendor/` — Pyodide v314.0.8 (6 archivos, ~14 MB) y `@hpcc-js/wasm-graphviz` 1.29.2 — con lock SHA-256 por asset (mismo patrón que `diagram_icons.py`: dependencia interna vendorizada, ADR-006). Idempotente: re-corre sin descargar lo vigente.
  - `check`: anti-drift doble — página regenerada == página en disco; hashes del vendor contra su lock. Vendor ausente = OK (capacidad opcional); byte alterado = exit 1 DRIFT.
- **`diagram_export.py dotcodegen`**: deriva DOT stdlib determinista desde el IR (hulls/`anidados` como `subgraph cluster` anidados con su color, aristas etiquetadas) — base del export WASM del playground y útil para inspección/difusión con Graphviz nativo.
- **Página playground**: editor JSON con validación en vivo (errores de `validate_ir` + `icon_errors`), render en iframe con el mismo HTML gobernado, paleta de iconos con filtro (click = copiar ID canónico), `#ir=` base64url para compartir sin backend, export SVG/PNG con marca de agua BORRADOR, y **degradación con aviso** en `file://` o sin vendor (el portal sigue file://-first; solo el playground exige `python -m http.server`).

### Fixed
- **`diagram_ir.py`**: fallback de `design_tokens` robusto fuera del árbol del arnés — en runtimes embebidos (FS virtual de Pyodide) la ruta relativa podía lanzar `IndexError` y romper el módulo; además el fallback embebido incorpora `diagram-ir-default` (color de grupos sin color), que faltaba y rompía el render sin tokens. `diagram_export.py` importa `subprocess` de forma perezosa (ausente en WASM).

### Self-test
- **13 checks nuevos** (sección 9c4): emit con source real embebido y runtime pineado, marca BORRADOR/aviso file:///registro, check OK tras emit, DRIFT por página editada a mano, iconos embebidos base64, bootstrap Pyodide validando/renderizando/derivando DOT con los módulos reales, vendor simulado con lock SHA-256, check íntegro y DRIFT por byte alterado, dotcodegen con hulls anidados y determinismo. Suite: **393 checks OK** (394 con Graphviz presente).

### Documentación
- **`sdlc-diagrams`**: `diagram_playground.py` y `dotcodegen` documentados; Fase 3 marcada como implementada; el plan continúa con Fase 4 (adaptador KubeDiagrams).
- **Propuesta 02**: Fase 3 ✅, versión 1.3.

## [2.36.0] - 2026-11-30

**Exports estáticos PNG/SVG/PDF derivados del IR vía Diagrams (Fase 2, propuesta 02).** `diagram_export.py` convierte el IR gobernado de D2/D3/D5 en un script Diagrams generado — nunca mantenido a mano — y lo ejecuta solo con las dependencias pineadas presentes (ADR-006). El IR sigue siendo la única fuente; los exports son vistas con anti-drift por hash.

### Added
- **`diagram_export.py codegen|export|check`** (sdlc-diagrams):
  - `codegen`: genera el script Diagrams derivado — nodos con `icono` canónico resueltos a clases por introspección (alias incluidos: `aws.compute.ec2`→`EC2`, `k8s.compute.deploy`→`Deploy`), nodos sin icono como `generic.blank.Blank`, hulls y `anidados` → `Cluster` anidados con su color, aristas → `Edge` etiquetadas. Determinista: mismo IR → mismo script.
  - `export`: ejecuta el script solo si `diagrams==0.25.1` **y** Graphviz (`dot`) están presentes; multi-formato en una corrida (`--formatos png,svg,pdf`); escribe lock `exports/index.json` con hash del IR y SHA-256 por archivo. Sin dependencias → exit 2 DEGRADADO con instrucciones, nunca traceback.
  - `check`: anti-drift stdlib puro — sin exports previos pasa (capacidad opcional); IR modificado sin re-exportar, archivo alterado o faltante → exit 1 DRIFT. No requiere Diagrams ni Graphviz.
  - Solo tipos `container` (D2), `deployment` (D3) e `integration` (D5); los demás conservan el HTML interactivo como vista gobernada.
- **Self-test**: 10 checks nuevos (codegen con hulls anidados y colores, determinismo, resolución de clase con resolver simulado, rechazo de tipos fuera de D2/D3/D5, check opcional/vigente/drift por PNG alterado/drift por IR tocado, degradación exit 2 sin dependencias; export real condicional cuando Graphviz+diagrams están presentes). Suite: **379 checks OK** (380 con Graphviz presente: se ejercita el export real con archivos y lock).

### Documentación
- **`sdlc-diagrams`**: `diagram_export.py` documentado; Fase 2 marcada como implementada; el plan continúa con Fase 3 (playground IR) y Fase 4 (adaptador KubeDiagrams).
- **Propuesta 02**: Fase 2 ✅.

## [2.35.0] - 2026-11-30

**Graphviz como dependencia interna pineada con doble runtime (ADR-006).** Fase 1 de la propuesta 02: Graphviz deja de ser condición evitada y pasa a ser dependencia gobernada con el patrón ya validado (`pin + doctor + degradación`). Habilita las fases siguientes (exports vía Diagrams, playground IR, adaptador KubeDiagrams) sin tocar el gobierno.

### Added
- **ADR-006**: Graphviz aceptado como dependencia interna pineada. Doble runtime: nativo (binario + `diagrams==0.25.1`) en CI/máquina del arquitecto para exports gobernados con anti-drift; WASM (Graphviz→WebAssembly, asset del portal, planificado Fase 3) para exports de conveniencia con marca "BORRADOR — sin recibo".
- **`harness_doctor.py` → `pinned_deps_status()`**: bloque informativo "Dependencias internas pineadas" que reporta `graphviz` (versión vía `dot -V`, o ausencia con instrucciones de instalación por SO) y `diagrams` (versión vs pin exigido). **Nunca bloquea**: no suma al conteo de fallos ni cambia el exit code — su ausencia degrada exports, no el gobierno.
- **`graphviz` declarado** en `harness-optional-deps` de `sdlc-diagrams` (manifiesto regenerado).

### Documentación
- **ADR-005** enmendado con nota: la regla 5 se precisa — Graphviz ya no se evita, se gobierna; la degradación stdlib para validar/renderizar HTML se conserva íntegra.
- **`sdlc-diagrams`**: nueva sección "Dependencias internas pineadas (ADR-006)"; el plan de incrementos se reordena según las fases de la propuesta 02 (exports D2/D3/D5 → playground IR → adaptador K8s).
- **Self-test**: 5 checks nuevos (doctor implementa el bloque pineado, lo reporta funcionalmente, `pinned_deps_status` cubre graphviz y diagrams, ausencia de `dot` = degradado con instrucciones, y el bloque nunca alimenta el conteo de fallos). Suite: **368 checks OK**.

## [2.34.0] - 2026-11-26

**Routing híbrido de diagramas PLT-01 e iconos autocontenidos.** ADR-005 asigna una fuente única a los ocho diagramas de arquitectura: IR gobernado para D1–D3 y D5–D8, Mermaid `sequenceDiagram` para D4. Python Diagrams aporta iconos sin reemplazar el IR; KubeDiagrams queda definido como futuro adaptador Kubernetes→IR.

### Added
- **`diagram_catalog.py` + `assets/catalogo-arquitectura.json`**: routing canónico D1–D8, consulta por diagrama y referencia Markdown derivada con `check` anti-drift.
- **IR `integration` (D5)** e **iconos opcionales en nodos flow** con IDs canónicos `provider.categoria.recurso`; validación de recursos, IDs duplicados y diff de cambios de icono.
- **`diagram_icons.py sync|check`**: caché local de solo los PNG referenciados, lock `icons/index.json` con Diagrams 0.25.1, ruta relativa y SHA-256, fusión de entradas entre IR y verificación sin el paquete instalado.
- **HTML con PNG incrustados como `data:`**: validar/renderizar con caché no requiere red, Graphviz ni Diagrams; los IR sin iconos conservan la ruta stdlib anterior.
- **Regresión**: routing, anti-drift, integración D5, iconos, fusión de caché, hashes, IDs inválidos/duplicados y limpieza de instrucciones retiradas.

### Documentación
- **ADR-005** y nota de enmienda en ADR-003; `sdlc-diagrams`, `sdlc-cloud-engineer`, guía de uso y README actualizados al routing vigente.
- **Alcance honesto**: el adaptador KubeDiagrams→IR y los exports PNG/SVG/PDF mediante Diagrams quedan planificados; no se anuncian como disponibles.

## [2.33.4] - 2026-09-13

**CODEOWNERS derivado, no copiado a mano.** La frontera dura en Git se genera desde las dos fuentes de verdad del gobierno de identidades (matriz de autoridad + roster) — la plantilla manual se desactualizaba en silencio (de hecho ya estaba vieja respecto a la matriz: cost-estimation, roles.md, tdd-waiver…).

### Added
- **`codeowners_gen.py`** (orquestador): deriva `.github/CODEOWNERS` — una línea por artefacto gobernado con los titulares reales del rol dueño (`spec/user-stories.md @ana`). Un rol sin persona en el roster no desaparece en silencio: la línea queda comentada como `# SIN TITULAR` y se reporta como warning (la frontera no aplica en GitHub para ese artefacto — visible). `--check` es el anti-drift para CI: tocar matriz o roster sin regenerar = exit 1.
- **`authority_check.load_roster()`**: parser del roster reutilizable (usuario → roles), ahora compartido por `roles_of_author` y el generador.

### Removed
- **`assets/CODEOWNERS-template`** (orquestador): reemplazada por el generador. La plantilla copiada a mano era exactamente el tipo de artefacto que el arnés prohíbe: narración sin verificación.

### Documentación
- **`sdlc-orchestrator`**: la frontera dura en Git ahora es el CODEOWNERS derivado + branch protection; `codeowners_gen.py` documentado en la sección de scripts.
- **`sdlc-devops-engineer`**: Fase -1 — tras diligenciar el roster, derivar `.github/CODEOWNERS` con `codeowners_gen.py` y activar "Require review from Code Owners".
- **Guía de uso**: sección de autoridad actualizada al generador.
- **Self-test**: 4 checks nuevos (derivación con titulares reales, cero SIN TITULAR con roster completo, --check sin drift y con drift al tocar el roster, rol sin titular comentado y visible). Suite: **345 checks OK**.

## [2.33.3] - 2026-09-13

**Fase -1 coherente y con dientes: roster real, pausa de TDD verificable y stack greenfield explícito.** Nace de la revisión de la Fase -1: DevOps no puede montar CI/CD de un stack que aún no se decide — Fase -1 es bootstrap de gobierno agnóstico de stack, y sus dos estados blandos (roster plantilla, pausa de TDD narrativa) pasan a ser verificables.

### Added
- **Roster de personas reales exigible en GATE 0/1** (`gate_verify.py`, transversal 3): `spec/team-roster.yaml` siguiendo siendo la plantilla (o sin miembros) = fallo del gate. La matriz de autoridad dice qué rol posee cada artefacto; el roster dice qué humano encarna cada rol — sin roster real, `authority_check --author` y el CODEOWNERS son letra muerta.
- **Pausa de Strict TDD con dientes** (`gate_verify.py`, transversal 4): `detect_stack.py` exit 2 (sin test runner) bloquea GATE 2 salvo **waiver aprobado por humano** — `spec/tdd-waiver.md` (plantilla nueva en `sdlc-devops-engineer/assets/`, owner `devops-engineer` en la matriz) con recibo vigente emitido con `--approved-by`. Cierra la trampa documentada en producción ("la pausa fue narrativa", TopBirds).
- **Aprobación degradada visible** (`receipt.py`): si el aprobador de un gate humano encarna el **mismo rol** que emite el artefacto (según el roster), se imprime warning no bloqueante y queda registrado en la auditoría (`nota: aprobacion degradada`). Legítimo en equipos de una persona; invisible nunca más.
- **Estado greenfield explícito** (`pipeline_state.py`): sin stack detectado ya no se ve como brownfield roto — el estado derivado declara "PENDIENTE DE DECISIÓN (GATE 0 / ADR de Fase 2) | Strict TDD EN PAUSA" con su plan de resolución.

### Documentación
- **`sdlc-devops-engineer`**: Fase -1 reescrita — agnóstica de stack por diseño (detecta brownfield, no adivina greenfield), paso explícito de roster real, waiver de TDD, y aclaración de que el pipeline real y la IaC son Fase 6 (aquí solo pipelines vacíos verdes).
- **README**: la fila de Fase -1 ya no dice "CI/CD + IaC base" (engañoso); describe el bootstrap de gobierno real.
- **`sdlc-orchestrator`**: GATE 1 exige roster diligenciado y añade el disparador post-ADR de stack (re-generar pipeline-state y confirmar runner o waiver, sin esperar a Fase 4); descripción de `gate_verify.py` actualizada.
- **Matriz de autoridad**: nueva entrada `spec/tdd-waiver.md` → `devops-engineer`.
- **Self-test**: 6 checks nuevos (roster plantilla falla GATE 0, aprobación degradada advertida y auditada, GATE 2 sin runner/waiver falla, GATE 2 con waiver pasa, pipeline-state greenfield explícito). Suite: **339 checks OK**.

## [2.33.2] - 2026-09-13

**Anti-drift del prototipo: los tokens del design system son upstream del inventario de pantallas.** Un cambio en `tokens.json` ahora revoca derivadamente el recibo del prototipo aprobado — el contrato visual usa los tokens reales, así que si los tokens cambian, las pantallas se re-aprueban.

### Fixed
- **`spec_diff_impact.py` — `tokens.json` añadido como dependencia upstream de `screen-inventory.md`**: hasta aquí, cambiar los tokens del design system no invalidaba el recibo del prototipo (brecha de drift Penpot/Figma detectada en la revisión de gobierno del propio arnés). Con `receipt.py verify` los recibos guardan el hash de sus dependencias upstream, así que la invalidación es derivada aunque el `--apply` se olvide.
- **Self-test**: check nuevo — `tokens.json` revoca `screen-inventory.md`. Suite: **333 checks OK**.

### Documentación
- **`sdlc-ux-designer` y `sdlc-orchestrator`**: la regla "cambio = re-aprobación" del prototipo ahora incluye explícitamente los tokens del design system como disparador.

## [2.33.1] - 2026-09-13

**Parches de diseño menores detectados en la revisión de gobierno del propio arnés.** La fase del auto-registro de activaciones se deriva de la skill y la excepción de ubicación del prototipo del portal queda documentada.

### Fixed
- **`receipt.py` — fase del auto-registro derivada de la skill**: el registro automático de activación en `spec/metrics/usage.jsonl` (respaldo v2.16) tomaba la fase del gate (`audit_log.gate_fase`), así una skill mono-fase aprobando en un gate de otra fase quedaba mal contada — ux-designer (fase 2) emitiendo su recibo GATE 1 registraba fase "3" y distorsionaba la cobertura por fase de METRICS.md. Nueva regla: si la fase del gate está entre las `harness-phases` declaradas por la skill se usa la del gate (precisa para skills multi-fase como security-engineer 2/4/5); si no, manda la fase declarada de la skill; sin skill localizable (scripts vendorados en el proyecto) degrada a la fase del gate como antes. El evento registra `fase_src: skill|gate` para trazabilidad.
- **Self-test**: 3 checks nuevos sobre la derivación de fase (ux-designer→2/skill, security-engineer→5/gate, product-owner→0/gate). Suite: **332 checks OK**.

### Documentación
- **`sdlc-ux-designer`**: excepción documentada de ubicación del prototipo — cuando las pantallas pertenecen al design system del propio arnés (portal PANT-01..08), el artefacto gobernado puede vivir en `docs/design-system/ux/` junto a los tokens canónicos; todo proyecto gobernado sigue usando `spec/ux/`. El gobierno (inventario + archivo versionado + exports + recibo) es idéntico en ambos casos.
- **`sdlc-orchestrator`**: la responsabilidad #2 documenta la nueva derivación de fase del auto-registro.

## [2.33.0] - 2026-09-12

**Prototipo gobernado en Penpot.** El inventario de pantallas PANT-01..08 deja de ser degradación elegante: las 8 pantallas están construidas y verificadas en el proyecto Penpot «Arnes SDLC — Portal» (instancia autoalojada, MCP oficial), con interacciones navegables conectadas, y el inventario tiene **recibo GATE 1 vigente** (aprobado por csalamando, 9 checks OK).

### Added
- **Prototipo Penpot PANT-01..08** (proyecto «Arnes SDLC — Portal»): las 8 pantallas del portal construidas con el MCP de Penpot sobre `docs/design-system/tokens.json` (colores y tipografía reales del DS), verificadas visualmente una a una.
- **Interacciones navegables conectadas y verificadas**: PANT-01 → PANT-02 (chip «bugs QA» y sidebar «Arquitectura»), PANT-01 → PANT-03/PANT-04 como overlays (caja de búsqueda y botón «?»), PANT-03 → PANT-02 (filas «vision.md» / «ADR-001»).
- **Renders de revisión reales** (`docs/design-system/ux/exports/`, 8 PNG): exportados del prototipo y verificados visualmente; sustituyen a los renders ilustrativos previos.
- **Identificadores canónicos de adaptación** en `screen-inventory.md`: tabla PANT → HU-xx (capacidad del portal) / ROL-xx (rol canónico del arnés), que permite que `gate_checker --tipo screen-inventory` valide el inventario adaptado (9 checks OK).
- **`docs/design-system/ux/prototipo.penpot` versionado**: export del proyecto Penpot (742 KB, zip validado: 735 entradas, mismo file-id del proyecto), cerrando el artefacto gobernado del estándar de la skill `sdlc-ux-designer`.
- **Recibo GATE 1 emitido** sobre `docs/design-system/ux/screen-inventory.md` (`--approved-by csalamando`, sha256 `d1cec7aa…`) y **log de auditoría inicializado** (`spec/audit/events.jsonl`).

### Fixed
- **Self-test del arnés (job `consistency`)**: commitear `spec/receipts/` por primera vez activó por diseño (v2.21) el requisito de recibo propio de los IR referenciados; la plantilla `architecture.md` (el ejemplo, v2.8.1) quedó sin recibo de su fixture IR. Se emite el recibo FASE 2 del fixture → 329/329 checks. Trampa documentada en la guía de uso («Trampas frecuentes de gobierno»).
- **CI `derivados` (403 en autofix)**: `GITHUB_TOKEN` del repo elevado a *Read and write* (Settings → Actions → Workflow permissions) para que la rama `autofix/derivados` pueda publicarse. Drift del grafo regenerado y commiteado en el release.

### Notas
- El export se descargó desde la UI de Penpot (File → Exportar como .penpot): el RPC de exportación de la instancia local rechazaba la petición (`No matching clause`, exporter no disponible) y el MCP no exporta archivos. Recibo re-emitido tras anotar el `.penpot` en el inventario (revoca el SHA anterior por diseño).

## [2.32.0] - 2026-09-12

**Sistema de diseño del arnés.** Toda la UI HTML que genera el arnés (portal, inicio/dashboard, diagramas IR, grafo de código) pasa a derivar de tokens canónicos únicos en `docs/design-system/tokens.json`, con contraste WCAG AA verificado por script y contrato de accesibilidad. Adiós a los ~285 colores hardcodeados y a las 4 copias del bloque `:root` copiadas a mano.

### Added
- **`docs/design-system/tokens.json` (v1.0.0)** — fuente única de verdad (formato Style Dictionary simplificado): color por tema (oscuro/claro) con tokens semánticos (`muted-aa`, `accent-strong`, `on-accent`, `warn-text`, `focus`), tipografía system-ui (escala rem sobre base 15px), espaciado (base 4px), radios, sombras, motion y paletas dataviz gobernadas (`palette-series`, `palette-graph`, `diagram-types`, `diagram-ir-*`). Auditoría de contraste embebida: `audit.pairs-aa` con 19 pares verificados por `--check`.
- **`docs/design-system/design-system.md`** — el sistema de diseño como documento gobernado: principios (ningún color fuera de token, tema dual obligatorio, AA mínimo, system-ui, los cuatro estados son contrato), catálogo de componentes con variantes y estados (botón, input, nav-item, chip, tarjeta, tabla, migas, resultado de búsqueda, código, scrollbar), tabla de los cuatro estados loading/empty/error/success por superficie y contrato de accesibilidad (focus-visible, reduced-motion, ARIA).
- **`skills/sdlc-orchestrator/scripts/design_tokens.py`** — emisor canónico: lee `tokens.json` (env → repo → snapshot embebido) y emite el bloque `:root` / `:root[data-theme=claro]` por subset (`core`, `graph`, `diagram`, `all`). `--check` valida estructura, paridad snapshot↔archivo y los pares AA; `--emit` imprime el CSS. `docs/design-system/sync_snapshot.py` regenera el snapshot embebido tras editar tokens.
- **Design system UX gobernado** (`docs/design-system/ux/`): inventario de pantallas `PANT-01..08` del portal (estados + interacciones + mapa de navegación Mermaid), styleguide vivo generado desde los tokens (`build_styleguide.py` → `styleguide.html`, toggle de tema, ejemplos de los 4 estados) y renders PNG de revisión en `exports/`. El prototipo Penpot se materializa cuando el MCP tenga proyecto conectado (hoy: degradación elegante por estándar de la skill).
- **Portal v1.5.0 — accesibilidad y estados**: anillo `:focus-visible` en todo interactivo + `prefers-reduced-motion` (shell y páginas de documento), ARIA (landmark `nav`, `aria-current` en el ítem activo, `aria-label` en botones de icono, `aria-expanded` en ayuda, `role="status"` en el estado de carga), estado **loading del iframe** (spinner del shell, PANT-08) y texto terciario migrado de `--muted` (3.9:1, fallaba AA) a `--muted-aa` (6.5:1).
- **Portal v1.5.1 — `?tema=` en URL**: portal (shell y páginas) y diagramas IR aceptan `?tema=claro|oscuro`, igual que el grafo standalone — el parámetro gana sobre localStorage y `prefers-color-scheme` (capturas headless, enlaces con tema forzado). No persiste hasta que el usuario pulsa el toggle.
- **Self-test `[9i]`** (14 checks nuevos): tokens canónicos consumidos por los 5 generadores, cero hex fuera del bloque de tokens en el grafo standalone, paridad de fallbacks embebidos con `tokens.json`, shell con focus-visible/ARIA/loading, y artefactos del DS versionados. Suite: **329 checks OK**.

### Changed
- **`portal_lib.py`**: `TOKENS_CSS` y el shell emiten desde `design_tokens` (placeholder `__TOKENS__`); ya no hay bloques de tokens copiados en la plantilla.
- **`harness_graph.py`**: el grafo standalone del pipeline (`docs/graph.html`) ahora es **dual tema** (toggle ☀/☾ con la misma clave `dir-tema` del portal), todos sus colores derivan de tokens (0 hex fuera del bloque `:root`), `_STATUS_COLOR` como variables, badges de estado con `color-mix`, paletas dataviz desde `tokens.json` y contrato focus-visible/reduced-motion.
- **`diagram_ir.py`**: bloque `:root` desde `design_tokens` (subset `diagram`, con fallback embebido verificado), `TIPO_BASE`/`ESTADOS_CAP`/acentos (trust, link) desde `tokens.json`, y subtítulos de diagrama a `--muted-aa` (AA).
- **`code_graph.py`**: tokens y paleta del grafo de código desde `design_tokens`/`tokens.json` (mismo patrón de fallback verificado).
- Nuevos tokens añadidos sin romper valores existentes (emisión 100% compatible; solo agrega variables): `--muted-aa`, `--accent-strong`, `--on-accent`, `--warn-text`, `--focus`.

### Fixed
- **`gate_checker.check_sprint_learning`**: la memoria learning del sprint se resuelve anclada al **proyecto del artefacto** (subiendo desde su directorio) antes que al cwd. Antes, ejecutar el gate desde la raíz de un repo que también tiene `spec/memory/entries` (p. ej. el propio arnés) leía la memoria equivocada y rechazaba reviews sanos. Bug de entorno real detectado por el self-test.

## [2.31.1] - 2026-09-12

**Documentación con evidencia real.** El README se renueva con capturas del proyecto real CATI y diagramas vivos del propio arnés, y se documenta cómo una organización inyecta su conocimiento (políticas, lineamientos y patrones) en los gates.

### Added
- **Capturas del proyecto real CATI en el README** (`demos/cati-*.png`, 7 imágenes): portal del proyecto (inicio con pipeline y gates, métricas con tendencias y tiempos por gate, arquitectura con ADRs ↔ Tech Radar, memoria con aprendizajes y handoffs, auditoría con cadena de hash íntegra), diagrama IR de despliegue Azure derivado de Terraform y pipeline CI/CD derivado de los 4 workflows de `.github/workflows/`.
- **Diagramas IR del propio arnés** (`docs/diagrams/`): `arnes-fases-gates` (pipeline FASE -1 → 7-8 con gates humanos/automáticos, back-edges de bug crítico y realimentación del backlog) y `arnes-memoria` (scopes ORG/USER/PROJECT con hulls, búsqueda federada, promoción de patrones y bloqueo de GATE 1 por políticas). Cada uno existe como IR versionado (fuente diff-able), HTML interactivo y PNG referenciado en el README; `diagram_ir.py check` sin drift.
- **Guía de conocimiento organizacional** (`docs/conocimiento-organizacional.md`): los 4 canales para inyectar conocimiento de la organización (políticas org con attestation/desviaciones, Tech Radar + Principios + Decision Packages, matriz de autoridad + glosario, reglas `arch_lint`), comandos exactos, reglas de gobierno y receta de adopción en 6 pasos. Nueva sección "Tu organización dentro del arnés" en el README con enlace a la guía.

### Changed
- README: sección Demo reescrita alrededor de CATI (reemplaza las capturas `portal2-*` como escaparate principal), diagramas IR embebidos con enlace a sus versiones interactivas en las secciones de proceso y memoria, y enlaces nuevos en Documentación.

## [2.31.0] - 2026-09-11

**"Lo invisible no se puede medir."** La página de Métricas del portal gana la vista que faltaba para detectar skills que trabajan sin dejar traza: contribución de cada skill por sprint.

### Added
- **Gráfica "Contribución por skill por sprint"** en la página 📊 Métricas del portal: barras apiladas (un sprint por barra, un segmento por skill) derivadas de la tabla de la sección 3 de cada `sprint-review-NN.md`. `parse_reviews` ahora extrae `skills: {skill: {activaciones, artefactos}}` de cada snapshot; nuevo helper `_svg_stacked_bars` (SVG self-contained, tooltip por segmento, leyenda, total sobre cada barra).
- **Alerta de skills silenciosas**: bajo la gráfica, el portal advierte qué roles del catálogo `EXPECTED` (skill_metrics) no tienen ninguna activación registrada en ningún sprint — el síntoma exacto detectado en CATI (devs front/back sin entregables medibles, resuelto estructuralmente en v2.29 con los dev-logs).
- **Actualización garantizada**: como todo el portal, la gráfica es una vista derivada — se regenera con `harness_graph.py --proyecto` (Fase 8 de cada sprint y tras cada emisión/revocación de recibo); nunca se edita a mano. Cada nuevo sprint review la extiende automáticamente.

### Verificación
- Self-test en verde (**312 checks**, +3: presencia de la gráfica en `metricas.html`, barras apiladas con las skills del fixture, alerta de skills silenciosas). Fixture `proyecto-demo` enriquecido con tablas de skills multi-skill en sus dos sprint reviews; SVG validado como XML bien formado.

### Added (post-release)
- Plantilla `assets/technical-design-template.md` en `sdlc-software-architect`: formato de la TD-xxx de Nivel 1 (tipo, deriva-de TS, cubre HU/BR, base arquitectónica, criterio verificable, handoff a Nivel 2) con 5 reglas (aprobación del Architect, trazabilidad completa, nivel de detalle correcto, cobertura del sprint, cambios = change-request). Referenciada desde el paso 6 del proceso del skill.

## [2.30.0] - 2026-09-11

**"Nadie improvisa diseño."** Las historias técnicas pasan a tener niveles explícitos con dueño y fase: el arquitecto define y aprueba el alto nivel; los desarrolladores escriben el diseño detallado antes de codificar.

### Added
- **Historias técnicas en 3 niveles gobernados** (matriz de autoridad + `harness-owns`):
  - **Nivel 0 — decisión de iniciativa**: `spec/technical-stories.md` (sin cambios: owner `solution-architect`, GATE 0, enablers/deuda/spikes/NFRs para el caso de negocio).
  - **Nivel 1 — alto nivel de construcción**: `spec/technical-design.md` (nuevo, owner `software-architect`, Fase 2-3): historias técnicas derivadas de `architecture.md`/`api-contract.yaml`/`data-model.md`, con aceptación verificable y trazabilidad a HU/BR. El Architect las genera y las aprueba.
  - **Nivel 2 — diseño detallado**: `spec/technical-design-backend.md` y `spec/technical-design-frontend.md` (nuevos, owners `backend-dev`/`frontend-dev`, Fase 4): diseño por HU **antes de codificar** (endpoints/funciones, estrategia de tests, mocks MSW, estados). Si el Nivel 1 no cubre la HU, el dev escala al Architect en vez de improvisar. Alimenta el `dev-log` (v2.29).
- Docs actualizados: proceso del Software Architect (paso nuevo de Nivel 1), entradas y sección "Diseño detallado" en ambos skills dev, aclaración de niveles en Solution Architect, y pipeline del orquestador (Fases 2 y 4 anotadas).
- Portal: `technical-design.md` clasifica en 🏛️ Arquitectura; las variantes `-backend`/`-frontend` en 💻 Desarrollo (regla específica antes que la genérica).

### Verificación
- Self-test en verde (**309 checks**, +9: clasificación portal de los 3 niveles y owners de matriz v2.29/v2.30).
- `manifest_check.py --write` y `harness_graph.py --write` regenerados sin drift.

## [2.29.0] - 2026-09-11

**"El trabajo que no deja traza no se puede medir."** Correcciones detectadas en la operación real de CATI: los skills de desarrollo no dejaban entregables medibles, la cadena de sprint reviews tenía huecos silenciosos, y 6 artefactos del portal caían en la categoría equivocada por keywords y precedencia de reglas.

### Added
- **Traza de entregables de los skills dev (Fase 4)**: nuevos artefactos gobernados `spec/dev-log-backend.md` (owner: `backend-dev`) y `spec/dev-log-frontend.md` (owner: `frontend-dev`) en la matriz de autoridad — por cada HU: tests Red primero, commits, cobertura, mocks MSW y contrato verificado. Checklist de salida (DoD) de ambos skills actualizado: sin entrada en el dev-log el trabajo no es medible en el portal ni en el sprint review. La categoría 💻 Desarrollo del portal deja de estar vacía.
- **Owners faltantes en la matriz**: `spec/runbook-deploy-rollback.md` y `spec/checklist-validacion-dev.md` → `devops-engineer`; `spec/docs/` → `technical-writer` (antes no poseía ningún artefacto). `harness-owns` actualizado en las 4 skills.
- **Gate de continuidad de sprint reviews**: `gate_checker.py --tipo sprint-review` ahora exige que el review del sprint N-1 exista en el mismo directorio (`check_sprint_continuity`). Detectado en CATI: solo existían los reviews de los sprints 11, 12 y 14 — el mecanismo existía pero nada verificaba que se generara en cada sprint. El review faltante es reconstruible con `sprint_review.py --sprint <N>` desde métricas y auditoría histórica.

### Fixed
- **Portal — 6 reclasificaciones** (`_REGLES` en `portal_lib.py`):
  - ADR-010 "lecciones del despliegue dev": plataforma → **arquitectura**. Bug de precedencia: `plataforma` se evaluaba antes que `arquitectura` y "despliegue" ganaba sobre "adr". La regla de arquitectura ahora precede a plataforma.
  - Checklist de validación post-deploy dev: procesos → **devsecops** (nueva keyword `"checklist"`).
  - Gap Analysis PoC vs Spec: procesos → **negocio** (nueva keyword `"gap"`).
  - Épicas (`epics.md`): procesos → **negocio** (la keyword era `"epica"` y `"epics"` no la contenía; ahora `"epic"`).
  - Pipeline State (derivado de recibos + cadena de auditoría): procesos → **auditoría**.
  - Estimación de Costos y supuestos (`cost-estimation.md`, `cost-assumptions.yaml`, owner real cloud-pricing): negocio → **plataforma**.
- Registry del portal de CATI reclasificado (6 items corregidos in place).

### Verificación
- Self-test completo en verde (**300 checks**, +9: seis de clasificación portal v2.29 y tres de continuidad de sprint reviews, incluido el caso CATI "review 14 sin 13 falla").
- `manifest_check.py --write` y `harness_graph.py --write` regenerados sin drift.

## [2.28.0] - 2026-09-11

**"Cada artefacto vive donde manda su gobernante."** El menú lateral del portal deja de clasificar por *tipo de documento* y pasa a clasificar **por el rol que gobierna cada artefacto** (quién lo crea, lo aprueba y responde por su vigencia). Desaparece el cajón de sastre "Documentos".

### Changed
- **Portal v1.3 — menú lateral por rol gobernante**: nueva taxonomía de 11 categorías — 🏠 Inicio, 💼 **Negocio** (PO/BA/Product Analyst/Pricing: visión, backlog, HU, reglas, glosario, cost-estimation, impact-report), 🏛️ **Arquitectura** (Software/Solution/Enterprise Architect, Decision Engine, Data Engineer: **ADRs**, contrato OpenAPI, data-model, tech radar, principios, exception-log, tech-debt, diagramas), 💻 **Desarrollo** (guías, READMEs, referencia de API derivada), 🧪 **QA** (**test-plan**, qa-report, E2E, carga), 📊 **Agilidad (Métricas)** (métricas, sprint reviews, reporte gerencial), 🔄 **Procesos** (pipeline-state, authority-matrix, risk-tier), 🎨 **UI/UX** (flows, design-system, tokens, prototipo), 🔐 **DevSecOps** (threat-model, security-requirements, pipeline-cicd), ☁️ **Plataforma** (release, SLO, incidentes, postmortems, cloud-costs) y 🧾 **Auditoría y Trazabilidad** (cadena de custodia, recibos de gates, CHANGELOG, memoria como subgrupo, grafo de código).
- **Sin categoría genérica "Documentos"**: el fallback pasa a ser `procesos` y `portal_lib.py --check` **advierte** los items caídos ahí para que su rol gobernante los reclame (`categoria=` explícita o keyword en `_REGLES`).
- **Reclasificaciones clave**: ADRs y tech-radar salen de Gobernanza → **Arquitectura**; threat-model y security → **DevSecOps**; test-plan → **QA**; sprint reviews → **Agilidad (Métricas)**; Memoria deja de ser categoría propia → subgrupo plegable de **Auditoría y Trazabilidad**.
- **Grafo de código → Auditoría y Trazabilidad** (subgrupo `codigo`, card con color propio en el sweep de diagramas): es evidencia derivada del índice, no una decisión de arquitectura.
- **Migración automática**: los `registry.json` existentes con la taxonomía vieja (`gobernanza`/`operacion`/`calidad`/`metricas`/`memoria`/`docs`) se re-clasifican al cargar — ningún proyecto queda con items huérfanos.

### Removed
- **`grafo-modulos.html` retirado del arnés** (vista SVG estática de acoplamiento entre módulos, v2.27): no aportaba valor frente al grafo interactivo. `code_graph.py emit_views()` la **borra** si un proyecto aún la tiene; `render_modules()` eliminada.

### Verificación
- Self-test completo en verde (**291 checks**, aserciones actualizadas a la nueva taxonomía: ADR→arquitectura, threat-model→devsecops, sprint-review→agilidad, ausencia de grafo-modulos).
- Portal del fixture demo regenerado: menú verificado por categoría, `portal_lib.py --check` y `harness_graph.py --proyecto --check` sin drift.

## [2.27.1] - 2026-09-10

### Changed
- **Portal · página Arquitectura — cards de diagramas agrupadas por tipo**: cada card representa un tipo de diagrama IR (`architecture`, `sequence`, `workflow`, `dataflow`, …) en lugar de un diagrama individual. Header = tipo + cantidad de diagramas; cuerpo = lista de enlaces clicables a los n diagramas del tipo (misma navegación de antes); footer = línea de color que identifica el tipo (paleta fija por tipo, gris para `general` cuando el IR no declara `tipo`). Las cards se ordenan por cantidad descendente. Sin IR `tipo` el diagrama cae en `general` — retrocompatible.

## [2.27.0] - 2026-09-10

**"El índice ya era un grafo; ahora se ve."** `code_graph.py` convierte el índice code_intel (SQLite: símbolos + aristas de llamada) en dos vistas derivadas que el portal recoge automáticamente en la página Arquitectura.

### Added
- **`code_graph.py emit|check|stats`** en `sdlc-orchestrator/scripts/` (stdlib puro, sin CDN): lee `<proyecto>/.codeintel/index.db` y emite a `spec/diagrams/`:
  - `grafo-codigo.html` — grafo interactivo force-directed (JS autocontenido): nodos=archivos coloreados por directorio, tamaño=nº de símbolos, zoom/pan, hover, panel de detalle (símbolos, depende de / dependen de él), filtros por directorio, buscador y top-25 hubs por in-degree.
  - `grafo-modulos.html` — grafo estático SVG de módulos (directorios): acoplamiento real medido, grosor de arista = llamadas+imports que cruzan módulos, con tabla de aristas. Pieza documentable para `spec/architecture/`.
- **Tema día/noche compartido con el portal**: ambas vistas usan los `TOKENS_CSS` de `portal_lib` (con copia de respaldo embebida) y la clave `dir-tema`; el toggle ☀/☾ del shell las retema en vivo vía postMessage, igual que los diagramas IR. El canvas lee los tokens en cada frame.
- **Garantía de inclusión en el dashboard**: `harness_graph.main_proyecto` llama `code_graph.emit_views()` ANTES del sweep de diagramas (best-effort, nunca bloquea) — regenerar el portal regenera y registra las vistas en la página Arquitectura en la misma pasada.
- **Anti-drift `check`**: fingerprint SHA-256 del subgrafo embebido en el HTML; exit 1 si las vistas quedan atrás del índice (mismo patrón que los demás derivados del arnés).
- **Filtros anti-ruido por defecto**: excluye tests, cobertura y vendors, y llamadas a frameworks de test/librería estándar (`describe`/`it`/`expect`…) que dominan el in-degree sin informar. `--include-tests` los reincorpora.
- **Gobierno** (documentado en el SKILL del orquestador): *dónde* — script junto a `code_intel.py`, salida en `spec/diagrams/` registrada por el sweep de `harness_graph.emit_portal`; *cuándo* — tras cada `code_intel.py index` y en cada regeneración del portal; *quién* — ejecuta el rol de desarrollo/orquestador al reindexar; consumen Arquitecto (vista módulos) y devs (interactivo).

### Notas
- Matiz del esquema: las aristas del índice son a nivel **archivo** (archivo → nombre llamado), no símbolo→símbolo. El grafo interactivo es de archivos y el ranking de hubs es por in-degree de símbolo; no se inventa atribución símbolo→símbolo.
- Capacidad opcional: sin índice, `emit` informa y sale 0; `check` pasa (degrada como el resto de capacidades code_intel).

### Verificación
- Probado contra índice real (95 archivos útiles, 442 aristas archivo→archivo, 6 módulos, 2 686 llamadas a símbolos no indexados reportadas honestamente): `emit` + `check` en verde, JSON embebido parseable, JS validado con `node --check`, ambas vistas renderizadas en Chrome headless en **tema claro y oscuro** (PNG de evidencia).
- 289 checks de self-test en verde (9 nuevos: emisión de ambas vistas, tokens/`dir-tema` presentes en las dos, exclusión de tests y ruido, reporte de no resueltas, `check` sin drift, detección de drift al tocar el índice, degradación sin índice en `emit` y `check`).

## [2.26.1] - 2026-09-10

### Fixed
- **Aristas que saltan columnas ya no atraviesan nodos** (defecto visto en deployment: `ecs→core` cruzaba PostgreSQL RDS en línea recta): span > 1 se enruta por el canal inferior con estilo normal; `_layout` reserva altura para estos canales igual que para back-edges.
- **Etiquetas de hull truncadas** al ancho disponible, reservando la zona del badge de `ubicacion` del nodo superior derecho ("SUBNET PRIVADA DATOS" vs pill "AWS RDS").
- **Etiquetas de límites de confianza al pie de la línea** (antes pisaban las etiquetas de zona en la franja superior).
- **Chips de etiqueta de arista truncados al hueco entre nodos** con elipsis (el texto completo sigue en el panel de detalle) — "⚠S · (1) Envía credenciales (HTTPS)" ya no invade las tarjetas vecinas.

### Verificación
- 291 checks de self-test en verde (2 nuevos: canal para skip-edges, límite al pie + chip truncado).

## [2.26.0] - 2026-09-10

**"Feedback visual convertido en renderer."** Tres extensiones al motor IR nacidas de la revisión visual de los fixtures: headroom para hulls anidados, color por nodo y líneas divisorias de límite de confianza estilo DFD.

### Added
- **Headroom vertical para hulls anidados** (v1.4): con `anidados`, los nodos se desplazan 46px por nivel de profundidad — las etiquetas de los hulls externos ya no pisan el título/subtítulo (regresión cubierta por self-test: etiqueta más alta con y>85).
- **Color por nodo** (`"color"`): sobreescribe la paleta del tipo — habilita internos/externos en stakeholder y énfasis puntuales en cualquier diagrama. Normalizado en el `diff`.
- **Líneas de límite de confianza** (`"limites": [{"label", "despues_rank"}]`): divisorias verticales rojas punteadas entre columnas de rank, etiquetadas `[ LÍMITE DE CONFIANZA ]` — el componente DFD clásico de los threat models. `validate` exige `label` y `despues_rank` entero.
- Tipo de nodo nuevo: `proceso` (◯) para DFD; entidad externa se modela con `external` (⬡) y almacén con `db` (⛁).

### Fixed (fixtures rediseñados tras revisión visual)
- **ER**: de fila india a disposición 2D (Pago y Liquidación en el mismo rank, apilados) — las relaciones se leen sin recorrer toda la línea.
- **Stakeholder**: nodo central del sistema con aristas "usa: portal + API / consola ops / reportes" por rol, y color morado (internos) vs azul (externos) via `"color"`.
- **Threat-model**: rediseñado como DFD STRIDE — entidad externa → proceso → almacén, flujos numerados (1)-(4) en ambas direcciones y dos límites de confianza divisorios.

### Verificación
- 280 checks de self-test en verde (4 nuevos: headroom, color por nodo, líneas de límite, rechazo de límite sin rank).

## [2.25.0] - 2026-09-10

**"Del contexto a la amenaza: el IR cubre el ciclo completo."** Cinco tipos nuevos de diagramas vivos sobre el mismo renderer y lenguaje visual: hulls anidados, cardinalidades, drill-down y trust boundaries. Completan el top-10 de vistas del arnés (deployment, component, ER, stakeholder, threat-model).

### Added
- **`tipo: "deployment"`** en `diagram_ir.py`: zonas con **hulls anidados** — nuevo campo top-level `"anidados": {"hijo": "padre"}` (región→VPC→subnet; el padre se expande hasta envolver al hijo; ciclos y referencias a grupos inexistentes rechazados por `validate`). Hereda `ubicacion` obligatoria. Cubre topología de red.
- **`tipo: "component"` (C4 L3)**: componentes dentro del boundary de un contenedor; **drill-down IR-a-IR** — un nodo con `"ir": "otro.ir.json"` muestra marcador ↗ y el panel de detalle enlaza a la vista hija.
- **`tipo: "er"` (Entidad-Relación)**: entidades `entity|db|store`; toda arista exige `card_d`/`card_h` del catálogo `1|N|M|0..1|0..N|1..N|1..1|N..M`, dibujadas junto a cada extremo.
- **`tipo: "stakeholder"` (onion)**: anillos concéntricos via `anidados`; nodos tipo `role` (◍).
- **`tipo: "threat-model"` (STRIDE/DFD)**: grupos en `"trust": [...]` se dibujan como **trust boundary** (borde rojo grueso, ⛨); aristas con `"amenaza": "S|T|R|I|D|E"` (validado) se etiquetan `⚠X · label`, incluidos back-edges.
- Tipos de nodo nuevos: `entity` (▦) y `role` (◍). Fixtures: `diagram-deployment`, `diagram-component`, `diagram-er`, `diagram-stakeholder`, `diagram-threat-model` (+ HTML derivados).
- Dueños de IR: deployment → `sdlc-cloud-engineer`, er → `sdlc-data-engineer`, threat-model → `sdlc-security-engineer`, stakeholder → `sdlc-business-analyst`, component → `sdlc-software-architect`.

### Changed
- `diagram_ir.py` VERSION → 1.3.0; `_bandas` (hulls) soporta anidados y trust; el diff normaliza `ir`, `card_d`, `card_h` y `amenaza`; el panel de detalle muestra el enlace de drill-down; las etiquetas `⚠STRIDE` aplican también en back-edges.
- HTML derivados regenerados en `tests/fixtures/`, `demos/` y `.analysis/`.

### Verificación
- 275 checks de self-test en verde (15 nuevos: validación + render de los 5 tipos, y 5 rechazos de reglas: ubicación en deployment, grupo en component, cardinalidad en ER, amenaza fuera de STRIDE, ciclo en anidados).
- Retrocompatible: IRs existentes sin los campos nuevos validan y renderizan igual.

## [2.24.1] - 2026-09-10

### Fixed
- **Bandas `columnas` sin solapes**: el rect de columna baja de `MY-52` a `MY-40` y la etiqueta de dominio a `MY-16` — ya no rozan el subtítulo "derivado de…" del encabezado.
- **`validate` rechaza dominios de capability-map repartidos en varias columnas** (ranks distintos dentro del mismo `grupo`): era el origen de las etiquetas de dominio sobrepuestas; ahora se detecta en CI con mensaje accionable ("asigna el mismo rank a todas sus capacidades"). Fixture BIAN corregido: un rank por dominio.

### Verificación
- 260 checks de self-test en verde (1 nuevo: rechazo de dominio multi-columna).

## [2.24.0] - 2026-09-10

**"El IR crece: contexto, contenedores y capacidades."** Tres nuevas vistas de diagramas vivos sobre el mismo renderer y el mismo lenguaje visual — cero primitivos nuevos de interacción, solo reglas de gobierno y dos glyphs (anillo central, pill de madurez).

### Added
- **`tipo: "context"` (C4 L1)** en `diagram_ir.py`: exige exactamente 1 nodo con `"central": true` (dibujado con doble anillo punteado) y que toda arista toque el sistema central. Tipos de nodo nuevos en `TIPO_BASE`: `actor` (☺) y `external` (⬡).
- **`tipo: "container"` (C4 L2)**: exige `"bandas": "hulls"`, que todo nodo caiga dentro de un boundary (`grupo` declarado) y hereda la regla de `ubicacion` obligatoria de `architecture`.
- **`tipo: "capability-map"` (mapa de capacidades BIAN)**: exige `"bandas": "columnas"` (columna = dominio), `grupo` en toda capacidad y `"estado"` del catálogo `adoptar|madurar|mantener|retirar`, dibujado como pill de madurez coloreado en la esquina inferior del nodo, visible también en el panel de detalle y en el `diff`.
- Fixtures: `tests/fixtures/diagram-context.ir.json`, `diagram-container.ir.json`, `diagram-capability-map.ir.json` (+ sus HTML derivados).
- Dueños de IR actualizados en `sdlc-diagrams`: context/container → `sdlc-software-architect`, capability-map → `sdlc-solution-architect`.

### Changed
- `diagram_ir.py` VERSION → 1.2.0; `_elements()` del diff normaliza `estado` y `central`.
- HTML derivado de `diagram-flow`/`diagram-sequence` regenerado (el panel de detalle ahora muestra `estado` cuando existe).

### Verificación
- 259 checks de self-test en verde (12 nuevos: validación positiva y render de los 3 tipos, y 6 rechazos de reglas de gobierno).
- Retrocompatible: IRs existentes sin `tipo` nuevo no cambian su validación; el drift de los HTML viejos se resuelve con `render`.

## [2.23.0] - 2026-09-09

**"La auditoría se ve."** El portal del proyecto aprende a mostrar la memoria de auditoría (ADR-004) y el menú deja de clasificar por tipo de archivo para organizarse por pregunta del usuario. Propuesta completa: [docs/propuesta-portal-auditoria-v2.23.md](docs/propuesta-portal-auditoria-v2.23.md).

### Added
- **Página 🛡 Auditoría** (`paginas/gobernanza-auditoria.html`): 100% derivada de `spec/audit/events.jsonl` — salud de la cadena de hash, tabla de revocaciones con motivo/relación/aprobador, línea de tiempo de eventos (emit/revoke/arch_lint/contract_diff) con aprobador humano y `harness_version` por evento, contadores re-derivados (el self-test los recomputa y los compara). Sin auditoría, la página persiste con empty-state accionable (`init_project.py`) — no desaparece del menú.
- **Bloque Gobernanza en Inicio**: recibos emitidos, revocaciones, eventos, aprobadores y estado de la cadena — la promesa "auditable" deja de ser invisible.
- **Categoría 🛡 Gobernanza** en el menú (entre Métricas y Arquitectura): ADRs, threat model, security, tech radar y recibos dejan de clasificarse como "docs" u "operación" — son gobernanza.
- **Sub-grupos plegables en el menú lateral**: cuando una categoría supera 6 ítems, los grupos del registry (p. ej. `reports/` con 14 sprint reviews) se colapsan en un `<details>` con contador. El menú deja de inundarse.
- **CHANGELOG e INDEX fuera del menú**: `mdview` los registra con `oculto=True` — buscables (Ctrl+K), sin espacio en el lateral.

### Changed
- `PORTAL_VERSION` → 1.2.0: el `--check` exige regenerar portales con el shell nuevo (drift visible, como siempre).
- `infer_categoria()`: gobernanza evalúa primero; la tabla de reglas queda como fuente única de la clasificación.

### Verificación
- 247 checks de self-test en verde (12 nuevos: 9g/9h cubren contadores derivados, aprobador visible, categoría, grupos plegables, índices ocultos y empty-state).
- Retrocompatible: proyectos sin `spec/audit/` ven el empty-state; regenerar el portal (`harness_graph.py --proyecto .`) adopta el menú nuevo.

## [2.22.1] - 2026-09-09

**Hotfix de vendoring** — encontrados al aplicar v2.22.0 sobre un proyecto real (TopBirdsColombia, ver [verificación](docs/verificacion-topbirds-v2.22.md)): los scripts vendorados en `scripts/` plano del proyecto no resolvían recursos hermanos.

### Fixed
- **`audit_log.harness_version()`**: al correr vendorado no hay `SKILL.md` junto al script → devolvía `None` y los eventos (p. ej. de `arch_lint`) quedaban sin `harness_version`, rompiendo `audit_verify` ("memoria de auditoría NO íntegra" en todos los gates). Ahora `FALLBACK_VERSION` embebida garantiza el campo; nuevo check de self-test la mantiene sincronizada con el frontmatter.
- **`gate_checker._find_diagram_ir()`**: solo buscaba `../../sdlc-diagrams/scripts/diagram_ir.py` (instalación completa); con vendoring plano no validaba los IR referenciados y GATE 1 fallaba. Ahora también resuelve `diagram_ir.py` en el mismo directorio del script vendorado.
- **Limpieza de repo**: `.analysis/` (clones temporales de verificación) ignorado; el portal del fixture quedó fuera del tracking (artefacto derivado regenerable).

## [2.22.0] - 2026-09-09

**"El arranque y el cambio son deterministas."** v2.22 abre con N4: el "mínimo para iniciar un proyecto" deja de ser interpretación y pasa a ser ejecución — mismo scaffold, mismos controles, auditoría desde el primer minuto; y los gates de entrega dejan de leerse en prosa para verificarse agregados con `gate_verify.py`. Nace del [diagnóstico de brechas](docs/diagnostico-brechas-promesa-valor.md) (proyectos que inician cada uno con archivos y controles distintos).

### Added
- **`init_project.py`**: scaffold determinista e idempotente — estructura `spec/` completa, matriz de autoridad, roster y tech radar copiados desde los assets del arnés, memoria de auditoría inicializada con génesis + evento `bootstrap` (modo y flags del arranque registrados). **Nunca sobrescribe** un archivo existente (lo reporta como saltado). `--capas` scaffolda `architecture-rules.yaml` (activa `arch_lint`); `--sin-ui/--sin-datos/--sin-procesos` ajustan el scaffold al routing.
- **`gate_verify.py --gate "GATE N"`**: verificación agregada del gate — para cada artefacto exigible: presencia + `gate_checker --tipo` + recibo vigente con hash coincidente; transversal: memoria de auditoría íntegra (sin auditoría no hay gate) y, en GATE 2, `arch_lint` en verde si hay reglas declaradas. Respeta los condicionales del routing (`--sin-ui` etc. excluyen lo que no aplica). Catálogo GATE 0/1/2/2.5/3 y `SPRINT-N` (sprint-review); rechaza gates fuera del catálogo N3. Exit 1 lista cada faltante.
- **`pipeline_state.py` (N7) — el estado del pipeline se deriva, no se narra**: regenera `spec/pipeline-state.md` desde matriz de autoridad + recibos + memoria de auditoría + `detect_stack` (cierra B-14: el archivo narrado a mano con recibo que certificaba narración). Marcado DERIVADO, nunca editado a mano ni con recibo; `--check` anti-drift para CI (ignora la línea de timestamp para ser byte-estable). `init_project.py` genera el primer estado en el arranque.
- **`receipt.py` guarda `approved_by` en el recibo** (no solo en el evento de auditoría): el recibo queda autocontenido y `pipeline_state` muestra quién aprobó.
- **Invalidación derivada automática (N2) — la revocación deja de depender de la memoria del agente**:
  - Los recibos guardan el **hash de sus dependencias upstream** (grafo canónico `DEPENDS_ON` de `spec_diff_impact`): `receipt.py verify` y `status --strict` invalidan/alertan derivadamente cuando una dependencia cambió, aunque el artefacto mismo no se tocara.
  - `spec_diff_impact.py --apply`: ejecuta la revocación derivada en el momento del cambio — invalida los recibos vigentes de todo el downstream y registra cada uno en la auditoría con causa y relación (supersedes/conflicts_with). Sin `--apply` sigue solo informando.
- **`harness_doctor.py --check-vendored` (N5) — el gobernado no puede editar al gobernante**: compara por SHA-256 cada script vendorado en el proyecto (convención `scripts/*.py`) contra la release instalada del arnés. Patch local, drift de versión o script ajeno a la release (p. ej. uno retirado) = exit 1 con el detalle. Proyecto sin scripts vendorados = OK (ejecutar desde la instalación es la forma preferida). Primer stage de la plantilla CI (`governance`).
- **Plantilla CI endurecida** (`assets/ci-pipeline.yaml`): nuevo stage `governance` primero (check-vendored, audit_verify, status --strict, pipeline_state --check), `arch_lint` en lint y `contract_diff --contra-git` en contract.
- **HITL portable (N11) — el confinamiento verificado sobre hechos, no sobre promesas**:
  - `circuit_breaker.py`: la regla "una corrección acotada por gate antes de escalar" deja de ser prosa — los fallos quedan en `spec/run-state.yaml`; superado `--max` el artefacto se **congela** (el agente no reintenta más) y solo un humano lo descongela con `--approved-by` auditado. `status` da veredicto para CI.
  - `blast_radius_check.py`: el diff de git (incluidos archivos nuevos sin trackear) debe calzar con el alcance autorizado (`--allowed` o la sección `## Alcance autorizado` del change-request). Escape = exit 1 + evento `blast_radius` en la auditoría. Los artefactos escritos por scripts (auditoría, run-state, pipeline-state, METRICS, portal) están exentos por construcción.
  - EVENTOS_NUCLEO: +`circuit_breaker`, +`blast_radius`.

### Changed
- Matriz de autoridad: nuevas entradas `spec/architecture-rules.yaml` (owner `software-architect`), `spec/audit/` (owner `orchestrator`) y `spec/pipeline-state.md` (derivado, owner `orchestrator`) — los artefactos de gobierno de v2.21+ quedan bajo la misma autoridad que el resto.
- `EVENTOS_NUCLEO` de la auditoría incluye `arch_lint` y `contract_diff` (eventos de v2.21 promovidos a núcleo).

### Notas
- Self-test: secciones [10f] (init + gate_verify), [10g] (pipeline-state derivado) y [10h] (N2: deps con hash en el recibo, verify que invalida derivadamente, --apply que revoca y audita downstream, strict que lo refleja). 216 checks.
- Con N11, v2.22 cierra su alcance: arranque determinista (N4), estado derivado (N7), invalidación derivada (N2), check-vendored (N5) y HITL portable (N11). [Núcleo recomendado](docs/nucleo-recomendado-control.md).

## [2.21.0] - 2026-09-09

**"La auditoría es un hecho, no una promesa."** v2.21 abre la memoria de auditoría del arnés (ADR-004): una traza append-only de hechos de gobierno, separada de la memoria de trabajo, que hace estructuralmente imposible que el retrabajo desaparezca de las métricas al re-aprobar un artefacto. Nace del [diagnóstico de brechas de la promesa de valor](docs/diagnostico-brechas-promesa-valor.md) (B-01: los recibos revocados se sobrescribían y la métrica de retrabajo estaba condenada a cero).

### Added
- **Memoria de auditoría (`audit_log.py`, ADR-004)**: `spec/audit/events.jsonl` append-only con **cadena de hash** (`prev_hash` por evento, génesis `"0"*64`) — tamper-evident antes de Git. Todo evento lleva `ts` **UTC ISO-8601 con zona** y `harness_version` obligatorios. Eventos núcleo: `audit_init` (génesis), `emit`, `invalidado`, `revocado`, `use`, `bootstrap`, `harness_upgrade`, `freestyle`. CLI: `init --proyecto` (una sola vez; falla si el log ya existe) y `append --evento ...`.
- **`audit_verify.py`**: verifica la integridad de la traza (JSON válido, campos obligatorios, `ts` con zona, `seq` monotónico desde 1, génesis `audit_init`, cadena `prev_hash`→`hash` continua y recalculable). Exit 1 listando cada manipulación. Para CI y Fase 8.
- **`receipt.py` escribe en la auditoría automáticamente**: `emit` registra `emit` (con `approved_by` opcional y nota de *re-emisión* cuando el recibo previo no estaba vigente — el retrabajo queda explícito); `verify` registra `invalidado` con hashes anterior/nuevo; `revoke` registra `revocado` con razón, relación y aprobador. Los eventos guardan el artefacto con **ruta relativa y separadores `/`** (portable, sin filtrar rutas locales).
- **`receipt.py emit --approved-by <identidad>`**: los gates humanos (0/1/3) pueden registrar quién aprobó — la aprobación humana deja de ser solo narración.
- **Catálogo cerrado de gates (N3)**: `audit_log.gate_valido()` define el catálogo — fijos `GATE 0/1/2/2.5/3` + dinámicos `SPRINT-N`/`FASE-N` — con normalización (`GATE-0` ≡ `GATE 0`). `receipt.py emit` **rechaza gates fuera del catálogo** (adiós a `gate2` inventado que colaba texto libre al pipeline).
- **`--approved-by` exigible en gates humanos (N3)**: `GATE 0`, `GATE 1`, `GATE 3` y `SPRINT-*` son gates de decisión humana — `emit` falla con exit 1 si no declara aprobador ("el agente no puede auto-aprobarse"). Gates automáticos (`GATE 2/2.5`, `FASE-N`) no lo exigen.
- **`receipt.py status --strict`**: veredicto ejecutable para CI — exit 1 si hay recibos no vigentes, artefactos faltantes o hashes que no coinciden. Sin `--strict`, `status` sigue siendo solo informativo.
- **Gates de diagramas IR exigibles (N6)** — los diagramas vuelven a ser parte fundamental y *verificable* de la propuesta de arquitectura:
  - `diagram_ir.py validate` reconoce el campo top-level `"tipo"` (`architecture|sequence|workflow|dataflow|lifecycle`) y, en `architecture`, **exige `ubicacion` en todo nodo/participante** — cada componente declara dónde corre. IRs sin `tipo` (pre-v2.21) siguen validando.
  - `gate_checker.py --tipo architecture`: el patrón `mermaid` se reemplaza por verificación real — exige ≥1 IR referenciado (`diagrams/*.ir.json`), que exista, que pase `validate`, y —si el proyecto ya gobierna con recibos— que tenga **recibo vigente con hash coincidente** (un diagrama editado sin re-aprobar bloquea el gate).
  - `gate_checker.py --tipo architecture-proposal`: cada opción (A, B, …) debe referenciar su propio IR — comparar sin ver no es comparar.
  - Plantilla `architecture.md` migrada de bloque mermaid a IR referenciado, con IR mínimo de ejemplo en `assets/diagrams/architecture-c4.ir.json`; guías de `sdlc-software-architect` y `sdlc-diagrams` actualizadas (fuera la referencia obsoleta a draw.io MCP).
- **`arch_lint.py` (N9) — la arquitectura deja de ser prosa y pasa a ser política binaria**: si el proyecto declara `spec/architecture-rules.yaml` (capas + dependencias `forbidden` entre ellas, owner `software-architect`, con recibo), el linter verifica que el código la respete — Python vía `ast` (imports absolutos y relativos), JS/TS vía patrones sobre rutas relativas; librerías externas se ignoran. Exit 1 por violación o configuración inválida (capa sin paths, regla que cita capa no declarada, política sin `forbidden`); exit 0 si el proyecto no declara reglas (condicional). Cada corrida registra evento `arch_lint` en la memoria de auditoría (reglas + hash, archivos analizados, violaciones, resultado). GATE 2 lo exige en verde cuando las reglas existen. Plantilla de ejemplo en `assets/architecture-rules.yaml`.
- **`contract_diff.py` (N10) — la interfaz pública blindada**: compara el contrato OpenAPI viejo/nuevo y clasifica cada cambio (breaking: path/operación/parámetro eliminado, parámetro recién requerido, tipo cambiado, propiedad de respuesta eliminada; el resto compatible). **Breaking change sin bump de versión mayor en `info.version` = gate bloqueado.** Modos: `--old/--new` para CI y `--contra-git` contra HEAD; el gate `api-contract` lo aplica automáticamente cuando el contrato tiene versión previa en git. PyYAML requerido — si falta, exit 2 con mensaje claro (un control que no se ejecuta no es control). Cada comparación registra evento `contract_diff` en la auditoría.
- **ADR-004** (`docs/decisions/`): la decisión de las dos memorias (trabajo vs auditoría) y sus modelos de consistencia opuestos.

### Changed
- **`receipt.py revoke` exige `--reason`** (breaking menor): una revocación sin causa declarada no es auditoría. Acepta además `--relation supersedes|conflicts_with` y `--approved-by`.
- Si `audit_log.py` no acompaña a `receipt.py` (vendoring incompleto en proyectos), la emisión lo **advierte en consola** — el drift de scripts copiados queda visible hasta que `--check-vendored` (plan N5) lo vuelva bloqueante.
- **Métricas derivadas del log (N8)**: `skill_metrics.py` y `sprint_review.py` leen la memoria de auditoría como fuente primaria (fallback a archivos de recibo en proyectos pre-v2.21). Consecuencias directas del diagnóstico:
  - **"Trabajo rehecho" cuenta hechos** (eventos `invalidado`/`revocado`), no estados de archivo: re-aprobar ya no resetea la métrica a cero.
  - **"Gates al primer intento" con fórmula única** (emisiones con `attempts==1` / total de emisiones) en ambos reportes — antes METRICS y sprint review se contradecían.
  - **Catálogo único gate→fase** (`audit_log.gate_fase`): normaliza `GATE-1` ≡ `GATE 1`, mapea `SPRINT-*` → fase 8 y `FASE-N` → N; la fila "?" de falsos "adorno" desaparece.
  - Las activaciones auto-registradas por `receipt.py` quedan **también** como eventos `use` en el log (primer paso de la absorción de `usage.jsonl`); `skill_metrics` fusiona y deduplica ambas fuentes.
  - `sprint_review.py` endurecido para consolas Windows cp1252 (salida UTF-8 segura con `→`/`⚠`).
  - El **cierre guiado de sprint** de `sprint_review.py` ya no sugiere un gate inventado (`--gate gate2`): ahora imprime el comando real `--gate SPRINT-{NN} --tipo sprint-review --role orchestrator --approved-by <quien-cierra>` — la guía del arnés no puede contradecir su propio catálogo.

### Notas
- Retrocompatible salvo dos endurecimientos deliberados: el `--reason` de `revoke` y el `--approved-by` exigible en gates humanos (flujos que emitían `GATE 0/1/3` o `SPRINT-*` sin aprobador ahora fallan con un mensaje claro). `usage.jsonl` se mantiene (las métricas migran al log en la siguiente iteración del plan, N8); los `.receipt.json` siguen siendo el estado operativo y ahora son estado derivado del log.
- Self-test: memoria de auditoría + métricas sobre el log + catálogo de gates + gates de diagramas IR (validate con ubicacion exigible, architecture sin IR no pasa, IR editado tras recibo bloquea, propuesta exige diagrama por opción) + arch_lint (violaciones Python ast y JS, config inválida, política vacía, evento en auditoría) + contract_diff (breaking sin bump bloquea, bump declarado pasa, gate api-contract contra git, evento en auditoría). 190 checks.
- Roadmap del diagnóstico: v2.21 queda completa (auditoría, aprobador humano, métricas sobre el log, gates de diagramas IR, arch_lint, contract_diff); v2.22 traerá init/gate_verify, hash compuesto de dependencias, check-vendored, pipeline-state derivado y HITL portable ([núcleo recomendado](docs/nucleo-recomendado-control.md)).

## [2.20.1] - 2026-09-07

### Fixed
- **CI en verde (cross-platform)**: `harness_graph.py --proyecto` fallaba en Linux cuando un recibo traía la ruta absoluta del artefacto con separadores de Windows (`D:\...`) — `os.path.basename` no separa `\` en POSIX y el modelo derivaba nombres de artefacto incorrectos. Ahora `derive_project` normaliza ambos separadores al leer `artefacto` de los recibos. Nuevo check de regresión en el self-test con un recibo de ruta Windows (138 checks).

## [2.20.0] - 2026-09-07

**"El tablero se convierte en el centro de control."**  v2.20 reemplaza el dashboard monolítico por un **portal web único** del proyecto — navegable, buscable y con identidad visual compartida — y retira la generación `.drawio`, que no alcanzaba el nivel de detalle requerido.

### Added
- **Portal único del proyecto (`portal_lib.py`, stdlib puro)**: `harness_graph.py --proyecto` ahora emite `spec/portal/`:
  - **Shell** (`index.html`): menú lateral colapsable con árbol por categorías (🏠 Inicio, 📊 Métricas, 🏛 Arquitectura, 💼 Negocio, 🧪 Calidad, 🚀 Operación, 📚 Documentos, 🧠 Memoria) con contadores y subgrupos; routing por hash `#/id/<slug>` (funciona desde `file://`, sin servidor); **miga de pan** (Inicio › Categoría › Página) con botones ‹ › de historial — la navegación interna doc→doc empuja historial, así que "atrás" devuelve a donde estabas — y **última página visitada persistida por proyecto** (reabre donde te quedaste); estado persistente (sidebar, tema, zoom).
  - **Búsqueda global (Ctrl+K)**: índice de texto plano de todas las páginas (títulos, contenido de los `.md`, nodos e insights de diagramas), con resultados priorizados y resaltado.
  - **Tema claro/oscuro y zoom A−/A/A+ compartidos**: mismas variables CSS y mismas claves de `localStorage` (`dir-tema`, `dir-zoom`) que los diagramas IR; el shell propaga el tema al contenido por `postMessage` y cada página lo aplica al cargar.
  - **Páginas modulares y densas** (info relacionada en la misma pantalla, sin saltar entre páginas): `inicio` (pipeline compacto + acumulado — de entrada se ve cómo va el proyecto), `metricas` (tendencias + tiempos en dos columnas), `arquitectura` (tarjetas de diagramas vivos + ADRs ↔ Tech Radar **vinculados**: clic en un ADR resalta su tecnología en el radar y viceversa), `memoria` (aprendizajes + sesiones lado a lado). El **glosario** y la **ayuda** ("cómo navegar") viven en el menú superior derecho del shell, no ocupan páginas. Las páginas se auto-reportan al shell (`data-page-id` + `postMessage`), así los enlaces internos doc→doc actualizan el menú sin recargar; los artefactos del popup por fase abren el `.md` dentro del portal (no en pestaña nueva).
  - **Generación modular por registry**: cada generador (`harness_graph`, `mdview`, `diagram_ir`) solo **registra** lo suyo en `spec/portal/registry.json`; `rebuild_index()` poda entradas huérfanas y reescribe `manifest.js` + `search-index.js` + `index.html`. Añadir contenido nunca regenera el sitio completo a mano, y `portal_lib.py --check` detecta drift en CI. Items `oculto` (fuera del menú lateral, enrutables y buscables) y `topbar` configurable por el generador.
- **`mdview.py` v2.0**: los `.md` de la spec se renderizan a `spec/portal/paginas/docs/` con la identidad del portal (sin backlink al viejo dashboard), reescriben los enlaces `.md` internos a su página renderizada y se auto-registran con texto buscable y categoría inferida de la ruta (`adr/`→Arquitectura, `reports/`→Operación, `vision/backlog/user-stories`→Negocio, `memory/`→Memoria…).
- **`diagram_ir.py`**: auto-registro best-effort en el portal tras cada `render` (categoría Arquitectura, u Operación si el título es pipeline/CI-CD; texto de búsqueda con nodos e insights) y listener de tema del shell.
- **`spec/dashboard.html`** queda como redirect al portal pero conserva el comentario `dashboard-state`: `harness_graph.py --proyecto --check` sigue comparando exactamente lo mismo.

### Removed
- **Generación `.drawio` retirada**: `diagram_render.py` solo procesa Mermaid (`.mmd`/`.md` vía mmdc); los `.drawio` se rechazan con mensaje claro de retiro. La vía vigente para diagramas gobernados es el IR interactivo (`diagram_ir.py`, ADR-003) y Mermaid para renders de CI.
- **Retiro físico de la vía drawio**: eliminados `iac_to_diagram.py`, las referencias por familia (`c4-and-cloud-styles.md`, `bpmn.md`, `sequence-gantt-gitflow.md`), el asset `c4-contenedores-ejemplo.drawio` y los demos `.drawio`/`tfstate`. Referencias vivas actualizadas: matriz de autoridad y `arch_signoff.py` firman `despliegue.ir.json` (ya no `.drawio`), `harness_doctor.py` solo reporta mmdc, plantillas del solution-architect usan `.ir.json` y el technical-writer enlaza el HTML IR.

### Notas
- Retrocompatible: los proyectos existentes regeneran el portal con el mismo `harness_graph.py --proyecto .` de siempre; los recibos, gates y el `--check` del dashboard no cambian. `spec/docs-html/` (v2.18) queda sustituido por `spec/portal/` (puede borrarse a mano).
- Self-test: 138 checks verdes (sección [9d] reescrita para el portal y [9f] con 13 checks del shell, registry, páginas densas, vinculación ADR↔radar, poda y drift). El fixture demo incluye un diagrama vivo IR y PostgreSQL en HOLD para demostrar la vinculación.

## [2.19.0] - 2026-09-07

**"Un diagrama de arquitectura que no dice dónde corre cada cosa, no dice nada."**  v2.19 endurece la vista de los diagramas vivos IR: tema claro/oscuro, control de fuente, badges de ubicación de despliegue y textos que nunca desbordan su nodo.

### Added
- **`diagram_ir.py` v1.1 — tema claro/oscuro**: toda la vista migra a variables CSS (`:root[data-theme=claro]`); toggle ☀/🌙 en la toolbar superior, persistente en `localStorage`. Default: campo opcional `"tema": "claro"|"oscuro"` del IR, si no, `prefers-color-scheme` del navegador. Aplica a `flow` y `sequence`.
- **Control de tamaño de fuente**: botones `A− / A / A+` en la toolbar (zoom 0.6–1.8, persistente en `localStorage`).
- **Badge de ubicación de despliegue** (`"ubicacion"` en nodos y participantes): pill en la esquina superior del nodo con icono automático — ☁ nube (AWS/Azure/GCP/IBM/SaaS…), ⌂ on-premise/datacenter, ◈ otro. Visible también en el panel de detalle y comparable en `diff` (un cambio de ubicación aparece como nodo modificado). Pensado para diagramas de arquitectura: cada componente declara en qué nube/región/on-prem corre.
- **Textos sin desborde**: títulos con wrap determinista a máximo 2 líneas (reduce a 12.5px si no cabe a 13.5px) y subtítulos con elipsis, por estimación de ancho sin medir fuentes — el texto nunca sale del nodo. Aplica a nodos flow, rombos `decision` y cabeceras de participantes.
- Fixture de ejemplo `tests/fixtures/demo-arquitectura-ubicaciones.ir.json` (arquitectura multi-nube + on-prem con badges).
- **Lenguaje visual común en TODAS las vías de diagramas** (no solo el IR):
  - `pipeline_diagram.py`: `--tema auto|claro|oscuro` (directiva `%%{init: {'theme': ...}}%%` por bloque; `auto` deja que el renderer elija); ids de job largos se quiebran con `<br/>` para no desbordar el nodo; `check` detecta el tema grabado en el `.md`.
  - `diagram_render.py`: `--tema claro|oscuro` propagado a mmdc (`-t dark|default` + fondo `#0b1220`/blanco, coherente con la paleta del IR).

### Notas
- Retrocompatible: los IR existentes renderizan igual (tema oscuro por defecto); `ubicacion` y `tema` son opcionales. Los `.drawio`/`.md` derivados se regeneran con el mismo `generate` de siempre.
- Self-test: 128 checks verdes (nueva sección [9e] con 11 checks para los tres generadores).

## [2.18.0] - 2026-09-05

**"La spec se lee donde se mira."**  v2.18 convierte el dashboard en el punto de entrada de lectura del proyecto: los documentos Markdown de la spec y los diagramas vivos se abren desde el tablero, renderizados y sin servidor.

### Added
- **`sdlc-orchestrator/scripts/mdview.py`** (stdlib puro): visor Markdown estático estilo GitHub (tema oscuro acorde al dashboard). `mdview.py build --spec <dir>` genera `spec/docs-html/` con una página por documento (top-level, `reports/`, `adr/`, `diagrams/`, `memory/`) más un `index.html`; cada página enlaza de vuelta al dashboard. Cobertura: encabezados, tablas GFM, listas, citas, código, enlaces, imágenes; mermaid se muestra como código fuente (sin red). Inspirado en el patrón `grip --export` ([joeyespo/grip](https://github.com/joeyespo/grip)) pero **sin GitHub API ni dependencias** — offline y determinista.
- **Dashboard navegable**: botón **📄 Documentos** (índice de la spec renderizada), botón **🗺 Diagramas** (popup con los `spec/diagrams/*.html` vivos), y los artefactos `.md` del popup de fases ahora abren su **página renderizada** en vez del Markdown crudo.
- Self-test: sección [9d] (5 checks). Total: 116 checks.

### Changed
- `harness_graph.py --proyecto`: regenera `spec/docs-html/` en cada corrida (best-effort, nunca bloquea); el modelo incluye `diagramas`.

### Notas
- `spec/docs-html/` es artefacto derivado (como `dashboard.html`): se regenera, nunca se edita a mano. Recomendado versionarlo para lectura offline; quien prefiera no versionarlo puede ignorarlo en `.gitignore` y regenerarlo con `harness_graph.py --proyecto .`.

## [2.17.0] - 2026-09-05

**"El diagrama que se explora se mantiene; el que solo se mira, muere."**  v2.17 añade una vía de diagramas **vivos e interactivos** con render determinista de cero tokens, inspirada en [archify](https://github.com/tt-a1i/archify) (inspiración, no dependencia — mismo patrón que engram → `mem.py` en v2.16). Ver [ADR-003](docs/decisions/ADR-003-diagramas-ir-interactivos.md).

### Added
- **`sdlc-diagrams/scripts/diagram_ir.py`** (stdlib puro): renderer de diagramas interactivos desde IR JSON versionado en `spec/diagrams/*.ir.json`. El IR es la fuente de verdad (diff-able en PR, lo edita el rol dueño, recibe el recibo); el HTML/SVG auto-contenido es vista derivada que **nunca se edita a mano**. Subcomandos: `render`, `validate` (esquema + referencias), `diff` (Before/After: nodos/aristas/mensajes/insights agregados, eliminados, modificados — exit 2 si hay cambios), `check` (anti-drift, exit 1 si el HTML quedó atrás).
- **Dos motores de layout**: `flow` (architecture / workflow / dataflow / lifecycle según `bandas`: hulls, filas o columnas; rombos `decision`, `terminal` doble borde, back-edges rosa punteados enrutados por los huecos entre columnas) y `sequence` (lifelines, mensajes numerados, retornos punteados, barras de activación con margen, aire real entre cabeceras y primer mensaje).
- **Interacción uniforme estilo archify** en los 5 tipos: clic en elemento → foco + panel de detalle con relaciones; leyenda clicable tipo *lens* (hasta 2 tipos simultáneos); estado compartible por URL (`#focus=`, `#lens=`); tarjetas de **insights** bajo el diagrama (viven en el IR — el `diff` detecta cuándo un insight queda desalineado del grafo).
- Fixtures de ejemplo: `tests/fixtures/diagram-flow.ir.json` y `diagram-sequence.ir.json`.
- Self-test: sección [9c] con 11 checks (validate, render auto-contenido, drift on/off, diff vacío/con cambios, IR inválido). Total: 110 checks.

### Changed
- `sdlc-diagrams/SKILL.md`: nueva sección "Diagramas interactivos desde IR" con la tabla IR vs drawio y reglas de gobierno (recibo sobre el IR, HTML derivado).
- `sdlc-orchestrator/SKILL.md`: referencia a `diagram_ir.py` junto a los scripts de diagramas.

### Notas
- Los `.drawio` siguen siendo el formato para diagramas formales con stakeholders (C4, BPMN, cloud con iconos oficiales); los `.ir.json` son para diagramas vivos de seguimiento. Coexisten.
- Dueños del IR por tipo: architecture/sequence → `sdlc-software-architect`, workflow CI/CD → `sdlc-devops-engineer`, lifecycle de HU → `sdlc-orchestrator`, dataflow → `sdlc-data-engineer`.

## [2.16.0] - 2026-09-04

**"La memoria se cierra con evidencia, no con voluntad."**  v2.16 cierra brecha detectada sobre la disciplina de memoria/métricas estaba prescrita en texto pero nada la verificaba — proyectos con 14 sprints y **cero** memorias.

### Added
- **`mem.py close-check`** (gate verificable de cierre de ciclo, Fase 8): exit 1 si el sprint cierra sin memoria `learning` en la ventana, sin handoff de sesión, con sesiones abiertas o con `usage.jsonl` vacío. La ventana se deriva de la fecha del último sprint review (`--since` para override).
- **`mem.py save --topic_key`**: identidad estable por tema — re-guardar con la misma clave **auto-supersede** la memoria vigente anterior (mata los duplicados competidores tipo `tablas-nombres-...-p` / `...-m` de CATI). Columna `topic_key` en el índice con migración suave.
- **`mem.py context`**: digest mínimo de arranque para el orquestador (sesión activa, último handoff, memorias vigentes recientes, conflictos, políticas mandatory) — equivalente al `mem_context` de engram, en pocos tokens.
- **Handoff estructurado**: `mem.py session end --goal --done --next --files` escribe `sessions/SES-*.md` con secciones de handoff recuperables tras compactación; avisa si la sesión cierra sin memorias.
- **Sesiones en el dashboard**: `harness_graph.py` lee `spec/memory/sessions/` y muestra los últimos handoffs (botón "🕓 Sesiones") — el dashboard responde "qué se está trabajando", no solo "qué se ha generado".
- **Auto-registro de activaciones**: `receipt.py emit --role X` escribe la activación en `spec/metrics/usage.jsonl` como respaldo contra el olvido de `skill_metrics.py use`; `skill_metrics.py report` deduplica (el uso manual manda; los auto-registros colapsan a uno por skill+fase+día).

### Changed
- `sdlc-memory/SKILL.md`: protocolo actualizado (context al arrancar, topic_key, handoff estructurado, close-check en Fase 8).
- `sdlc-orchestrator/SKILL.md`: paso 7 del flujo y Fase 8 exigen handoff + `close-check` en verde antes de archivar el ciclo.

## [2.15.2] - 2026-09-02

### Fixed
- **`sdlc-technical-writer/assets/gh-pages-docs.yml`**: el `environment` del job `deploy` usaba un flow mapping con `${{ }}` dentro (`{ name: ..., url: ${{ ... }} }`), que es **YAML inválido** — GitHub no podía parsear el workflow y lo reportaba como run fallido (con la ruta del archivo como nombre) en *cada push*, aunque el trigger push estuviera comentado. Reescrito en block style. Detectado en CATI: el fallo "docs-pages" que parecía de Pages deshabilitado era en realidad este error de sintaxis. Validados todos los assets `.yml` del arnés con parser.
- **`authority-matrix.yaml` (asset)**: usaba dos claves en una línea (`- path: X  owner: Y`), YAML **inválido** que los scripts toleraban por parseo regex; cualquier consumidor con parser real (yq, CI) fallaba. Convertido a block style válido y actualizados los tres regex consumidores (`authority_check.py`, `manifest_check.py`, `self_test.py`). El self-test suma la sección [9b]: **todos los assets `.yml/.yaml` deben parsear como YAML válido** — la clase de bug queda cerrada estructuralmente. **Nota de adopción:** quien vendorice scripts debe actualizar también su `spec/authority-matrix.yaml` al formato nuevo (los scripts v2.15.2 esperan `path:` y `owner:` en líneas separadas).

## [2.15.1] - 2026-09-02

### Fixed
- **`ci-spec-governance.yml` (asset)**: el job `dashboard-freshness` solo regenera y commitea cuando `harness_graph.py --check` detecta **drift real** (la huella embebida ignora el timestamp; antes commiteaba en cada push a main por la sola diferencia de fecha de generación). Añadido `concurrency: dashboard-freshness` para evitar la carrera bot-vs-bot cuando dos push seguidos disparan el job (detectado en la adopción en CATI: un run quedaba rojo por push rechazado del otro).

## [2.15.0] - 2026-09-02

**"La visibilidad se gobierna, no se pide."** Hasta v2.14 la telemetría (métricas, sprint review, dashboard) vivía en la capa de convención: el agente debía *recordar* generarla y nada bloqueaba si no ocurría. v2.15 sube cada pieza a la capa más fuerte posible (gate, CI, git). Ver guía §5o "Qué controla el arnés y qué no".

### Added
- **Gate `sprint-review` con exigencia semántica** (`gate_checker.py --tipo sprint-review`): 8 checks de secciones + **obligatoriedad de memoria `learning` creada dentro del periodo del sprint**. Un sprint sin aprendizaje registrado ya no pasa el gate. El workflow CI aplica este gate a `spec/reports/*.md`.
- **`sprint_review.py` cierra el sprint por sí mismo**: regenera `spec/METRICS.md` siempre, **autogenera la memoria `learning`** cuando el sprint fue limpio (sin rehechos, gates 1er intento 100%, sin freestyle) y no había una, e imprime los 3 comandos de cierre (gate + recibo + dashboard).
- **Dashboard con frescura garantizada en CI** (`ci-spec-governance.yml`): en PR, step visible (warning) de drift con `harness_graph.py --check`; en push a main, **regenera y auto-commitea `spec/dashboard.html`** (`chore: dashboard regenerado [skip ci]`). `harness_doctor.py` alerta si el proyecto tiene workflows pero ninguno menciona `harness_graph`.
- **Dueños de la telemetría**: `spec/METRICS.md`, `spec/metrics/`, `spec/reports/` y `spec/dashboard.html` entran a la matriz de autoridad y a `CODEOWNERS-template` (owner: orchestrator) — dejan de ser tierra de nadie.
- **Tokens honestos**: sprint review y dashboard separan tokens **medidos** (reportados) de **estimados** (chars/4), muestran el **% de cobertura medida** y alertan cuando los estimados difieren >25% de los reportados. Nuevo KPI "Tokens medidos (cobertura)" en el dashboard.
- **`tdd_order_check.py`** (nuevo script, stdlib puro): por cada HU del rango de commits verifica en `git log` que el commit `test(HU-xxx): red` precede al `feat(HU-xxx): green`. El TDD intra-sesión no es observable; el orden de commits sí. Step CI en modo warning y KPI "HUs con orden TDD en commits" en el dashboard.
- **Convención de commits TDD** en `sdlc-backend-dev-tdd` y `sdlc-frontend-dev-tdd`: commits separados red→green con el formato que `tdd_order_check.py` verifica.
- **Self-test sección [9]**: gate sprint-review (positivo y negativo), dueños de telemetría en la matriz y detección de orden TDD invertido en repo sintético. Fixture `proyecto-demo` actualizado: sus reviews son ahora el ejemplo canónico que pasa el gate.

## [2.14.1] - 2026-08-25

### Added
- **`docs/gobernanza-github.md`**: especificación paso a paso para convertir la matriz de autoridad y los gates en fronteras duras nativas de GitHub — teams ↔ roles, branch protection con Code Owners y stale reviews, status checks requeridos, environments como aprobación de GATE 3, bypass de emergencia gobernado (learning obligatorio) y perfiles de adopción mínimo/completo.
- **Guía §5n "Distribución, versionado y gobierno a nivel GitHub"**: aclara el modelo de distribución — el agente ejecuta las skills instaladas en su ruta; la copia vendorizada en el proyecto es el registro de versión y lo que corre en CI. Referenciada desde §5d y CONTRIBUTING.

## [2.14.0] - 2026-08-24

### Added
- **Stepper superior en el dashboard**: fase actual en grande, **progreso por HU cerradas** (soporta alcances que crecen y productos en evolución continua; fallback a gates si no hay estructura HU) y chips de **ciclos ejecutados** (sprints, bugs QA→TDD, hotfixes, replans, impact-reports con ×N).
- **Gráficas de línea SVG** de tendencias (lead time por gate, % 1er intento, retrabajo/artefactos) a partir del 3er sprint review; con 1-2 sprints, **tarjetas delta** (valor + Δ vs sprint anterior).
- **Histórico completo por fecha**: serie acumulada derivada de los timestamps de los recibos — cubre los sprints anteriores al primer `sprint_review.py` (los recibos no mienten sobre cuándo pasó algo).
- **Tiempos de fase y de ciclo**: barras + tabla por gate (apertura, cierre, trabajo dentro del gate y **día del proyecto en que cerró** — muestra el orden real de cierre, incluida gobernanza retroactiva) y duración de cada sprint entre cierres de review.
- **Tech Radar como gráfica de radar** (columna por cuadrante con tooltip) + KPIs de ADRs adoptadas y tecnologías en radar.
- **Popup por fase** (clic en nodos del grafo o del stepper): descripción, gate, artefactos generados en el proyecto y **tarjetas por skill con entradas (IN) y salidas (OUT)** derivadas del manifiesto. Los chips con archivo existente son **hipervínculos `target="_blank"`** al `.md` real (0 bytes extra; el contenido no se incrusta para no inflar el dashboard).
- **Botones de cabecera "Aprendizajes" y "Glosario"** que abren popup (las secciones estáticas del final desaparecen).
- **Control de tamaño de fuente (A−/A+)** persistente (localStorage), disponible en el dashboard y dentro de cada popup.
- **Glosario del arnés** (14 términos: gate, recibo, Risk Tier, ADR, paved roads, drift, lead time, ciclo…).
- Secciones del dashboard **colapsables** (`<details>`).

### Changed
- KPI "Recibos rehechos" renombrado a **"Recibos invalidados"** (invalidados + revocados — nombre alineado con el mecanismo real de `receipt.py`).

### Fixed
- **Grafo del dashboard sin traslapes**: lienzo más alto, títulos de nodos en filas alternadas, etiquetas de gates compactas con tooltip (vigentes/rehechos), loops sin recorrer ya no muestran texto (arco tenue con tooltip; texto solo si tienen recorridos ×N o están activos), anclas de texto en nodos extremos.
- Etiquetas cortadas en la gráfica de radar y ADR con prefijo duplicado en la tabla de decisiones.

## [2.13.0] - 2026-08-24

### Added
- **Panel "Decisiones gobernadas" en el dashboard del proyecto**: ADRs parseados de `spec/adr/` (o `docs/decisions/`) con **estado** (Adopted/Proposed/Superseded con badges de color) y **Risk Tier** — el diferencial del arnés (decisiones de 8 pasos, excepciones Tier 1) ahora es visible de un vistazo. Conteo del **Tech Radar** por cuadrante (ADOPT/TRIAL/ASSESS/HOLD) desde `spec/tech-radar.yaml` — los paved roads sin abrir el YAML.
- **"Qué se ha generado por fase"**: nueva sección con los artefactos con recibo vigente agrupados por macro-fase, y contador "N artefactos ✓" bajo cada nodo del grafo.
- **Recorridos históricos en los loops del grafo**: cada arco muestra "×N" (sprints corridos, bugs devueltos, hotfixes, replans) siempre que N>0, independiente de si está activo ahora — un loop en ×0 queda tenue ("nunca hubo hotfix" también informa).
- **Banda de progreso** azul sobre la línea principal del pipeline: el tramo completado hasta la fase actual se ve sin leer etiquetas.

### Fixed
- `parse_radar`: el conteo por cuadrante ya no se "desborda" entre secciones con YAML real (líneas en blanco entre entradas) — verificado contra `spec/tech-radar.yaml` de un proyecto real.
- `parse_adrs`: archivos índice/consolidado sin número (`ADR-consolidados.md`) ya no rompen el parseo.

## [2.12.1] - 2026-08-23

### Added
- **Versión del arnés visible y estampada**: el orquestador declara `harness-version` en su frontmatter (fuente única); el manifiesto derivado la registra; los **recibos nuevos la estampan** (`harness_version`) — la evidencia queda autodescriptiva (la lección de CATI: gates `fase2` de una versión vieja se descubrieron por accidente); `harness_doctor.py` muestra la versión instalada y **alerta si el proyecto operó con una versión anterior**; el dashboard del proyecto y el grafo del arnés la muestran en su encabezado/pie. El self-test cruza que la versión declarada coincida con la última entrada del CHANGELOG — olvidar el bump rompe el build. Decisión: versión única del arnés (no por skill) mientras las skills se distribuyan juntas.

### Fixed
- **Dashboard con proyectos reales (lecciones de CATI)**: `norm_gate()` normaliza alias históricos de gates en recibos (`fase2` → `GATE 2`) — proyectos adoptados en versiones viejas ya no aparecen "sin recibos". El conteo de HU cerradas escanea múltiples layouts (`src/`, `backend/src`, `frontend/src`, `e2e/`, …) en vez de asumir `src/` + `tests/`, y ya no resta por id (bug que marcaba 0 HU cerradas en proyectos con tests correctos).

## [2.12.0] - 2026-08-23

### Added
- **Dashboard vivo del proyecto** (`harness_graph.py --proyecto <dir>`, [ADR-002](docs/decisions/ADR-002-dashboard-html-proyecto.md)): genera **un solo `spec/dashboard.html`, siempre "el ahora"** — pipeline con gates pintados según sus recibos, fase actual, loops de feedback activos resaltados (bug/hotfix según invalidaciones), contadores acumulados (sprints, releases, HU cerradas, gates al primer intento), tendencias por sprint con **alerta automática** cuando un lead time empeora >15%, y memorias `learning` recientes. Todo derivado de fuentes gobernadas (`receipts/` + `spec/` + `sprint-review-NN.md`); cero narración manual. El estado derivado viaja incrustado en el propio HTML (`<!-- dashboard-state -->`) y `--check` detecta drift sin archivos auxiliares. Regla de frescura: alerta en CI, **no bloquea gates** (visualización, no evidencia).
- `spec/dashboard.html` registrado en la matriz de autoridad (owner: orchestrator, como los diagramas derivados).
- Fixture `tests/fixtures/proyecto-demo` (2 sprints, recibos vigentes + 1 invalidado, 1 release, trazabilidad HU) + 5 checks nuevos en el self-test (85 total): modelo derivado, generación, drift y detección de drift al mutar un recibo.

## [2.11.1] - 2026-08-23

### Fixed
- **Grafo del pipeline más legible**: lienzo más alto (340 → 540 px), arcos de feedback escalonados por distancia (los loops largos van por fuera y ya no se pisan), etiquetas en el punto medio real de la curva Bézier, fuentes más grandes (fases .85 rem, loops .78 rem) y nodos de 56 px.
- **Flechas de dirección en los loops**: cada arco de feedback termina en una flecha ámbar en el **borde** del nodo destino (antes quedaba tapada por el círculo del nodo).

### Propuestas (backlog, no implementado)
- **Modo `--proyecto` para `harness_graph.py`** (candidato a v2.12): el mismo grafo alimentado del estado real de un proyecto — gates según recibos válidos de `receipt.py`, fase actual por artefactos presentes en `spec/`, avance de sprint desde `sprint_review.py` y `traceability_matrix.py`, arcos de feedback resaltados cuando hay bugs activos. Generaría `spec/pipeline-status.html` como tablero vivo regenerable en CI. Requiere ADR (Risk Tier 2): define un artefacto nuevo y su regla de frescura.

## [2.11.0] - 2026-08-23

### Added
- **`harness_graph.py` (herramienta CLI 18)**: grafo interactivo del pipeline en `docs/graph.html`, **derivado del manifiesto** y del grafo de dependencias de `spec_diff_impact.py` — nunca editado a mano. Las 6 macro-fases como nodos, las 21 skills agrupadas por fase (desde el frontmatter `harness-*`), y los loops de realimentación (sprints, TDD, hotfix, delta-spec, impact-report → backlog). HTML self-contained sin dependencias externas, ideal para explicar el arnés sin una pared de texto. Modos `--write` (regenera) y `--check` (exit 1 si el grafo quedó atrás del manifiesto — integrado al self-test, 80 checks).

## [2.10.1] - 2026-08-23

### Docs
- **README con diagramas Mermaid** (render nativo de GitHub, sin imágenes que mantener): el pipeline completo con gates coloreados por tipo (humanos vs automáticos, §3), el ciclo de vida de un recibo RDD como diagrama de estados (ACTIVE → INVALIDATED/REVOKED → re-gate, §5) y las tres capas de memoria con precedencia y promoción (§6). Dogfooding: la propia skill `sdlc-diagrams` predica doc-as-code con Mermaid.
- **Quick start de 2 minutos** al inicio del README (descargar ZIP → descomprimir `.skill` → "usa el orquestador SDLC"), antes solo en la guía.
- **Tabla de las 21 skills colapsable** (`<details>`) — la portada ya no la sufre quien no la necesita.

## [2.10.0] - 2026-08-23

### Added
- **Routing derivado del manifiesto**: `manifest_check.py --routing [--sin-ui] [--sin-datos] [--sin-procesos]` imprime los roles por fase que aplican a la iniciativa, con las capacidades condicionales **auto-excluidas** (sin UI → no hay prototipo `spec/ux/`; sin proceso que automatizar → no hay PDD; sin datos significativos → `sdlc-data-engineer` no participa). El orquestador lo ejecuta al iniciar (nueva sección "Routing desde el manifiesto" en su SKILL.md) — la tabla de routing deja de ser solo prosa interpretada.
- **`docs/decisions/ADR-001-skills-por-capas-rank.md`**: decisión **diferida** de las capas con rank estilo DeepSeek (proyecto > usuario > bundled). Requieren madurez alta en el uso de este tipo de herramientas (gobierno de variantes, precedencia, validez de recibos con skills divergentes) y el enfoque del arnés es **centralizar esas decisiones para que los equipos maduren sin asumir riesgos**. Con re-evaluation triggers concretos (demanda real de una organización, estándar Agent Skills con capas, madurez demostrada vía Sprint Reviews).
- `self_test.py`: 3 checks nuevos del routing derivado (sección [7] pasa de 3 a 6 checks).

## [2.9.0] - 2026-08-23

### Added
- **Manifiesto dinámico del arnés** (implementa la inspiración pendiente de DeepSeek Harness — "Everything is a plugin" / capability seams — adaptada a un estándar Markdown agnóstico de agente): cada skill declara sus metadatos en el frontmatter de su propio `SKILL.md` (`harness-role`, `harness-phases`, `harness-owns`, `harness-gates`, `harness-conditional`, `harness-optional-deps`) y el manifiesto pasa a ser un **artefacto derivado**, nunca editado a mano.
- **`manifest_check.py`** (orquestador, herramienta CLI 17): `--write` regenera `assets/harness-manifest.yaml` escaneando skills (metadatos + scripts en disco); `--check` falla (exit 1) ante drift o inconsistencias cruzadas — gate declarado que `gate_checker.py` no soporta, artefacto `owns` ausente de la matriz de autoridad, artefacto de la matriz sin skill que lo declare; `--summary` imprime la vista legible de las 21 skills.
- **`harness_doctor.py` consume el manifiesto**: las expectativas (qué skills y scripts deben existir) se leen de `harness-manifest.yaml` en vez de listas quemadas en el código — añadir una skill o script ya no requiere tocar el doctor (con fallback a listas mínimas históricas si el manifiesto no está instalado: degradación elegante).
- `self_test.py`: nueva sección [7] — manifiesto sin drift, frontmatter presente, doctor consumiendo el manifiesto.

### Por qué
Los bugs de v2.8.1 nacieron de listas quemadas en prosa ("espera 14 scripts", "16 herramientas", grafo de impacto literal). Con el manifiesto derivado, esa clase de bug queda cerrada estructuralmente: la próxima vez que una skill declare algo que no existe, el self-test y el CI fallan en rojo antes del release. Trabajo futuro documentado: skills por capas con rank (proyecto > usuario > bundled), análogo a los scopes de memoria.

## [2.8.2] - 2026-08-23

### Added
- **`tests/self_test.py`** (solo repo fuente — NO entra al ZIP de release ni es una skill): regresión de consistencia del arnés con 71 checks (compilación de scripts, las 13 plantillas pasan su propio gate, grafo de impacto completo, matriz de autoridad, roles end-to-end, validación cruzada sin depender del cwd). Red de seguridad para mantenedores, nacida de la revisión de v2.8.1.
- Guía de uso §5k: checklist de release para quienes **modifican** el arnés (self-test verde → CHANGELOG → tag → release), claramente separada del flujo de quienes solo lo usan.

## [2.8.1] - 2026-08-23

Revisión de calidad profunda sobre v2.8.0: las features de v2.7/v2.8 quedaron documentadas por encima de lo que los scripts realmente hacían. Esta versión cierra esa brecha — todo lo prometido en el CHANGELOG ahora está verificado ejecutando los scripts.

### Fixed
- **`spec_diff_impact.py`**: el grafo de dependencias quedó congelado en v2.2 y no conocía los artefactos nuevos — cambiar `roles.md` o `screen-inventory.md` devolvía "Artefacto desconocido" y **no revocaba nada**, contradiciendo v2.7 ("cambiar un rol revoca HU, UX, test-plan") y v2.8 (revocación de `spec/ux/`). Añadidos al grafo: `roles.md`, `process-definition.md`, `screen-inventory.md`, `epics.md`, `architecture-proposal.md`, `technical-stories.md`, `cost-estimation.md`, `adr`, `tech-radar.yaml` y `diagrams`, con sus aristas (p. ej. `user-stories.md` depende de `roles.md`; `src-frontend` de `screen-inventory.md`).
- **`screen-inventory-template.md` no pasaba su propio gate**: placeholders `HU-xxx`/`ROL-xx` no cumplen los patrones `HU-\d+`/`ROL-\d+`. Ahora usa `HU-001`/`HU-002`/`ROL-01`/`ROL-02` (9 checks OK).
- **Mismo defecto en otras 3 plantillas**: `backlog.md` (sin fila con `EP-\d+`), `qa-report.md` (sin `HU-\d+`) y `adr-template-8steps.md` (Advice Log con fecha placeholder `{YYYY-MM-DD}` que no cumple el patrón de fecha). Las cuatro plantillas de artefactos con gate ahora pasan su propio `gate_checker.py`.
- **Matriz de autoridad incompleta**: 8 artefactos con skill dueña pero sin owner declarado podían ser aprobados por cualquier rol ("SIN REGLA"). Añadidos: `spec/glossary.md` y `spec/security-requirements.md` (el más delicado: un dev podía aprobar sus propios requisitos de seguridad), `spec/data-governance.md` → data-engineer, `spec/tokens.json` → ux-designer, `spec/cloud-costs.md` → cloud-engineer, `spec/exception-log.md` → enterprise-architect, `spec/team-roster.yaml` y `spec/risk-tier.yaml` → orchestrator.
- **Doc vs código en roles (v2.7)**: el orquestador decía "si existe `roles.md`, toda HU debe citar ROL-xx definidos" pero el código solo validaba los ROL citados. `gate_checker.py` ahora exige que **toda HU** cite al menos un ROL-xx del catálogo cuando este existe (sin catálogo, degradación elegante: el gate pasa igual). Plantilla `user-stories.md` actualizada: `Como ROL-01 (...)`.
- **Validación cruzada silenciosa**: `check_roles_refs`/`check_screens_refs` usaban rutas relativas a cwd — ejecutados desde otro directorio se saltaban sin avisar. Nueva función `resolve_spec_path` que localiza `spec/` subiendo desde el artefacto; verificado funcionando desde un cwd ajeno.
- **Numeración de fases ambigua**: `pipeline.md` ponía Discovery en Fase 1 y el orquestador en Fase 0. Ahora el orquestador alinea: FASE 0 = Visión + Discovery de la iniciativa (PO + Solution Architect, GATE 0), FASE 1 = análisis BA.
- **`.gitignore`**: faltaba `.codeintel/` (índice derivable de v2.3) — el propio `harness_doctor.py` lo reportaba.

### Verificación
- 23/23 scripts compilan; 18/18 CLI responden; 13/13 tipos de gate probados contra plantillas; autoridad por rol probada por pares rol-artefacto (autorizado/rechazado); revocación de `roles.md` → 24 artefactos downstream.

## [2.8.0] - 2026-08-23

### Added
- **Prototipos de pantalla gobernados** (`spec/ux/`, owner `ux-designer`, condicional a iniciativas con UI): las pantallas con sus flujos de interacción pasan a ser un artefacto de validación temprana — negocio navega el prototipo antes de escribir código y su aprobación es el contrato visual del sprint. Estándar del arnés: **Penpot** (open-source MPL-2.0, diseños en estándares web SVG/CSS/JSON, design tokens nativos sincronizables con `spec/tokens.json`, prototipado interactivo, self-hostable, servidor MCP oficial para que el agente cree y modifique pantallas). El archivo de diseño se versiona en Git junto a la spec — fuente de verdad auditable, no un enlace a una nube propietaria.
- **Estructura gobernada**: `spec/ux/screen-inventory.md` (inventario PANT-xx: HU que cubre, ROL que la opera, estados loading/empty/error/success, interacciones con destino — plantilla `assets/screen-inventory-template.md`), `spec/ux/prototipo.penpot` (archivo versionado) y `spec/ux/exports/` (renders PNG/SVG para revisión en GATE 1 sin abrir la herramienta).
- **Gobierno**: GATE 1 exige inventario con recibo vigente para las pantallas del sprint — sin prototipo aprobado, el Dev Front no implementa esas pantallas. Cambios en HU/flujos/roles revocan el recibo de `spec/ux/` vía `spec_diff_impact.py` y las pantallas impactadas se re-aprueban. Sin MCP de Penpot disponible, el inventario y wireframes se entregan igualmente (degradación elegante). Alternativa Figma documentada: el artefacto gobernado es el export versionado, nunca el archivo vivo en la nube.
- `gate_checker.py`: tipo nuevo `screen-inventory` (9 checks) con validación cruzada — las HU-xx citadas en el inventario deben existir en `user-stories.md`.
- Matriz de autoridad: `spec/ux/` → `ux-designer`.

## [2.7.0] - 2026-08-23

### Added
- **Catálogo de roles gobernado** (`spec/roles.md`, plantilla `assets/roles-template.md` en `sdlc-business-analyst`): el "Como <rol>" de las historias deja de ser una palabra libre y pasa a ser referencia a un artefacto versionado. Un rol es nombre + acciones que habilita + contexto/condiciones + reglas que lo restringen (BR/SEC). Los conflictos de interés entre roles se declaran y su priorización la firma el PO; el Architect deriva el RBAC del diseño desde este artefacto.
- **PDD — Process Definition Document** (`spec/process-definition.md`, plantilla `assets/pdd-template.md`): captura del proceso **AS-IS** (disparadores, flujo, excepciones conocidas/desconocidas, volúmenes, SLA, aplicaciones, riesgos y supuestos) para iniciativas que automatizan o rediseñan procesos (RPA/BPM). Sin firma del Process Owner (recibo) no hay diseño TO-BE; una excepción descubierta en piloto re-emite y re-aprueba el PDD.
- `gate_checker.py`: tipos nuevos `roles` y `process-definition`; validación cruzada — los ROL-xx citados en `user-stories.md` deben existir en el catálogo (aplica también al tipo `user-stories` cuando existe `roles.md`).
- Matriz de autoridad: `spec/roles.md` y `spec/process-definition.md` → `business-analyst`.

## [2.6.0] - 2026-08-23

### Added
- **Diagramas como mecanismo de aceptación de cambios** (`sdlc-diagrams` gana `scripts/`): ningún diagrama cuenta como válido sin recibo de aprobación del rol dueño sobre su contenido. Dos direcciones con gobierno distinto:
  - **Derivados de fuente** (se recrean, nunca se editan a mano): la regeneración propone el cambio → el diff en Git se revisa → el rol dueño lo acepta con `receipt.py emit --role <rol>`.
  - **De diseño** (C4, BPMN, secuencia, Gantt, GitFlow): edición manual, pero si la spec que representan cambia, `spec_diff_impact.py` revoca su recibo y deben re-aprobarse.
- **`iac_to_diagram.py`** (generate/check): topología de despliegue derivada de `terraform.tfstate` (lo realmente desplegado) o ARM/Bicep compilado, con iconos oficiales AWS/Azure/GCP y clusters por módulo/resource group. Python stdlib puro — no ejecuta Terraform. `check` = drift detection (exit 1 si el diagrama difiere de la fuente).
- **`pipeline_diagram.py`** (generate/validate/check): flowchart Mermaid por workflow de GitHub Actions (triggers, jobs, `needs:`) + validación de `needs:` inexistentes y ciclos de dependencias sin binarios externos.
- **`diagram_render.py`** (render/render-dir/engines): render headless a SVG/PNG vía drawio-desktop CLI (el SVG embebe el fuente: la imagen sigue editable) o mmdc (renderiza bloques Mermaid dentro de Markdown y reescribe las referencias — doc-as-code). Motores opcionales con degradación elegante: sin ellos, el fuente versionado sigue siendo el entregable.
- Matriz de autoridad: `spec/diagrams/despliegue.drawio` → `cloud-engineer`; `spec/diagrams/pipeline-cicd.md` → `devops-engineer`.
- Orquestador: sección "Diagramas como mecanismo de aceptación"; GATE 3 exige diagramas derivados regenerados y con recibo vigente; Fase 8 verifica drift (`check`) en el cierre.

### Changed
- `harness_doctor.py`: compila los 3 scripts de `sdlc-diagrams` y reporta motores de render disponibles (informativo, nunca bloquea).

## [2.5.0] - 2026-08-23

### Added
- **Sprint Review** (`sprint_review.py`, script 16 del orquestador): reporte versionado de cierre de sprint en `spec/reports/sprint-review-NN.md` (un archivo por sprint → serie histórica). Secciones: resumen ejecutivo, avance del proyecto (aprobados por gate + recibos rehechos), desempeño del arnés (embebe las métricas de skills de v2.4), lead time por gate (timestamps de recibos), **tendencia vs sprint anterior** (KPIs embebidos como comentarios que el propio script relee) y aprendizajes/acciones.
- Relación de artefactos: `METRICS.md` = tablero vivo (se sobrescribe); `sprint-review-NN.md` = snapshot histórico; `impact-report.md` (product-analyst) = impacto de negocio — se enlaza, no se duplica.
- Fase 8: el paso de métricas ahora genera el Sprint Review (obligatorio al cerrar cada sprint).

### Changed
- `harness_doctor.py`: 14 scripts del orquestador (antes 13).

## [2.4.0] - 2026-08-23

### Added
- **Telemetría de skills** (`skill_metrics.py`, script 15 del orquestador): medición del aporte y la disciplina de las skills sin meter telemetría en el contexto del agente (escritura por CLI en comandos existentes; lectura bajo demanda).
  - `use --skill <rol> --fase <N>`: registro append-only de activaciones en `spec/metrics/usage.jsonl`.
  - `report` → `spec/METRICS.md` con tres vistas: **aporte** (artefactos con recibo, % gates al primer intento, tokens por skill), **cobertura** (detector de *freestyle*: rol con artefactos sin activación registrada = trabajo fuera de la skill; activación sin artefactos = skill de adorno) y **señales** accionables para mejorar skills.
- `receipt.py emit`: telemetría opcional `--tokens-in/-out --tokens-src reportado|estimado --attempts K`. Tokens exactos cuando la plataforma del agente los expone; estimación chars/4 calculada por el script cuando no — nunca depende de la narración del agente.
- Fase 8: el orquestador genera `METRICS.md` y guarda las señales como memoria `learning` (mejora continua de las skills).

### Changed
- `harness_doctor.py`: 13 scripts del orquestador (antes 12).
- README §4d y Guía §5f documentan la versión.

## [2.3.1] - 2026-08-23

### Added
- `spec_index.py`: el `spec/INDEX.md` generado incluye ahora un bloque "Cómo leer este repo" (4 reglas: spec como fuente de verdad, recibos SHA-256, consultar `.codeintel` antes de leer código, memorias con `--brief`) — el proyecto se auto-explica a cualquier agente que aterrice en el repo, sin archivos de instrucciones adicionales (sin AGENTS.md) ni contexto permanente extra.

### Fixed
- `spec_index.py`: el resumen de artefactos no detectaba encabezados markdown en archivos multilínea (faltaba `re.M` en el patrón) y caía al fallback de primera línea.

## [2.3.0] - 2026-08-22

### Added
- **`code_intel.py`** (orquestador): mini motor de inteligencia de código propio (inspirado en Gortex, reimplementado a medida). Grafo de símbolos en SQLite derivable (`.codeintel/index.db`, gitignored, incremental por SHA-256), Python stdlib puro, sin daemon. Extracción por niveles: `ast` para Python (fidelidad total) + patrones para 15 lenguajes más. Comandos: `index`, `symbol`, `context` (cuerpo exacto del símbolo o esqueleto del archivo), `impact` (blast radius BFS con razón por arista), `tests` (tests candidatos, evidencia para GATE 2), `search` (FTS5 sobre firmas/docstrings), `map`, `stats`.
- **`spec_index.py`** (orquestador): genera `spec/INDEX.md`, digest de una página con sha256, tamaño y resumen por artefacto — el agente se orienta leyendo un archivo y solo abre lo que necesita (verificando recibo).
- **`context_packager.py`**: antepone `spec/INDEX.md` al paquete y, para roles de desarrollo con índice disponible, instruye consultar símbolos vía `code_intel.py` en vez de leer archivos completos (`--code-root`).
- **`mem.py search --brief`**: una línea por memoria (id + título); abrir con `mem.py get` solo la relevante.
- Orquestador: sección "Contexto mínimo e inteligencia de código"; GATE 2 acepta `code_intel.py tests` como evidencia de cobertura de tests; change-request combina `spec_diff_impact.py` (spec) + `code_intel.py impact` (código).

### Changed
- `harness_doctor.py`: 12 scripts del orquestador (antes 10), chequea `.codeintel/` en `.gitignore` y existencia del índice.

## [2.2.0] - 2026-08-20

### Added
- **Matriz de autoridad** (`spec/authority-matrix.yaml`, plantilla en `sdlc-orchestrator/assets/`): un rol dueño por artefacto de la spec; cambiarla requiere PR (gobierno auditado).
- **Recibos con rol**: `receipt.py emit --role <rol>` rechaza la emisión si el rol no es el owner declarado; `verify` re-valida el rol contra la matriz vigente; `status` muestra el rol emisor.
- **`authority_check.py`** (orquestador): validación standalone de autoría (`--role` o `--author` + `spec/team-roster.yaml`) para CI.
- Plantillas `CODEOWNERS-template` (frontera dura en Git con branch protection), `team-roster-template.yaml` y workflow `ci-spec-governance.yml` (autoridad + gates por PR).

## [2.1.0] - 2026-08-20

### Added
- **`sdlc-solution-architect`** (Fases 0-2): el arquitecto de la iniciativa. Acompaña a negocio/PO/BA a detallar historias, escribe historias técnicas (`spec/technical-stories.md`: enablers, deuda, spikes, NFRs) y elabora la propuesta de arquitectura con opciones, ADRs preliminares y scorecard. Plantillas: `technical-story-template.md`, `architecture-proposal-template.md`.
- **`sdlc-cloud-pricing`** (Fases 0 y 6): estimación CAPEX/OPEX/TCO a 3 años en AWS y Azure, en 3 escenarios (mínimo viable / crecimiento esperado / pico), con supuestos versionados en YAML y fecha de validez de precios. Scripts: `cost_estimator.py`, `unit_prices.py`.
- **GATE 0** (aprobación de la iniciativa): gate humano previo a GATE 1 con tres tipos nuevos en `gate_checker.py` — `architecture-proposal`, `technical-stories`, `cost-estimation`. Los tres artefactos emiten recibo SHA-256.
- **Routing "discovery"**: iniciativa nueva o evolución de producto → PO + BA + Solution Architect + Cloud Pricing → GATE 0.
- Versionado formal del repo con releases: los 21 `.skill` se adjuntan como assets instalables en cada release.

### Changed
- `harness_doctor.py`: espera 21 skills.
- Pipeline: Fase 0 pasa a ser Discovery (PO + BA + Solution Architect + pricing).
- README: licencia con nombre completo del autor; crédito de Engram como "diferencial"; descripción precisa "arnés para agentes".

## [2.0.0] - 2026-08-13

### Added
- **`sdlc-decision-engine`**: framework de decisiones de 8 pasos (Natanzon) con `decision_engine.py` (validación + Decision Packages) y `scorecard_calculator.py`.
- **`sdlc-enterprise-architect`**: Tech Radar (ADOPT/TRIAL/ASSESS/HOLD), Principios Arquitectónicos, gobernanza por excepción, Paved Roads.
- **Risk Tiering** (`decision_sizing.py`): clasifica el Risk Tier (1/2/3) y fija el nivel de gobernanza.
- **Advice Process** (`advisor.py`): stakeholders por impacto; el consejo no es vinculante pero omitirlo bloquea GATE 1.
- **Firma arquitectónica** (`arch_signoff.py`): recibo `ARCH-xxx.json` con hash compuesto ADR + artefactos de diseño.
- `gate_checker.py --tipo adr`: validación semántica de los 8 pasos, Tech Radar y firma vigente.

## [1.1.0] - 2026-08-08

### Added
- **Receipts** (`receipt.py`): recibos SHA-256 emit/verify/status/revoke; invalidación automática al cambiar el artefacto.
- **Routing orgánico**: rutas directo / exploración delegada / hotfix / full-pipeline / change-request.
- **Fase 8 — Archivo**: merge de delta-specs, cierre del ciclo.
- `harness_doctor.py` (health check) y `detect_stack.py` (TDD en pausa sin test runner).
- Perfiles de modelo por fase (`references/model-profiles.md`).

## [1.0.0] - 2026-08-01

### Added
- Versión inicial: 15 skills de roles + `sdlc-memory` (Git-nativa, 3 scopes, políticas y desviaciones, MCP), pipeline Fases -1 a 7, gates 1/2/2.5/3, SDD + TDD.
