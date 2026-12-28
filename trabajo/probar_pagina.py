"""Compara lo que muestra index.html con los datos, carrera por carrera, y prueba el buscador, el menú y los anchos.

    pip install -r trabajo/requirements.txt
    python trabajo/probar_pagina.py

Usa el Chrome o el Edge que ya está instalado. Si no hay, instala uno con: playwright install chromium
Necesita conexión, para la letra. Va en partes que no dependen entre sí, hasta 4 a la vez, y tarda cerca de un minuto.
"""
import re
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from playwright.sync_api import sync_playwright
from armar_pagina import SALIDA, datos as leer_datos

pagina, datos = SALIDA.as_uri(), leer_datos()
A, carreras = datos['anios'], datos['carreras']
SIN_PAES, PRIMERA_OPCION = 'Sin admisión vía PAES', 'Selecciona tu carrera'


def miles(n):
    return '$' + f'{n:,}'.replace(',', '.')


def porc(x):
    return '' if x is None else ('−' if x < 0 else '') + f'{abs(x) * 100:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.') + '%'


def simple(t):
    return ''.join(c for c in unicodedata.normalize('NFD', t) if not unicodedata.combining(c)).lower()


def direccion(c):
    return re.sub(r'[^a-z0-9]+', '-', simple(c['nombre'])).strip('-')


def dato(c, a):                              # arancel y link
    return c['valores'].get(str(a)) or [None, '']


def alza(c, a):
    hoy, antes = dato(c, a)[0], c.get('antes') if a == A[0] else dato(c, a - 1)[0]
    return hoy / antes - 1 if hoy and antes else None


# lo que se lee en una celda: texto propio, detalle de abajo y link
CELDAS = """s => [...document.querySelectorAll(s)].map(f => [...f.cells].map(x => {
  const y = x.cloneNode(true), chico = [...y.querySelectorAll('small,.via')].map(e => { e.remove(); return e.textContent; });
  return [y.textContent.trim(), chico.join('|'), x.querySelector('a')?.href || ''];
}))"""


def prueba_carreras(pg, igual, parte):
    for c in carreras[parte::3]:
        n = c['nombre']
        pg.click('#abrir')
        igual('primera opción', pg.locator('#lista li').first.text_content(), PRIMERA_OPCION)
        pg.fill('#buscar', n)
        op = pg.evaluate("[...document.querySelectorAll('#lista li')].map(l => [l.firstChild.textContent, l.querySelector('small')?.textContent || ''])")
        i = [x[0] for x in op].index(n)
        igual((n, 'aviso en la lista'), op[i][1], SIN_PAES if 'via' in c else '')
        pg.locator('#lista li').nth(i).click()
        igual((n, 'elegida'), [pg.text_content('#elegida'), pg.text_content('#nombre'), pg.text_content('#grado')], [n, n, c['grado']])
        igual((n, 'panel cerrado'), pg.is_hidden('#panel'), True)
        igual((n, 'dirección'), pg.evaluate('location.hash'), '#' + direccion(c))
        igual((n, 'ficha'), pg.get_attribute('#ficha a', 'href'), datos['fuente'] + c['ficha'] + '/')
        por, link = c.get('via', ('', None))
        igual((n, 'vía'), pg.evaluate("[document.querySelector('#via').textContent, document.querySelector('#via a')?.href || null]"), [SIN_PAES + por if por else '', link])
        con = [a for a in A if dato(c, a)[0]]
        igual((n, 'sin registro hasta que se creó'), con[0] >= c.get('creada', A[0]), True)
        igual((n, 'títulos de la tabla'), pg.evaluate("[...document.querySelectorAll('.evolucion thead th')].map(x => x.textContent)"), ['Año', 'Arancel', 'Alza respecto al año anterior', f'Alza acumulada respecto a {con[0]}'])
        for a, f in zip(A, pg.evaluate(CELDAS, '#evolucion tr')):
            v, u = dato(c, a)
            igual((n, a), f[:2], [[str(a), 'Nueva en admisión PAES' if c.get('paes') == a else '', ''], [miles(v) if v else 'Sin registro', '', u]])
            if c.get('creada') == a:
                fin = ['La carrera se creó este año']
            else:
                fin = [porc(alza(c, a) if a > A[0] else None), porc(v / dato(c, con[0])[0] - 1 if v and a > con[0] else None)]
            igual((n, a, 'alzas'), [x[0] for x in f[2:]], fin)
        globos = "s => [...document.querySelectorAll(s + ' .zona')].map(z => z.getAttribute('aria-label'))"
        igual((n, 'gráfica de arancel'), pg.evaluate(globos, '#g-arancel'), [f'{a}: {miles(dato(c, a)[0])}' for a in con])
        igual((n, 'gráfica de alza'), pg.evaluate(globos, '#g-alza'), [f'{a}: {porc(alza(c, a))}' for a in A[1:] if alza(c, a) is not None])


