"""Revisa cada arancel de la página contra todas las versiones guardadas de admision.uc.cl.

1. Pide a web.archive.org la lista de copias de cada ficha y de la página con todas las carreras.
2. Baja cada versión distinta una sola vez: las copias iguales traen el mismo código.
3. Lee "Arancel anual AAAA: $X" en cada versión.
4. Cuenta cuántas versiones muestran cada monto y entre qué fechas, y lo compara con index.html.

    python verificacion/revisar_montos.py                    todas las carreras
    python verificacion/revisar_montos.py derecho medicina   solo esas fichas, sin escribir los .csv

Escribe revision_montos.csv y versiones_por_pagina.csv. Lo bajado queda en copias/ y no se vuelve a pedir.
Solo necesita Python 3.9 o más nuevo. La primera vez baja unas 1.360 versiones y tarda cerca de media hora.
actualizar.py usa este mismo lector para buscar montos nuevos.
"""
import csv
import gzip
import html
import http.client
import json
import random
import re
import ssl
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
COPIAS = AQUI / 'copias'
CONEXIONES, PAUSA = 2, 0.6              # con más conexiones, o sin pausa, web.archive.org empieza a cortar

UC = 'admision.uc.cl/'
LISTAS = {'carreras': UC + 'carreras/', 'carreras-buscar': UC + 'carreras-buscar'}      # traen todas las carreras
ARANCELES = {'aranceles-de-pregrado': UC + 'financiamiento-y-matricula/financiamiento-y-matricula-futuros-estudiantes/aranceles-de-pregrado/'}
LISTA_2021 = {'aranceles-uc-2021': 'arancelesybeneficios.uc.cl/aranceles/aranceles-pregrado'}

# dirección que tuvo esta ficha hasta 2023
ANTIGUA = {'pedagogia-en-educacion-fisica-y-salud': 'pedagogia-en-educacion-fisica-y-salud-para-educacion-basica-y-media'}

# la lista de 2021 nombra distinto algunas carreras, o pone varias en una sola línea
OTRO_NOMBRE = {
    'Agronomía e Ingeniería Forestal': ['agronomia', 'ingenieria-forestal'],
    'Antropología-Arqueología': ['antropologia', 'arqueologia'],
    'Periodismo - Dirección Audiovisual - Publicidad': ['periodismo', 'direccion-audiovisual', 'publicidad'],
    'College Ciencias Naturales y Matemática': ['college-ciencias-naturales-y-matematicas'],
    'Letras mención en Lingüística y Literatura Hispánicas': ['letras-hispanicas'],
    'Letras mención en Lingüística y Literatura Inglesas': ['letras-inglesas'],
    'Licenciatura en Ingeniería en Ciencias de Datos': ['licenciatura-en-ingenieria-en-ciencia-de-datos'],
    'Pedagogía en Educación Parvularia': ['pedagogia-en-educacion-parvularia-santiago'],
    'Pedagogía en Educación Parvularia - Campus Villarrica': ['pedagogia-en-educacion-parvularia-villarrica'],
    'Pedagogía General Básica': ['pedagogia-general-basica-santiago'],
    'Pedagogía General Básica - Campus Villarrica': ['pedagogia-general-basica-campus-villarrica'],
    'Pedagogía en Educación Media en Física': ['pedagogia-media-en-fisica'],
    'Pedagogía en Educación Media en Matemática': ['pedagogia-media-en-matematica'],
    'Pedagogía en Educación Media en Química': ['pedagogia-media-en-quimica'],
    'Pedagogía en Educación Física y Salud': ['pedagogia-en-educacion-fisica-y-salud-para-educacion-basica-y-media'],
    'Programa de Formación Pedagógica': ['pedagogia-en-educacion-media'],
}

CASOS = {
    ('actuacion', 2025): 'La UC lo corrigió en enero de 2025',
    ('bachillerato-inicia-en-ciencias-naturales-y-matematica-campus-villarrica', 2025): 'La ficha existía, sin arancel',
    ('ciencia-politica', 2023): 'Desde septiembre de 2023 la ficha repitió el monto de 2022',
    ('fisica', 2024): 'La UC lo corrigió entre enero y febrero de 2024',
    ('geografia', 2025): 'La UC lo corrigió en enero de 2025',
    ('pedagogia-en-educacion-media', 2023): 'La ficha no se actualizó en 2023. Sale en la página de aranceles de pregrado, como Programa de Formación Pedagógica',
    ('planificacion-urbana', 2026): 'Desde agosto de 2026 la lista muestra 7.892.000 sin año, que es el monto de 2025',
    ('programa-de-pedagogia-para-profesionales', 2027): 'Baja 30%',
}


# --- web.archive.org

class SinRespuesta(Exception):
    pass


