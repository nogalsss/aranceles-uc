"""Actualiza la página con los aranceles que publica la UC.

    python actualizar.py                    busca montos nuevos en las copias de admision.uc.cl que guarda web.archive.org
    python actualizar.py montos_2028.csv    usa lo que leíste en vivo con verificacion/leer_admision.js
    python actualizar.py --sin-buscar       solo arma la página, por ejemplo después de corregir un monto a mano

Anota lo nuevo en trabajo/carreras.csv y trabajo/aranceles.csv, arma index.html y dice qué cambió y qué hay que revisar.
No publica nada. Solo necesita Python 3.9 o más nuevo, sin instalar nada. La guía está en trabajo/README.md.
"""
import argparse
import csv
import re
import shutil
import socket
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from trabajo import armar_pagina as pagina
from verificacion import revisar_montos as uc

AQUI = Path(__file__).resolve().parent
FICHA = pagina.ADMISION + 'carreras/{}/'
COPIA = 'https://web.archive.org/web/{}/https://{}'
avisos = []                 # lo que una persona tiene que mirar antes de publicar


def pesos(x):
    return '$' + uc.puntos(x)


def porcentaje(x):
    return f'{x * 100:.2f}%'.replace('.', ',')


def grado_limpio(g):
    g = re.sub(r'\s*/\s*', ' / ', re.sub(r'\s+\(a\)', '(a)', g))
    return g.replace('Licenciado / a', 'Licenciado/a')


# --- los archivos de trabajo

class Trabajo:
    def __init__(self):
        self.carreras = {f['ficha']: f for f in pagina.leer('carreras.csv')}
        self.montos = {(ficha, anio): x for ficha, suyos in pagina.leer_aranceles().items() for anio, x in suyos.items()}
        self.revisado = pagina.leer_revisado()

    @property
    def ultimo(self):
        return max(anio for _, anio in self.montos)

    def nombre(self, ficha):
        return self.carreras[ficha]['nombre']

    def agregar(self, ficha, x, anio):
        if ficha not in self.carreras:
            self.carreras[ficha] = dict(ficha=ficha, nombre=x['nombre'], grado=grado_limpio(x['grado']), creada=anio, paes_desde='', sin_paes='', link_sin_paes='')
            avisos.append(f'{x["nombre"]}: es nueva en la lista y quedó como creada en {anio}. Revisa ese año y, si no tiene admisión vía PAES, completa sin_paes en carreras.csv.' + ('' if x['grado'] else ' También falta su grado.'))

    def guardar(self):
        pagina.escribir('carreras.csv', [self.carreras[f] for f in sorted(self.carreras)])
        pagina.escribir('aranceles.csv', [dict(ficha=f, anio=a, arancel=m, fuente=u) for (f, a), (m, u) in sorted(self.montos.items())])
        (pagina.AQUI / 'revisado.txt').write_bytes(f'{self.revisado}\n'.encode())


# --- de dónde salen los montos nuevos: {ficha: nombre, grado, año y monto} y el día en que la UC los mostraba

def leer_csv(archivo):
    """Lo que descargó leer_admision.js. El monto vale si es el mismo en la lista de carreras y en la ficha"""
    if not archivo.exists():
        sys.exit(f'No encuentro {archivo}')
    with open(archivo, encoding='utf-8-sig', newline='') as f:
        filas = list(csv.DictReader(f))
    if not filas or not {'ficha', 'nombre', 'grado', 'anio', 'en_lista', 'en_ficha', 'leido'} <= set(filas[0]):
        sys.exit(f'{archivo.name} no es lo que descarga verificacion/leer_admision.js')
    leido = {}
    for x in filas:
        a, b = x['en_lista'], x['en_ficha']
        distintos = a and b and a != b
        leido[x['ficha']] = dict(nombre=x['nombre'], grado=x['grado'], anio=int(x['anio']) if x['anio'] else None, monto=int(a or b) if (a or b) and not distintos else None,
                                 problema=f'la lista dice {pesos(int(a))} y la ficha {pesos(int(b))}. No lo cambié' if distintos else None)
    return leido, max(datetime.strptime(x['leido'], '%d-%m-%Y').date() for x in filas)


def listas_guardadas(desde='0', hasta='9'):
    """Las copias de la lista de carreras entre dos fechas, de la más antigua a la más nueva: [(nombre, fecha, dirección)]"""
    return sorted(((n, *v) for n in uc.LISTAS for v in uc.versiones_de(n) if desde <= v[0] < hasta), key=lambda v: v[1])