def prueba_tablas(pg, igual):
    prom = {}
    for a in A:
        xs = [x for x in (alza(c, a) for c in carreras) if x is not None]
        prom[a] = sum(xs) / len(xs)
    F = pg.evaluate("[...document.querySelectorAll('#promedios tbody tr')].map(f => [f.cells[0].textContent, f.cells[2].textContent, f.querySelector('i').offsetWidth / f.querySelector('.pista').offsetWidth])")
    igual('alza promedio', [f[:2] for f in F], [[str(a), porc(prom[a])] for a in A])
    igual('barras del promedio', [abs(f[2] - prom[a] / max(prom.values())) < .01 for a, f in zip(A, F)], [True] * len(A))
    # resumen del último año
    u = A[-1]
    visto = lambda d: round(d[0] * 100, 2)              # con el mismo porcentaje a la vista, orden alfabético
    al = sorted(((alza(c, u), c['nombre'], SIN_PAES + c['via'][0] if 'via' in c else '') for c in carreras if alza(c, u) is not None), key=lambda d: (-visto(d), simple(d[1])))
    menores = sorted((d for d in al if visto(d) <= visto(al[-5])), key=lambda d: (visto(d), simple(d[1])))
    igual('títulos del resumen', pg.evaluate("[...document.querySelectorAll('#general thead th')].map(x => x.textContent)"), [f'Mayor aumento {u}', 'Alza', f'Menor aumento {u}', 'Alza'])
    for i, (que, xs) in enumerate((('mayor', al[:6]), ('menor', menores))):
        filas = pg.evaluate(CELDAS, f'#general > div:nth-child({i + 1}) tbody tr')
        igual(que, [(f[0][0], f[0][1], f[1][0]) for f in filas], [(n, via, porc(x)) for x, n, via in xs])
    hoy = [dato(c, u)[0] for c in carreras]
    igual('tramos', pg.evaluate("[...document.querySelectorAll('.tramos button')].map(b => [b.querySelector('span').textContent, b.querySelector('b').textContent])"),
          [['Más de 10 millones', str(sum(v > 1e7 for v in hoy))], ['Entre 7 y 10 millones', str(sum(7e6 <= v <= 1e7 for v in hoy))], ['Menos de 7 millones', str(sum(v < 7e6 for v in hoy))]])
    # todas las carreras
    T = pg.evaluate(CELDAS, '#todas tbody tr')
    por = {c['nombre']: c for c in carreras}
    igual('todas, una vez cada una', sorted(f[0][0] for f in T), sorted(por))
    for f in T:
        c = por[f[0][0]]
        igual((c['nombre'], 'fila'), f[0][1:], [SIN_PAES + c['via'][0] if 'via' in c else '', datos['fuente'] + c['ficha'] + '/'])
        for a, x in zip(A, f[1:]):
            v, link = dato(c, a)
            detalle = 'se creó este año' if c.get('creada') == a else 'nueva en PAES' if c.get('paes') == a else ''
            igual((c['nombre'], a, 'tabla'), x, [miles(v) if v else 'Sin registro', detalle, link])
    igual('logo y nombre de la barra', pg.evaluate("[...document.querySelectorAll('.inicio a')].map(a => [a.getAttribute('href'), a.target, a.rel, a.getAttribute('aria-label') || a.textContent])"), [['https://elpuclitico.cl/', '', '', 'El PUClítico'], ['#tu-carrera', '', '', 'Aranceles UC']])
    igual('aviso de los links', pg.evaluate("[...document.querySelectorAll('.ayuda')].map(x => [x.closest('section').id, x.textContent.replaceAll('\u00a0', ' ')])"), [['todas-las-carreras', 'Haz clic en un arancel para ver su fuente, o en una carrera para ver su página de admisión.']])
    igual('íconos de la pestaña', pg.evaluate("Promise.all([...document.querySelectorAll('link[rel=icon]')].map(l => new Promise(listo => { const i = new Image(); i.onload = i.onerror = () => listo([l.getAttribute('sizes'), i.naturalWidth + 'x' + i.naturalHeight]); i.src = l.href; })))"), [['32x32'] * 2, ['192x192'] * 2])
    igual('íconos dentro del archivo', pg.evaluate("[...document.querySelectorAll('img,link[rel=icon]')].filter(e => !(e.src || e.href).startsWith('data:image/png;base64,')).length"), 0)
    igual('links de vías', pg.evaluate("[...document.querySelectorAll('#todas .via')].filter(v => v.querySelector('a')).map(v => v.querySelector('a').href).sort()"), sorted(c['via'][1] for c in carreras if 'via' in c and c['via'][1]))
    igual('texto de arriba', [pg.text_content('#revisado'), pg.text_content('#bajada')], ['Revisado el ' + datos['revisado'],
          f'Aranceles de las carreras de pregrado desde {A[0]} hasta {u}, mostrados para las {len(carreras)} carreras que aparecen en admision.uc.cl. Los aranceles recopilados son obtenidos desde la propia página de admisión UC, así como de web.archive.org, que recopila versiones antiguas de los sitios web.'])
    igual('texto del pie', pg.text_content('#pie'), f'Los aranceles de {u} salen de admision.uc.cl y los de años anteriores, de sus versiones pasadas en web.archive.org. El alza promedio de {A[0]} usa también los aranceles UC {A[0] - 1}. Revisado el {datos["revisado"]}.')
    links = lambda s: pg.evaluate("s => [...document.querySelectorAll(s + ' a')].map(a => [a.textContent, a.href, a.target])", s)
    fuentes = [['admision.uc.cl', datos['fuente'], '_blank'], ['web.archive.org', 'https://web.archive.org/web/*/' + datos['fuente'], '_blank']]
    igual('links de arriba', links('#bajada'), fuentes)
    igual('links del pie', links('#pie'), [*fuentes, [f'aranceles UC {A[0] - 1}', datos['previa'], '_blank']])
    en_vivo, copia = r'https://admision\.uc\.cl/', r'https://web\.archive\.org/web/\d{14}/https?://admision\.uc\.cl/'
    igual('y es cierto para cada monto', [(c['nombre'], a) for c in carreras for a in A if dato(c, a)[0] and not re.match(en_vivo if a == u else copia, dato(c, a)[1])], [])
    texto = pg.evaluate("document.documentElement.outerHTML.replace(/https?:\\/\\/[^\"' ]+/g,'')")
    igual('sin aviso de no oficial ni asteriscos', re.findall(r'no oficial|[*]', pg.evaluate("document.body.innerText.toLowerCase()")), [])
    igual('no nombra Wayback Machine', bool(re.search(r'wayback|internet archive', texto, re.I)), False)


