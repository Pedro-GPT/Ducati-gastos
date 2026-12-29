#!/usr/bin/env python3
"""Añade un repostaje de la Ducati a index.html e imprime los textos ya calculados para la hoja y el panel.

Uso: python3 tools/registrar.py --fecha 2026-12-29 --km 45194 --litros 12.64 --eurl 1.479 --importe 18.69
Si algo no cuadra no cambia nada: imprime NO REGISTRADO y el motivo, y sale con código 1.
"""
import argparse, datetime, json, pathlib, re, sys

MARCA = "      // FIN-REPOSTAJES"
TRAMO_KM = 2000
FILA = re.compile(r"^      \{n: (\d+), fecha: '([\d-]+)', km_totales: (\d+), litros: ([\d.]+), eur_l: ([\d.]+), importe: ([\d.]+),", re.M)
MANT = re.compile(r"\{fecha: '[\d-]+', km: \w+, concepto: '([^']*)', importe: ([\d.]+)")


def es(v, d):
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def euros(v):
    return es(v, 0 if abs(v - round(v)) < 0.005 else 2)


def fuera(motivo):
    print("NO REGISTRADO: " + motivo)
    sys.exit(1)


p = argparse.ArgumentParser()
p.add_argument("--fecha", required=True)
p.add_argument("--km", type=int, required=True)
for x in ("litros", "eurl", "importe"):
    p.add_argument("--" + x, type=float, required=True)
a = p.parse_args()

archivo = pathlib.Path(__file__).resolve().parent.parent / "index.html"
html = archivo.read_text(encoding="utf-8")
if html.count(MARCA) != 1:
    fuera("index.html no tiene la marca FIN-REPOSTAJES una sola vez")
filas = [(int(n), f, int(k), float(l), float(e), float(i)) for n, f, k, l, e, i in FILA.findall(html)]
if not filas or [f[0] for f in filas] != list(range(1, len(filas) + 1)):
    fuera("las filas de index.html no se han podido leer bien")

try:
    dia = datetime.date.fromisoformat(a.fecha)
except ValueError:
    fuera("la fecha no es válida")
if min(a.km, a.litros, a.eurl, a.importe) <= 0:
    fuera("falta algún dato")
if abs(a.litros * a.eurl - a.importe) > 0.1:
    fuera(f"litros x precio da {es(a.litros * a.eurl, 2)} € y el importe es {es(a.importe, 2)} €")

ya = [f for f in filas if f[1:3] == (a.fecha, a.km)]
if ya:
    if abs(ya[0][5] - a.importe) > 0.005 or abs(ya[0][3] - a.litros) > 0.005 or ya[0][0] != len(filas):
        fuera(f"ya hay un repostaje con esa fecha y km (n.º {ya[0][0]}) y no es igual o no es el último")
    n = ya[0][0]
else:
    if a.km <= filas[-1][2]:
        fuera(f"los km ({es(a.km, 0)}) no son mayores que los del último repostaje ({es(filas[-1][2], 0)})")
    if a.fecha < filas[-1][1]:
        fuera(f"la fecha es anterior a la del último repostaje ({filas[-1][1]})")
    n = len(filas) + 1

base = f"      {{n: {n}, fecha: '{a.fecha}', km_totales: {a.km}, litros: {a.litros:.2f}, eur_l: {a.eurl:.3f}, importe: {a.importe:.2f}, fiable: true"
if not ya:
    filas.append((n, a.fecha, a.km, a.litros, a.eurl, a.importe))
    archivo.write_text(html.replace(MARCA, base + "},\n" + MARCA), encoding="utf-8")

# Tramos de 2.000 km: mismo cálculo que hace la página
ini, lit, imp, cerrado = filas[0], 0.0, 0.0, None
for f in filas[1:]:
    lit, imp, km = lit + f[3], imp + f[5], f[2] - ini[2]
    if km >= TRAMO_KM:
        if f[0] == n:
            cerrado = f"Tramo cerrado: {es(km, 0)} km, {es(lit / km * 100, 2)} L/100 km, {es(imp / km, 3)} €/km de combustible"
        ini, lit, imp = f, 0.0, 0.0

mant = MANT.findall(html)
combustible, otros = sum(f[5] for f in filas), sum(float(i) for _, i in mant)
nombre = "neumáticos" if all(c.startswith("Neumáticos") for c, _ in mant) else "mantenimiento"
fecha_es = dia.strftime("%d/%m/%Y")
print(json.dumps({
    "n": n,
    "ya_estaba": bool(ya),
    "hoja_fila": f"| {a.fecha} | {es(a.km, 0)} | Combustible | {es(a.importe, 2)} | {es(a.litros, 2)} L a {es(a.eurl, 3)} €/L |",
    "hoja_total": f"**Total acumulado: {es(combustible + otros, 2)} €** (combustible {es(combustible, 2)} € + {nombre} {euros(otros)} €)",
    "panel_fila_con_foto": base + ", foto: '/_blob/ID_FOTO'},",
    "panel_fila_sin_foto": base + "},",
    "tramo_cerrado": cerrado,
    "commit": f"Repostaje {fecha_es}: {es(a.importe, 2)} € ({es(a.km, 0)} km)",
    "resumen": f"Repostaje {n} pasado: {fecha_es}, {es(a.importe, 2)} €, {es(a.litros, 2)} L, {es(a.km, 0)} km. Total acumulado: {es(combustible + otros, 2)} €" + (f". {cerrado}" if cerrado else ""),
}, ensure_ascii=False, indent=1))
