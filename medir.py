#!/usr/bin/env python3
"""Quien escribe los protocolos de agentes de IA: recuento por region.

Tres fuentes y un resumen:

  python medir.py github  --repo modelcontextprotocol/modelcontextprotocol --desde 2025-12-29 --salida mcp.csv
  python medir.py github  --repo a2aproject/A2A --desde 2025-12-29 --salida a2a.csv
  python medir.py gitlog  --clon ruta/al/clon --desde 2025-12-29 --salida mcp_git.csv
  python medir.py ietf    --borradores borradores.txt --salida ietf.csv
  python medir.py resumen mcp.csv --mapa mapa_regiones.csv

`github` necesita un token en la variable de entorno GITHUB_TOKEN (basta uno
sin permisos: solo lee datos publicos). `gitlog` no necesita red, pero solo ve
el nombre y el correo del commit, no la empresa ni la ubicacion declaradas.

El script no decide la region de nadie por su cuenta: aplica las reglas de
`mapa_regiones.csv` y deja "sin clasificar" todo lo que no encaje. Revisa a
mano esas filas y publica el porcentaje sin clasificar junto al resultado.
"""
import argparse
import collections
import csv
import os
import re
import subprocess
import sys
import time

try:
    import requests
except ImportError:  # gitlog y resumen funcionan sin requests
    requests = None

BOT = re.compile(r"\[bot\]|github-actions|dependabot|copilot|^claude$|-bot$", re.I)
CORREO_GENERICO = {
    "users.noreply.github.com", "gmail.com", "googlemail.com", "outlook.com",
    "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com", "proton.me",
    "protonmail.com", "qq.com", "163.com", "126.com", "foxmail.com", "yeah.net",
}
CAMPOS = ["clave", "login", "nombre", "commits", "empresa", "ubicacion", "dominio"]


def dominio(correo):
    d = (correo or "").split("@")[-1].lower()
    return "" if d in CORREO_GENERICO else d


def dominio_principal(cuenta):
    """El dominio no generico mas usado por un autor, o cadena vacia."""
    cuenta = {d: n for d, n in cuenta.items() if d}
    return max(cuenta, key=cuenta.get) if cuenta else ""


def escribir(ruta, filas, campos):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    print(f"{len(filas)} filas en {ruta}")


# --------------------------------------------------------------- GitHub (API)

def gh(url, params=None):
    """Una peticion a la API de GitHub, con espera si se agota la cuota."""
    cabeceras = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    while True:
        r = requests.get(url, params=params, headers=cabeceras, timeout=30)
        if r.status_code == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
            espera = max(5, int(r.headers["X-RateLimit-Reset"]) - int(time.time()) + 2)
            print(f"Cuota agotada; espero {espera} s", file=sys.stderr)
            time.sleep(espera)
            continue
        r.raise_for_status()
        return r.json()


def cmd_github(a):
    if requests is None:
        sys.exit("Falta el paquete requests: pip install requests")
    autores = {}
    dominios = collections.defaultdict(collections.Counter)
    pagina = 1
    while True:
        lote = gh(f"https://api.github.com/repos/{a.repo}/commits",
                  {"since": a.desde + "T00:00:00Z", "per_page": 100, "page": pagina})
        if not lote:
            break
        for c in lote:
            if len(c.get("parents", [])) > 1:      # commit de fusion
                continue
            cuenta = c.get("author") or {}
            firma = c["commit"]["author"]
            login = cuenta.get("login", "")
            if cuenta.get("type") == "Bot" or BOT.search(login) or BOT.search(firma["name"]):
                continue
            # Sin cuenta enlazada, la unica identidad es el correo del commit.
            clave = login or firma["email"].lower()
            fila = autores.setdefault(clave, {
                "clave": clave, "login": login, "nombre": firma["name"],
                "commits": 0, "empresa": "", "ubicacion": "", "dominio": "",
            })
            fila["commits"] += 1
            dominios[clave][dominio(firma["email"])] += 1
        pagina += 1
    for clave, fila in autores.items():
        fila["dominio"] = dominio_principal(dominios[clave])
        if fila["login"]:
            perfil = gh(f"https://api.github.com/users/{fila['login']}")
            fila["empresa"] = (perfil.get("company") or "").strip()
            fila["ubicacion"] = (perfil.get("location") or "").strip()
    escribir(a.salida, sorted(autores.values(), key=lambda f: -f["commits"]), CAMPOS)


# ------------------------------------------------------------ clon local (git)

def cmd_gitlog(a):
    salida = subprocess.run(
        ["git", "-C", a.clon, "log", "--no-merges", "--since", a.desde, "--format=%an\t%ae"],
        capture_output=True, text=True, check=True).stdout
    autores = {}
    dominios = collections.defaultdict(collections.Counter)
    for linea in salida.splitlines():
        nombre, correo = linea.rsplit("\t", 1)
        if BOT.search(nombre) or BOT.search(correo):
            continue
        clave = nombre.strip().lower()
        fila = autores.setdefault(clave, {
            "clave": clave, "login": "", "nombre": nombre.strip(),
            "commits": 0, "empresa": "", "ubicacion": "", "dominio": "",
        })
        fila["commits"] += 1
        dominios[clave][dominio(correo)] += 1
    for clave, fila in autores.items():
        fila["dominio"] = dominio_principal(dominios[clave])
    escribir(a.salida, sorted(autores.values(), key=lambda f: -f["commits"]), CAMPOS)


