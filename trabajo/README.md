# Guía del proyecto

La página es un solo archivo, `index.html`, y no se edita a mano. Un comando lee los aranceles que publica la UC, los anota en dos tablas y con ellas arma la página:

```
admision.uc.cl  →  carreras.csv y aranceles.csv  →  index.html
```

- [Preparar](#preparar)
- [Actualizar los aranceles](#actualizar-los-aranceles)
- [Corregir un dato a mano](#corregir-un-dato-a-mano)
- [Cambiar el diseño](#cambiar-el-diseño)
- [Probar](#probar)
- [Publicar](#publicar)
- [Hacer tu propia versión](#hacer-tu-propia-versión)
- [Cómo está planteado](#cómo-está-planteado)
- [Archivos](#archivos)

## Preparar

1. Instala [Python](https://www.python.org/downloads/) 3.9 o más nuevo. No hay que instalar nada más.
2. Baja el proyecto con **Code → Download ZIP**, o con git:

```
git clone https://github.com/nogalsss/aranceles-uc.git
cd aranceles-uc
```

Los comandos de esta guía se corren desde esa carpeta. En Mac y Linux puede ser `python3` en vez de `python`.

## Actualizar los aranceles

```
python actualizar.py
```

Busca la lista de carreras de admision.uc.cl más nueva que tenga guardada web.archive.org, anota los montos nuevos, arma `index.html` y muestra qué cambió y qué conviene revisar. No publica nada.

La UC cambia los montos al año siguiente entre fines de diciembre y comienzos de enero.

### Si web.archive.org todavía no tiene los montos nuevos

Puede tardar semanas. Para no esperar, léelos tú en el navegador:

1. Abre https://admision.uc.cl/carreras/, aprieta F12 y entra a la consola.
2. Pega todo el contenido de [leer_admision.js](../verificacion/leer_admision.js) y aprieta Enter. Si el navegador no deja pegar, escribe ahí lo que te pide y pega de nuevo.
3. En cerca de un minuto se descarga un archivo como `montos_2028.csv`. Muévelo a la carpeta del proyecto y corre:

```
python actualizar.py montos_2028.csv
```

### Qué hace el comando cuando cambia el año

- Cada arancel nuevo queda con el link de su ficha en admision.uc.cl.
- Los del año que termina cambian de link, porque su ficha ya muestra el año nuevo: pasan a una copia de web.archive.org donde se ve ese monto.
- Si la UC mostró dos montos para el año que termina, queda el que aparece en más copias, y avisa.
- Una carrera nueva se agrega sola, como creada ese año. Revisa si es así y si tiene admisión vía PAES.
- Una carrera que ya no sale en la lista no se borra sola: avisa.

La primera vez que cambia el año baja unas 150 páginas, de a dos y con pausas para no cargar web.archive.org, y tarda unos minutos. Si se corta, al correrlo de nuevo sigue donde quedó.

## Corregir un dato a mano

Edita la tabla, en Excel o en un editor de texto, y arma la página:

```
python actualizar.py --sin-buscar
```

`aranceles.csv` tiene una fila por carrera y año:

| Columna | Qué va |
|---|---|
| `ficha` | El final de la dirección de la carrera en admision.uc.cl, por ejemplo `trabajo-social` |
| `anio` | El año de admisión |
| `arancel` | El monto en pesos, por ejemplo `6240000` |
| `fuente` | El link que se abre al hacer clic en el monto. Tiene que ser de la UC, o su copia en web.archive.org |

El primer año de la tabla, 2021, no se muestra: solo sirve para calcular el alza promedio de 2022.

`carreras.csv` tiene una fila por carrera:

| Columna | Qué va |
|---|---|
| `ficha` | La misma de `aranceles.csv` |
| `nombre` y `grado` | Como los escribe la UC |
| `creada` | El año de su primera generación, si es 2022 o después. Antes de ese año la página dice "Sin registro" |
| `paes_desde` | El año en que sumó admisión PAES, si la carrera ya existía |
| `sin_paes` | Por dónde se postula, si no tiene admisión vía PAES |
| `link_sin_paes` | La página de esa vía de admisión |

`revisado.txt` guarda la fecha de la última lectura, por ejemplo `2026-12-27`.

## Cambiar el diseño

Edita [plantilla.html](plantilla.html), que es la página sin los datos: textos, colores y cálculos. Después corre `python actualizar.py --sin-buscar`. Si editas `index.html`, el cambio se pierde la próxima vez que se arma.

## Probar

Abre `index.html` en el navegador: funciona sin servidor. Para revisarla completa:

```
pip install -r trabajo/requirements.txt
python trabajo/probar_pagina.py
```

Compara cada carrera con las tablas y prueba el buscador, el menú, los links y los anchos de teléfono a computador. Usa Chrome o Edge y tarda cerca de un minuto. Tiene que terminar con `con error: 0`.

Para revisar los montos contra todas las copias de admision.uc.cl está [revisar_montos.py](../verificacion/revisar_montos.py), explicado en el [README](../README.md#cómo-se-verificó-cada-monto).

## Publicar

```
git add -A
git commit -m "Aranceles 2028"
git push
```

GitHub Pages muestra el cambio en cerca de un minuto. Si el repositorio no es tuyo, haz un fork y envía un pull request.

## Hacer tu propia versión

1. Haz un fork del repositorio en GitHub.
2. En **Settings → Pages**, elige **Deploy from a branch**, la rama `main` y la carpeta `/ (root)`. Queda en `https://tu-usuario.github.io/aranceles-uc/`.
3. Cambia lo que quieras y publícalo.

Para otra universidad hay que cambiar:

- los datos de `carreras.csv` y `aranceles.csv`;
- la dirección de la universidad en `armar_pagina.py`, que también revisa que las fuentes sean de ese sitio;
- las direcciones y la lectura de cada página en `leer_admision.js` y `revisar_montos.py`;
- los textos, los colores y el logo en `plantilla.html`.

## Cómo está planteado

- Los montos salen solo de la UC: admision.uc.cl y sus copias. Los de 2021 salen de su lista de aranceles.
- Las carreras son las que hoy están en la lista de admisión.
- El año de cada monto es el de admisión.
- Cada arancel lleva el link de su fuente. Si no se encontró, dice "Sin registro".
- Una carrera parte en su primera generación. A veces la UC publica el arancel un año antes: ese monto queda en la tabla y la página no lo muestra.
- El alza promedio es el promedio simple de las carreras con arancel ese año y el anterior.
- El alza acumulada es respecto a 2022, o al primer año con arancel.
- `index.html` lleva adentro los datos, el diseño y los cálculos. Lo único que pide a internet es la letra.

Dos carreras con historia:

- Planificación Urbana existe desde 2014, pero hasta 2026 solo se entraba por College.
- Pedagogía en Religión Católica recibió estudiantes por PAES hasta 2023.

## Archivos

| Archivo | Qué es |
|---|---|
| [actualizar.py](../actualizar.py) | El comando que busca los montos y actualiza la página |
| [carreras.csv](carreras.csv), [aranceles.csv](aranceles.csv) y [revisado.txt](revisado.txt) | Los datos |
| [plantilla.html](plantilla.html) | El diseño y los cálculos de la página |
| [icono](icono) | El logo de la barra y de la pestaña. Es de [El PUClítico](https://elpuclitico.cl/) |
| [armar_pagina.py](armar_pagina.py) | Junta todo lo anterior en `index.html` |
| [probar_pagina.py](probar_pagina.py) | Las pruebas de la página |
| [armar_excel.py](armar_excel.py) y [base_excel.xlsx](base_excel.xlsx) | Rehacen `ARANCELES_UC_ordenado.xlsx`. Tienen sus propios montos: el comando no los actualiza |
| [requirements.txt](requirements.txt) | Lo que se instala solo para las pruebas y el Excel |
| [leer_admision.js](../verificacion/leer_admision.js) | Lee en el navegador los montos que la UC muestra hoy |
| [revisar_montos.py](../verificacion/revisar_montos.py) | Revisa cada monto contra todas las copias guardadas |
