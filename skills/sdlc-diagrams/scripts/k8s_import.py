#!/usr/bin/env python3
"""k8s_import.py — KubeDiagrams como adaptador de ENTRADA (Vía B, Fase 4, propuesta 02).

import    --fuente FILE|DIR [--out FILE] [--titulo T] [--sin-iconos]
transform --dot-json FILE   [--out FILE] [--titulo T] [--sin-iconos]

Convierte manifiestos K8s / kustomize / Helm (offline primero, ADR-005 regla 6)
en un IR `deployment` **observado**: recursos → nodos con iconos `k8s.*`
canónicos, namespaces/aplicaciones → hulls anidados, relaciones → aristas.

El IR resultante es SEPARADO del IR de diseño: va marcado como observado
(`origen.naturaleza: observado`, herramienta, fuente exacta, timestamp) y el
diff diseño-vs-observado se vuelve insumo verificable de revisión arquitectónica.
Nunca sobrescribe el IR de diseño aprobado.

`transform` es stdlib puro (de un `.dot_json` ya generado); `import` exige las
dependencias pineadas (ADR-006): kubediagrams==0.9.0 + Graphviz (`dot`).
Clúster vivo: NO soportado aquí — solo con opt-in explícito y sanitización,
fase posterior.

Exit: 0 OK · 1 error de contenido/contrato · 2 dependencias ausentes (degradado).
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

KUBEDIAGRAMS_PIN = "0.9.0"

# kind de Kubernetes → icono canónico diagrams (k8s.<categoria>.<recurso>,
# verificado por introspección contra diagrams==0.25.1).
ICONOS_K8S = {
    "Deployment": "k8s.compute.deploy",
    "ReplicaSet": "k8s.compute.rs",
    "StatefulSet": "k8s.compute.sts",
    "DaemonSet": "k8s.compute.ds",
    "Job": "k8s.compute.job",
    "CronJob": "k8s.compute.cronjob",
    "Pod": "k8s.compute.pod",
    "Service": "k8s.network.svc",
    "Ingress": "k8s.network.ing",
    "NetworkPolicy": "k8s.network.netpol",
    "Endpoints": "k8s.network.ep",
    "ConfigMap": "k8s.podconfig.cm",
    "Secret": "k8s.podconfig.secret",
    "PersistentVolume": "k8s.storage.pv",
    "PersistentVolumeClaim": "k8s.storage.pvc",
    "StorageClass": "k8s.storage.sc",
    "Namespace": "k8s.group.ns",
    "ServiceAccount": "k8s.rbac.sa",
    "Role": "k8s.rbac.role",
    "ClusterRole": "k8s.rbac.c-role",
    "RoleBinding": "k8s.rbac.rb",
    "ClusterRoleBinding": "k8s.rbac.crb",
    "HorizontalPodAutoscaler": "k8s.clusterconfig.hpa",
    "ResourceQuota": "k8s.clusterconfig.quota",
    "LimitRange": "k8s.clusterconfig.limits",
    "CustomResourceDefinition": "k8s.others.crd",
}

# kind → tipo semántico del IR (TIPO_BASE de diagram_ir).
TIPO_NODO = {
    "Job": "job", "CronJob": "job",
    "Service": "edge", "Ingress": "edge", "Endpoints": "edge",
    "NetworkPolicy": "security",
    "ConfigMap": "store", "Secret": "store",
    "PersistentVolume": "db", "PersistentVolumeClaim": "db", "StorageClass": "db",
    "ServiceAccount": "role", "Role": "role", "ClusterRole": "role",
    "RoleBinding": "role", "ClusterRoleBinding": "role",
}

# Colores de hulls: asignados por orden alfabético de nombre (determinista).
PALETA_HULLS = ("#a78bfa", "#60a5fa", "#34d399", "#fbbf24",
                "#f472b6", "#2dd4bf", "#fb7185", "#94a3b8")


def _slug(texto):
    s = re.sub(r"[^a-z0-9]+", "-", str(texto).lower()).strip("-")
    return s or "recurso"


def _kind_de(tooltip):
    """'kind: Service\\napiVersion: v1\\n...' → ('Service', 'v1')."""
    m = re.match(r"kind:\s*(\S+)\s*\napiVersion:\s*(\S+)", tooltip or "")
    if m:
        return m.group(1), m.group(2)
    m = re.match(r"kind:\s*(\S+)", tooltip or "")
    return (m.group(1), "") if m else ("Recurso", "")


def parse_dot_json(data):
    """Valida el contrato dot_json y devuelve (clusters, nodos, aristas).

    Contrato pineado (KubeDiagrams 0.9.0, vía pygraphviz): raíz con `objects`
    y `edges`; cada objeto tiene `_gvid`, `name`; los clusters se nombran
    `cluster_<título>` y anidan vía `subgraphs`/`nodes` (listas de gvid);
    los nodos llevan `label` (nombre del recurso) y `tooltip` (YAML con
    `kind:` y `apiVersion:`); las aristas llevan `tail`/`head` (gvid).
    """
    if not isinstance(data, dict) or "objects" not in data or "edges" not in data:
        raise ValueError("contrato dot_json: la raíz debe tener 'objects' y 'edges' "
                         "(¿generado con kube-diagrams -f dot_json?)")
    clusters, nodos = {}, {}
    for o in data["objects"]:
        for clave in ("_gvid", "name"):
            if clave not in o:
                raise ValueError(f"contrato dot_json: objeto sin '{clave}': {str(o)[:120]}")
        gvid = o["_gvid"]
        if o["name"].startswith("cluster_"):
            clusters[gvid] = {
                "titulo": o["name"][len("cluster_"):],
                "nodos": list(o.get("nodes", [])),
                "subgrafos": list(o.get("subgraphs", [])),
            }
        else:
            kind, api = _kind_de(o.get("tooltip", ""))
            nodos[gvid] = {"nombre": o.get("label", o["name"]),
                           "kind": kind, "api": api}
    aristas = []
    for e in data["edges"]:
        for clave in ("tail", "head"):
            if clave not in e:
                raise ValueError(f"contrato dot_json: arista sin '{clave}': {str(e)[:120]}")
        aristas.append({"desde": e["tail"], "hasta": e["head"],
                        "label": e.get("xlabel", ""),
                        "tooltip": e.get("tooltip", "")})
    return clusters, nodos, aristas


def _etiqueta_arista(xlabel, tooltip):
    """Etiqueta de arista: xlabel DOT si existe; si no, clave hoja del spec path
    ('spec.rules[0]...backend.service.name: x' → 'service'). Determinista."""
    if xlabel:
        return xlabel
    linea = (tooltip or "").splitlines()[0] if tooltip else ""
    segs = [s for s in linea.split(":", 1)[0].split(".")
            if s and "[" not in s and s != "spec"]
    if not segs:
        return "relaciona"
    if segs[-1] in ("name", "namespace") and len(segs) > 1:
        return segs[-2]
    return segs[-1]


def _asignacion_clusters(clusters):
    """gvid de nodo → gvid del cluster MÁS profundo que lo contiene."""
    padre = {}
    for gvid, c in clusters.items():
        for sub in c["subgrafos"]:
            padre[sub] = gvid

    def profundidad(gvid):
        p, n = 0, gvid
        while n in padre:
            n = padre[n]
            p += 1
        return p

    asign = {}
    for gvid, c in clusters.items():
        for n in c["nodos"]:
            if n not in asign or profundidad(gvid) > profundidad(asign[n]):
                asign[n] = gvid
    return asign


def transform(data, titulo=None, con_iconos=True):
    """dot_json (dict) → IR `deployment` observado. Determinista (sin timestamp)."""
    clusters, nodos, aristas = parse_dot_json(data)
    asign = _asignacion_clusters(clusters)
    padre = {sub: g for g, c in clusters.items() for sub in c["subgrafos"]}

    def titulo_ns(gvid):
        """Namespace raíz del cluster (ubicación del recurso en el clúster)."""
        n = gvid
        while n is not None:
            t = clusters[n]["titulo"]
            if t.startswith("Namespace:"):
                return t.split(":", 1)[1].strip()
            n = padre.get(n)
        return "cluster"

    # Hulls: un grupo por cluster, anidados según subgrafos
    grupos = {}
    for i, gvid in enumerate(sorted(clusters, key=lambda g: clusters[g]["titulo"])):
        grupos[clusters[gvid]["titulo"]] = PALETA_HULLS[i % len(PALETA_HULLS)]
    anidados = {}
    for gvid, c in clusters.items():
        p = padre.get(gvid)
        if p is not None:
            anidados[c["titulo"]] = clusters[p]["titulo"]

    # Nodos
    ir_nodos, ids, usados = [], {}, set()
    for gvid in sorted(nodos, key=lambda g: (nodos[g]["kind"], nodos[g]["nombre"])):
        info = nodos[gvid]
        base = _slug(f"{info['kind']}-{info['nombre']}")
        nid, n = base, 2
        while nid in usados:
            nid = f"{base}-{n}"
            n += 1
        usados.add(nid)
        ids[gvid] = nid
        cluster_gvid = asign.get(gvid)
        grupo = clusters[cluster_gvid]["titulo"] if cluster_gvid is not None else None
        nodo = {"id": nid, "titulo": info["nombre"],
                "sub": info["kind"],
                "tipo": TIPO_NODO.get(info["kind"], "service"),
                "ubicacion": titulo_ns(cluster_gvid) if cluster_gvid is not None else "cluster"}
        if grupo:
            nodo["grupo"] = grupo
        else:
            # deployment exige hull por nodo: grupo de rescate determinista
            nodo["grupo"] = "Cluster"
        if con_iconos and info["kind"] in ICONOS_K8S:
            nodo["icono"] = ICONOS_K8S[info["kind"]]
        ir_nodos.append(nodo)
    if any(n["grupo"] == "Cluster" for n in ir_nodos):
        grupos.setdefault("Cluster", PALETA_HULLS[len(grupos) % len(PALETA_HULLS)])

    ir_aristas, vistas = [], set()
    for a in aristas:
        if a["desde"] not in ids or a["hasta"] not in ids:
            continue  # aristas a/desde clusters (etiquetas de hull): no son recursos
        label = _etiqueta_arista(a["label"], a["tooltip"])
        clave = (ids[a["desde"]], ids[a["hasta"]], label)
        if clave in vistas:
            continue
        vistas.add(clave)
        ir_aristas.append({"desde": clave[0], "hasta": clave[1], "label": label})

    ir = {"kind": "flow", "tipo": "deployment",
          "titulo": titulo or "Despliegue observado (K8s)",
          "bandas": "hulls",
          "grupos": grupos,
          "nodos": ir_nodos,
          "aristas": ir_aristas}
    if anidados:
        ir["anidados"] = anidados
    return ir


def marcar_observado(ir, fuente, herramienta):
    """Sello de procedencia: observado, herramienta, fuente exacta, timestamp."""
    ir["origen"] = {"naturaleza": "observado",
                    "herramienta": herramienta,
                    "fuente": str(fuente),
                    "generado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return ir


def _kubediagrams_exe():
    """Ruta al script kube-diagrams del entorno pineado, o None."""
    import importlib.metadata as im
    try:
        version = im.version("kubediagrams")
    except im.PackageNotFoundError:
        return None, None
    candidato = Path(sys.executable).with_name("kube-diagrams")
    exe = str(candidato) if candidato.is_file() else shutil.which("kube-diagrams")
    return exe, version


def generar_dot_json(fuente, workdir):
    """Corre kube-diagrams -f dot_json sobre la fuente; devuelve el dict.

    workdir debe ser una ruta SIN puntos: kube-diagrams deriva el formato del
    último '.' del -o (limitación conocida de 0.9.0).
    """
    exe, version = _kubediagrams_exe()
    if not exe:
        print(f"DEGRADADO: kubediagrams=={KUBEDIAGRAMS_PIN} ausente — la importación "
              "K8s se omite; validar y renderizar IR no lo requieren. Instalar: "
              f"pip install kubediagrams=={KUBEDIAGRAMS_PIN} (+ Graphviz)",
              file=sys.stderr)
        return None, 2
    if not shutil.which("dot"):
        print("DEGRADADO: Graphviz (dot) ausente — kube-diagrams lo exige para "
              "generar el grafo; la importación K8s se omite. Instalar: "
              "winget install Graphviz.Graphviz · brew install graphviz · "
              "apt install graphviz", file=sys.stderr)
        return None, 2
    salida = Path(workdir) / "salida"
    proc = subprocess.run([sys.executable, exe, "-f", "dot_json",
                           "-o", str(salida), str(fuente)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    dot_json_path = salida.with_name("salida.dot_json")
    if proc.returncode != 0 or not dot_json_path.is_file():
        err = (proc.stderr or proc.stdout or "")[-600:]
        if "kube-diagrams.yaml" in err:
            print("DEGRADADO: instalación Windows de KubeDiagrams sin su config junto "
                  "al script — copia `bin/kube-diagrams.yaml` y `bin/icons/` del "
                  "entorno al directorio `Scripts/` donde está `kube-diagrams` "
                  "(layout POSIX asumido por 0.9.0; ver SKILL sdlc-diagrams).",
                  file=sys.stderr)
            return None, 2
        print(f"ERROR: kube-diagrams falló sobre '{fuente}':\n{err}", file=sys.stderr)
        return None, 1
    try:
        return json.loads(dot_json_path.read_text(encoding="utf-8")), 0
    except ValueError as exc:
        print(f"ERROR: dot_json inválido: {exc}", file=sys.stderr)
        return None, 1


def _escribir_ir(ir, out):
    texto = json.dumps(ir, ensure_ascii=False, indent=2) + "\n"
    if out:
        Path(out).write_text(texto, encoding="utf-8", newline="\n")
        print(f"OK {out} ({len(texto)} bytes) — IR observado; el de diseño no se toca")
    else:
        print(texto, end="")
    return 0


def cmd_import(fuente, out=None, titulo=None, con_iconos=True):
    fuente = Path(fuente)
    if not fuente.exists():
        print(f"ERROR: fuente inexistente: {fuente}", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="k8simport-") as tmp:
        data, code = generar_dot_json(fuente, tmp)
        if code:
            return code
    try:
        ir = transform(data, titulo=titulo or f"K8s observado — {fuente.name}",
                       con_iconos=con_iconos)
    except ValueError as exc:
        print(f"ERROR contrato dot_json: {exc}", file=sys.stderr)
        return 1
    _, version = _kubediagrams_exe()
    marcar_observado(ir, fuente, f"KubeDiagrams {version or 'desconocida'}")
    return _escribir_ir(ir, out or fuente.with_suffix(".observado.ir.json"))


def cmd_transform(dot_json, out=None, titulo=None, con_iconos=True):
    try:
        data = json.loads(Path(dot_json).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: no se pudo leer '{dot_json}': {exc}", file=sys.stderr)
        return 1
    try:
        ir = transform(data, titulo=titulo, con_iconos=con_iconos)
    except ValueError as exc:
        print(f"ERROR contrato dot_json: {exc}", file=sys.stderr)
        return 1
    marcar_observado(ir, dot_json, "KubeDiagrams (dot_json externo)")
    return _escribir_ir(ir, out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_imp = sub.add_parser("import", help="manifiestos/Helm/kustomize → IR observado")
    p_imp.add_argument("--fuente", required=True,
                       help="archivo YAML, directorio kustomize o chart Helm")
    p_imp.add_argument("--out")
    p_imp.add_argument("--titulo")
    p_imp.add_argument("--sin-iconos", action="store_true")
    p_tr = sub.add_parser("transform", help=".dot_json existente → IR (stdlib puro)")
    p_tr.add_argument("--dot-json", required=True)
    p_tr.add_argument("--out")
    p_tr.add_argument("--titulo")
    p_tr.add_argument("--sin-iconos", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "import":
        return cmd_import(args.fuente, args.out, args.titulo,
                          con_iconos=not args.sin_iconos)
    return cmd_transform(args.dot_json, args.out, args.titulo,
                         con_iconos=not args.sin_iconos)


if __name__ == "__main__":
    sys.exit(main())
