#!/usr/bin/env python3
"""diagram_export.py — exports estáticos PNG/SVG/PDF derivados del IR vía Diagrams.

export --ir FILE [--formatos png,svg,pdf] [--out DIR]
codegen --ir FILE [--out DIR]
check  --ir FILE

El IR sigue siendo la única fuente gobernada (ADR-005/006): el .py generado y
las imágenes son vistas derivadas — no se editan a mano ni reciben recibo.
Solo D2/D3/D5 (container/deployment/integration); el HTML interactivo es la
vista gobernada para todo lo demás.

Dependencias internas pineadas (ADR-006): codegen/export exigen
diagrams==0.25.1; export exige además Graphviz (`dot`). check opera solo con
el lock exports/index.json — sin Diagrams ni Graphviz.

Exit: 0 OK · 1 error de contenido o drift · 2 dependencias ausentes (degradado).
"""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_ir import icon_parts, load_ir, validate_ir  # noqa: E402

DIAGRAMS_VERSION = "0.25.1"
TIPOS_EXPORTABLES = {"container", "deployment", "integration"}
FORMATOS_VALIDOS = ("png", "jpg", "svg", "pdf", "dot")
LOCK_NAME = "index.json"
HEADER = "# GENERADO por diagram_export.py desde {ir} — vista derivada; no editar a mano (ADR-005)."


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ir_sha256(ir_path):
    return hashlib.sha256(Path(ir_path).read_bytes()).hexdigest()


def exports_dir(ir_path, out=None):
    return Path(out).resolve() if out else Path(ir_path).resolve().parent / "exports"


def ir_stem(ir_path):
    name = Path(ir_path).name
    return name[:-len(".ir.json")] if name.endswith(".ir.json") else Path(name).stem


def sanitize_var(node_id):
    return re.sub(r"\W|^(?=\d)", "_", str(node_id))


def resolve_icon_class(icono):
    """ID canónico provider.categoria.recurso → (módulo, clase) por introspección.

    Empareja por nombre normalizado (alias incluidos: S3, Deploy, EC2...).
    Requiere el paquete diagrams instalado; el self-test lo sustituye por una
    tabla simulada (la suite no exige la dependencia).
    """
    parts = icon_parts(icono)
    if not parts:
        raise ValueError(f"icono inválido (provider.categoria.recurso): {icono}")
    provider, category, name = parts
    try:
        module = importlib.import_module(f"diagrams.{provider}.{category}")
    except ImportError as exc:
        raise RuntimeError(
            f"resolver iconos exige diagrams=={DIAGRAMS_VERSION} instalado") from exc
    target = re.sub(r"[^a-z0-9]", "", name.lower())
    for cls_name in sorted(dir(module)):
        if cls_name.startswith("_"):
            continue
        candidate = getattr(module, cls_name)
        if isinstance(candidate, type) and \
                re.sub(r"[^a-z0-9]", "", cls_name.lower()) == target:
            return f"diagrams.{provider}.{category}", cls_name
    raise ValueError(f"diagrams no expone una clase para el icono '{icono}'")


def node_class(node):
    if node.get("icono"):
        return resolve_icon_class(node["icono"])
    return "diagrams.generic.blank", "Blank"


def _j(value):
    return json.dumps(value, ensure_ascii=False)