def prueba_uso(pg, igual):
    elegida = lambda: pg.text_content('#elegida')
    igual('al abrir', [elegida(), pg.is_hidden('#detalle')], [PRIMERA_OPCION, True])
    # teclado
    pg.focus('#abrir'); pg.keyboard.press('m'); pg.keyboard.type('edicina v'); pg.keyboard.press('Enter')
    igual('teclado', elegida(), 'Medicina Veterinaria')
    pg.keyboard.press('ArrowDown'); igual('abre con flecha', pg.is_visible('#panel'), True)
    pg.keyboard.press('ArrowDown'); pg.keyboard.press('Enter'); igual('flecha y enter', elegida(), 'Música')
    pg.click('#abrir'); pg.fill('#buscar', 'zzz'); igual('sin resultados', 'Ninguna carrera' in pg.text_content('#lista'), True)
    pg.keyboard.press('Escape'); igual('escape', [pg.is_hidden('#panel'), elegida()], [True, 'Música'])
    pg.click('#abrir'); pg.mouse.click(5, 5); igual('clic afuera', pg.is_hidden('#panel'), True)
    # menú: baja a la sección, la marca y no borra la carrera de la dirección
    for i, (seccion, texto) in enumerate((('tu-carrera', 'Tu carrera'), ('alza-promedio', 'Alza promedio'), ('resumen', f'Resumen{A[-1]}'), ('todas-las-carreras', 'Todas'))):
        a = pg.locator('nav a').nth(i)
        a.click()
        pg.wait_for_function("s => { const y = Math.round(scrollY), igual = y === window.antes; window.antes = y; return igual && document.querySelector('nav [aria-current]').hash === '#' + s; }", arg=seccion, polling=150, timeout=5000)
        arriba = pg.evaluate("s => document.getElementById(s).getBoundingClientRect().top - (s === 'tu-carrera' ? 36 : 0)", seccion)
        igual(('menú', seccion), [a.text_content(), abs(arriba - 67) <= 1, pg.evaluate('location.hash')], [texto, True, '#musica'])
        igual(('foco en el título', seccion), pg.evaluate("s => document.getElementById(s).querySelector('h1,h2') === document.activeElement", seccion), True)
    # el logo lleva a El PUClítico en la misma pestaña, al volver sigue la carrera elegida, y el nombre sube al inicio
    pg.context.route('https://elpuclitico.cl/**', lambda r: r.fulfill(body='', content_type='text/html'))
    pg.click('.logo'); pg.wait_for_url('https://elpuclitico.cl/'); igual('logo, sin abrir otra pestaña', len(pg.context.pages), 1)
    pg.go_back(); igual('al volver del logo', [elegida(), pg.is_visible('#detalle')], ['Música', True])
    pg.click('.marca'); pg.wait_for_function('scrollY === 0'); igual('nombre de la barra', pg.evaluate("document.activeElement.id"), 'titulo')
    # los botones del resumen abren y cierran las carreras de cada tramo
    u, boton, abierto = A[-1], pg.locator('.tramos button'), lambda: pg.evaluate("[...document.querySelectorAll('.tramos button')].map(b => b.getAttribute('aria-expanded'))")
    igual('tramos cerrados', [pg.is_hidden('#del-tramo'), abierto()], [True, ['false'] * 3])
    for i, (tramo, cabe) in enumerate((('Más de 10 millones', lambda v: v > 1e7), ('Entre 7 y 10 millones', lambda v: 7e6 <= v <= 1e7), ('Menos de 7 millones', lambda v: v < 7e6))):
        suyas = sorted((-dato(c, u)[0], c['nombre'], SIN_PAES + c['via'][0] if 'via' in c else '') for c in carreras if cabe(dato(c, u)[0]))
        boton.nth(i).click(); filas = pg.evaluate(CELDAS, '#del-tramo tbody tr')
        igual((tramo, 'abierto'), [pg.is_visible('#del-tramo'), abierto(), pg.evaluate("[...document.querySelectorAll('#del-tramo thead th')].map(x => x.textContent)")], [True, ['true' if j == i else 'false' for j in range(3)], [tramo, f'Arancel {u}']])
        igual((tramo, 'carreras'), sorted((f[0][0], f[0][1], f[1][0]) for f in filas), sorted((n, via, miles(-v)) for v, n, via in suyas))
        igual((tramo, 'de mayor a menor'), [f[1][0] for f in filas], [miles(-v) for v, _, _ in suyas])
    boton.nth(2).press('Enter'); igual('tramo cerrado con el teclado', [pg.is_hidden('#del-tramo'), abierto()], [True, ['false'] * 3])
    boton.nth(0).click(); n = pg.text_content('#del-tramo a >> nth=0'); pg.click('#del-tramo a >> nth=0'); igual('carrera del tramo', elegida(), n); boton.nth(0).click()
    # links dentro de la página y gráficas
    pg.click('#general a >> nth=0'); igual('carrera de las tablas', [pg.is_visible('#detalle'), elegida()], [True, pg.text_content('#general a >> nth=0')])
    pg.wait_for_function("Math.abs(document.getElementById('banda').getBoundingClientRect().top - document.querySelector('.menu').getBoundingClientRect().bottom) <= 1")
    pg.locator('#g-arancel .zona').nth(1).hover(); igual('globo con el mouse', pg.locator('#g-arancel .globo').count(), 1)
    pg.locator('#g-alza .zona').nth(1).focus(); igual('globo con teclado', pg.locator('#g-alza .globo').count(), 1)
    pg.click('#abrir'); pg.locator('#lista li').first.click(); igual('volver a la primera opción', [elegida(), pg.is_hidden('#detalle'), pg.evaluate('location.hash')], [PRIMERA_OPCION, True, ''])
    # dirección directa a cada carrera
    for c in carreras:
        pg.evaluate("h => { location.hash = h; }", direccion(c)); pg.wait_for_function("n => document.title.startsWith(n + ':')", arg=c['nombre'])
        igual((c['nombre'], 'dirección directa'), elegida(), c['nombre'])
    igual('ids sin repetir', len({direccion(c) for c in carreras}), len(carreras))


