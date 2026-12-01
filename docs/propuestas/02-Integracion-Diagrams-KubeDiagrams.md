# Integración profunda de Diagrams y KubeDiagrams con el arnés

> Propuesta 02 · Versión 1.4 · Fecha: 2026-12-01 · Estado: COMPLETADA (offline) — Fase 1 en v2.35.0 (ADR-006) · Fase 2 en v2.36.0 (`diagram_export.py`) · Fase 3 en v2.37.0 (`diagram_playground.py`) · Fase 4 en v2.38.0 (`k8s_import.py`). Lectura de clúster vivo queda como fase posterior opt-in.
> Origen: revisión a fondo de la integración v2.34.0 (ADR-005) a petición del dueño del arnés.
> Relación con ADR-005: no lo enmienda. Lo desarrolla: convierte sus dos capacidades "planificadas" (exports vía Diagrams, adaptador KubeDiagrams→IR) en un plan construible, y añade una decisión nueva — Graphviz como dependencia interna pineada con doble runtime — que requerirá su propio ADR (o enmienda) antes de implementarse.
> Propósito: producir los diagramas que el arnés requiere (PLT-01) aprovechando que Diagrams es Python puro y que ambos proyectos ya demuestran visualización y descarga multi-formato, sin renunciar a la filosofía del arnés: una fuente gobernada por diagrama, dependencias opcionales pineadas y verificadas, adaptadores como vía de entrada, y degradación elegante.
> Regla de oro (heredada de ADR-005): **el IR JSON es la única fuente gobernada; todo export, imagen o script generado es una vista derivada sin recibo propio.**

---

## 1. Punto de partida: qué quedó integrado en v2.34.0

| Herramienta | Rol hoy | Estado |
|---|---|---|
| Diagrams (mingrammer) | Proveedor de iconos: `diagram_icons.py sync\|check`, caché local con lock SHA-256, HTML incrusta PNG como `data:` | ✅ Implementado |
| Diagrams como backend de export (PNG/SVG/PDF) | Citado en ADR-005 (regla 5 y consecuencias) | 📋 Planificado, sin construir |
| KubeDiagrams | Adaptador futuro K8s→IR `deployment` (offline primero, clúster opt-in) | 📋 Planificado, sin construir |
| WebApp/visor de KubeDiagrams | Descartado: duplicaría el portal | ❌ Decisión firme (se mantiene) |

Hoy solo consumimos **iconos**. La generación real de diagramas con ambas herramientas está diseñada pero no construida.

## 2. Capacidades verificadas de ambas herramientas

### Diagrams (mingrammer, MIT)

- Formatos de salida: **PNG, JPG, SVG, PDF y DOT**, con multi-formato en una sola ejecución (`outformat=["png","svg","pdf"]`).
- Requiere el binario **Graphviz**; Python 3.9+.
- Tiene un **playground online oficial** que corre el paquete real en el navegador vía **Pyodide** (CPython→WebAssembly) con **Graphviz WASM**: todo client-side, sin backend, con buscador de nodos por proveedor→categoría, autocompletado, export PNG/SVG/JPEG y enlaces compartibles que codifican el diagrama en la URL.
- Es la base de iconos de KubeDiagrams.

### KubeDiagrams (philippemerle, Apache 2.0 desde v0.4.0)

- Entradas: manifiestos K8s, kustomization, Helm charts, helmfiles y estado vivo del clúster (vía `kubectl`). 51+ recursos nativos y CRDs por configuración.
- Salidas: PNG, JPG, SVG, PDF, DOT, **dot_json, D2, Mermaid y draw.io** — los formatos estructurados (`dot`/`dot_json`) son ideales como contrato de entrada para un adaptador hacia el IR.
- Distribución scriptable: paquete PyPI, imagen Docker, GitHub Action, plugin kubectl y plugin JetBrains.
- Licencia: el cambio GPL-3.0 → **Apache 2.0** elimina el obstáculo legal de integración.
- También renderiza vía **Graphviz**: es la misma dependencia que Diagrams.

## 3. Decisión nueva que propone este documento: Graphviz como dependencia interna pineada

v2.34.0 trató Graphviz como condición a evitar. Esta propuesta lo revierte con argumentos:

1. **Es una sola dependencia compartida** que desbloquea las dos vías a la vez (exports de Diagrams y render/adaptador de KubeDiagrams).
2. **La filosofía del arnés no prohíbe dependencias externas**; prohíbe dependencias *obligatorias y opacas*. Graphviz se internaliza con el mismo patrón ya validado para `diagrams==0.25.1`: versión pineada, verificación al inicio (`harness_doctor.py`), instalación documentada (`winget install Graphviz.Graphviz` en Windows, paso estándar en CI) y **degradación** — sin Graphviz, el IR valida y renderiza HTML exactamente como hoy.
3. **Doble runtime** (sección 5): el binario nativo solo lo necesita quien publica; los visores del portal usan Graphviz WASM sin instalar nada.

