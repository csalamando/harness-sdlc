---
id: MEM-20261130-002
type: learning
project: harness-sdlc
created: 2026-11-30T22:38:05
session: SES-20261130-223804
tags: [diagramas,iconos,testing,dependencias]
links: [ADR-006,ADR-005,MEM-20261130-001,MEM-20260913-003]
supersedes: []
---
# Iconos: el ID canonico no es el nombre del servicio; resolver por introspectroccion normalizada

**What**: Al probar el export real de v2.36.0, el icono 'aws.compute.ecs' fallo: en diagrams 0.25.1 el recurso es 'elastic-container-service.png' (la clase es ElasticContainerService, alias ECS). El ID canonico provider.categoria.recurso sigue el NOMBRE DEL ARCHIVO de recurso, no el nombre corto del servicio. diagram_export.resolve_icon_class lo absorbe: introspecta el modulo diagrams.<provider>.<categoria> y empareja por nombre normalizado (sin guiones, minusculas), asi alias (S3, Deploy, EB) y renombres entre versiones resuelven sin tablas manuales. La misma normalizacion aplica al validador: icon_errors exige recurso resoluble antes de aprobar el IR.

**Why**: Una tabla estatica servicio->clase seria otra fuente duplicada que se desactualiza con cada release de diagrams (MEM-20260913-003). La introspeccion deriva la verdad del paquete pineado en runtime; el pin (0.25.1) mas el lock SHA-256 de la cache mantienen la reproducibilidad.

**Where**: -

**Key details**: -

**Learned**: 1) Al generar codigo contra un paquete pineado, derivar por introspeccion en runtime, nunca tablas manuales. 2) Los errores de recurso inexistente se detectan temprano en validate (icon_errors), no al exportar. 3) Para capacidades con dependencias opcionales, el self-test usa doble camino condicional: degradado deterministico en toda maquina + camino real cuando la dependencia esta presente (el conteo de checks varia por maquina: documentarlo en el CHANGELOG, p.ej. 379/380).