# ------------------------------------------------------------ IETF Datatracker

def cmd_ietf(a):
    """SIN PROBAR desde el entorno donde se escribio: comprueba los campos.

    `borradores.txt` lleva un nombre de borrador por linea (por ejemplo
    draft-ietf-agentproto-...). La lista se compila a mano desde la pagina de
    documentos del grupo y desde el buscador de Datatracker, porque los filtros
    por lista de su API no son fiables.
    """
    if requests is None:
        sys.exit("Falta el paquete requests: pip install requests")
    filas = []
    with open(a.borradores, encoding="utf-8") as f:
        nombres = [l.strip() for l in f if l.strip() and not l.startswith("#")]
    for nombre in nombres:
        r = requests.get("https://datatracker.ietf.org/api/v1/doc/documentauthor/",
                         params={"document__name": nombre, "format": "json", "limit": 100},
                         timeout=30)
        r.raise_for_status()
        autores = r.json().get("objects", [])
        if not autores:
            print(f"Sin autores: {nombre}", file=sys.stderr)
        for au in autores:
            filas.append({
                "clave": f"{nombre}|{au.get('person', '')}",
                "login": nombre,                      # aqui, el borrador
                "nombre": au.get("person", ""),
                "commits": 1,                         # una autoria
                "empresa": (au.get("affiliation") or "").strip(),
                "ubicacion": (au.get("country") or "").strip(),
                "dominio": dominio(au.get("email") or ""),
            })
        time.sleep(0.5)                               # cortesia con el servidor
    escribir(a.salida, filas, CAMPOS)


# -------------------------------------------------------------------- resumen

def cargar_mapa(ruta):
    reglas = collections.defaultdict(list)            # campo -> [(patron, region)]
    with open(ruta, encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            if fila["campo"].startswith("#"):
                continue
            reglas[fila["campo"]].append((fila["patron"].lower(), fila["region"]))
    return reglas


def clasificar(valor, reglas):
    """Primera regla cuyo patron aparece como palabra completa en el valor."""
    v = (valor or "").lower()
    for patron, region in reglas:
        if re.search(rf"(?<![a-z]){re.escape(patron)}(?![a-z])", v):
            return region
    return "sin clasificar"


def tabla(titulo, cuenta):
    total = sum(cuenta.values())
    print(f"\n{titulo} (total {total})")
    for region, n in cuenta.most_common():
        print(f"  {region:18s} {n:6d}  {100 * n / total:5.1f} %")


def cmd_resumen(a):
    reglas = cargar_mapa(a.mapa)
    for ruta in a.csv:
        with open(ruta, encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        por = {k: collections.Counter() for k in
               ("commits/empleador", "autores/empleador", "commits/residencia", "autores/residencia")}
        cruce = collections.defaultdict(collections.Counter)
        for fila in filas:
            n = int(fila["commits"])
            # Empleador: primero la empresa declarada; si no hay, el dominio.
            empleador = clasificar(fila["empresa"], reglas["empresa"])
            if empleador == "sin clasificar":
                empleador = clasificar(fila["dominio"], reglas["dominio"])
            residencia = clasificar(fila["ubicacion"], reglas["ubicacion"])
            cruce[residencia][empleador] += n
            por["commits/empleador"][empleador] += n
            por["autores/empleador"][empleador] += 1
            por["commits/residencia"][residencia] += n
            por["autores/residencia"][residencia] += 1
        print(f"\n===== {ruta}: {len(filas)} filas")
        for titulo, cuenta in por.items():
            tabla(titulo, cuenta)
        # Cruce: para quien trabajan quienes dicen vivir en Europa.
        for region in ("UE", "Reino Unido"):
            if cruce[region]:
                tabla(f"commits de residentes en {region}, por empleador", cruce[region])
        if a.pendientes:
            sin = [f for f in filas
                   if clasificar(f["empresa"], reglas["empresa"]) == "sin clasificar"
                   and clasificar(f["dominio"], reglas["dominio"]) == "sin clasificar"]
            base = os.path.splitext(os.path.basename(ruta))[0]
            raiz, ext = os.path.splitext(a.pendientes)
            escribir(f"{raiz}_{base}{ext or '.csv'}", sin, CAMPOS)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="orden", required=True)

    g = sub.add_parser("github", help="commits y perfiles por la API de GitHub")
    g.add_argument("--repo", required=True)
    g.add_argument("--desde", required=True, help="AAAA-MM-DD")
    g.add_argument("--salida", required=True)
    g.set_defaults(f=cmd_github)

    l = sub.add_parser("gitlog", help="commits desde un clon local, sin red")
    l.add_argument("--clon", required=True)
    l.add_argument("--desde", required=True, help="AAAA-MM-DD")
    l.add_argument("--salida", required=True)
    l.set_defaults(f=cmd_gitlog)

    i = sub.add_parser("ietf", help="autores de borradores en Datatracker (sin probar)")
    i.add_argument("--borradores", required=True)
    i.add_argument("--salida", required=True)
    i.set_defaults(f=cmd_ietf)

    r = sub.add_parser("resumen", help="porcentajes por region")
    r.add_argument("csv", nargs="+")
    r.add_argument("--mapa", default="mapa_regiones.csv")
    r.add_argument("--pendientes", help="CSV con las filas sin empleador clasificado")
    r.set_defaults(f=cmd_resumen)

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
