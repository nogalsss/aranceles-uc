"""Rehace ARANCELES_UC_ordenado.xlsx a partir de base_excel.xlsx.

    pip install -r trabajo/requirements.txt
    python trabajo/armar_excel.py

Deja el resultado en trabajo/ARANCELES_UC_nuevo.xlsx, para no pisar el Excel de la carpeta principal.
Los valores de las fórmulas aparecen al abrirlo en Excel. La página no usa este Excel: sus montos están en aranceles.csv.
"""
from pathlib import Path
import openpyxl
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.text import (CharacterProperties, Paragraph,
                                   ParagraphProperties, RegularTextRun)
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils.units import pixels_to_EMU
from openpyxl.utils import get_column_letter as L
from openpyxl.utils.indexed_list import IndexedList
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableFormula, TableStyleInfo

AQUI = Path(__file__).resolve().parent
SRC, OUT = AQUI / 'base_excel.xlsx', AQUI / 'ARANCELES_UC_nuevo.xlsx'
YEARS = [2022, 2023, 2024, 2025, 2026, 2027]
MIL, PCT = '#,##0', '0.00%'

# ---------- datos de la versión anterior, sin tocar ningún valor ----------
src = openpyxl.load_workbook(SRC)
sd = src['Datos']
data = []
for r in range(2, sd.max_row + 1):
    vals = [sd.cell(r, 2 + 2 * k).value for k in range(6)]
    if sd.cell(r, 1).value and any(v is not None for v in vals):
        data.append((sd.cell(r, 1).value, vals))
# estos 3 valores van como los publicó la UC en la ficha de cada carrera
UC = {('Ingeniería Comercial', 2022): (7526000, 6996000), ('Enfermería', 2023): (4948000, 5632000),
      ('Psicología', 2023): (6999000, 6990000)}
for name, vals in data:
    for (n, y), (antes, uc) in UC.items():
        if n == name:
            assert vals[YEARS.index(y)] == antes, (n, vals)
            vals[YEARS.index(y)] = uc
sw = src['Web UC histórico']
web = []
for r in range(2, sw.max_row + 1):
    if sw.cell(r, 13).value:
        web.append((sw.cell(r, 1).value, [sw.cell(r, 3 + k).value for k in range(6)],
                    sw.cell(r, 11).value, sw.cell(r, 12).value, sw.cell(r, 13).value))
for x in web:
    if x[0] == 'Bachillerato Inicia en Ciencias Naturales y Matemática - Campus Villarrica':
        assert x[1][3] == 6356000
        x[1][3] = None      # en 2025 la UC no publicó su arancel
    if x[0] == 'Planificación Urbana':
        assert x[1][4] is None
        x[1][4] = 8360000
assert len(data) == 66 and len(web) == 71, (len(data), len(web))
last = len(data) + 1

# ---------- libro con la letra del archivo original ----------
wb = Workbook()
BASE = Font(name='Arial', size=10)
wb._fonts = IndexedList([BASE])
wb._named_styles['Normal'].font = BASE
wb.properties.creator = ''
BOLD = Font(name='Arial', size=10, bold=True)
LINK = Font(name='Arial', size=10, underline='single', color='0563C1')
CEN = Alignment(horizontal='center')


def put(ws, r, c, v, fmt=None, center=True, font=None):
    cell = ws.cell(r, c, v)
    if fmt:
        cell.number_format = fmt
    if center:
        cell.alignment = CEN
    if font:
        cell.font = font
    return cell


def header(ws, names, r=1):
    for j, t in enumerate(names, 1):
        put(ws, r, j, t, center=j > 1, font=BOLD)


def table(ws, name, ref, headers, calc=None):
    t = Table(displayName=name, ref=ref)
    t._initialise_columns()
    for col, h in zip(t.tableColumns, headers):
        col.name = h
        if calc and h in calc:
            col.calculatedColumnFormula = TableFormula(attr_text=calc[h])
    t.tableStyleInfo = TableStyleInfo(name=None, showFirstColumn=False, showLastColumn=False,
                                      showRowStripes=False, showColumnStripes=False)
    ws.add_table(t)


def widths(ws, ws_widths):
    for j, w in enumerate(ws_widths, 1):
        ws.column_dimensions[L(j)].width = w