def buscar_copia(revisado):
    """La lista de carreras más nueva de web.archive.org, si es posterior a la última revisión de la página"""
    print('Buscando en web.archive.org...', flush=True)
    uc.bajar_indices(uc.LISTAS)
    for n, fecha, direccion in reversed(listas_guardadas()):
        dia = datetime.strptime(fecha[:8], '%Y%m%d').date()
        if dia <= revisado:
            print(f'La lista guardada más nueva es del {pagina.en_palabras(dia)}, y la página ya está revisada al {pagina.en_palabras(revisado)}.')
            return None
        uc.bajar_versiones([(n, fecha, direccion)])
        leido = uc.leer_lista(uc.abrir(n, fecha))
        if sum(x['monto'] is not None for x in leido.values()) > 30:         # si no, la copia quedó a medias: se usa la anterior
            print(f'Lista de carreras guardada el {pagina.en_palabras(dia)}.')
            return leido, dia
    return None


# --- el año que termina: su ficha en vivo pasa a mostrar el año nuevo, así que el link cambia a una copia que muestre el monto

def cerrar(t, leido, anio):
    """Deja cada arancel de ese año con el monto que más mostró la UC y un link a una copia donde se ve"""
    print(f'Buscando una copia de cada arancel {anio}...', flush=True)
    desde, hasta = f'{anio - 1}12', f'{anio + 1}02'
    uc.bajar_indices(uc.LISTAS)
    listas = listas_guardadas(desde, hasta)
    uc.bajar_versiones(listas)
    listas = [(n, fecha, {uc.ANTIGUA.get(f, f): x for f, x in uc.leer_lista(uc.abrir(n, fecha)).items()}) for n, fecha, _ in listas]
    votos = defaultdict(Counter)
    for _, _, vistas in listas:
        for ficha, x in vistas.items():
            if x['anio'] == anio and x['monto']:
                votos[ficha][x['monto']] += 1

    fichas, montos, links = [f for f in {**t.carreras, **leido} if (f, anio) in t.montos or votos[f]], {}, {}
    for f in fichas:
        antes = t.montos.get((f, anio), [None])[0]
        montos[f] = votos[f].most_common(1)[0][0] if votos[f] else antes
        t.agregar(f, leido.get(f), anio)
        if antes and antes != montos[f]:
            avisos.append(f'{t.nombre(f)} {anio}: la página decía {pesos(antes)}, pero la UC mostró {pesos(montos[f])} en más copias. Quedó ese.')

    # primero en las copias de la ficha, desde la más nueva; si ninguna muestra el monto, en las de la lista de carreras
    uc.bajar_indices({f: f'{uc.UC}carreras/{f}/' for f in fichas})
    quedan = {f: [v for v in uc.versiones_de(f) if desde <= v[0] < hasta] for f in fichas}
    while quedan := {f: v for f, v in quedan.items() if v and f not in links}:
        ronda = {f: v.pop() for f, v in quedan.items()}
        uc.bajar_versiones([(f, *v) for f, v in ronda.items()])
        links.update({f: COPIA.format(fecha, f'{uc.UC}carreras/{f}/') for f, (fecha, _) in ronda.items() if (anio, montos[f]) in uc.leer_ficha(uc.abrir(f, fecha))})
    for f in fichas:
        for n, fecha, vistas in reversed(listas):
            if f not in links and (vistas.get(f, {}).get('anio'), vistas.get(f, {}).get('monto')) == (anio, montos[f]):
                links[f] = COPIA.format(fecha, uc.LISTAS[n])
        if f not in links:
            avisos.append(f'{t.nombre(f)} {anio}: no hay una copia que muestre {pesos(montos[f])}, y su link va a abrir la ficha de otro año.')
        t.montos[f, anio] = [montos[f], links.get(f, FICHA.format(f))]


# --- pasar lo leído a los archivos de trabajo

def incorporar(t, leido, dia):
    """Devuelve el año que se incorporó, o None si la lectura es de un año anterior o la UC va a medias con el nuevo"""
    leido = {uc.ANTIGUA.get(f, f): x for f, x in leido.items()}
    con_monto = {f: x for f, x in leido.items() if x['anio'] and x['monto']}
    if not con_monto:
        sys.exit('No encontré ningún arancel en lo que se leyó.')
    anio, completo = max(x['anio'] for x in con_monto.values()), True
    al_dia = [f for f, x in con_monto.items() if x['anio'] == anio]
    if anio > t.ultimo and len(al_dia) < len(con_monto) / 2:
        print(f'La UC recién está publicando los aranceles {anio}: van {len(al_dia)} de {len(leido)}. Vuelve a correrlo en unos días.')
        anio, completo = t.ultimo, False
    if anio < t.ultimo:
        print(f'Lo que se leyó es de {anio} y la página ya tiene {t.ultimo}: no cambié nada.')
        return
    if anio > t.ultimo:
        for a in range(t.ultimo, anio):
            cerrar(t, leido, a)

    for ficha, x in con_monto.items():
        if x['anio'] != anio:
            if x['anio'] < anio:
                avisos.append(f'{x["nombre"]}: la UC todavía muestra el arancel {x["anio"]}.')
            continue
        t.agregar(ficha, x, anio)
        hay, previo = t.montos.get((ficha, anio)), t.montos.get((ficha, anio - 1), [None])[0]
        if hay and hay[0] == x['monto']:
            continue
        if x['monto'] == previo:
            avisos.append(f'{x["nombre"]}: la UC muestra {pesos(previo)} como {anio}, que es el monto de {anio - 1}. No lo cambié.')
            continue
        t.montos[ficha, anio] = [x['monto'], FICHA.format(ficha)]

    for ficha, x in leido.items():
        if not x['monto'] or not x['anio']:
            avisos.append(f'{x["nombre"]}: {x.get("problema") or "sale en la lista sin arancel, o sin el año"}.')
    for ficha in set(t.carreras) - set(leido):
        avisos.append(f'{t.nombre(ficha)}: ya no sale en la lista de la UC. Si la quitaron, borra sus filas de carreras.csv y aranceles.csv.')
    t.revisado = max(t.revisado, dia)
    return anio if completo else None