### Cómo se gobierna la dependencia

- Pin de versión en el manifiesto (`optional-deps` de `sdlc-diagrams`), igual que `diagrams==0.25.1`.
- `harness_doctor.py` verifica presencia y versión de Graphviz y reporta degradado/ausente, nunca falla el flujo de gobierno.
- Self-test cubre ambos caminos: con la dependencia disponible (fixture de export) y sin ella (degradación al HTML stdlib).

## 4. Vía A — Diagrams como pipeline completo de exports (IR → imagen)

Nuevo script `diagram_export.py` en `sdlc-diagrams`:

1. **Codegen derivado**: lee el IR (`container` D2, `deployment` D3, `integration` D5) y genera un script Python Diagrams — nodos con `icono` canónico → clases `diagrams.<provider>.*`; hulls → `Cluster`; aristas → `Edge` etiquetadas. El `.py` generado es artefacto intermedio (como el HTML): no se edita a mano, no se versiona como fuente, no recibe recibo.
2. **Ejecución condicionada**: solo si `diagrams==0.25.1` + Graphviz están presentes → PNG/SVG/PDF para la wiki (multi-formato en una corrida).
3. **Anti-drift**: el export estampa el hash del IR; `diagram_export.py check` falla (exit 1) si el IR cambió sin re-exportar — mismo patrón que `codeowners_gen --check` y `diagram_catalog check`.
4. **Doble uso de la caché de iconos**: la misma caché con lock SHA-256 que hoy alimenta el HTML alimenta los exports.

### Alcance limitado y honesto

- Vía A aplica solo a **D2, D3 y D5**. El export no puede expresar los overlays STRIDE de D8, la clasificación de D6 ni el foco/lens: el HTML interactivo sigue siendo la vista gobernada para todo.
- Los diagramas D1/D6/D7 conservan su ruta actual (HTML stdlib) sin export Diagrams.

## 5. Vía C+ — El portal absorbe el playground (doble runtime)

El playground de Diagrams demuestra que visualizar y descargar en varios formatos **sin backend** es viable. El portal del arnés ya hace eso con HTML autocontenido; esta vía absorbe sus cuatro capacidades diferenciales **sin reemplazarlo**:

1. **Edición en vivo con nuestro propio motor.** Página "playground IR" del portal que corre **nuestro `diagram_ir.py` real en Pyodide** (es stdlib puro — invariante ya exigida por el arnés): editas el JSON del IR, ves el render al instante con la validación del arnés corriendo client-side, y descargas el `.ir.json` listo para gobernar. Cero reimplementación: el mismo archivo corre en CI y en el navegador.
2. **Navegador de iconos con búsqueda.** Paleta proveedor→categoría construida sobre `icons/index.json` y la caché existente, que inserta el ID canónico validado. Ataca la clase de error "icono inválido" que hoy solo se detecta al validar.
3. **Export multi-formato client-side.** Con Graphviz WASM versionado en el portal (archivo estático, cacheable tras la primera carga), la página del diagrama gana "descargar SVG/PNG/PDF" sin instalar nada. Es export de conveniencia (reuniones); el export gobernado para la wiki oficial sigue siendo el de CI (runtime nativo, con anti-drift).
4. **Enlaces compartibles sin backend.** El IR (o un fragmento) codificado en la URL del playground, para compartir borradores sin publicar en la wiki. Cuando el borrador madura, entra al flujo gobernado normal: validación → recibo → portal.

**Lo que NO cambia:** la WebApp de KubeDiagrams se mantiene descartada; la degradación stdlib se conserva; los exports del navegador no sustituyen al export gobernado.

## 6. Vía B — KubeDiagrams como adaptador de entrada (K8s → IR)

Nuevo script `k8s_import.py` en `sdlc-diagrams`:

1. Corre `kube-diagrams -f dot_json` sobre manifiestos/kustomize/Helm (**offline primero**, regla 6 de ADR-005).
2. Transforma el grafo estructurado → IR `deployment`: recursos → nodos con iconos `k8s.*` canónicos; namespaces/labels → hulls; relaciones → aristas. La traducción DOT↔IR es más simple y estable que parsear Mermaid o D2.
3. Escribe un IR **separado y marcado como observado** (`origen: kubediagrams`, timestamp, fuente exacta). Nunca sobrescribe el IR de diseño aprobado; el diff diseño-vs-observado se vuelve insumo verificable de revisión arquitectónica (¿el despliegue real sigue reflejando el D3 aprobado?).
4. **Contrato versionado**: `dot_json` es formato interno de KubeDiagrams; se trata como contrato pineado (versión fijada en `optional-deps` + fixture dorado en self-test que falla si el esquema cambia al actualizar).
5. Clúster vivo: solo opt-in explícito, con sanitización (sin valores de secretos, sin datos de entornos productivos sensibles) — ADR-005 regla 6.

