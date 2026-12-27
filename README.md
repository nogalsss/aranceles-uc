# Aranceles de pregrado UC

Aranceles de pregrado de la Pontificia Universidad Católica de Chile desde 2022, con el alza de cada año.

**Página:** https://nogalsss.github.io/aranceles-uc/

La página nace de la idea de entregar una versión más bonita y formal del Excel con los aranceles de cada carrera.

## Cómo actualizarla

Solo necesita Python 3.9 o más nuevo, sin instalar nada:

```
git clone https://github.com/nogalsss/aranceles-uc.git
cd aranceles-uc
python actualizar.py
```

El comando busca los aranceles nuevos que publicó la UC, arma la página y muestra qué cambió. La [guía](trabajo/README.md) explica cómo leerlos en vivo, corregir un dato, probar, publicar y hacer tu propia versión.

## Archivos

| Archivo | Qué es |
|---|---|
| [ARANCELES_UC_original.xlsx](ARANCELES_UC_original.xlsx) | El Excel original, con 66 carreras de 2022 a 2026 |
| [ARANCELES_UC_ordenado.xlsx](ARANCELES_UC_ordenado.xlsx) | El Excel modificado, en el que se basa la página |
| [index.html](index.html) | La página |
| [actualizar.py](actualizar.py) | El comando que la actualiza |
| [trabajo](trabajo) | Los datos, el diseño y el código con que se arma, con su guía |
| [verificacion](verificacion) | El código con que se revisó cada monto, y sus resultados |

## Qué cambió del original al modificado

- Se agregaron 2027, un buscador de carreras, gráficos y tablas por año.
- Se corrigieron tres montos: Ingeniería Comercial 2022, Enfermería 2023 y Psicología 2023.
- Trabajo Social 2026 dice $6.420.000 en el modificado. La página usa $6.240.000, que es el monto publicado por la UC.

## Fuentes

Todos los montos salen de páginas de la UC. En la página, cada arancel lleva el link de su fuente.

- **El año más nuevo:** [admision.uc.cl](https://admision.uc.cl/carreras/), en la lista de carreras y en la ficha de cada una.
- **Los años anteriores, desde 2022:** las mismas páginas de admision.uc.cl, en las copias que guarda web.archive.org.
- **2021, solo para calcular el alza promedio de los aranceles de las carreras del 2021 al 2022:** [aranceles UC 2021](https://web.archive.org/web/20210725055948/http://arancelesybeneficios.uc.cl/aranceles/aranceles-pregrado).

## Cómo se verificó cada monto

Esta es la revisión del 27 de diciembre de 2026, con los aranceles de 2022 a 2027.

web.archive.org guarda copias de una misma página en distintas fechas. Estas son, por ejemplo, [las de la ficha de Trabajo Social](https://web.archive.org/web/2026*/https://admision.uc.cl/carreras/trabajo-social/). Un programa las leyó todas para ver si la UC mostró siempre el mismo monto:

1. Pide la lista de copias de cada ficha y de la lista de carreras, desde 2021.
2. Descarta las repetidas. Cada copia trae un código que sale de su contenido: si dos tienen el mismo código, son la misma versión.
3. Baja cada versión distinta y busca en ella "Arancel anual", el año y el monto.
4. Cuenta cuántas versiones muestran cada monto y entre qué fechas, y lo compara con la página.

| Qué se leyó | Páginas | Copias guardadas | Versiones distintas |
|---|---:|---:|---:|
| Fichas de las carreras | 72 | 1.329 | 1.288 |
| Lista de carreras | 2 | 60 | 54 |
| Aranceles de pregrado | 1 | 16 | 16 |
| Aranceles UC 2021 | 1 | 6 | 6 |
| **Total** | **76** | **1.411** | **1.364** |

Son 72 fichas para 71 carreras porque una cambió de dirección.

| Año | Montos | Versiones que muestran cada monto |
|---|---:|---|
| 2021 | 62 | 5 |
| 2022 | 63 | De 11 a 26 |
| 2023 | 66 | De 9 a 18, salvo Pedagogía en Educación Media, con 3 |
| 2024 | 68 | De 15 a 23 |
| 2025 | 69 | De 18 a 24 |
| 2026 | 71 | De 7 a 12 |
| 2027 | 71 | Leído en vivo, en la lista y en la ficha |

Los 408 montos de la página coinciden con los de la UC. El detalle está en estos archivos:

- [revision_montos.csv](verificacion/revision_montos.csv): cada monto, cuántas versiones lo muestran y entre qué fechas.
- [versiones_por_pagina.csv](verificacion/versiones_por_pagina.csv): cuántas copias y versiones tiene cada página.
- [montos_2027.csv](verificacion/montos_2027.csv): lo leído en vivo.

### Casos especiales

Si la UC mostró dos montos para un mismo año, vale el que aparece en más versiones.

| Carrera y año | Monto | Qué pasó |
|---|---:|---|
| Ciencia Política 2023 | $6.064.000 | Desde septiembre de 2023 la ficha repitió el monto de 2022, $5.328.000 |
| Física 2024 | $5.020.000 | La lista del 4 de enero de 2024 decía $5.704.000 y la UC lo corrigió |
| Geografía 2025 | $5.286.000 | La lista del 15 de enero de 2025 decía $5.412.000 y la UC lo corrigió |
| Actuación 2025 | $6.008.000 | La lista del 15 de enero de 2025 decía $6.006.000 y la UC lo corrigió |
| Planificación Urbana 2026 | $8.360.000 | Desde agosto de 2026 la lista muestra $7.892.000 sin año, que es el monto de 2025 |
| Pedagogía en Educación Media 2023 | $5.416.000 | La ficha no se actualizó ese año. El monto sale de la página de aranceles de pregrado, como Programa de Formación Pedagógica |

El año de cada monto es el de admisión. Seis montos que la UC publicó antes de la primera generación de una carrera quedan como "Sin registro".

### Cómo correr el código

```
python verificacion/revisar_montos.py
```

La primera vez baja todas las versiones, de a dos y con pausas para no cargar web.archive.org, y tarda cerca de media hora. Para revisar una sola carrera: `python verificacion/revisar_montos.py trabajo-social`.

Los aranceles del año más nuevo se leen con [leer_admision.js](verificacion/leer_admision.js), que se pega en la consola del navegador en la lista de carreras de admision.uc.cl.

## Licencia

El código es abierto, con licencia [MIT](LICENSE): cualquiera puede usarlo, cambiarlo y compartirlo. Los aranceles son datos publicados por la UC, y el logo de la barra es de [El PUClítico](https://elpuclitico.cl/).