def _dot_esc(value):
    """Escapa una cadena para DOT (comillas, barras y saltos de línea)."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def dot_source(ir, stem="diagrama"):
    """Deriva DOT (Graphviz) desde el IR: stdlib puro, determinista.

    Sirve al runtime nativo (`dot` CLI) y al WASM del playground (Fase 3).
    Nodos como cajas etiquetadas; hulls/anidados como subgraph cluster_* con su
    color; aristas etiquetadas. Los iconos no se incrustan (vista de export).
    """
    nodos = ir.get("nodos", [])
    aristas = ir.get("aristas", [])
    grupos = ir.get("grupos", {}) or {}
    anidados = ir.get("anidados", {}) or {}

    lines = ["digraph G {",
             '  graph [rankdir=LR, bgcolor="transparent", fontname="Segoe UI",'
             ' labelloc="b", labeljust="c", fontsize=14,'
             f' label="{_dot_esc(ir.get("titulo", stem))}"];',
             '  node [shape=box, style="rounded,filled", fillcolor="#ffffff",'
             ' fontname="Segoe UI", fontsize=12, color="#64748b"];',
             '  edge [fontname="Segoe UI", fontsize=10, color="#475569"];']

    por_grupo = {}
    for n in nodos:
        por_grupo.setdefault(n.get("grupo"), []).append(n)
    hijos = {}
    for hijo, padre in anidados.items():
        hijos.setdefault(padre, []).append(hijo)

    def node_line(n, ind):
        label = n.get("titulo", n["id"])
        if n.get("sub"):
            label = f"{label}\\n{n['sub']}"
        lines.append(f'{ind}{sanitize_var(n["id"])} [label="{_dot_esc(label)}"];')

    contador = [0]

    def emit_hull(hull, ind):
        contador[0] += 1
        color = grupos.get(hull)
        cattr = f'\n{ind}  color="{color}"; pencolor="{color}";' if color else ""
        lines.append(f'{ind}subgraph cluster_{contador[0]} {{')
        lines.append(f'{ind}  label="{_dot_esc(hull)}";')
        lines.append(f'{ind}  style="rounded,filled"; fillcolor="#00000008";'
                     f' fontname="Segoe UI"; fontsize=13;{cattr}')
        for n in por_grupo.get(hull, []):
            node_line(n, ind + "  ")
        for hijo in hijos.get(hull, []):
            emit_hull(hijo, ind + "  ")
        lines.append(f"{ind}}}")

    for n in por_grupo.get(None, []):
        node_line(n, "  ")
    for hull in grupos:
        if hull not in anidados:  # raíces; los hijos se emiten anidados
            emit_hull(hull, "  ")
    for a in aristas:
        lines.append(f'  {sanitize_var(a["desde"])} -> {sanitize_var(a["hasta"])}'
                     f' [label="{_dot_esc(a.get("label", ""))}"];')
    lines.append("}")
    return "\n".join(lines) + "\n"


def codegen(ir, ir_name, stem, formatos):
    """Genera el script Diagrams derivado (determinista: orden del IR)."""
    nodos = ir.get("nodos", [])
    aristas = ir.get("aristas", [])
    grupos = ir.get("grupos", {}) or {}
    anidados = ir.get("anidados", {}) or {}

    clases = {}
    imports = {}
    for n in nodos:
        module, cls = node_class(n)
        clases[n["id"]] = cls
        imports.setdefault(module, set()).add(cls)

    lines = [HEADER.format(ir=ir_name),
             "from diagrams import Cluster, Diagram, Edge"]
    for module in sorted(imports):
        lines.append(f"from {module} import {', '.join(sorted(imports[module]))}")
    lines.append("")
    fmts = ", ".join(_j(f) for f in formatos)
    lines.append(f"with Diagram({_j(ir.get('titulo', stem))}, show=False, "
                 f"filename={_j(stem)}, outformat=[{fmts}], direction=\"LR\"):")

    def node_line(n, ind):
        label = n.get("titulo", n["id"])
        if n.get("sub"):
            label = f"{label}\n{n['sub']}"
        return f"{ind}{sanitize_var(n['id'])} = {clases[n['id']]}({_j(label)})"

    por_grupo = {}
    for n in nodos:
        por_grupo.setdefault(n.get("grupo"), []).append(n)
    hijos = {}
    for hijo, padre in anidados.items():
        hijos.setdefault(padre, []).append(hijo)

    def emit_hull(hull, ind):
        color = grupos.get(hull)
        attr = f", graph_attr={{'color': {_j(color)}}}" if color else ""
        lines.append(f"{ind}with Cluster({_j(hull)}{attr}):")
        cuerpo = False
        for n in por_grupo.get(hull, []):
            lines.append(node_line(n, ind + "    "))
            cuerpo = True
        for hijo in hijos.get(hull, []):
            emit_hull(hijo, ind + "    ")
            cuerpo = True
        if not cuerpo:
            lines.append(f"{ind}    pass")

    ind = "    "
    for n in por_grupo.get(None, []):
        lines.append(node_line(n, ind))
    for hull in grupos:
        if hull not in anidados:  # raíces; los hijos se emiten anidados
            emit_hull(hull, ind)
    for a in aristas:
        etiqueta = a.get("label", "")
        lines.append(f"{ind}{sanitize_var(a['desde'])} >> Edge(label={_j(etiqueta)})"
                     f" >> {sanitize_var(a['hasta'])}")
    return "\n".join(lines) + "\n"


def _deps_error(ir, ejecuta=False):
    iconos = any(n.get("icono") for n in ir.get("nodos", []))
    try:
        installed = importlib.metadata.version("diagrams")
        if installed != DIAGRAMS_VERSION:
            return (f"diagrams {installed} instalado; export exige exactamente "
                    f"{DIAGRAMS_VERSION} (dependencia pineada, ADR-006)")
    except importlib.metadata.PackageNotFoundError:
        if ejecuta or iconos:
            return (f"diagrams ausente; codegen/export con iconos y toda ejecución "
                    f"exigen diagrams=={DIAGRAMS_VERSION} "
                    f"(pip install diagrams=={DIAGRAMS_VERSION})")
    return None


def _load_valid(ir_path):
    ir = load_ir(ir_path)
    errs = validate_ir(ir)
    if errs:
        raise ValueError("IR inválido: " + "; ".join(errs))
    tipo = ir.get("tipo")
    if tipo not in TIPOS_EXPORTABLES:
        raise ValueError(f"tipo '{tipo}' no exportable vía Diagrams "
                         f"(solo {', '.join(sorted(TIPOS_EXPORTABLES))} = D2/D3/D5); "
                         "el HTML interactivo es la vista gobernada para los demás")
    return ir


def _lock_path(out_dir):
    return Path(out_dir) / LOCK_NAME


def _read_lock(out_dir):
    path = _lock_path(out_dir)
    if not path.is_file():
        return {"diagrams_version": DIAGRAMS_VERSION, "exports": {}}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cmd_codegen(ir_path, out=None, formatos=("png", "svg", "pdf")):
    ir_path = Path(ir_path).resolve()
    ir = _load_valid(ir_path)
    err = _deps_error(ir)
    if err:
        print(f"DEGRADADO: {err}", file=sys.stderr)
        return 2
    out_dir = exports_dir(ir_path, out)
    out_dir.mkdir(parents=True, exist_ok=True)
    script = out_dir / f"{ir_stem(ir_path)}.export.py"
    script.write_text(codegen(ir, ir_path.name, ir_stem(ir_path), formatos),
                      encoding="utf-8", newline="\n")
    print(f"OK: script derivado en {script} (no se edita a mano; se regenera desde el IR)")
    return 0


def cmd_export(ir_path, out=None, formatos=("png", "svg", "pdf")):
    ir_path = Path(ir_path).resolve()
    ir = _load_valid(ir_path)
    err = _deps_error(ir, ejecuta=True)
    if err:
        print(f"DEGRADADO: {err}", file=sys.stderr)
        return 2
    if not shutil.which("dot"):
        print("DEGRADADO: Graphviz (dot) ausente — exports omitidos; validar y "
              "renderizar HTML no lo requieren. Instalar: winget install "
              "Graphviz.Graphviz · brew install graphviz · apt install graphviz",
              file=sys.stderr)
        return 2
    out_dir = exports_dir(ir_path, out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = ir_stem(ir_path)
    script = out_dir / f"{stem}.export.py"
    script.write_text(codegen(ir, ir_path.name, stem, formatos),
                      encoding="utf-8", newline="\n")
    import subprocess  # perezoso: ausente en runtimes WASM (playground Pyodide)
    proc = subprocess.run([sys.executable, str(script)], cwd=out_dir,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    if proc.returncode != 0:
        print(f"ERROR: Diagrams/Graphviz falló:\n{(proc.stderr or proc.stdout)[-800:]}",
              file=sys.stderr)
        return 1
    archivos = {}
    faltantes = []
    for fmt in formatos:
        f = out_dir / f"{stem}.{fmt}"
        if f.is_file():
            archivos[f.name] = sha256(f)
        else:
            faltantes.append(f.name)
    if faltantes:
        print(f"ERROR: Graphviz no produjo: {', '.join(faltantes)}", file=sys.stderr)
        return 1
    lock = _read_lock(out_dir)
    entradas = dict(lock.get("exports", {}))
    entradas[ir_path.name] = {
        "ir_sha256": ir_sha256(ir_path),
        "formatos": list(formatos),
        "script": script.name,
        "archivos": archivos,
    }
    new_lock = {"diagrams_version": DIAGRAMS_VERSION,
                "exports": dict(sorted(entradas.items()))}
    _lock_path(out_dir).write_text(
        json.dumps(new_lock, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(f"OK: {len(archivos)} export(s) en {out_dir} — vistas derivadas del IR; "
          f"el recibo sigue emitiéndose sobre {ir_path.name}")
    for nombre in archivos:
        print(f"  + {nombre}")
    return 0


def cmd_check(ir_path, out=None):
    ir_path = Path(ir_path).resolve()
    out_dir = exports_dir(ir_path, out)
    lock = _read_lock(out_dir)
    entrada = (lock.get("exports") or {}).get(ir_path.name)
    if not entrada:
        print(f"OK: {ir_path.name} sin exports (capacidad opcional; "
              "export --ir <archivo> con Graphviz y diagrams instalados)")
        return 0
    errs = []
    if lock.get("diagrams_version") != DIAGRAMS_VERSION:
        errs.append(f"lock declara Diagrams {lock.get('diagrams_version')!r}; "
                    f"se exige {DIAGRAMS_VERSION}")
    if entrada.get("ir_sha256") != ir_sha256(ir_path):
        errs.append("el IR cambió desde el último export — re-exportar "
                    "(diagram_export.py export --ir <archivo>)")
    script = out_dir / entrada.get("script", "")
    if not script.is_file():
        errs.append(f"falta el script derivado {script.name}")
    for nombre, esperado in (entrada.get("archivos") or {}).items():
        f = out_dir / nombre
        if not f.is_file():
            errs.append(f"falta {nombre}")
        elif sha256(f) != esperado:
            errs.append(f"{nombre}: SHA-256 no coincide (archivo modificado a mano?)")
    if errs:
        print("EXPORTS CON DRIFT:", file=sys.stderr)
        for e in errs:
            print(f"- {e}", file=sys.stderr)
        return 1
    print(f"OK: exports de {ir_path.name} vigentes (IR y {len(entrada.get('archivos', {}))} "
          "archivo(s) sin drift; Diagrams/Graphviz no requeridos para check)")
    return 0


def cmd_dotcodegen(ir_path, out=None):
    """Escribe el DOT derivado del IR (stdlib puro; alimenta dot CLI y WASM)."""
    ir_path = Path(ir_path).resolve()
    ir = _load_valid(ir_path)
    out_dir = exports_dir(ir_path, out)
    out_dir.mkdir(parents=True, exist_ok=True)
    dot_file = out_dir / f"{ir_stem(ir_path)}.dot"
    dot_file.write_text(dot_source(ir, ir_stem(ir_path)), encoding="utf-8", newline="\n")
    print(f"OK: DOT derivado en {dot_file} (vista derivada; renderizar con dot o WASM)")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Exports estáticos derivados del IR vía Diagrams")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("export", "codegen", "check", "dotcodegen"):
        p = sub.add_parser(name)
        p.add_argument("--ir", required=True)
        p.add_argument("--out", default=None)
        if name in ("export", "codegen"):
            p.add_argument("--formatos", default="png,svg,pdf",
                           help="lista separada por comas (png,svg,pdf,jpg,dot)")
    args = parser.parse_args(argv)
    formatos = tuple(f.strip() for f in getattr(args, "formatos", "").split(",") if f.strip())
    for f in formatos:
        if f not in FORMATOS_VALIDOS:
            print(f"ERROR: formato '{f}' no soportado ({', '.join(FORMATOS_VALIDOS)})",
                  file=sys.stderr)
            return 1
    try:
        if args.cmd == "export":
            return cmd_export(args.ir, args.out, formatos)
        if args.cmd == "codegen":
            return cmd_codegen(args.ir, args.out, formatos)
        if args.cmd == "dotcodegen":
            return cmd_dotcodegen(args.ir, args.out)
        return cmd_check(args.ir, args.out)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
