---
id: MEM-20261130-001
type: learning
project: harness-sdlc
created: 2026-11-30T22:04:23
session: SES-20261130-220423
tags: [dependencias,gobernanza,diagramas,degradacion]
links: [ADR-006,ADR-005,MEM-20261126-001,MEM-20260913-002]
supersedes: []
---
# Aceptar una dependencia no rompe la filosofia: la pregunta no es si entra sino como entra

**What**: En v2.34.0 Graphviz se trato como condicion a evitar y eso dejo las dos capacidades diferenciales (exports Diagrams, adaptador KubeDiagrams) planificadas sin construir: ambas renderizan via Graphviz, evitarlo no evitaba la dependencia, la posponia. En v2.35.0 (ADR-006) se acepto como dependencia interna pineada: pin en optional-deps del manifiesto, verificacion informativa en harness_doctor (pinned_deps_status: version via dot -V o ausencia con instrucciones por SO), y doble runtime (nativo en CI para exports gobernados, WASM en el portal para visores). El doctor la reporta pero NUNCA la cuenta como fallo: sin Graphviz, validar y renderizar HTML siguen stdlib puro.

**Why**: La filosofia del arnes nunca prohibio dependencias externas; prohibe dependencias obligatorias y opacas. Una dependencia pineada + verificada al inicio + con degradacion probada en self-test (ambos caminos, deterministico) es tan gobernable como cualquier artefacto del arnes. El doble runtime resuelve la asimetria: quien publica instala una vez, quien consulta no instala nada.

**Where**: -

**Key details**: -

**Learned**: Cuando una capacidad diferencial exige una dependencia, evaluar: 1) pin declarado y visible; 2) verificacion informativa que nunca bloquea el gobierno; 3) degradacion real con self-test en ambos caminos (monkeypatch/shadow para simular ausencia de forma determinista); 4) si hay asimetria publicador/visor, doble runtime (nativo + WASM) antes que obligar instalacion a todos. Evitar la dependencia cuando dos capacidades la comparten no es pureza: es capacidad pospuesta.