# nada cortado ni encimado, con las 71 carreras
MEDIR = """() => {
  const malas = [], caja = e => e.getBoundingClientRect(), cabe = (e, que) => e.scrollWidth > e.clientWidth && malas.push([que, e.scrollWidth, e.clientWidth]);
  const choca = (a, b) => a.left < b.right - .5 && b.left < a.right - .5 && a.top < b.bottom - 3 && b.top < a.bottom - 3;
  cabe(document.querySelector('nav'), 'menú');
  const ico = document.querySelector('.menu img'), i = caja(ico);     // el ícono de la barra se ve entero, salvo en las pantallas más angostas
  if (innerWidth > 336 ? !ico.naturalWidth || i.height < 32 || i.left < 0 || i.right > caja(document.querySelector('nav')).left : i.height) malas.push(['ícono', i.width, i.height]);
  const l = caja(document.querySelector('.logo')), m = document.querySelector('.menu .ancho');      // se toca en todo el alto de la barra
  if (innerWidth > 336 && (l.height !== m.clientHeight || l.width < 38 || l.left < 0)) malas.push(['logo', l.width, l.height]);
  document.querySelectorAll('#general .marco,.tramos button,#promedios').forEach(e => cabe(e.closest('.marco') || e, 'tablas'));
  document.querySelectorAll('.ayuda').forEach(e => cabe(e, 'aviso'));
  document.querySelectorAll('.tramos button').forEach(b => { b.click(); cabe(document.querySelector('#del-tramo .marco'), b.textContent); cabe(document.documentElement, b.textContent + ', página'); b.click(); });
  for (const c of carreras) {
    elegir(c, true);
    cabe(document.documentElement, c.nombre + ', página');
    const m = document.querySelector('.evolucion').parentElement;
    cabe(m, c.nombre + ', tabla');
    for (const s of m.querySelectorAll('small')) { const r = document.createRange(); r.selectNodeContents(s); if (caja(r).right > caja(m).right) malas.push([c.nombre, s.textContent]); }
    for (const f of document.querySelectorAll('figure')) {
      const ts = [...f.querySelectorAll('svg text')].map(x => [x.textContent, caja(x)]);
      ts.forEach(([n, a], i) => {
        if (a.right > caja(f).right || a.left < caja(f).left) malas.push([c.nombre, f.id, 'se sale', n]);
        ts.slice(i + 1).forEach(([k, b]) => choca(a, b) && malas.push([c.nombre, f.id, 'se enciman', n, k]));
      });
    }
  }
  return malas;
}"""