# --- qué cambió en la página

def comparar(antes, ahora):
    nombres = {c['ficha']: c['nombre'] for d in (antes, ahora) for c in d}
    a, b = ({(c['ficha'], int(anio)): x for c in d for anio, x in c['valores'].items()} for d in (antes, ahora))
    lineas, nuevos = [], defaultdict(list)
    for clave in sorted(set(a) | set(b), key=lambda k: (k[1], nombres[k[0]])):
        ficha, anio = clave
        if clave not in a:
            nuevos[anio].append(ficha)
        elif clave not in b:
            lineas.append(f'{nombres[ficha]} {anio}: se quitó {pesos(a[clave][0])}')
        elif a[clave][0] != b[clave][0]:
            lineas.append(f'{nombres[ficha]} {anio}: {pesos(a[clave][0])} → {pesos(b[clave][0])}')
    for anio, fichas in nuevos.items():
        if len(fichas) <= 5:
            lineas += [f'{nombres[f]} {anio}: {pesos(b[f, anio][0])}, nuevo' for f in fichas]
            continue
        alzas = sorted((b[f, anio][0] / b[f, anio - 1][0] - 1, nombres[f]) for f in fichas if (f, anio - 1) in b)
        lineas.append(f'{len(fichas)} aranceles {anio} nuevos' + (f'. Alza promedio {porcentaje(sum(x for x, _ in alzas) / len(alzas))}, entre {porcentaje(alzas[0][0])} ({alzas[0][1]}) y {porcentaje(alzas[-1][0])} ({alzas[-1][1]})' if alzas else ''))
    links = sum(a[k][0] == b[k][0] and a[k][1] != b[k][1] for k in set(a) & set(b))
    return lineas + ([f'{links} links de fuentes cambiados'] if links else [])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=False, usage=argparse.SUPPRESS)
    p.add_argument('lectura', nargs='?', type=Path)
    p.add_argument('--sin-buscar', action='store_true')
    p.add_argument('-h', '--help', '--ayuda', action='help')
    o = p.parse_args()

    antes = uc.leer_pagina()[1] if pagina.SALIDA.exists() else []
    if not o.sin_buscar:
        t = Trabajo()
        try:
            if o.lectura:
                leido = leer_csv(o.lectura)
                if leido[1] < t.revisado:
                    sys.exit(f'Esa lectura es del {pagina.en_palabras(leido[1])}, anterior a la última revisión de la página.')
            else:
                with socket.create_connection(('web.archive.org', 443), timeout=15):
                    leido = buscar_copia(t.revisado)
            if leido:
                anio = incorporar(t, *leido)
                t.guardar()
                if o.lectura and anio and o.lectura.resolve() != (destino := AQUI / 'verificacion' / f'montos_{anio}.csv'):
                    shutil.copyfile(o.lectura, destino)
        except (OSError, uc.SinRespuesta) as e:
            if o.lectura:
                sys.exit(f'web.archive.org no respondió y no cambié nada. Prueba de nuevo en un rato, sigue donde quedó. ({e})')
            print('web.archive.org no respondió. Armo la página con los archivos de trabajo como están.')

    ahora = pagina.main()['carreras']
    cambios = comparar(antes, ahora)
    print('\n'.join(['\nQué cambió en la página:', *(f'  - {x}' for x in cambios)]) if cambios else 'Los aranceles de la página no cambiaron.')
    if avisos:
        print('\n'.join(['\nRevisa esto antes de publicarla:', *(f'  - {x}' for x in avisos)]))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        main()
    except KeyboardInterrupt:
        sys.exit('Detenido, sin cambiar nada. Al correrlo de nuevo sigue donde quedó.')