class Archivo:
    """Una sola conexión abierta para muchos pedidos. Abrir una por página hace que el sitio corte."""

    def __init__(self):
        self.conexion = None

    def cerrar(self):
        if self.conexion:
            self.conexion.close()
        self.conexion = None

    def pedir(self, ruta, intentos=8):
        for n in range(intentos):
            try:
                if self.conexion is None:
                    self.conexion = http.client.HTTPSConnection('web.archive.org', timeout=45)
                self.conexion.request('GET', ruta, headers={'User-Agent': 'revision-de-copias/1.0', 'Accept-Encoding': 'gzip'})
                r = self.conexion.getresponse()
                cuerpo = r.read()
                if (r.getheader('Connection') or '').lower() == 'close':
                    self.cerrar()
                if r.status in (301, 302):
                    ruta = re.sub(r'^https?://web\.archive\.org', '', r.getheader('Location'))
                    continue
                if r.status == 200:
                    time.sleep(PAUSA)
                    return gzip.decompress(cuerpo) if cuerpo[:2] == b'\x1f\x8b' else cuerpo
            except ssl.SSLCertVerificationError:
                sys.exit('Python no pudo comprobar el certificado de web.archive.org. En Mac se arregla abriendo "Install Certificates.command", en la carpeta de Python.')
            except (OSError, EOFError, http.client.HTTPException):
                self.cerrar()
            time.sleep(min(30, 2 ** n) + random.random())
        return None


def guardar(archivo, contenido):
    archivo.parent.mkdir(parents=True, exist_ok=True)
    parcial = archivo.with_suffix('.parcial')
    parcial.write_bytes(contenido)
    parcial.replace(archivo)


def indice(nombre):
    return COPIAS / 'indice' / f'{nombre}.txt'


def copias_de(nombre):
    """Las copias útiles de una página: [(fecha, dirección, código)]. Las repetidas traen el mismo código."""
    filas = [x.split() for x in indice(nombre).read_text(encoding='utf-8').splitlines() if x.strip()]
    return [(f, d, codigo) for f, d, tipo, estado, codigo, *_ in filas if (estado == '200' and 'html' in tipo) or 'revisit' in tipo]


def versiones_de(nombre):
    """La primera copia de cada versión distinta: [(fecha, dirección)]"""
    vistas = {}
    for fecha, direccion, codigo in copias_de(nombre):
        vistas.setdefault(codigo, (fecha, direccion))
    return list(vistas.values())


def hacer(tareas, que):
    """Baja lo que falte. tareas: [(archivo donde guardar, ruta, si el contenido sirve)]"""
    faltan = [t for t in tareas if not t[0].exists()]
    por_hilo, fallas = threading.local(), []

    def una(tarea):
        destino, ruta, sirve = tarea
        if not hasattr(por_hilo, 'archivo'):
            por_hilo.archivo = Archivo()
        contenido = por_hilo.archivo.pedir(ruta)
        if contenido is None or not sirve(contenido):
            return destino.name
        guardar(destino, contenido)

    with ThreadPoolExecutor(CONEXIONES) as hilos:
        try:
            for n, falla in enumerate(hilos.map(una, faltan), 1):
                fallas += [falla] if falla else []
                if n % 50 == 0 or n == len(faltan) > 5:
                    print(f'  {que}: {n} de {len(faltan)}', flush=True)
        except BaseException:                   # con Ctrl+C se detiene de inmediato, sin bajar lo que queda
            hilos.shutdown(cancel_futures=True)
            raise
    if fallas:
        raise SinRespuesta(f'No se pudieron bajar {len(fallas)}: {fallas[:5]}. Al correrlo de nuevo sigue donde quedó.')


def bajar_indices(paginas):
    """La lista de copias de cada página. Se vuelve a pedir si tiene más de un día"""
    for n in paginas:
        if indice(n).exists() and time.time() - indice(n).stat().st_mtime > 24 * 3600:
            indice(n).unlink()
    consulta = '/cdx/search/cdx?fl=timestamp,original,mimetype,statuscode,digest&from=2021&url='
    hacer([(indice(n), consulta + d, lambda b: b'<html' not in b[:300].lower()) for n, d in paginas.items()], 'listas de copias')


def bajar_versiones(cuales):
    """cuales: [(nombre, fecha, dirección)]"""
    entera = lambda b: b'</html>' in b[-4000:].lower() and b'Temporarily Offline' not in b
    hacer([(COPIAS / f'{n}@{fecha}.html', f'/web/{fecha}id_/{d}', entera) for n, fecha, d in cuales], 'versiones')


def abrir(nombre, fecha):
    return (COPIAS / f'{nombre}@{fecha}.html').read_text(encoding='utf-8', errors='replace')


# --- lectura de las páginas

def sin_codigo(h):
    return re.sub(r'(?s)<(script|style|noscript)\b.*?</\1>|<!--.*?-->', ' ', h)


