#!/usr/bin/env python3
"""harness_doctor.py — Health check read-only del arnes SDLC instalado.

Verifica: skills instaladas, plantillas assets presentes, scripts ejecutables,
estructura spec/ del proyecto.

Desde v2.9 las expectativas (qué skills y qué scripts deben existir) se leen del
manifiesto derivado `assets/harness-manifest.yaml` — ya no hay listas quemadas que
se desactualizan. Si el manifiesto no existe (instalación antigua), degrada a las
listas mínimas históricas.

Uso: python3 harness_doctor.py [--skills-dir <ruta>] [--project-dir <ruta>]
     python3 harness_doctor.py --check-vendored [dir-scripts-del-proyecto]
Exit 0 si todo OK; 1 si hay problemas.

N5 (v2.22): --check-vendored compara por SHA-256 cada script vendorado en el
proyecto (por convención scripts/*.py) contra la release instalada del arnés.
Drift, patch local o script ajeno a la release = exit 1 (el gobernado no puede
editar al gobernante). Los scripts deben ejecutarse desde la instalación de
skills; si se vendoran por necesidad de CI, este check corre primero en CI.
"""
import os, sys, json, argparse, subprocess, re
import hashlib


def _sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def check_vendored(skills_dir, vendored_dir):
    """Compara scripts vendorados del proyecto contra la release instalada."""
    manifest = load_manifest(skills_dir)
    if not manifest:
        print("FALLO: sin manifiesto del arnés no hay release contra la que "
              "comparar (regenerar: manifest_check.py --write)")
        return 1
    release = {}  # nombre -> (skill, hash)
    for skill, scripts in manifest.items():
        for s in scripts:
            p = os.path.join(skills_dir, skill, "scripts", s)
            if os.path.isfile(p):
                release[s] = (skill, _sha256(p))
    if not os.path.isdir(vendored_dir):
        print(f"CHECK-VENDORED OK: {vendored_dir} no existe — el proyecto ejecuta "
              "los scripts desde la instalación (la forma preferida).")
        return 0
    fallos = []
    for f in sorted(os.listdir(vendored_dir)):
        if not f.endswith(".py"):
            continue
        vp = os.path.join(vendored_dir, f)
        if f not in release:
            fallos.append(f"{f}: NO pertenece a la release del arnés — script local "
                          "o retirado (eliminar o upstream-ear al arnés vía PR)")
            continue
        skill, h = release[f]
        if _sha256(vp) != h:
            fallos.append(f"{f}: DRIFT — difiere de la release instalada "
                          f"({skill}). Patch local o versión vieja: re-vendored "
                          "desde la instalación, nunca parchar.")
    if fallos:
        print(f"CHECK-VENDORED FALLA: {len(fallos)} script(s) vendorados con drift:")
        for x in fallos:
            print(f"  - {x}")
        print("El gobernado no puede editar al gobernante: el CI del proyecto no "
              "continúa hasta resolver el drift.")
        return 1
    n = len([f for f in os.listdir(vendored_dir) if f.endswith(".py")])
    print(f"CHECK-VENDORED OK: {n} script(s) vendorados idénticos a la release.")
    return 0

# Fallback histórico (pre-v2.9) si no hay manifiesto instalado.
EXPECTED_SKILLS = [
    "sdlc-orchestrator", "sdlc-product-owner", "sdlc-business-analyst", "sdlc-ux-designer",
    "sdlc-software-architect", "sdlc-security-engineer", "sdlc-data-engineer",
    "sdlc-backend-dev-tdd", "sdlc-frontend-dev-tdd", "sdlc-qa-automation",
    "sdlc-devops-engineer", "sdlc-cloud-engineer", "sdlc-sre",
    "sdlc-product-analyst", "sdlc-technical-writer", "sdlc-memory", "sdlc-diagrams",
    "sdlc-decision-engine", "sdlc-enterprise-architect",
    "sdlc-solution-architect", "sdlc-cloud-pricing",
]
ORCH_SCRIPTS = ["gate_checker.py", "context_packager.py", "spec_diff_impact.py",
                "decision_sizing.py", "advisor.py", "arch_signoff.py",
                "traceability_matrix.py", "receipt.py", "detect_stack.py", "authority_check.py",
                "code_intel.py", "spec_index.py", "skill_metrics.py", "sprint_review.py",
                "manifest_check.py"]
MEM_SCRIPTS = ["mem.py", "mem_mcp.py"]
DIAGRAM_SCRIPTS = ["diagram_render.py", "diagram_ir.py", "pipeline_diagram.py",
                   "diagram_catalog.py", "diagram_icons.py"]


