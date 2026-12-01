#!/usr/bin/env python3
"""diagram_drift.py — vista derivada "diseño vs observado" en el portal (v2.39).

emit  --diseno A.ir.json --observado B.ir.json [--spec DIR] [--out FILE]
check --diseno A.ir.json --observado B.ir.json [--spec DIR]   (anti-drift página)
gate  --diseno A.ir.json --observado B.ir.json   (exit 1 si hay observado no aprobado)

Compara el IR de DISEÑO (aprobado, con recibo) con el IR OBSERVADO (importado
por k8s_import.py) y emite una página del portal: chips de resumen, tabla de
hallazgos y ambos diagramas lado a lado. Semántica de revisión arquitectónica:

  VERDE  conforme           — presente y equivalente en ambos
  ÁMBAR  en diseño sin desplegar | distinto — planeado no realizado, o deriva de atributos
  ROJO   observado no aprobado — desplegado sin pasar por el diseño

El emparejamiento es por TÍTULO normalizado (los ids difieren entre diseño y
observado por construcción). La página es una VISTA DERIVADA sin recibo: solo
lectura sobre los dos IR fuente; la deriva se resuelve actualizando el diseño
(nuevo recibo) o corrigiendo el despliegue. Determinista: mismos IR ⇒ misma
página. Stdlib puro.

Exit: 0 OK · 1 drift/contenido · gate: 1 si hay hallazgos rojos.
"""
import argparse
import html as _html
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagram_ir import load_ir, render  # noqa: E402

PAGE_NAME = "diff-despliegue.html"

# Atributos de nodo que cuentan como deriva. Grupo/detalle/icono son
# presentación o prosa del diseño; sub es libre en diseño y kind en observado.
ATTRS_NODO = ("tipo", "ubicacion")

_CSS = (
    ".chips{display:flex;flex-wrap:wrap;gap:.5rem;margin:.6rem 0 1rem}"
    ".chip{border-radius:999px;padding:.25rem .8rem;font-size:.8rem;font-weight:600;"
    "border:1px solid var(--panel-bd)}"
    ".chip.v{background:#34d39922;color:#34d399;border-color:#34d39955}"
    ".chip.a{background:#fbbf2422;color:#fbbf24;border-color:#fbbf2455}"
    ".chip.r{background:#fb718522;color:#fb7185;border-color:#fb718555}"
    ".badge{display:inline-block;border-radius:6px;padding:.08em .5em;font-size:.75rem;"
    "font-weight:600;white-space:nowrap}"
    ".badge.v{background:#34d39922;color:#34d399}.badge.a{background:#fbbf2422;color:#fbbf24}"
    ".badge.r{background:#fb718522;color:#fb7185}"
    ".dd-cols{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1rem}"
    "@media(max-width:900px){.dd-cols{grid-template-columns:1fr}}"
    ".dd-cols iframe{width:100%;height:520px;border:1px solid var(--panel-bd);"
    "border-radius:10px;background:var(--card-bg)}"
    ".dd-cols h3{margin:0 0 .4rem}"
)


def _norm(t):
    return re.sub(r"[^a-z0-9]+", "", str(t or "").lower())