def page(ws):
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = 9
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)


f = wb.active
f.title = 'Filtrador'
d = wb.create_sheet('Datos')
p = wb.create_sheet('Por año')
s = wb.create_sheet('Resumen por año')
w = wb.create_sheet('Web UC histórico')

# ---------- Datos ----------
heads = ['Selecciona tu carrera', '2022']
for y in YEARS[1:]:
    heads += [f'Alza {y}', str(y)]
header(d, heads)


def alza(r, k):
    a, b = L(2 + 2 * k), L(4 + 2 * k)
    return f'IF(AND(ISNUMBER({a}{r}),ISNUMBER({b}{r})),{b}{r}/{a}{r}-1,"")'


for r, (name, vals) in enumerate(data, 2):
    put(d, r, 1, name, center=False)
    for k, v in enumerate(vals):
        put(d, r, 2 + 2 * k, v, MIL)
        if k < 5:
            put(d, r, 3 + 2 * k, '=' + alza(r, k), PCT)
table(d, 'TablaDatos', f'A1:L{last}', heads, {f'Alza {YEARS[k + 1]}': alza(2, k) for k in range(5)})
widths(d, [62] + [12] * 11)
d.freeze_panes = 'B2'

# ---------- Por año ----------
heads = ['Carrera', 'Año', 'Arancel', 'Alza']
header(p, heads)
r = 2
for y in YEARS:
    for name, _ in data:
        put(p, r, 1, name, center=False)
        put(p, r, 2, y)
        val = f'INDEX(Datos!$A:$L,MATCH($A{r},Datos!$A:$A,0),MATCH($B{r}&"",Datos!$1:$1,0))'
        put(p, r, 3, f'=IF(ISNUMBER({val}),{val},"")', MIL)
        put(p, r, 4, f'=IFERROR(INDEX(Datos!$A:$L,MATCH($A{r},Datos!$A:$A,0),'
                     f'MATCH("Alza "&$B{r},Datos!$1:$1,0)),"")', PCT)
        r += 1
table(p, 'TablaPorAnio', f'A1:D{r - 1}', heads)
widths(p, [62, 10, 14, 12])
p.freeze_panes = 'A2'

# ---------- Resumen por año ----------
heads = ['Año', 'Arancel promedio', 'Alza promedio', 'Carreras']
header(s, heads)
s['A1'].alignment = CEN
P = "'Por año'"
for r, y in enumerate(YEARS, 2):
    put(s, r, 1, y)
    put(s, r, 2, f'=AVERAGEIFS({P}!$C:$C,{P}!$B:$B,$A{r})', MIL)
    put(s, r, 3, f'=IFERROR(AVERAGEIFS({P}!$D:$D,{P}!$B:$B,$A{r}),"")', PCT)
    put(s, r, 4, f'=COUNTIFS({P}!$B:$B,$A{r},{P}!$C:$C,">0")', '0')
table(s, 'TablaResumen', f'A1:D{len(YEARS) + 1}', heads)
widths(s, [10, 20, 18, 12])

# ---------- Web UC histórico ----------
heads = ['Carrera'] + [str(y) for y in YEARS] + ['Diferencias con Datos', 'Grado académico', 'Puntaje', 'Enlace']
header(w, heads)
for r, (name, vals, grado, punt, url) in enumerate(web, 2):
    put(w, r, 1, name, center=False)
    for k, v in enumerate(vals):
        put(w, r, 2 + k, v, MIL)
    partes = []
    for k, y in enumerate(YEARS):
        c = L(2 + k)
        dato = f'INDEX(Datos!${L(2 + 2 * k)}:${L(2 + 2 * k)},MATCH($A{r},Datos!$A:$A,0))'
        partes.append(f'IF(AND(ISNUMBER({c}{r}),ISNUMBER({dato})),IF({c}{r}<>{dato},"{y} ",""),"")')
    put(w, r, 8, f'=IF(ISNUMBER(MATCH($A{r},Datos!$A:$A,0)),TRIM({"&".join(partes)}),"No está en Datos")')
    put(w, r, 9, grado, center=False)
    try:
        punt = float(punt)
    except (TypeError, ValueError):
        pass
    put(w, r, 10, punt, '0.00' if isinstance(punt, float) else None)
    put(w, r, 11, f'=HYPERLINK("{url}","Ver")', font=LINK)