def texto(h):
    h = sin_codigo(h)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()


ARANCEL = re.compile(r'Arancel anual\s*(\d{4})?\s*[:.]?\s*\$?\s*(\d{1,3}(?:\.\d{3})+)')


def pesos(x):
    return int(x.replace('.', ''))


def puntos(x):
    return f'{x:,}'.replace(',', '.')


def leer_ficha(h):
    """{(año, monto)} de una ficha. El año es None si la UC no lo escribió"""
    return {(int(a) if a else None, pesos(m)) for a, m in ARANCEL.findall(texto(h))}


def leer_lista(h):
    """{ficha: nombre, grado, año y monto} de la lista de carreras. El año o el monto son None si la UC no los puso"""
    leido = {}
    for tarjeta in re.findall(r'(?s)<article\b.*?</article>', sin_codigo(h)):
        link, nombre = re.search(r'href="[^"]*/carreras/([^"/?#]+)/?"', tarjeta), re.search(r'(?s)<h3[^>]*>(.*?)</h3>', tarjeta)
        if link and nombre:
            grado, monto = re.search(r'(?s)Grado Académico:?\s*</b>(.*?)</div>', tarjeta), ARANCEL.search(texto(tarjeta))
            leido[link[1]] = dict(nombre=texto(nombre[1]), grado=texto(grado[1]).rstrip('.') if grado else '',
                                  anio=int(monto[1]) if monto and monto[1] else None, monto=pesos(monto[2]) if monto else None)
    return leido


def leer_formacion(h):
    """(año, monto) del Programa de Formación Pedagógica en la página de aranceles de pregrado"""
    t = texto(h)
    anio, monto = re.search(r'Aranceles de pregrado Admisión (\d{4})', t), re.search(r'Formación Pedagógica\s*:\s*\$([\d.]+)', t)
    return (int(anio[1]), pesos(monto[1])) if anio and monto else None


def limpio(s):
    s = unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.sub(r'[^a-z ]', ' ', s).split())


def leer_lista_2021(h, fichas):
    """(año, {ficha: monto}) de la lista de aranceles de pregrado de arancelesybeneficios.uc.cl"""
    lineas = [x for x in (re.sub(r'\s+', ' ', y).strip() for y in html.unescape(re.sub(r'<[^>]+>', '\n', sin_codigo(h))).split('\n')) if x]
    inicio = next(i for i, x in enumerate(lineas) if re.search(r'Aranceles de pregrado \d{4}', x))
    por_nombre = {limpio(nombre): ficha for ficha, nombre in fichas.items()}
    leido = {}
    for antes, linea in zip(lineas[inicio:], lineas[inicio + 1:]):
        monto = re.match(r'Arancel anual\s*:\s*\$([\d.]+)', linea)
        if monto:
            for ficha in OTRO_NOMBRE.get(antes) or [por_nombre.get(limpio(antes))]:
                if ficha:
                    leido[ficha] = pesos(monto[1])
    return int(re.search(r'\d{4}', lineas[inicio])[0]), leido


# --- comparación

def leer_pagina():
    """Los años y las carreras que muestra index.html"""
    datos = json.loads(re.search(r'(?s)const DATOS = (\{.*?\n\]\});', (AQUI.parent / 'index.html').read_text(encoding='utf-8'))[1])
    return datos['anios'], datos['carreras']


def juntar(carreras, paginas):
    """visto[ficha][año][monto] = fechas de las versiones que lo muestran"""
    visto = {c['ficha']: defaultdict(lambda: defaultdict(list)) for c in carreras}
    nombres = {c['ficha']: c['nombre'] for c in carreras}
    formacion = []
    for n in paginas:
        for fecha, _ in versiones_de(n):
            h = abrir(n, fecha)
            if n in LISTAS:
                leido = [(ANTIGUA.get(f, f), x['anio'], x['monto']) for f, x in leer_lista(h).items() if x['monto']]
            elif n in ARANCELES:
                formacion += [(fecha, x) for x in [leer_formacion(h)] if x]
                continue
            elif n in LISTA_2021:
                anio, montos = leer_lista_2021(h, nombres)
                leido = [(f, anio, m) for f, m in montos.items()]       # la copia de enero de 2022 ya trae los de 2022
            else:
                leido = [(ANTIGUA.get(n, n), a, m) for a, m in leer_ficha(h)]
            for ficha, anio, monto in leido:
                if ficha in visto:
                    visto[ficha][anio][monto].append(fecha)
    # la ficha de Pedagogía en Educación Media no se actualizó en 2023: ese año sale de la página de aranceles
    media = visto.get('pedagogia-en-educacion-media')
    if media is not None:
        faltan = {a for _, (a, _) in formacion if not media.get(a)}
        for fecha, (anio, monto) in formacion:
            if anio in faltan:
                media[anio][monto].append(fecha)
    return visto