def emparejar(dis, obs):
    """Empareja por título normalizado. Devuelve (nodos, aristas) clasificados.

    nodos: lista de {clase v|a|r, titulo, detalle}
    aristas: lista de {clase v|a|r, desc, detalle}
    """
    nodos_d = {}
    for n in dis.get("nodos", []):
        nodos_d.setdefault(_norm(n.get("titulo")), []).append(n)
    nodos_o = {}
    for n in obs.get("nodos", []):
        nodos_o.setdefault(_norm(n.get("titulo")), []).append(n)

    nodos = []
    for k in sorted(set(nodos_d) | set(nodos_o)):
        # Mismo título puede cubrir varios recursos (Deployment+Service+Ingress
        # "api-pedidos"): se emparejan por orden de kind; los sobrantes quedan
        # como hallazgos — nada desaparece silenciosamente de la comparación.
        ld = sorted(nodos_d.get(k, []), key=lambda n: str(n.get("sub", "")))
        lo = sorted(nodos_o.get(k, []), key=lambda n: str(n.get("sub", "")))
        for i in range(max(len(ld), len(lo))):
            d = ld[i] if i < len(ld) else None
            o = lo[i] if i < len(lo) else None
            ref = d or o
            titulo = ref.get("titulo", k)
            nombre = titulo + (f" ({ref.get('sub')})" if len(ld) + len(lo) > 1 else "")
            if d and not o:
                nodos.append({"clase": "a", "titulo": nombre,
                              "detalle": "en diseño, sin desplegar"})
            elif o and not d:
                nodos.append({"clase": "r", "titulo": nombre,
                              "detalle": "observado, no aprobado en diseño"})
            else:
                diffs = [f"{a}: {d.get(a) or '—'} → {o.get(a) or '—'}"
                         for a in ATTRS_NODO if (d.get(a) or "") != (o.get(a) or "")]
                if diffs:
                    nodos.append({"clase": "a", "titulo": nombre,
                                  "detalle": "distinto — " + "; ".join(diffs)})
                else:
                    nodos.append({"clase": "v", "titulo": nombre, "detalle": "conforme"})

    def _aristas(ir):
        titulos = {n["id"]: n.get("titulo", n["id"]) for n in ir.get("nodos", [])}
        out = {}
        for e in ir.get("aristas", []):
            # La etiqueta forma parte de la clave: varios recursos pueden
            # compartir título (Deployment+Service+Ingress "api-pedidos") y
            # sus relaciones no deben colapsar en una sola.
            clave = (_norm(titulos.get(e.get("desde"), e.get("desde"))),
                     _norm(titulos.get(e.get("hasta"), e.get("hasta"))),
                     _norm(e.get("label")))
            out.setdefault(clave, e.get("label", ""))
        return out

    ar_d, ar_o = _aristas(dis), _aristas(obs)
    aristas = []
    for clave in sorted(set(ar_d) | set(ar_o)):
        en_d, en_o = clave in ar_d, clave in ar_o
        desc = f"{clave[0]} → {clave[1]}" + (f" ({ar_o.get(clave) or ar_d.get(clave)})"
                                             if clave[2] else "")
        if en_d and not en_o:
            aristas.append({"clase": "a", "desc": desc,
                            "detalle": "relación en diseño, no desplegada"})
        elif en_o and not en_d:
            aristas.append({"clase": "r", "desc": desc,
                            "detalle": "relación observada, no aprobada en diseño"})
        else:
            aristas.append({"clase": "v", "desc": desc, "detalle": "conforme"})
    return nodos, aristas


def resumen(nodos, aristas):
    c = {"v": 0, "a": 0, "r": 0}
    for e in nodos + aristas:
        c[e["clase"]] += 1
    return c


def _esc(t):
    return _html.escape(str(t))