table(w, 'TablaWebHistorico', f'A1:K{len(web) + 1}', heads)
widths(w, [62] + [12] * 6 + [23, 66, 28, 10])
w.freeze_panes = 'B2'

# ---------- Filtrador ----------
# Orden: título y selector, evolución de la carrera, dos gráficos lado a lado, tablas.
# El selector es UNA sola celda ancha (F2): en Excel en línea, si se combina con columnas
# vecinas, la lista desplegable corta los nombres.
NOM, ALZ, AR = (f'Datos!${c}$2:${c}${last}' for c in 'AKL')
MED, FINA, NADA = Side(style='medium'), Side(style='thin'), Side()
PX = {'A': 70, 'B': 70, 'C': 112, 'D': 70, 'E': 26, 'F': 456, 'G': 70, 'H': 26, 'I': 112, 'J': 70}
for col, px in PX.items():
    f.column_dimensions[col].width = px / 7


def une(r, c1, c2):
    f.merge_cells(start_row=r, start_column=c1, end_row=r, end_column=c2)


def caja(r1, c1, r2, c2):
    """Borde exterior de la tabla y línea fina bajo el encabezado."""
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            f.cell(r, c).border = Border(
                left=MED if c == c1 else NADA, right=MED if c == c2 else NADA,
                top=MED if r == r1 else NADA,
                bottom=MED if r == r2 else FINA if r == r1 else NADA)


def nombre(r, first):
    """Carrera de la fila r; si empata con la fila de arriba, toma la siguiente de la lista."""
    if first:
        return f'INDEX({NOM},MATCH(G{r},{ALZ},0))'
    pos = f'MATCH(F{r - 1},{NOM},0)'
    return (f'INDEX({NOM},IF(G{r}=G{r - 1},{pos}+MATCH(G{r},INDEX({ALZ},{pos}+1):INDEX({ALZ},ROWS({ALZ})),0),'
            f'MATCH(G{r},{ALZ},0)))')


# título y selector
put(f, 1, 6, 'Busca tu carrera', font=Font(name='Arial', size=20, bold=True))
f['F1'].alignment = Alignment(horizontal='center', vertical='center')
put(f, 2, 6, 'Selecciona tu carrera', font=Font(name='Arial', size=16))
f['F2'].alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
caja(2, 6, 2, 6)
dv = DataValidation(type='list', formula1=f'Datos!$A$1:$A${last}', allow_blank=False,
                    showErrorMessage=True, showInputMessage=False)
f.add_data_validation(dv)
dv.add('F2')

# evolución de la carrera elegida
E0 = 4
for c, t in ((3, 'Año'), (6, 'Arancel'), (7, 'Alza'), (8, 'Alza acumulada')):
    put(f, E0, c, t, font=BOLD)
for k, y in enumerate(YEARS):
    r, col = E0 + 1 + k, L(2 + 2 * k)
    put(f, r, 3, y)
    dato = f'INDEX(Datos!${col}$2:${col}${last},MATCH($F$2,{NOM},0))'
    put(f, r, 6, f'=IFERROR(IF({dato}="","",{dato}),"")', MIL)
    put(f, r, 7, f'=IF(AND(ISNUMBER(F{r - 1}),ISNUMBER(F{r})),F{r}/F{r - 1}-1,"")' if k else None, PCT)
    put(f, r, 8, f'=IF(G{r}="","",(1+N(H{r - 1}))*(1+G{r})-1)' if k else None, PCT)
E1 = E0 + len(YEARS)
for r in range(E0, E1 + 1):
    une(r, 3, 5)
    une(r, 8, 9)
caja(E0, 3, E1, 9)

# tablas de información, después de los gráficos
G0, G1 = E1 + 2, E1 + 12
T0 = G1 + 2
put(f, T0, 2, 'Arancel 2027', center=False, font=BOLD)
put(f, T0, 4, 'Carreras', font=BOLD)
for r, (t, form) in enumerate([
        ('Más de 10 millones', f'=COUNTIF({AR},">10000000")'),
        ('Entre 7 y 10 millones', f'=COUNTIFS({AR},">=7000000",{AR},"<=10000000")'),
        ('Menos de 7 millones', f'=COUNTIF({AR},"<7000000")')], T0 + 1):
    put(f, r, 2, t, center=False)
    put(f, r, 4, form, '0')