# en teléfono, "Todas" muestra un año a la vez: lo que se ve con cada botón
POR_ANIO = """() => [...document.querySelectorAll('#elige button')].map(b => {
  b.click();
  return [[...document.querySelectorAll('#elige [aria-pressed=true]')].map(x => x.textContent), [...document.querySelectorAll('#todas tbody tr')].map(f => [...f.cells].filter(x => x.offsetWidth).map(x => (x.querySelector('a') || x).textContent))];
})"""
# los botones siguen bajo el menú al bajar, y tocar el borde de una celda abre su link
AL_BAJAR = """() => {
  const caja = e => e.getBoundingClientRect(), filas = [...document.querySelectorAll('#todas tbody tr')], f = filas.find(f => f.querySelector('.via a'));
  filas[40].scrollIntoView({ block: 'center', behavior: 'instant' });
  const pegados = Math.abs(caja(document.getElementById('elige')).top - caja(document.querySelector('.menu')).bottom) <= 1;
  f.scrollIntoView({ block: 'center', behavior: 'instant' });
  const toca = (x, y) => document.elementFromPoint(x, y)?.closest('a')?.href, celdas = [...f.cells].filter(x => x.offsetWidth), v = f.querySelector('.via a');
  return [pegados, ...celdas.map(x => toca(caja(x).right - 4, caja(x).bottom - 4) === x.querySelector('a').href), toca(caja(v).left + 5, caja(v).top + 5) === v.href];
}"""