## 7. Packaging: skill, no plugin

Se **extiende la skill `sdlc-diagrams` existente**. No se crea un plugin del entorno de escritorio: el arnés es portable entre repos y agentes, y un plugin lo ataría a una instalación concreta. Resumen de empaquetado:

| Elemento | Ubicación |
|---|---|
| `diagram_export.py` (Vía A) | `skills/sdlc-diagrams/scripts/` |
| `k8s_import.py` (Vía B) | `skills/sdlc-diagrams/scripts/` |
| Playground IR + Graphviz WASM + paleta de iconos (Vía C+) | Portal del proyecto (`spec/portal/`) + assets versionados |
| Pins `diagrams`, `kubediagrams`, Graphviz | `optional-deps` del manifiesto + verificación en `harness_doctor.py` |
| Fixtures dorados (export, dot_json, codegen) | `tests/fixtures/` + checks en `self_test.py` |

## 8. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Peso del Graphviz WASM (varios MB) en primera carga del portal | Carga diferida (solo al abrir export/playground), caché del navegador — mismo patrón del playground oficial |
| Instalación de Graphviz en Windows/CI desigual | Documentada + verificada por `harness_doctor.py`; degradación elegante si falta |
| Mantenimiento del codegen IR→Diagrams | Fixtures en self-test: nodos con/sin icono, hulls anidados región→VPC→subnet, aristas etiquetadas |
| `dot_json` como formato interno inestable | Pin de versión + fixture dorado que falla ruidosamente al actualizar KubeDiagrams |
| Imports no compatibles con Pyodide en `diagram_ir.py` a futuro | Check de self-test que vela por la invariante stdlib-puro del renderer |
| Los exports WASM informales circulen como si fueran la versión gobernada | Marca de agua "BORRADOR — sin recibo" en exports del navegador; solo el export de CI con hash vigente es oficial |

## 9. Plan por fases

1. **Fase 1 — ADR + dependencia** ✅ (v2.35.0): ADR-006 aceptada; Graphviz pineado en `harness-optional-deps`; `harness_doctor.py pinned_deps_status()` reporta sin bloquear; instalación documentada.
2. **Fase 2 — Vía A** ✅ (v2.36.0): `diagram_export.py codegen|export|check` para D2/D3/D5; codegen determinista con clusters anidados y colores; ejecución condicionada (exit 2 degradado); `check` anti-drift stdlib; 10 checks nuevos.
3. **Fase 3 — Vía C+** ✅ (v2.37.0): `diagram_playground.py emit|vendor|check`; playground IR en el portal con el `diagram_ir.py` real en Pyodide v314.0.8 (validación/render en vivo), paleta buscable de iconos cacheados, export SVG/PNG borrador con Graphviz WASM 1.29.2, enlaces `#ir=` sin backend, degradación con aviso en file://; runtimes vendorizados en el proyecto con lock SHA-256; `dotcodegen` (DOT stdlib) como base del export WASM; 13 checks nuevos.
4. **Fase 4 — Vía B** ✅ (v2.38.0): `k8s_import.py import|transform` offline (manifiestos/kustomize/Helm → IR `deployment` observado); hulls Namespace/Application anidados, iconos `k8s.*` canónicos, sello `origen` observado con fuente y timestamp, salida separada del diseño; fixture dorado `tests/fixtures/k8s-app.dot_json` que falla si el contrato cambia; adaptación Windows documentada (config `kube-diagrams.yaml` junto al script); clúster vivo queda como fase posterior opt-in.

Cada fase es un incremento propio (MINOR) con su entrada de CHANGELOG, bump de versión y self-test en verde, siguiendo MEM-20260912-001.

## 10. Criterios de éxito verificables

1. `diagram_export.py check` pasa tras exportar y falla (exit 1) al tocar el IR sin re-exportar.
2. Un D3 de fixture produce PNG+SVG+PDF en una sola corrida con iconos oficiales y hulls anidados.
3. `harness_doctor.py` reporta Graphviz presente/degradado/ausente y el flujo de gobierno nunca se bloquea por su ausencia.
4. El playground IR del portal renderiza y valida un IR editado en vivo, sin backend ni instalación, y descarga el `.ir.json` resultante.
5. La paleta de iconos inserta solo IDs canónicos que pasan validación.
6. `k8s_import.py` convierte un manifiesto fixture en IR `deployment` marcado como observado, sin tocar el IR de diseño; el fixture dorado de `dot_json` falla si el esquema cambia.
7. La regresión completa del arnés permanece en verde en cada fase.