for r in range(T0, T0 + 4):
    une(r, 2, 3)
caja(T0, 2, T0 + 3, 4)

put(f, T0, 6, 'Mayor aumento 2027', center=False, font=BOLD)
put(f, T0, 7, 'Alza', font=BOLD)
for q in range(6):
    r = T0 + 1 + q
    put(f, r, 7, f'=LARGE({ALZ},ROWS(G${T0 + 1}:G{r}))', PCT)
    put(f, r, 6, '=' + nombre(r, q == 0), center=False)
caja(T0, 6, T0 + 6, 7)

put(f, T0, 9, 'Promedio 2027', center=False, font=BOLD)
put(f, T0, 10, f'=AVERAGE({ALZ})', PCT, font=BOLD)
caja(T0, 9, T0, 10)

M0, EMPATES = T0 + 8, 13
put(f, M0, 6, 'Menor aumento 2027', center=False, font=BOLD)
put(f, M0, 7, 'Alza', font=BOLD)
for q in range(20):   # las 5 menores más todas las que empatan con ellas
    r = M0 + 1 + q
    k = f'SMALL({ALZ},ROWS(G${M0 + 1}:G{r}))'
    put(f, r, 7, f'=IFERROR(IF({k}<=SMALL({ALZ},5),{k},""),"")', PCT)
    put(f, r, 6, f'=IF(G{r}="","",{nombre(r, q == 0)})', center=False)
caja(M0, 6, M0 + EMPATES, 7)

# sangría para que el texto no quede pegado al borde
for c, r0, r1 in ((2, T0, T0 + 3), (6, T0, M0 + 20), (9, T0, T0)):
    for r in range(r0, r1 + 1):
        f.cell(r, c).alignment = Alignment(horizontal='left', indent=1)

# alto de filas
alto = {1: 33, 2: 45, 3: 9, E1 + 1: 9, G1 + 1: 9, T0 + 7: 9}
for r in range(1, M0 + EMPATES + 1):
    f.row_dimensions[r].height = alto.get(r, 13.5)


def grafico(titulo, col, fmt, color, desde, hasta, tope=None, paso=None):
    ch = BarChart()
    ch.type = 'col'
    cp = CharacterProperties(sz=1200, b=False)
    ch.title = Title(overlay=False, tx=Text(rich=RichText(p=[Paragraph(
        pPr=ParagraphProperties(defRPr=cp), r=[RegularTextRun(rPr=cp, t=titulo)])])))
    ch.add_data(Reference(f, min_col=col, min_row=E0, max_row=E1), titles_from_data=True)
    ch.set_categories(Reference(f, min_col=3, min_row=E0 + 1, max_row=E1))
    ch.series[0].graphicalProperties.solidFill = color
    ch.legend = None
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.y_axis.scaling.min = 0
    ch.y_axis.number_format = fmt
    ch.y_axis.scaling.max = tope
    ch.y_axis.majorUnit = paso
    ch.anchor = TwoCellAnchor(editAs='oneCell', _from=AnchorMarker(row=G0 - 1, **desde),
                              to=AnchorMarker(row=G1, **hasta))
    f.add_chart(ch)


medio = sum(PX[c] for c in 'BCDEFGHIJ') // 2 - sum(PX[c] for c in 'BCDE')   # mitad del bloque, dentro de F
grafico('Arancel', 6, '[=0]0;[<1000]"";#,##0', '70AD47', dict(col=1, colOff=0), dict(col=5, colOff=pixels_to_EMU(medio - 6)))
grafico('Alza', 7, '0%', 'ED7D31', dict(col=5, colOff=pixels_to_EMU(medio + 6)), dict(col=10, colOff=0), tope=0.2, paso=0.05)

for ws in wb:
    page(ws)
f.print_options.horizontalCentered = True
f.sheet_view.selection[0].activeCell = 'F2'
f.sheet_view.selection[0].sqref = 'F2'
wb.active = 0
wb.save(OUT)
print(OUT.name, 'listo:', ', '.join(ws.title for ws in wb))