def build_page(dis_path, obs_path):
    """Página determinista: mismos IR (y mismo harness) ⇒ mismo HTML."""
    dis, obs = load_ir(dis_path), load_ir(obs_path)
    nodos, aristas = emparejar(dis, obs)
    c = resumen(nodos, aristas)
    sello = obs.get("origen", {})
    etiquetas = {"v": "conforme", "a": "revisar", "r": "no aprobado"}
    filas = ""
    for e in nodos + aristas:
        if e["clase"] == "v":
            continue
        filas += (f"<tr><td><span class='badge {e['clase']}'>"
                  f"{etiquetas[e['clase']]}</span></td>"
                  f"<td>{_esc(e.get('titulo', e.get('desc')))}</td>"
                  f"<td>{_esc(e['detalle'])}</td></tr>")
    if not filas:
        filas = ("<tr><td colspan='3'><span class='badge v'>conforme</span> "
                 "El despliegue observado refleja el diseño aprobado.</td></tr>")
    origen_html = ""
    if sello:
        origen_html = (f" · observado: {_esc(sello.get('herramienta', '?'))} desde "
                       f"<code>{_esc(sello.get('fuente', '?'))}</code> "
                       f"({_esc(sello.get('generado', '?'))})")
    body = f"""
<h1>Diseño vs observado — {_esc(dis.get('titulo', 'despliegue'))}</h1>
<div class="pnote">Vista derivada (solo lectura): diseño <code>{_esc(os.path.basename(str(dis_path)))}</code>
vs observado <code>{_esc(os.path.basename(str(obs_path)))}</code>{origen_html}.
La deriva se resuelve actualizando el diseño (nuevo recibo) o corrigiendo el despliegue.</div>
<div class="chips">
  <span class="chip v">{c['v']} conformes</span>
  <span class="chip a">{c['a']} a revisar</span>
  <span class="chip r">{c['r']} observados no aprobados</span>
</div>
<h2>Hallazgos</h2>
<table><tr><th>estado</th><th>elemento</th><th>detalle</th></tr>{filas}</table>
<h2>Diagramas</h2>
<div class="dd-cols">
  <div><h3>Diseño aprobado</h3><iframe title="diseño" srcdoc="{_html.escape(render(dis), quote=True)}"></iframe></div>
  <div><h3>Observado</h3><iframe title="observado" srcdoc="{_html.escape(render(obs), quote=True)}"></iframe></div>
</div>
"""
    scripts = str(Path(__file__).resolve().parent.parent.parent
                  / "sdlc-orchestrator" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import portal_lib
    return portal_lib.page_wrap(
        f"Diseño vs observado — {dis.get('titulo', 'despliegue')}", body,
        page_id="diff-despliegue", extra_css=_CSS)


def _page_path(spec_dir):
    scripts = str(Path(__file__).resolve().parent.parent.parent
                  / "sdlc-orchestrator" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import portal_lib
    return Path(portal_lib.paginas_dir(spec_dir)) / PAGE_NAME


def cmd_emit(dis, obs, spec_dir="spec", out=None):
    html = build_page(dis, obs)
    out_path = Path(out) if out else _page_path(Path(spec_dir).resolve())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8", newline="\n")
    dis_ir, obs_ir = load_ir(dis), load_ir(obs)
    nodos, aristas = emparejar(dis_ir, obs_ir)
    c = resumen(nodos, aristas)
    print(f"OK {out_path} ({len(html)} bytes) — {c['v']} conformes, "
          f"{c['a']} a revisar, {c['r']} observados no aprobados")
    if not out:
        try:
            scripts = str(Path(__file__).resolve().parent.parent.parent
                          / "sdlc-orchestrator" / "scripts")
            if scripts not in sys.path:
                sys.path.insert(0, scripts)
            import portal_lib
            sd = Path(spec_dir).resolve()
            pid = portal_lib.register(
                sd, origen="diagram_drift", kind="diagrama", ruta=str(out_path),
                titulo=f"Diseño vs observado — {dis_ir.get('titulo', 'despliegue')}",
                categoria="arquitectura", grupo="diagramas",
                tags=["drift", "deployment", "revision"],
                texto="Comparación diseño aprobado vs despliegue observado: "
                      "conformes, en diseño sin desplegar, observados no aprobados.")
            n = portal_lib.rebuild_index(sd)
            print(f"portal: registrado como '{pid}' ({n} items)")
        except Exception:
            pass
    return 0


def cmd_check(dis, obs, spec_dir="spec"):
    out_path = _page_path(Path(spec_dir).resolve())
    if not out_path.is_file():
        print(f"DRIFT: {out_path} no existe — ejecuta diagram_drift.py emit")
        return 1
    if build_page(dis, obs) != out_path.read_text(encoding="utf-8"):
        print(f"DRIFT: {out_path} desactualizada (los IR cambiaron) — re-emite")
        return 1
    print("OK página sin drift")
    return 0


def cmd_gate(dis, obs):
    nodos, aristas = emparejar(load_ir(dis), load_ir(obs))
    c = resumen(nodos, aristas)
    print(f"diseño-vs-observado: {c['v']} conformes, {c['a']} a revisar, "
          f"{c['r']} observados no aprobados")
    if c["r"]:
        print("GATE: hay elementos observados no aprobados en el diseño", file=sys.stderr)
        return 1
    print("GATE: sin deriva no aprobada")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("emit", "check", "gate"))
    ap.add_argument("--diseno", required=True, help="IR de diseño aprobado")
    ap.add_argument("--observado", required=True, help="IR observado (k8s_import)")
    ap.add_argument("--spec", default="spec")
    ap.add_argument("--out", help="ruta de salida (por defecto, página del portal)")
    args = ap.parse_args(argv)
    if args.cmd == "emit":
        return cmd_emit(args.diseno, args.observado, args.spec, args.out)
    if args.cmd == "check":
        return cmd_check(args.diseno, args.observado, args.spec)
    return cmd_gate(args.diseno, args.observado)


if __name__ == "__main__":
    sys.exit(main())
