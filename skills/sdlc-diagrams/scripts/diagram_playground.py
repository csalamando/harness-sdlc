#!/usr/bin/env python3
"""diagram_playground.py — Playground IR del arnés dentro del portal (Fase 3, propuesta 02).

emit   [--spec DIR]   Genera spec/portal/paginas/playground.html (determinista) y la
                      registra en el portal. La página embebe el SOURCE REAL de
                      diagram_ir.py / diagram_export.py (derivación, nunca copia a
                      mano) y los iconos cacheados del proyecto (base64).
vendor [--spec DIR]   Descarga los runtimes pineados (Pyodide + Graphviz WASM) a
                      spec/portal/vendor/ con lock SHA-256 (mismo patrón que
                      diagram_icons.py: dependencia interna vendorizada, ADR-006).
check  [--spec DIR]   Anti-drift: página regenerada == página en disco; hashes del
                      vendor contra su lock (vendor ausente = OK, capacidad opcional).

Filosofía portal (file://-first): el portal sigue funcionando offline; SOLO el
playground exige servir por HTTP (los runtimes WASM no cargan desde file://).
La página degrada con aviso claro — nunca bloquea ni rompe el resto del portal.

Los exports del playground son BORRADORES sin recibo (marca de agua en el SVG);
la vista gobernada sigue siendo el HTML derivado del IR con su cadena de auditoría.

Exit: 0 OK · 1 drift / error de contenido.
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

PYODIDE_VERSION = "314.0.8"
HPCC_GV_VERSION = "1.29.2"
VENDOR_ASSETS = {
    "pyodide/pyodide.js":
        f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.js",
    "pyodide/pyodide.asm.mjs":
        f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.asm.mjs",
    "pyodide/pyodide.asm.wasm":
        f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide.asm.wasm",
    "pyodide/python_stdlib.zip":
        f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/python_stdlib.zip",
    "pyodide/pyodide-lock.json":
        f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full/pyodide-lock.json",
    "graphviz/index.js":
        "https://cdn.jsdelivr.net/npm/@hpcc-js/wasm-graphviz"
        f"@{HPCC_GV_VERSION}/dist/index.js",
}

PAGE_NAME = "playground.html"

# Bootstrap que corre DENTRO de Pyodide: importa los scripts reales del arnés
# escritos al FS virtual y expone validación/render/DOT como funciones JSON.
BOOT_PY = r'''
import json as _json
import sys as _sys
if "/pg" not in _sys.path:
    _sys.path.insert(0, "/pg")
import diagram_ir
import diagram_export


def _prep(ir):
    if "kind" not in ir:
        ir["kind"] = "sequence" if "participantes" in ir else "flow"
    ir["_base_dir"] = "/pg"
    return ir


def pg_validate(src):
    ir = _prep(_json.loads(src))
    errs = diagram_ir.validate_ir(ir) + diagram_ir.icon_errors(ir)
    return _json.dumps(errs, ensure_ascii=False)


def pg_render(src):
    return diagram_ir.render(_prep(_json.loads(src)))


def pg_dot(src):
    return diagram_export.dot_source(_prep(_json.loads(src)))
'''

# IR de ejemplo: sin iconos para validar/renderizar incluso con la caché vacía.
EJEMPLO_IR = {
    "kind": "flow",
    "tipo": "container",
    "titulo": "Ejemplo — API de pedidos",
    "bandas": "hulls",
    "grupos": {"Boundary: Cliente": "#60a5fa", "Boundary: AWS": "#a78bfa"},
    "nodos": [
        {"id": "web", "titulo": "SPA", "sub": "React", "tipo": "ui",
         "grupo": "Boundary: Cliente", "ubicacion": "Navegador"},
        {"id": "api", "titulo": "API pedidos", "sub": "FastAPI", "tipo": "service",
         "grupo": "Boundary: AWS", "ubicacion": "AWS"},
        {"id": "db", "titulo": "PostgreSQL", "tipo": "db",
         "grupo": "Boundary: AWS", "ubicacion": "AWS"},
    ],
    "aristas": [
        {"desde": "web", "hasta": "api", "label": "HTTPS"},
        {"desde": "api", "hasta": "db", "label": "SQL"},
    ],
}

PAGE_CSS_EXTRA = (
    ".pg-aviso{background:var(--card-bg);border:1px solid var(--panel-bd);"
    "border-left:4px solid var(--accent);border-radius:8px;padding:.7rem 1rem;"
    "margin:.6rem 0 1rem;font-size:.88rem}"
    ".pg-grid{display:grid;grid-template-columns:minmax(380px,44%) 1fr;gap:1rem}"
    "@media(max-width:900px){.pg-grid{grid-template-columns:1fr}}"
    ".pg-toolbar{display:flex;flex-wrap:wrap;gap:.4rem;margin-bottom:.5rem}"
    ".pg-toolbar button{background:var(--card-bg);border:1px solid var(--panel-bd);"
    "color:var(--fg);border-radius:7px;padding:.35rem .7rem;font-size:.82rem;cursor:pointer}"
    ".pg-toolbar button:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}"
    ".pg-toolbar button:disabled{opacity:.45;cursor:not-allowed}"
    "#pg-ir{width:100%;min-height:420px;box-sizing:border-box;background:var(--panel-bg);"
    "color:var(--fg);border:1px solid var(--panel-bd);border-radius:10px;padding:.8rem;"
    "font-family:ui-monospace,'Cascadia Code',Consolas,monospace;font-size:.82rem;"
    "line-height:1.5;resize:vertical}"
    ".pg-status{white-space:pre-wrap;font-size:.8rem;color:var(--sub);margin:.5rem 0;min-height:1.2em}"
    ".pg-status.bad{color:#dc2626}"
    "#pg-frame{width:100%;height:640px;border:1px solid var(--panel-bd);border-radius:10px;"
    "background:var(--card-bg);box-sizing:border-box}"
    ".pg-paleta-wrap{margin-top:.8rem;font-size:.85rem}"
    ".pg-paleta{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));"
    "gap:.4rem;max-height:260px;overflow-y:auto;margin-top:.5rem}"
    ".pg-ico{display:flex;align-items:center;gap:.45rem;background:var(--card-bg);"
    "border:1px solid var(--panel-bd);border-radius:7px;padding:.3rem .5rem;cursor:pointer;"
    "font-size:.72rem;color:var(--fg);text-align:left}"
    ".pg-ico:hover{border-color:var(--accent)}"
    ".pg-ico img{width:22px;height:22px;object-fit:contain;flex:none}"
    ".pg-ico span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
    "#pg-busca{width:100%;box-sizing:border-box;margin-top:.5rem;background:var(--panel-bg);"
    "color:var(--fg);border:1px solid var(--panel-bd);border-radius:7px;padding:.4rem .6rem;"
    "font-size:.85rem}"
    ".pg-empty{color:var(--muted-aa);font-size:.8rem;padding:.5rem}"
)

# Cuerpo de la página. __PAYLOAD__ se sustituye por el JSON embebido (sources
# reales + iconos + ejemplo); __APPJS__ por el JS de la aplicación.
PAGE_BODY = r"""
<h1>Playground IR de diagramas</h1>
<div class="pnote">Validación y render en vivo con el <code>diagram_ir.py</code> real del
arnés (Pyodide, en tu navegador; nada sale de la máquina). Los exports SVG/PNG son
<strong>borradores sin recibo</strong> — la vista gobernada se deriva del IR con
<code>diagram_ir.py render</code> y su cadena de auditoría.</div>
<div id="pg-aviso" class="pg-aviso" hidden></div>
<div class="pg-grid">
  <div>
    <div class="pg-toolbar">
      <button id="pg-btn-render" disabled>Validar y renderizar</button>
      <button id="pg-btn-svg" disabled>Exportar SVG</button>
      <button id="pg-btn-png" disabled>Exportar PNG</button>
      <button id="pg-btn-share">Copiar enlace</button>
      <button id="pg-btn-ejemplo">Restablecer ejemplo</button>
    </div>
    <textarea id="pg-ir" spellcheck="false"></textarea>
    <div id="pg-status" class="pg-status">iniciando…</div>
    <details class="pg-paleta-wrap">
      <summary>Paleta de iconos Diagrams (click = copiar ID canónico)</summary>
      <input id="pg-busca" type="search" placeholder="filtrar (aws, k8s, ec2…)">
      <div id="pg-paleta" class="pg-paleta"></div>
    </details>
  </div>
  <div><iframe id="pg-frame" title="Vista del diagrama"></iframe></div>
