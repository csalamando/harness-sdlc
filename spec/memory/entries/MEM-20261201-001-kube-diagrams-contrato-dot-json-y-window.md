---
id: MEM-20261201-001
type: learning
project: harness-sdlc
created: 2026-12-01T08:07:06
session: SES-20261201-080706
tags: [kubediagrams,kubernetes,fixture-dorado,contrato-pineado,windows,adr-005,adr-006]
links: [MEM-20261130-001]
supersedes: []
---
# kube-diagrams-contrato-dot-json-y-windows

**What**: Integrar KubeDiagrams 0.9.0 como adaptador de entrada K8s->IR con contrato dot_json pineado

**Why**: dot_json es formato interno no estabilizado de KubeDiagrams (via pygraphviz): hay que tratarlo como contrato pineado con fixture dorado, y su instalacion pip en Windows queda rota (busca kube-diagrams.yaml e icons junto al script pero van a bin/)

**Where**: skills/sdlc-diagrams/scripts/k8s_import.py, tests/fixtures/k8s-app.dot_json, docs/propuestas/02

**Key details**: -

**Learned**: 1) El paquete PyPI se llama KubeDiagrams (normalizado 'kubediagrams', sin guion) y NO expone modulo importable: es un script en <venv>/Scripts; localizarlo via Path(sys.executable).with_name('kube-diagrams'). 2) Fix Windows: copiar bin/kube-diagrams.yaml y bin/icons/ al Scripts/ del entorno (una vez); k8s_import detecta el fallo por el texto del error y da la instruccion exacta. 3) El -o de kube-diagrams deriva el formato del ultimo punto de la ruta: rutas con puntos (p. ej. '.analysis/') rompen el formato — usar rutas sin puntos. 4) Contrato dot_json util: raiz {objects, edges}; clusters = name 'cluster_<titulo>' con subgraphs/nodes por _gvid; nodos: label=nombre, tooltip empieza 'kind: X\napiVersion: Y'; aristas tail/head por gvid, xlabel opcional. 5) El fixture dorado se genera con la herramienta real y se elide 'image' (base64) por tamano; la suite compara transform(fixture)==IR dorado y detecta drift de esquema al actualizar. 6) En Git Bash de Windows, /tmp NO es el /tmp de Python: resolver con cygpath -w.
