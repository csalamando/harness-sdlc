---
id: MEM-20261130-004
type: learning
project: harness-sdlc
created: 2026-11-30T23:43:45
session: SES-20261130-234228
tags: [pyodide,wasm,portal,degradacion,vendor,adr-006]
links: [MEM-20261130-001]
supersedes: []
---
# runtimes-wasm-en-portal-file-first

**What**: Integrar runtimes WASM (Pyodide, Graphviz WASM) en un portal file://-first sin romper su filosofia

**Why**: El portal del arnes es offline-first (file://), pero Pyodide/WASM exigen HTTP (fetch interno de .wasm/.zip). Ademas, codigo Python que asume el arbol del repo (paths relativos a __file__, subprocess) revienta en el FS virtual de Pyodide

**Where**: skills/sdlc-diagrams/scripts/diagram_playground.py, diagram_ir.py (fallback design_tokens), diagram_export.py (subprocess perezoso)

**Key details**: -

**Learned**: 1) Vendorizar los runtimes EN EL PROYECTO (spec/portal/vendor/ con lock SHA-256), no en el repo del arnes — mismo patron que diagram_icons. 2) La pagina degrada con aviso claro en file:// o sin vendor; nunca bloquea el resto del portal. 3) Todo import no-stdlib que no se use siempre va perezoso (subprocess no existe en WASM). 4) Los fallbacks que resuelven rutas desde __file__ deben capturar Exception amplia: en /pg el parents[N] lanza IndexError, no ImportError. 5) El fallback embebido de tokens debe cubrir TODAS las claves que el modulo consulta (faltaba diagram-ir-default). 6) Embeber el SOURCE real de los scripts en la pagina (leido en emit) evita duplicacion y drift; check regenera y compara.