</div>
<script>window.PG_PAYLOAD=__PAYLOAD__;</script>
<script>__APPJS__</script>
"""

PAGE_JS_APP = r"""
(function(){
"use strict";
var P = window.PG_PAYLOAD || {};
function $(id){ return document.getElementById(id); }
var ta = $('pg-ir'), frame = $('pg-frame'), status = $('pg-status'), aviso = $('pg-aviso');
var btnRender = $('pg-btn-render'), btnSvg = $('pg-btn-svg'), btnPng = $('pg-btn-png');
var btnShare = $('pg-btn-share'), btnEjemplo = $('pg-btn-ejemplo');
var py = null, gvPromise = null;

function setStatus(msg, bad){
  status.textContent = msg;
  status.classList.toggle('bad', !!bad);
}
function showAviso(html){ aviso.hidden = false; aviso.innerHTML = html; }

function copyText(txt, okMsg){
  function done(){ setStatus(okMsg); }
  if(navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(txt).then(done, function(){ fallback(); });
  } else { fallback(); }
  function fallback(){
    var t = document.createElement('textarea');
    t.value = txt; document.body.appendChild(t); t.select();
    try{ document.execCommand('copy'); done(); }catch(e){ setStatus(txt); }
    t.remove();
  }
}

/* ── IR inicial: hash #ir= (enlace compartido) o ejemplo ── */
function decodeHash(){
  try{
    var m = /#ir=([A-Za-z0-9_-]+)/.exec(location.hash || '');
    if(!m) return null;
    var b = m[1].replace(/-/g, '+').replace(/_/g, '/');
    while(b.length % 4) b += '=';
    return decodeURIComponent(escape(atob(b)));
  }catch(e){ return null; }
}
ta.value = decodeHash() || JSON.stringify(P.ejemplo, null, 2);

/* ── Carga del runtime (Pyodide vendorizado en el proyecto) ── */
function loadScript(src){
  return new Promise(function(res, rej){
    var s = document.createElement('script');
    s.src = src; s.onload = res;
    s.onerror = function(){ rej(new Error('no se pudo cargar ' + src)); };
    document.head.appendChild(s);
  });
}
function b64bytes(b64){
  var bin = atob(b64), n = bin.length, u8 = new Uint8Array(n);
  for(var i = 0; i < n; i++) u8[i] = bin.charCodeAt(i);
  return u8;
}
function writeAssets(){
  py.FS.mkdirTree('/pg');
  py.FS.writeFile('/pg/diagram_ir.py', P.src_ir);
  py.FS.writeFile('/pg/diagram_export.py', P.src_export);
  var icons = P.icons || {}, ids = Object.keys(icons);
  py.FS.mkdirTree('/pg/icons');
  ids.forEach(function(id){
    var rel = icons[id].rel, parts = rel.split('/');
    if(parts.length > 1) py.FS.mkdirTree('/pg/icons/' + parts.slice(0, -1).join('/'));
    py.FS.writeFile('/pg/icons/' + rel, b64bytes(icons[id].b64));
  });
  return ids.length;
}

/* ── Validación / render con el diagram_ir.py real ── */
function validateNow(){
  try{ JSON.parse(ta.value); }
  catch(e){ return ['JSON inválido: ' + e.message]; }
  if(!py) return ['runtime no listo'];
  try{ return JSON.parse(py.globals.get('pg_validate')(ta.value)); }
  catch(e){ return ['error del runtime: ' + e]; }
}
function renderNow(){
  var errs = validateNow();
  if(errs.length){ setStatus('IR inválido:\n• ' + errs.join('\n• '), true); return; }
  try{
    frame.srcdoc = py.globals.get('pg_render')(ta.value);
    setStatus('OK — validado y renderizado con el diagram_ir.py real (Pyodide '
              + (P.pyodide || '') + ', stdlib local).');
  }catch(e){ setStatus('render falló: ' + e, true); }
}

/* ── Export borrador con Graphviz WASM (sin iconos; marca BORRADOR) ── */
function ensureGv(){
  if(!gvPromise){
    gvPromise = import('../vendor/graphviz/index.js').then(function(m){
      return m.Graphviz.load();
    });
  }
  return gvPromise;
}
function watermark(svg){
  var t = '<text x="10" y="98%" font-family="system-ui,sans-serif" font-size="13" '
        + 'fill="#b45309" fill-opacity="0.9">BORRADOR — sin recibo (playground, no gobernado)</text>';
  return svg.replace('</svg>', t + '</svg>');
}
function download(name, content, mime){
  var blob = content instanceof Blob ? content
                                     : new Blob([content], {type: mime || 'application/octet-stream'});
  var a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name;
  document.body.appendChild(a); a.click();
  setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 600);
}
function svgToPng(svg){
  return new Promise(function(res, rej){
    var img = new Image();
    var url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
    img.onload = function(){
      try{
        var c = document.createElement('canvas');
        c.width = Math.max(1, img.width * 2); c.height = Math.max(1, img.height * 2);
        var ctx = c.getContext('2d');
        ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, c.width, c.height);
        ctx.drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        c.toBlob(function(b){ b ? res(b) : rej(new Error('toBlob devolvió null')); }, 'image/png');
      }catch(e){ rej(e); }
    };
    img.onerror = function(){ URL.revokeObjectURL(url); rej(new Error('SVG no rasterizable')); };
    img.src = url;
  });
}
function exportFmt(fmt){
  var errs = validateNow();
  if(errs.length){ setStatus('Corrige el IR antes de exportar:\n• ' + errs.join('\n• '), true); return; }
  setStatus('generando ' + fmt.toUpperCase() + ' con Graphviz WASM…');
  var dot;
  try{ dot = py.globals.get('pg_dot')(ta.value); }
  catch(e){ setStatus('DOT falló: ' + e, true); return; }
  ensureGv().then(function(g){
    var svg = watermark(g.layout(dot, 'svg', 'dot'));
    if(fmt === 'svg'){
      download('diagrama-borrador.svg', svg, 'image/svg+xml');
      return null;
    }
    return svgToPng(svg).then(function(b){ download('diagrama-borrador.png', b); });
  }).then(function(){
    setStatus('Export ' + fmt.toUpperCase() + ' descargado (marca BORRADOR — sin recibo).');
  }).catch(function(e){ setStatus('export falló: ' + e, true); });
}

