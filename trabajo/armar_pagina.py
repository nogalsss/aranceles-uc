"""Arma index.html con los archivos de esta carpeta: carreras.csv, aranceles.csv, revisado.txt, plantilla.html e icono.

    python trabajo/armar_pagina.py

Solo necesita Python 3.9 o más nuevo, sin instalar nada. actualizar.py lo usa después de buscar montos nuevos.
"""
import csv
import io
import json
import re
import sys
from base64 import b64encode
from collections import defaultdict
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI.parent / 'index.html'
ADMISION = 'https://admision.uc.cl/'
MESES = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
COLUMNAS = {
    'carreras.csv': ['ficha', 'nombre', 'grado', 'creada', 'paes_desde', 'sin_paes', 'link_sin_paes'],
    'aranceles.csv': ['ficha', 'anio', 'arancel', 'fuente'],
}


def leer(archivo):
    """Las filas de un .csv, cada una con su número de línea. Sirve también si Excel lo guardó con punto y coma."""
    crudo = (AQUI / archivo).read_bytes()
    try:
        texto = crudo.decode('utf-8-sig')
    except UnicodeDecodeError:
        texto = crudo.decode('cp1252')
    lector = csv.DictReader(io.StringIO(texto, newline=''), delimiter=';' if ';' in texto.split('\n', 1)[0] else ',')
    if faltan := [c for c in COLUMNAS[archivo] if c not in (lector.fieldnames or [])]:
        sys.exit(f'{archivo}: falta la columna {", ".join(faltan)}')
    return [{**{c: (f[c] or '').strip() for c in COLUMNAS[archivo]}, 'linea': lector.line_num} for f in lector if any(f.values())]


def escribir(archivo, filas):
    with open(AQUI / archivo, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLUMNAS[archivo], extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        w.writerows(filas)


def leer_aranceles():
    """{ficha: {año: [arancel, link de su fuente]}}"""
    montos = defaultdict(dict)
    for f in leer('aranceles.csv'):
        donde, monto = f'aranceles.csv, línea {f["linea"]}, {f["ficha"]} {f["anio"]}', re.sub(r'[$.\s]', '', f['arancel'])
        if not re.fullmatch(r'20\d\d', f['anio']) or not re.fullmatch(r'\d{7,8}', monto):
            sys.exit(f'{donde}: el año o el arancel "{f["arancel"]}" no se entiende. Van como 2027 y 6678000')
        if not re.match(r'https://(web\.archive\.org/web/\d{14}/https?://)?(\w+\.)*uc\.cl/', f['fuente']):
            sys.exit(f'{donde}: la fuente tiene que ser una página de la UC o su copia en web.archive.org')
        if int(f['anio']) in montos[f['ficha']]:
            sys.exit(f'{donde}: está dos veces')
        montos[f['ficha']][int(f['anio'])] = [int(monto), f['fuente']]
    return montos


def leer_revisado():
    """El día en que se leyó por última vez la página de admisión"""
    escrito = (AQUI / 'revisado.txt').read_text(encoding='utf-8-sig').strip()
    try:
        return date.fromisoformat(escrito)
    except ValueError:
        sys.exit(f'revisado.txt: la fecha "{escrito}" no se entiende. Va como 2026-12-27')


def en_palabras(dia):
    return f'{dia.day} de {MESES[dia.month - 1]} de {dia.year}'


def datos():
    """Lo que va dentro de la página. El primer año del archivo solo sirve para el alza promedio del siguiente."""
    montos, carreras = leer_aranceles(), []
    previo, *anios = sorted({a for m in montos.values() for a in m})
    if anios != list(range(previo + 1, previo + 1 + len(anios))):
        sys.exit(f'aranceles.csv: falta un año entre {previo} y {anios[-1]}')
    fuentes = {m[previo][1] for m in montos.values() if previo in m}
    for f in leer('carreras.csv'):
        ficha, suyos, creada = f['ficha'], montos.pop(f['ficha'], {}), int(f['creada'] or 0)
        c = dict(nombre=f['nombre'], grado=f['grado'], ficha=ficha,
                 valores={str(a): suyos[a] for a in anios if a in suyos and a >= creada})     # antes de su primera generación, "Sin registro"
        if not c['nombre'] or not c['valores']:
            sys.exit(f'carreras.csv, línea {f["linea"]}, {ficha}: no tiene nombre o ningún monto en aranceles.csv')
        if previo in suyos:
            c['antes'] = suyos[previo][0]
        if creada:
            c['creada'] = creada
        if f['paes_desde']:
            c['paes'] = int(f['paes_desde'])
        if f['sin_paes']:
            c['via'] = [f['sin_paes'], f['link_sin_paes'] or None]
        carreras.append(c)
    if montos:
        sys.exit(f'aranceles.csv: estas fichas no están en carreras.csv: {", ".join(montos)}')
    return dict(anios=anios, revisado=en_palabras(leer_revisado()), fuente=ADMISION + 'carreras/', previa=fuentes.pop(), carreras=carreras)


def armar(d):
    filas = ',\n'.join('  ' + json.dumps(c, ensure_ascii=False, separators=(',', ':')) for c in d['carreras'])
    resto = json.dumps({k: v for k, v in d.items() if k != 'carreras'}, ensure_ascii=False)
    js = resto[:-1] + ', "carreras": [\n' + filas + '\n]}'
    assert '</script' not in js
    html = (AQUI / 'plantilla.html').read_text(encoding='utf-8').replace('/*DATOS*/', js)
    # los íconos van dentro de la página, para que siga siendo un solo archivo
    return re.sub(r'"(icono/[\w-]+\.png)"', lambda m: '"data:image/png;base64,' + b64encode((AQUI / m[1]).read_bytes()).decode() + '"', html)


def main():
    d = datos()
    with open(SALIDA, 'w', encoding='utf-8', newline='\n') as f:
        f.write(armar(d))
    print(f'{SALIDA.name} listo: {len(d["carreras"])} carreras y {sum(len(c["valores"]) for c in d["carreras"])} aranceles, de {d["anios"][0]} a {d["anios"][-1]}')
    return d


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
