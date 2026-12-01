# ADR-006: Graphviz como dependencia interna pineada con doble runtime

**Estado:** ACEPTADA · **Fecha:** 2026-11-30 · **Risk Tier:** 2  
**Enmienda:** ADR-005, únicamente la expectativa de la regla 5 sobre Graphviz (pasa de condición evitada a dependencia gobernada).  
**Origen:** `docs/propuestas/02-Integracion-Diagrams-KubeDiagrams.md` (Fase 1).

## 1. Problem Statement

v2.34.0 (ADR-005) integró Diagrams solo como proveedor de iconos y evitó Graphviz por completo: validar y renderizar el IR siguen siendo stdlib puro. Pero las dos capacidades diferenciales que el arnés quiere de estas herramientas — exports estáticos PNG/SVG/PDF para la wiki (Diagrams) y el adaptador Kubernetes→IR (KubeDiagrams) — **ambas renderizan vía Graphviz**. Evitarlo no evita la dependencia: la pospone y deja las dos vías planificadas sin construir.

La pregunta no es si Graphviz entra, sino cómo entra sin romper la filosofía del arnés: nada de dependencias obligatorias u opacas para gobernar.

## 2. Decisión

**Graphviz se acepta como dependencia interna pineada del arnés, con doble runtime y degradación garantizada.**

1. **Pineada y visible.** Graphviz se declara en `harness-optional-deps` de `sdlc-diagrams` (manifiesto derivado) junto a `diagrams==0.25.1`. `harness_doctor.py` reporta su presencia y versión (`dot -V`) en un bloque informativo de dependencias pineadas.
2. **Nunca bloquea el gobierno.** El bloque del doctor es informativo: no suma al conteo de fallos. Sin Graphviz, validar el IR y renderizar HTML funcionan exactamente igual (stdlib puro); lo que se degrada son los exports estáticos y, cuando llegue, el adaptador KubeDiagrams. Instalación documentada: `winget install Graphviz.Graphviz` (Windows), `brew install graphviz` (macOS), `apt install graphviz` (Linux), paso estándar en CI.
3. **Doble runtime.**
   - **Nativo** (binario Graphviz + `diagrams` pineado): en la máquina del arquitecto y en CI, para los exports gobernados con anti-drift (hash del IR).
   - **WASM** (Graphviz compilado a WebAssembly, asset estático versionado en el portal): cualquier visor exporta SVG/PNG/PDF desde el navegador, sin instalar nada. El export de navegador es de conveniencia y llevará marca "BORRADOR — sin recibo"; el oficial para la wiki es el de CI.
4. **Quien publica instala una vez; quien consulta no instala nada.** La degradación stdlib de ADR-005 regla 5 se conserva íntegra para validar y renderizar.

## 3. Opciones consideradas

1. **Seguir evitando Graphviz (status quo v2.34.0) — DESCARTADA.** Deja exports y adaptador K8s planificados indefinidamente; la "independencia" se paga con capacidad.
2. **Exigir Graphviz para renderizar el IR — DESCARTADA.** Rompería la degradación stdlib: validar y explorar diagramas no puede depender de un binario externo.
3. **Solo runtime WASM, sin binario nativo — DESCARTADA como única vía.** CI y el anti-drift por hash necesitan un pipeline nativo reproducible; WASM complementa, no sustituye.
4. **Dependencia interna pineada con doble runtime — ADOPTADA.** Internaliza la dependencia con el patrón ya validado (`diagrams==0.25.1`): pin + verificación en doctor + degradación + self-test en ambos caminos.

## 4. Consecuencias

- `harness_doctor.py` gana `pinned_deps_status()`: reporta `graphviz` (versión o ausencia con instrucciones) y `diagrams` (versión vs pin) sin afectar el exit code.
- `sdlc-diagrams` declara `graphviz` en `harness-optional-deps`; el manifiesto se regenera.
- Se habilita la Fase 2 de la propuesta 02 (`diagram_export.py`: codegen IR→Diagrams con `check` anti-drift, solo D2/D3/D5) y la Fase 4 (`k8s_import.py`), que comparten esta misma dependencia.
- El portal ganará el runtime WASM en la Fase 3 (playground IR + export client-side).
- Self-test vigila la invariante: el doctor reporta Graphviz en ambos estados y **su presencia nunca cambia el exit code**.

## 5. Criterios de éxito

1. `harness_doctor.py` imprime el bloque "Dependencias internas pineadas" con el estado de `graphviz` y `diagrams` en cualquier máquina.
2. Con `dot` no resoluble en PATH, el doctor reporta AUSENTE con instrucciones de instalación y su exit code es idéntico al de una corrida con PATH normal.
3. `diagrams==0.25.1` instalado se reporta OK; otra versión o su ausencia se reportan con el pin exigido.
4. La regresión completa del arnés permanece en verde.