/* ── Enlace compartible: el IR viaja en el hash, sin backend ── */
btnShare.onclick = function(){
  var b = btoa(unescape(encodeURIComponent(ta.value)))
            .replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  try{ history.replaceState(null, '', '#ir=' + b); }catch(e){}
  copyText(location.href.split('#')[0] + '#ir=' + b,
           'Enlace copiado — el IR viaja en el hash de la URL (sin backend).');
};
btnEjemplo.onclick = function(){
  ta.value = JSON.stringify(P.ejemplo, null, 2);
  renderNow();
};
btnRender.onclick = renderNow;
btnSvg.onclick = function(){ exportFmt('svg'); };
btnPng.onclick = function(){ exportFmt('png'); };

/* ── Paleta de iconos cacheados en el proyecto ── */
function buildPalette(){
  var wrap = $('pg-paleta'), icons = P.icons || {}, ids = Object.keys(icons).sort();
  if(!ids.length){
    wrap.innerHTML = '<div class="pg-empty">Sin iconos en caché. Ejecuta '
      + '<code>diagram_icons.py sync --ir &lt;archivo&gt;</code> en el proyecto y '
      + 're-emite esta página (<code>diagram_playground.py emit</code>).</div>';
    return;
  }
  var frag = document.createDocumentFragment();
  ids.forEach(function(id){
    var b = document.createElement('button');
    b.className = 'pg-ico'; b.type = 'button';
    b.setAttribute('data-id', id); b.title = id + ' — click para copiar';
    var img = document.createElement('img');
    img.src = 'data:image/png;base64,' + icons[id].b64; img.alt = '';
    var span = document.createElement('span'); span.textContent = id;
    b.appendChild(img); b.appendChild(span);
    b.onclick = function(){
      copyText(id, 'ID copiado: ' + id + ' — úsalo como "icono" en un nodo flow.');
    };
    frag.appendChild(b);
  });
  wrap.appendChild(frag);
  $('pg-busca').addEventListener('input', function(){
    var q = this.value.toLowerCase();
    Array.prototype.forEach.call(wrap.children, function(el){
      el.style.display = el.getAttribute('data-id').indexOf(q) >= 0 ? '' : 'none';
    });
  });
}
buildPalette();

