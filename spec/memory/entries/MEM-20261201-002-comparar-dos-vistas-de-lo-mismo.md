---
id: MEM-20261201-002
type: learning
project: harness-sdlc
created: 2026-12-01T08:48:08
session: SES-20261201-084808
tags: [drift,emparejamiento,ir,revision-arquitectonica]
links: []
supersedes: []
---
# comparar-dos-vistas-de-lo-mismo

**What**: Emparejar elementos entre un IR de diseno y uno observado que usan ids distintos por construccion

**Why**: diff_ir compara por (clase, id), pero el IR observado genera ids desde kind+nombre K8s y el de diseno usa ids libres; comparar por id lo marca todo como agregado+eliminado. Y los recursos K8s homonimos (Deployment+Service+Ingress 'api-pedidos') rompen el emparejamiento 1:1 por titulo

**Where**: skills/sdlc-diagrams/scripts/diagram_drift.py

**Key details**: -

**Learned**: 1) Emparejar por TITULO normalizado, no por id. 2) Homonimos: agrupar por titulo en listas y emparejar por posicion ordenada (kind); los sobrantes son hallazgos — nunca setdefault+dict que descarta silenciosamente. 3) Las aristas necesitan la etiqueta en la clave: entre homonimos, todas las relaciones comparten (desde,hasta) y colapsan. 4) Decidir que atributos cuentan como deriva es una decision de producto: tipo+ubicacion si; grupo/detalle/icono/sub son presentacion o prosa y generan ruido. 5) El self-test con datos realistas (homonimos) descubrio los dos colapsos antes que el usuario — los fixtures dorados solos no bastaban.