def load_manifest(skills_dir):
    """Lee assets/harness-manifest.yaml del orquestador (formato plano generado).
    Devuelve {skill: [scripts]} o None si no existe."""
    path = os.path.join(skills_dir, "sdlc-orchestrator", "assets", "harness-manifest.yaml")
    if not os.path.isfile(path):
        return None
    scripts, current = {}, None
    for line in open(path, encoding="utf-8"):
        m = re.match(r"  - name: (\S+)", line)
        if m:
            current = m.group(1); scripts[current] = []
        elif line.startswith("    scripts:") and current:
            scripts[current] = re.findall(r"[\w.-]+\.py", line)
    return scripts or None

def check(ok_list, label, ok, detail=""):
    ok_list.append(ok)
    print(f"  {'OK ' if ok else 'FALTA'} {label} {detail}")


DIAGRAMS_PIN = "0.25.1"
KUBEDIAGRAMS_PIN = "0.9.0"


def pinned_deps_status():
    """Estado de las dependencias internas pineadas (ADR-006).

    Informativo: su ausencia degrada capacidades (exports PNG/SVG/PDF, sync de
    iconos) pero nunca el gobierno — validar y renderizar HTML son stdlib puro.
    """
    import shutil as _s
    import subprocess as _sp
    out = []
    dot = _s.which("dot")
    if not dot:
        out.append("graphviz: AUSENTE — exports PNG/SVG/PDF omitidos (degradado); "
                   "validar y renderizar HTML no lo requieren. Instalar: "
                   "winget install Graphviz.Graphviz (Windows) · brew install graphviz "
                   "(macOS) · apt install graphviz (Linux)")
    else:
        try:
            r = _sp.run([dot, "-V"], capture_output=True, text=True, timeout=15)
            m = re.search(r"version ([\w.-]+)", (r.stdout or "") + " " + (r.stderr or ""))
            out.append(f"graphviz: OK ({m.group(1) if m else 'versión no detectada'})"
                       " — exports nativos habilitados")
        except Exception:
            out.append("graphviz: presente pero `dot -V` falló — revisar la instalación")
    try:
        import importlib.metadata as _im
        dv = _im.version("diagrams")
        out.append("diagrams: OK (== " + DIAGRAMS_PIN + ")" if dv == DIAGRAMS_PIN
                   else f"diagrams: VERSIÓN DISTINTA ({dv}) — sync de iconos exige "
                        f"diagrams=={DIAGRAMS_PIN}")
    except Exception:
        out.append(f"diagrams: AUSENTE — iconos solo desde caché con lock vigente; "
                   f"sync exige diagrams=={DIAGRAMS_PIN}")
    try:
        import importlib.metadata as _im
        kv = _im.version("kubediagrams")
        out.append("kubediagrams: OK (== " + KUBEDIAGRAMS_PIN + ")" if kv == KUBEDIAGRAMS_PIN
                   else f"kubediagrams: VERSIÓN DISTINTA ({kv}) — la importación K8s→IR "
                        f"exige kubediagrams=={KUBEDIAGRAMS_PIN}")
    except Exception:
        out.append(f"kubediagrams: AUSENTE — importación K8s→IR omitida (degradado); "
                   f"el resto del gobierno no lo requiere. Instalar: "
                   f"pip install kubediagrams=={KUBEDIAGRAMS_PIN}")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    ap.add_argument("--project-dir", default=os.getcwd())
    ap.add_argument("--check-vendored", nargs="?", const="scripts", default=None,
                    metavar="DIR", help="N5: verifica scripts vendorados (default: "
                    "scripts/ del proyecto) contra la release instalada y sale")
    a = ap.parse_args()
    skills_dir = os.path.abspath(a.skills_dir)
    if a.check_vendored is not None:
        vd = a.check_vendored
        if not os.path.isabs(vd):
            vd = os.path.join(os.path.abspath(a.project_dir), vd)
        sys.exit(check_vendored(skills_dir, vd))
    results = []

    print(f"Skills dir: {skills_dir}")
    manifest = load_manifest(skills_dir)
    if manifest:
        expected_skills = sorted(manifest)
        print(f"  (expectativas leídas del manifiesto derivado: {len(expected_skills)} skills)")
    else:
        expected_skills = EXPECTED_SKILLS
        print("  (manifiesto no encontrado — usando listas mínimas históricas; "
              "regenerar con manifest_check.py --write)")
    for name in expected_skills:
        d = os.path.join(skills_dir, name)
        has_md = os.path.isfile(os.path.join(d, "SKILL.md"))
        check(results, f"skill {name}", os.path.isdir(d) and has_md)

    if manifest:
        print("\nScripts por skill (compilacion, según manifiesto):")
        for skill in expected_skills:
            for s in manifest[skill]:
                p = os.path.join(skills_dir, skill, "scripts", s)
                ok = os.path.isfile(p) and subprocess.run(["python3", "-m", "py_compile", p], capture_output=True).returncode == 0
                check(results, f"{skill}/{s}", ok)
    else:
        print("\nScripts del orquestador (compilacion):")
        for s in ORCH_SCRIPTS:
            p = os.path.join(skills_dir, "sdlc-orchestrator", "scripts", s)
            ok = os.path.isfile(p) and subprocess.run(["python3", "-m", "py_compile", p], capture_output=True).returncode == 0
            check(results, s, ok)

        print("\nScripts de memoria (compilacion):")
        for s in MEM_SCRIPTS:
            p = os.path.join(skills_dir, "sdlc-memory", "scripts", s)
            ok = os.path.isfile(p) and subprocess.run(["python3", "-m", "py_compile", p], capture_output=True).returncode == 0
            check(results, s, ok)

        print("\nScripts de diagramas (compilacion):")
        for s in DIAGRAM_SCRIPTS:
            p = os.path.join(skills_dir, "sdlc-diagrams", "scripts", s)
            ok = os.path.isfile(p) and subprocess.run(["python3", "-m", "py_compile", p], capture_output=True).returncode == 0
            check(results, s, ok)
    import shutil as _sh
    print("  Motores de render (opcionales): mmdc=" + ("OK" if _sh.which("mmdc") or _sh.which("npx") else "no")
          + " — sin motor, el render se omite y el fuente .mmd/.ir.json sigue siendo el entregable")

    # Dependencias internas pineadas (ADR-006): se reportan, NUNCA bloquean —
    # su ausencia degrada capacidades (exports, sync de iconos), no el gobierno.
    print("  Dependencias internas pineadas (ADR-006, informativo):")
    for line in pinned_deps_status():
        print(f"    {line}")

    print(f"\nProyecto: {a.project_dir}")
    spec = os.path.join(a.project_dir, "spec")
    for sub in ["", "memory/entries", "receipts"]:
        p = os.path.join(spec, sub)
        check(results, f"spec/{sub}", os.path.isdir(p), "(se crea al primer uso)" if not os.path.isdir(p) else "")
    gi = os.path.join(a.project_dir, ".gitignore")
    if os.path.isfile(gi):
        gi_text = open(gi, encoding="utf-8", errors="ignore").read()
        check(results, ".gitignore incluye spec/memory/.index/", ".index" in gi_text)
        check(results, ".gitignore incluye .codeintel/ (índice derivable)", ".codeintel" in gi_text)
    ci_db = os.path.join(a.project_dir, ".codeintel", "index.db")
    check(results, ".codeintel/index.db (code_intel indexado)",
          os.path.isfile(ci_db),
          "" if os.path.isfile(ci_db) else "(correr: code_intel.py --root <proyecto> index)")

    # Frescura del dashboard en CI (v2.15): si el proyecto tiene workflows pero
    # ninguno regenera/verifica el dashboard, la visibilidad queda por demanda.
    wf_dir = os.path.join(a.project_dir, ".github", "workflows")
    if os.path.isdir(wf_dir):
        mencion = False
        for wf in os.listdir(wf_dir):
            if wf.endswith((".yml", ".yaml")):
                txt = open(os.path.join(wf_dir, wf), encoding="utf-8", errors="ignore").read()
                if "harness_graph" in txt:
                    mencion = True
                    break
        check(results, "CI regenera/verifica spec/dashboard.html (harness_graph)",
              mencion,
              "sin eso el dashboard solo se actualiza por demanda — añadir ci-spec-governance.yml")

    # Versión del arnés: instalada vs. la última vista en los recibos del proyecto (v2.12.1)
    import json as _json
    hv = None
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from manifest_check import harness_version
        hv = harness_version(skills_dir)
    except Exception:
        pass
    print(f"\nVersión del arnés instalado: {hv or 'no declarada (anterior a v2.12.1)'}")
    rdir = os.path.join(spec, "receipts")
    if os.path.isdir(rdir):
        versions = set()
        for f in sorted(os.listdir(rdir)):
            if f.endswith(".receipt.json"):
                try:
                    v = _json.load(open(os.path.join(rdir, f), encoding="utf-8")).get("harness_version")
                    if v:
                        versions.add(v)
                except (OSError, ValueError):
                    pass
        if hv and versions and hv not in versions and max(versions) < hv:
            print(f"  ⚠ el proyecto operó con arnés {sorted(versions)} y tienes instalado {hv}"
                  " — considera actualizar la adopción (nuevos gates, herramientas y plantillas)")
        elif versions:
            print(f"  Recibos del proyecto emitidos con arnés: {', '.join(sorted(versions))}")
        else:
            print("  Recibos sin harness_version (emitidos con arnés anterior a v2.12.1)")

    n_fail = results.count(False)
    print(f"\nEstado: {'OK' if n_fail == 0 else f'REVISAR — {n_fail} problema(s)'}")
    sys.exit(0 if n_fail == 0 else 1)

if __name__ == "__main__":
    main()