def prueba_anchos(pg, igual, *anchos):
    pg.wait_for_function('document.fonts.status === "loaded"')
    igual('letra Rubik', pg.evaluate("[...document.fonts].some(f => f.family.includes('Rubik') && f.status === 'loaded')"), True)
    for w in anchos:
        pg.set_viewport_size({'width': w, 'height': 800}); pg.wait_for_timeout(120)
        igual(('ancho', w), pg.evaluate(MEDIR), [])
        if w > 736:
            igual(('todas', w), pg.evaluate("[document.getElementById('elige').offsetHeight, document.querySelector('#todas tbody tr').cells.length, [...document.querySelectorAll('#todas :is(th,td)')].filter(x => !x.offsetWidth).length]"), [0, len(A) + 1, 0])
            igual(('todas', w, 'entera o se arrastra'), pg.evaluate("(m => m.scrollWidth <= m.clientWidth || getComputedStyle(m).overflowX === 'auto')(document.getElementById('larga'))"), True)
            continue
        igual(('todas', w, 'parte en el último año'), pg.evaluate("[...document.querySelectorAll('#elige [aria-pressed=true]')].map(x => x.textContent)"), [str(A[-1])])
        igual(('todas', w, 'los años caben en sus botones'), pg.evaluate("[...document.querySelectorAll('#elige button')].filter(b => { const r = document.createRange(); r.selectNodeContents(b); return r.getBoundingClientRect().width > b.clientWidth; }).length"), 0)
        igual(('todas', w, 'no se arrastra'), pg.evaluate("(m => m.scrollWidth - m.clientWidth)(document.querySelector('.marco.larga'))"), 0)
        orden = pg.evaluate("carreras.map(c => c.nombre)"); por = {c['nombre']: c for c in carreras}
        for a, (marcado, filas) in zip(A, pg.evaluate(POR_ANIO)):
            igual(('todas', w, a), [marcado, filas], [[str(a)], [[n, miles(dato(por[n], a)[0]) if dato(por[n], a)[0] else 'Sin registro'] for n in orden]])
        igual(('todas', w, 'al bajar'), pg.evaluate(AL_BAJAR), [True] * 4)
        pg.locator('#elige button').last.click()


PARTES = [('carreras', 0), ('carreras', 1), ('carreras', 2), ('uso',), ('tablas',),
          ('anchos', 320, 344, 360, 374), ('anchos', 375, 390, 412, 433), ('anchos', 540, 736, 768, 1024, 1440)]


def abrir(p):
    for canal in ('chrome', 'msedge', None):
        try:
            return p.chromium.launch(channel=canal)
        except Exception as e:
            falla = e
    raise falla


def correr(parte):
    bien, mal, err = [], [], []
    def igual(que, hay, debe):
        bien.append(que) if hay == debe else mal.append((que, hay, debe))
    with sync_playwright() as p:
        b = abrir(p)
        pg = b.new_page(viewport={'width': 1280, 'height': 900})
        pg.set_default_timeout(5000)
        pg.set_default_navigation_timeout(30000)     # la letra viene de internet y puede tardar
        pg.on('pageerror', lambda e: err.append(str(e)))
        pg.on('console', lambda m: err.append(m.text) if m.type == 'error' else None)
        try:
            pg.goto(pagina)
            globals()['prueba_' + parte[0]](pg, igual, *parte[1:])
        except Exception as e:
            mal.append(('se detuvo', type(e).__name__, str(e)[:300]))
        b.close()
    return parte, len(bien), mal, err


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ok, mal, err = 0, [], []
    with ProcessPoolExecutor(4) as grupo:
        for parte, bien, m, e in grupo.map(correr, PARTES):
            print(*parte, '|', bien, 'correctas', f'| {len(m)} con error' if m else '')
            ok += bien; mal += m; err += e
    print('correctas:', ok, '| con error:', len(mal), '| errores de la página:', err)
    for m in mal[:15]: print('  ', m)
    sys.exit(1 if mal or err else 0)