/* ── Arranque con degradación elegante (filosofía del portal) ── */
function boot(){
  if(location.protocol === 'file:'){
    showAviso('<b>Modo lectura.</b> El playground necesita HTTP: los runtimes WASM no '
      + 'cargan desde <code>file://</code>. Sirve el portal con '
      + '<code>python -m http.server -d spec/portal</code> y abre '
      + '<code>http://localhost:8000/</code>. El editor y la paleta siguen disponibles; '
      + 'el resto del portal funciona igual sin servidor.');
    setStatus('sin runtime (file://) — edición disponible, validación/render desactivados.');
    return;
  }
  loadScript('../vendor/pyodide/pyodide.js').then(function(){
    setStatus('cargando Pyodide ' + (P.pyodide || '') + ' (primera vez lee ~14 MB del vendor local)…');
    return loadPyodide({indexURL: '../vendor/pyodide/'});
  }).then(function(instance){
    py = instance;
    var n = writeAssets();
    return py.runPythonAsync(P.boot).then(function(){ return n; });
  }).then(function(n){
    btnRender.disabled = false; btnSvg.disabled = false; btnPng.disabled = false;
    setStatus('runtime listo (' + n + ' iconos en /pg/icons).');
    renderNow();
  }).catch(function(e){
    showAviso('<b>Runtime no disponible.</b> ' + String(e) + ' — ejecuta '
      + '<code>python skills/sdlc-diagrams/scripts/diagram_playground.py vendor</code> '
      + 'en el proyecto para descargar los runtimes pineados (Pyodide + Graphviz WASM).');
    setStatus('sin runtime — edición disponible, validación/render desactivados.');
  });
}
boot();
})();
"""


# ── Utilidades ────────────────────────────────────────────────────────────────

def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fetch_bytes(url):
    """Descarga un asset (único punto de red; el self-test lo sustituye)."""
    with urllib.request.urlopen(url, timeout=180) as resp:
        return resp.read()


def vendor_dir(spec_dir):
    return Path(spec_dir) / "portal" / "vendor"


def _portal_lib():
    scripts = str(Path(__file__).resolve().parent.parent.parent
                  / "sdlc-orchestrator" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import portal_lib
    return portal_lib


def _collect_icons(spec_dir):
    """Iconos cacheados del proyecto → {id: {rel, b64}} para embeber/paletizar."""
    base = Path(spec_dir) / "diagrams" / "icons"
    icons = {}
    if base.is_dir():
        for p in sorted(base.rglob("*.png")):
            rel = p.relative_to(base).as_posix()
            icons[rel[:-4].replace("/", ".")] = {
                "rel": rel,
                "b64": base64.b64encode(p.read_bytes()).decode("ascii"),
            }
    return icons


def build_page(spec_dir):
    """Página determinista: mismo harness + mismos iconos ⇒ mismo HTML."""
    scripts = Path(__file__).resolve().parent
    payload = {
        "pyodide": PYODIDE_VERSION,
        "graphviz_wasm": HPCC_GV_VERSION,
        "src_ir": (scripts / "diagram_ir.py").read_text(encoding="utf-8"),
        "src_export": (scripts / "diagram_export.py").read_text(encoding="utf-8"),
        "boot": BOOT_PY,
        "ejemplo": EJEMPLO_IR,
        "icons": _collect_icons(spec_dir),
    }
    data = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).replace("</", "<\\/")
    app_js = PAGE_JS_APP.replace("</", "<\\/")
    body = PAGE_BODY.replace("__PAYLOAD__", data).replace("__APPJS__", app_js)
    return _portal_lib().page_wrap("Playground IR — diagramas del arnés", body,
                                   page_id="playground",
                                   extra_css=PAGE_CSS_EXTRA)


def _page_path(spec_dir):
    return Path(_portal_lib().paginas_dir(spec_dir)) / PAGE_NAME


# ── Comandos ──────────────────────────────────────────────────────────────────

def cmd_emit(spec_dir):
    pl = _portal_lib()
    out = _page_path(spec_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    html = build_page(spec_dir)
    out.write_text(html, encoding="utf-8", newline="\n")
    pid = pl.register(spec_dir, origen="diagram_playground", kind="herramienta",
                      ruta=str(out), titulo="Playground IR de diagramas",
                      categoria="arquitectura", grupo="diagramas",
                      tags=["playground", "ir", "diagramas", "pyodide", "graphviz"],
                      texto="Editor IR en vivo: valida y renderiza con el "
                            "diagram_ir.py real (Pyodide), paleta de iconos y "
                            "exports SVG/PNG borrador con Graphviz WASM.")
    n = pl.rebuild_index(spec_dir)
    print(f"OK {out} ({len(html)} bytes) · registrado en portal '{pid}' ({n} items)")
    return 0


def cmd_vendor(spec_dir):
    vd = vendor_dir(spec_dir)
    vd.mkdir(parents=True, exist_ok=True)
    lock_path = vd / "lock.json"
    prev_assets = {}
    if lock_path.is_file():
        try:
            prev_assets = json.loads(lock_path.read_text(
                encoding="utf-8")).get("assets", {})
        except (OSError, ValueError):
            prev_assets = {}
    assets, descargados, reusados = {}, 0, 0
    for rel in sorted(VENDOR_ASSETS):
        dest = vd / rel
        prev = prev_assets.get(rel, {})
        if dest.is_file() and prev.get("sha256") == sha256_file(dest):
            assets[rel] = prev
            reusados += 1
            continue
        data = fetch_bytes(VENDOR_ASSETS[rel])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        assets[rel] = {"url": VENDOR_ASSETS[rel], "bytes": len(data),
                       "sha256": hashlib.sha256(data).hexdigest()}
        descargados += 1
        print(f"  descargado {rel} ({len(data)} bytes)")
    lock = {"pyodide_version": PYODIDE_VERSION,
            "hpcc_wasm_graphviz_version": HPCC_GV_VERSION,
            "assets": assets}
    lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2,
                                    sort_keys=True) + "\n",
                         encoding="utf-8", newline="\n")
    print(f"OK vendor {vd} ({len(assets)} assets: {descargados} descargados, "
          f"{reusados} vigentes)")
    return 0


def cmd_check(spec_dir):
    out = _page_path(spec_dir)
    if not out.is_file():
        print(f"DRIFT: {out} no existe — ejecuta diagram_playground.py emit")
        return 1
    if build_page(spec_dir) != out.read_text(encoding="utf-8"):
        print(f"DRIFT: {out} desactualizada (harness o iconos cambiaron) — "
              "re-emite con diagram_playground.py emit")
        return 1
    lock_path = vendor_dir(spec_dir) / "lock.json"
    if not lock_path.is_file():
        print("OK página sin drift · vendor sin instalar (capacidad opcional)")
        return 0
    errores = []
    try:
        assets = json.loads(lock_path.read_text(encoding="utf-8")).get("assets", {})
    except ValueError:
        assets = {}
        errores.append("lock.json corrupto")
    for rel, meta in sorted(assets.items()):
        f = vendor_dir(spec_dir) / rel
        if not f.is_file():
            errores.append(f"{rel}: archivo ausente")
        elif sha256_file(f) != meta.get("sha256"):
            errores.append(f"{rel}: SHA-256 no coincide con el lock")
    if errores:
        print("DRIFT vendor:\n" + "\n".join(f"  - {e}" for e in errores))
        return 1
    print(f"OK página sin drift · vendor íntegro ({len(assets)} assets)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("emit", "vendor", "check"))
    ap.add_argument("--spec", default="spec",
                    help="directorio spec del proyecto (default: spec)")
    args = ap.parse_args(argv)
    spec_dir = Path(args.spec).resolve()
    if args.cmd == "emit":
        return cmd_emit(spec_dir)
    if args.cmd == "vendor":
        return cmd_vendor(spec_dir)
    return cmd_check(spec_dir)


if __name__ == "__main__":
    sys.exit(main())