def dia(fecha):
    return f'{fecha[6:8]}-{fecha[4:6]}-{fecha[:4]}'


def leer_en_vivo(anio):
    """Lo que leyó leer_admision.js ese año: {ficha: fila}. Si no se leyó en vivo, el año se compara con las copias"""
    archivo = AQUI / f'montos_{anio}.csv'
    if not archivo.exists():
        return {}
    with open(archivo, encoding='utf-8-sig', newline='') as f:
        return {x['ficha']: x for x in csv.DictReader(f)}


def comparar(anios, carreras, visto):
    previo, en_vivo, filas = anios[0] - 1, leer_en_vivo(anios[-1]), []
    for c in sorted(carreras, key=lambda c: c['nombre']):
        ficha = c['ficha']
        for anio in [previo, *anios]:
            pagina = c.get('antes') if anio == previo else c['valores'].get(str(anio), [None])[0]
            montos, nota = visto[ficha].get(anio, {}), CASOS.get((ficha, anio), '')
            if anio == anios[-1] and en_vivo:
                v = en_vivo.get(ficha)
                iguales = v and v['en_lista'] == v['en_ficha']
                filas.append([c['nombre'], anio, pagina, int(v['en_ficha']) if iguales else '', 'en vivo', v['leido'] if v else '', v['leido'] if v else '', '', nota])
                continue
            if anio == previo and pagina is None:
                continue
            uc = max(montos, key=lambda m: len(montos[m])) if montos else ''
            fechas = sorted(montos.get(uc, []))
            if montos and pagina is None:
                nota = nota or 'Publicado antes de la primera generación'
            filas.append([c['nombre'], anio, pagina or 'Sin registro', uc, len(fechas) or '', dia(fechas[0]) if fechas else '', dia(fechas[-1]) if fechas else '',
                          ', '.join(f'{puntos(m)} en {len(x)}' for m, x in montos.items() if m != uc), nota])
    return filas


def escribir(nombre, titulos, filas):
    with open(AQUI / nombre, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(titulos)
        w.writerows(filas)


def main(pedidas):
    anios, carreras = leer_pagina()
    aparte = (anios[0] - 1, anios[-1])      # estos dos años no salen de las copias de cada ficha
    if pedidas:
        carreras = [c for c in carreras if c['ficha'] in pedidas]
        if len(carreras) != len(pedidas):
            sys.exit('Escribe las fichas como salen en su dirección, por ejemplo: trabajo-social')
    fichas = {c['ficha']: f'{UC}carreras/{c["ficha"]}/' for c in carreras}
    fichas.update({vieja: f'{UC}carreras/{vieja}/' for vieja, nueva in ANTIGUA.items() if nueva in fichas})
    paginas = fichas if pedidas else {**LISTAS, **ARANCELES, **LISTA_2021, **fichas}
    if 'pedagogia-en-educacion-media' in pedidas:
        paginas = {**ARANCELES, **fichas}
    bajar_indices(paginas)
    bajar_versiones([(n, *v) for n in paginas for v in versiones_de(n)])
    filas = comparar(anios, carreras, juntar(carreras, paginas))
    con_monto = [f for f in filas if f[2] != 'Sin registro' and (not pedidas or f[1] not in aparte)]
    distintos = [f for f in con_monto if f[2] != f[3]]
    if pedidas:
        for f in filas:
            if f[1] not in aparte and f[3]:
                print(f'{f[0]} {f[1]}: UC {puntos(f[3])} en {f[4]} versiones, página {f[2] if f[2] == "Sin registro" else puntos(f[2])}', *[f'| también {f[7]}'] * bool(f[7]), *[f'| {f[8]}'] * bool(f[8]))
    else:
        escribir('revision_montos.csv', ['Carrera', 'Año', 'Página', 'UC', 'Versiones que lo dicen', 'Primera', 'Última', 'Otros montos vistos', 'Nota'], filas)
        nombres = {c['ficha']: c['nombre'] for c in carreras}
        escribir('versiones_por_pagina.csv', ['Página', 'Dirección', 'Copias guardadas', 'Versiones distintas', 'Primera', 'Última'],
                 [[nombres.get(ANTIGUA.get(n, n), n), d, len(copias_de(n)), len(versiones_de(n)), dia(copias_de(n)[0][0]), dia(copias_de(n)[-1][0])] for n, d in paginas.items()])
    print(f'Páginas: {len(paginas)}. Versiones: {sum(len(versiones_de(n)) for n in paginas)}. Montos que coinciden: {len(con_monto) - len(distintos)} de {len(con_monto)}.')
    for f in distintos:
        print('  distinto:', *f[:5])


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        main(sys.argv[1:])
    except SinRespuesta as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit('Detenido. Al correrlo de nuevo sigue donde quedó.')
