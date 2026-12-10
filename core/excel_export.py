"""Exporta el estudio a un Excel editable con fórmulas vivas, gráfico y logos."""
from __future__ import annotations

import io
from datetime import date

import pandas as pd

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference, ScatterChart, Series
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

FONT = "Arial"
AZUL_OSC = "1F3864"
AZUL = "2E75B6"
CELESTE = "DDEBF7"
AMARILLO = "FFF2CC"
GRIS = "F2F2F2"

thin = Side(style="thin", color="A6A6A6")
BORDE = Border(left=thin, right=thin, top=thin, bottom=thin)
F_TXT = Font(name=FONT, size=10)
F_B = Font(name=FONT, size=10, bold=True)
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_LINK = Font(name=FONT, size=10, color="008000")
F_HDR = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FILL_HDR = PatternFill("solid", fgColor=AZUL)
FILL_IN = PatternFill("solid", fgColor=AMARILLO)
FILL_SUB = PatternFill("solid", fgColor=CELESTE)
FILL_GRIS = PatternFill("solid", fgColor=GRIS)
CENTRO = Alignment(horizontal="center", vertical="center", wrap_text=True)
IZQ = Alignment(horizontal="left", vertical="center", wrap_text=True)

PRIMERA_FILA = 7  # filas 1-5 reservadas para logos y título


EQ_DIR = __import__("pathlib").Path(__file__).resolve().parent.parent / "assets" / "ecuaciones"


def _ecuaciones(ws, fila, items, col_ini=2, paso_cols=3, escala=0.5, titulo=None):
    """Coloca ecuaciones (imágenes en formato de ecuación) en una franja horizontal.
    items: lista de (etiqueta, nombre_png). Devuelve la siguiente fila libre."""
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.utils.units import pixels_to_EMU
    if titulo:
        _celda(ws, f"{get_column_letter(col_ini)}{fila}", titulo, Font(name=FONT, size=9, bold=True), borde=False,
               align=Alignment(horizontal="left"))
        fila += 1
    por_fila = max(1, len(items))
    for k, (lab, nom) in enumerate(items):
        col = col_ini + k * paso_cols
        _celda(ws, f"{get_column_letter(col)}{fila}", lab, Font(name=FONT, size=8, italic=True, color="595959"),
               borde=False, align=Alignment(horizontal="left"))
        img = XLImage(str(EQ_DIR / f"{nom}.png"))
        w, h = img.width * escala, img.height * escala
        img.width, img.height = w, h
        img.anchor = OneCellAnchor(_from=AnchorMarker(col=col - 1, colOff=pixels_to_EMU(4), row=fila,
                                                      rowOff=pixels_to_EMU(3)),
                                   ext=XDRPositiveSize2D(pixels_to_EMU(w), pixels_to_EMU(h)))
        ws.add_image(img)
    for r in range(fila, fila + 4):
        ws.row_dimensions[r].height = 15
    return fila + 4


def _fijar_alturas(ws):
    """Alturas explícitas en todas las filas para que las ecuaciones no se desplacen al abrir el archivo."""
    for r in range(1, ws.max_row + 1):
        if ws.row_dimensions[r].height is not None:
            continue
        alto = 15
        for c in ws[r]:
            if (isinstance(c.value, str) and not c.value.startswith("=") and c.alignment is not None
                    and c.alignment.wrap_text):
                w = ws.column_dimensions[c.column_letter].width or 9
                lineas = -(-len(c.value) // max(int(w * 1.1), 1))
                if c.coordinate in ws.merged_cells:
                    lineas = 1
                alto = max(alto, min(15 * lineas, 60))
        ws.row_dimensions[r].height = alto


def _encabezado(ws, titulo: str, subtitulo: str, logos: list[bytes], ancho_cols: int):
    ws.sheet_view.showGridLines = False
    for r in range(1, 6):
        ws.row_dimensions[r].height = 18
    ultima = get_column_letter(ancho_cols)
    ws.merge_cells(f"B2:{get_column_letter(ancho_cols - 1)}2")
    ws.merge_cells(f"B3:{get_column_letter(ancho_cols - 1)}3")
    ws.merge_cells(f"B4:{get_column_letter(ancho_cols - 1)}4")
    ws["B2"] = titulo
    ws["B2"].font = Font(name=FONT, size=14, bold=True, color=AZUL_OSC)
    ws["B3"] = subtitulo
    ws["B3"].font = Font(name=FONT, size=10, italic=True, color="404040")
    ws["B4"] = "Proyección poblacional y tasa de crecimiento promedio anual"
    ws["B4"].font = Font(name=FONT, size=9, color="7F7F7F")
    for c in ("B2", "B3", "B4"):
        ws[c].alignment = Alignment(horizontal="center", vertical="center")
    for col in range(1, ancho_cols + 1):
        ws.cell(row=5, column=col).border = Border(bottom=Side(style="medium", color=AZUL_OSC))
    # Logos: el primero a la izquierda, el segundo a la derecha, el resto junto al segundo
    anclas = ["A1", f"{ultima}1"] + [f"{get_column_letter(max(1, ancho_cols - i))}1" for i in range(1, 4)]
    for i, data in enumerate(logos[:5]):
        try:
            img = XLImage(io.BytesIO(data))
            esc = 70 / img.height
            img.height, img.width = 70, img.width * esc
            ws.add_image(img, anclas[i])
        except Exception:  # imagen no válida: se omite sin romper el archivo
            continue


def _celda(ws, ref, valor, font=F_TXT, fill=None, fmt=None, align=IZQ, borde=True):
    c = ws[ref]
    c.value = valor
    c.font = font
    if fill:
        c.fill = fill
    if fmt:
        c.number_format = fmt
    c.alignment = align
    if borde:
        c.border = BORDE
    return c


def _hdr(ws, fila, col, textos):
    for j, t in enumerate(textos):
        _celda(ws, f"{get_column_letter(col + j)}{fila}", t, F_HDR, FILL_HDR, align=CENTRO)


def generar_excel(d: dict) -> bytes:
    """d: diccionario con ficha, censos, tasas, proyeccion, caudales, norma, logos."""
    wb = Workbook()
    logos = d.get("logos", [])
    lugar = d["ficha"].get("Parroquia", "")
    subt = f"Parroquia {lugar} – Cantón {d['ficha'].get('Cantón','')} – Provincia de {d['ficha'].get('Provincia','')}"
    proyecto = d["ficha"].get("Proyecto", "Estudio de abastecimiento de agua potable")

    # ------------------------------------------------------------------ Ficha
    ws = wb.active
    ws.title = "Ficha"
    _encabezado(ws, proyecto.upper(), subt, logos, 5)
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 34
    ws.column_dimensions["C"].width = 48
    ws.column_dimensions["D"].width = 14
    ws.column_dimensions["E"].width = 14
    f = PRIMERA_FILA
    ws.merge_cells(f"B{f}:C{f}")
    _celda(ws, f"B{f}", "FICHA TÉCNICA DE UBICACIÓN Y DEL PROYECTO", F_HDR, FILL_HDR, align=CENTRO)
    f += 1
    for k, v in d["ficha"].items():
        if k.startswith("§"):
            ws.merge_cells(f"B{f}:C{f}")
            _celda(ws, f"B{f}", k[1:], F_B, FILL_SUB)
        else:
            _celda(ws, f"B{f}", k, F_B, FILL_GRIS)
            _celda(ws, f"C{f}", v if v not in (None, "") else "—", F_INPUT)
        f += 1
    f += 1
    _celda(ws, f"B{f}", "Leyenda", F_B, borde=False)
    _celda(ws, f"C{f}", "Texto azul = dato ingresado (editable)", F_INPUT, borde=False)
    _celda(ws, f"C{f+1}", "Texto negro = fórmula   ·   Texto verde = vínculo a otra hoja", F_TXT, borde=False)
    _celda(ws, f"C{f+2}", "Fondo amarillo = parámetro de diseño que puedes cambiar", F_TXT, FILL_IN, borde=False)
    _celda(ws, f"B{f+4}", f"Generado el {date.today():%d/%m/%Y} con la app de Proyección Poblacional",
           Font(name=FONT, size=8, italic=True, color="7F7F7F"), borde=False)

    # ---------------------------------------------------------------- Censos
    ws = wb.create_sheet("Censos")
    _encabezado(ws, "DATOS CENSALES Y TASAS DE CRECIMIENTO", subt, logos, 9)
    anchos = [3, 14, 10, 14, 14, 14, 14, 14, 14]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    f = PRIMERA_FILA
    _hdr(ws, f, 2, ["Año censal", "", "Población (hab)", "Fuente"])
    ws.merge_cells(start_row=f, start_column=2, end_row=f, end_column=3)
    ws.merge_cells(start_row=f, start_column=5, end_row=f, end_column=9)
    censos = d["censos"]
    fila_c0 = f + 1
    for i, (anio, pob, fuente) in enumerate(censos):
        r = fila_c0 + i
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
        _celda(ws, f"B{r}", int(anio), F_INPUT, FILL_IN, "0", CENTRO)
        _celda(ws, f"D{r}", float(pob), F_INPUT, FILL_IN, "#,##0", CENTRO)
        ws.merge_cells(start_row=r, start_column=5, end_row=r, end_column=9)
        _celda(ws, f"E{r}", fuente, F_TXT)
    fila_cn = fila_c0 + len(censos) - 1

    f = fila_cn + 3
    _celda(ws, f"B{f-1}", "Tasas por período intercensal", F_B, borde=False, align=Alignment(horizontal="left"))
    _hdr(ws, f, 2, ["Período", "Δt (años)", "P inicial", "P final", "ka (hab/año)",
                    "Aritmética", "Geométrica", "Exponencial"])
    fila_t0 = f + 1
    for i in range(len(censos) - 1):
        r = fila_t0 + i
        a, b = fila_c0 + i, fila_c0 + i + 1
        _celda(ws, f"B{r}", f'=B{a}&"–"&B{b}', F_TXT, align=CENTRO)
        _celda(ws, f"C{r}", f"=B{b}-B{a}", F_TXT, fmt="0", align=CENTRO)
        _celda(ws, f"D{r}", f"=D{a}", F_TXT, fmt="#,##0", align=CENTRO)
        _celda(ws, f"E{r}", f"=D{b}", F_TXT, fmt="#,##0", align=CENTRO)
        _celda(ws, f"F{r}", f"=(E{r}-D{r})/C{r}", F_TXT, fmt="#,##0.00", align=CENTRO)
        _celda(ws, f"G{r}", f"=F{r}/D{r}", F_TXT, fmt="0.000%", align=CENTRO)
        _celda(ws, f"H{r}", f"=(E{r}/D{r})^(1/C{r})-1", F_TXT, fmt="0.000%", align=CENTRO)
        _celda(ws, f"I{r}", f"=(LN(E{r})-LN(D{r}))/C{r}", F_TXT, fmt="0.000%", align=CENTRO)
    fila_tn = fila_t0 + len(censos) - 2
    fp = fila_tn + 1
    ws.merge_cells(f"B{fp}:E{fp}")
    _celda(ws, f"B{fp}", "PROMEDIO", F_B, FILL_SUB, align=CENTRO)
    for col in "FGHI":
        _celda(ws, f"{col}{fp}", f"=AVERAGE({col}{fila_t0}:{col}{fila_tn})", F_B, FILL_SUB,
               "0.000%" if col != "F" else "#,##0.00", CENTRO)
    r = fp + 2
    r = _ecuaciones(ws, r, [("Aritmético", "i_arit"), ("Geométrico", "i_geom"), ("Exponencial", "i_expo")],
                    col_ini=2, paso_cols=3,
                    titulo="Tasa de cada período despejada de las ecuaciones NB 688, Tabla 2.2 "
                           "(P0 = censo anterior, Pf = censo posterior, t = años entre censos):")
    _celda(ws, f"B{r}", "La tasa de cada método es el promedio de las tasas de cada período.",
           Font(name=FONT, size=9, italic=True), borde=False, align=Alignment())
    ref_promedios = {"Aritmético": f"Censos!$G${fp}", "Geométrico": f"Censos!$H${fp}",
                     "Exponencial": f"Censos!$I${fp}"}

    # ----------------------------------------------------------------- Tasas
    ws = wb.create_sheet("Tasas")
    _encabezado(ws, "TASA DE CRECIMIENTO ADOPTADA", subt, logos, 5)
    for c, w in zip("ABCDE", [3, 46, 16, 60, 4]):
        ws.column_dimensions[c].width = w
    t = d["tasas"]
    f = PRIMERA_FILA
    _hdr(ws, f, 2, ["Concepto", "Tasa anual", "Observación"])
    filas = [
        ("Promedio método aritmético", f"={ref_promedios['Aritmético']}", F_LINK, "Calculada (hoja Censos)"),
        ("Promedio método geométrico", f"={ref_promedios['Geométrico']}", F_LINK, "Calculada (hoja Censos)"),
        ("Promedio método exponencial", f"={ref_promedios['Exponencial']}", F_LINK, "Calculada (hoja Censos)"),
        ("Tasa INEC parroquial 2010–2022", t.get("inec_parroquia"), F_INPUT, "INEC, CPV 2022, Tabla 5.2"),
        ("Tasa INEC cantonal 2010–2022", t.get("inec_canton"), F_INPUT, "INEC, CPV 2022, Tabla 5.1"),
        ("Tasa INEC provincial 2010–2022", t.get("inec_provincia"), F_INPUT, "INEC, CPV 2022, Tabla 5"),
        (f"Tasa referencial por región ({t.get('region','')})", t.get("tasa_region"), F_INPUT,
         "CPE INEN 5 Parte 9-2 (Sierra 1,0 %; Costa, Amazonía y Galápagos 1,5 %)"),
    ]
    for i, (lab, val, font, obs) in enumerate(filas):
        r = f + 1 + i
        _celda(ws, f"B{r}", lab, F_B, FILL_GRIS)
        _celda(ws, f"C{r}", val, font, fmt="0.000%", align=CENTRO)
        _celda(ws, f"D{r}", obs, F_TXT)
    r = f + 2 + len(filas)
    fila_tasa = r
    _celda(ws, f"B{r}", "TASA ADOPTADA PARA EL DISEÑO (i)", Font(name=FONT, size=11, bold=True, color=AZUL_OSC), FILL_SUB)
    c = _celda(ws, f"C{r}", t["adoptada"], Font(name=FONT, size=11, bold=True, color="0000FF"), FILL_IN, "0.000%", CENTRO)
    c.comment = Comment("Celda editable: cambia la tasa y toda la proyección se recalcula.", "App")
    _celda(ws, f"D{r}", t.get("criterio", ""), F_TXT)
    ws.row_dimensions[r].height = 45
    r += 1
    fila_metodo = r
    _celda(ws, f"B{r}", "MÉTODO ADOPTADO PARA EL DISEÑO", Font(name=FONT, size=11, bold=True, color=AZUL_OSC), FILL_SUB)
    _celda(ws, f"C{r}", t["metodo"], Font(name=FONT, size=11, bold=True, color="0000FF"), FILL_IN, align=CENTRO)
    lista = "Aritmético,Geométrico,Exponencial" + (",Componentes" if d["proyeccion"].get("componentes") else "")
    _celda(ws, f"D{r}", "Lista desplegable: " + lista.replace(",", ", "), F_TXT)
    dv = DataValidation(type="list", formula1=f'"{lista}"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add(f"C{r}")
    r += 2
    _celda(ws, f"B{r}", "Criterios normativos aplicados", F_B, borde=False)
    for regla in d["norma"]["reglas"]:
        r += 1
        ws.merge_cells(f"B{r}:D{r}")
        _celda(ws, f"B{r}", "• " + regla, Font(name=FONT, size=9), borde=False)
        ws.row_dimensions[r].height = 26

    # ------------------------------------------------------------ Proyección
    ws = wb.create_sheet("Proyeccion")
    _encabezado(ws, "PROYECCIÓN DE LA POBLACIÓN", subt, logos, 8)
    for c, w in zip("ABCDEFGHI", [3, 40, 14, 12, 16, 16, 16, 18, 18]):
        ws.column_dimensions[c].width = w
    p = d["proyeccion"]
    compv = p.get("componentes")
    f = PRIMERA_FILA
    _hdr(ws, f, 2, ["Parámetro", "Valor"])
    params = [
        ("Población del último censo P0 (hab)", f"=Censos!$D${fila_cn}", F_LINK, "#,##0"),
        ("Año del último censo (t0)", f"=Censos!$B${fila_cn}", F_LINK, "0"),
        ("Tasa adoptada i (%)", f"=Tasas!$C${fila_tasa}*100", F_LINK, "0.000"),
        ("Método adoptado", f"=Tasas!$C${fila_metodo}", F_LINK, "@"),
        ("Ajuste por población flotante/migratoria", p.get("ajuste", 0.0), F_INPUT, "0.0%"),
        ("Año inicial del proyecto", p["anio_ini"], F_INPUT, "0"),
        ("Período de diseño (años)", p["periodo"], F_INPUT, "0"),
    ]
    celdas = {}
    for i, (lab, val, font, fmt) in enumerate(params):
        r = f + 1 + i
        _celda(ws, f"B{r}", lab, F_B, FILL_GRIS)
        _celda(ws, f"C{r}", val, font, FILL_IN if font is F_INPUT else None, fmt, CENTRO)
        celdas[i] = f"$C${r}"
    P0, T0, I, MET, AJ, AINI, PER = (celdas[k] for k in range(7))
    _celda(ws, f"D{f+7}", "años", F_TXT, borde=False)
    _celda(ws, f"E{f+5}", "← editable", Font(name=FONT, size=8, italic=True, color="7F7F7F"), borde=False)

    f = f + 10
    _hdr(ws, f, 2, ["Año", "n", "t = Año − t0", "Aritmético", "Geométrico", "Exponencial", "Población de diseño"]
         + (["Componentes (edad y sexo)"] if compv else []))
    fila_p0 = f + 1
    n_filas = int(p["periodo"]) + 1
    for k in range(n_filas):
        r = fila_p0 + k
        _celda(ws, f"B{r}", f"={AINI}+C{r}", F_TXT, fmt="0", align=CENTRO)
        _celda(ws, f"C{r}", k, F_TXT, fmt="0", align=CENTRO)
        _celda(ws, f"D{r}", f"=B{r}-{T0}", F_TXT, fmt="0", align=CENTRO)
        _celda(ws, f"E{r}", f"=ROUND({P0}*(1+{I}*D{r}/100)*(1+{AJ}),0)", F_TXT, fmt="#,##0", align=CENTRO)
        _celda(ws, f"F{r}", f"=ROUND({P0}*(1+{I}/100)^D{r}*(1+{AJ}),0)", F_TXT, fmt="#,##0", align=CENTRO)
        _celda(ws, f"G{r}", f"=ROUND({P0}*EXP({I}*D{r}/100)*(1+{AJ}),0)", F_TXT, fmt="#,##0", align=CENTRO)
        if compv:
            _celda(ws, f"I{r}", f"=ROUND({compv[k]:.4f}*(1+{AJ}),0)", F_TXT, fmt="#,##0", align=CENTRO)
            frm = (f'=IF({MET}="Aritmético",E{r},IF({MET}="Exponencial",G{r},'
                   f'IF({MET}="Componentes",I{r},F{r})))')
        else:
            frm = f'=IF({MET}="Aritmético",E{r},IF({MET}="Exponencial",G{r},F{r}))'
        _celda(ws, f"H{r}", frm, F_B, FILL_SUB, "#,##0", CENTRO)
    fila_pn = fila_p0 + n_filas - 1
    r = fila_pn + 2
    r = _ecuaciones(ws, r, [("Aritmético", "arit"), ("Geométrico", "geom"), ("Exponencial", "expo")],
                    col_ini=2, paso_cols=2,
                    titulo="Ecuaciones (NB 688, Tabla 2.2): i = tasa en %, t = años desde el último censo")
    for t_ in ["Componentes: proyección por edad y sexo (fecundidad, mortalidad y migración); ver hojas EdadSexo y "
               "Componentes. Sus valores vienen de la app." if compv else "",
               "Las filas de la tabla corresponden al período de diseño elegido en la app. Si en Excel aumentas el "
               "período, copia la última fila hacia abajo."]:
        if t_:
            _celda(ws, f"B{r}", t_, Font(name=FONT, size=9, italic=True), borde=False, align=Alignment())
            r += 1

    # Gráfico como el de referencia del curso: datos censales + métodos en un solo gráfico (ejes X numéricos)
    ch = ScatterChart()
    ch.title = f"PROYECCIÓN DE POBLACIÓN ({p['anio_ini']}-{p['anio_ini'] + int(p['periodo'])})"
    ch.style = 13
    ch.y_axis.title = "PROYECCIÓN DE POBLACIÓN"
    ch.x_axis.title = "AÑO"
    ch.height, ch.width = 11, 19
    xs = Reference(ws, min_col=2, min_row=fila_p0, max_row=fila_pn)
    estilos = [(6, "GEOMÉTRICO", "70AD47", "diamond", None), (5, "ARITMÉTICO", "7030A0", "square", None),
               (7, "EXPONENCIAL", "FF0000", "none", "dash")]
    if compv:
        estilos.insert(0, (9, "COMPONENTES DEMOGRÁFICAS", "2E75B6", "circle", None))
    for col, nombre, color, marca, guion in estilos:
        srs = Series(Reference(ws, min_col=col, min_row=fila_p0, max_row=fila_pn), xs, title=nombre)
        srs.graphicalProperties.line.solidFill = color
        srs.graphicalProperties.line.width = 19050
        if guion:
            srs.graphicalProperties.line.dashStyle = guion
        srs.marker.symbol = marca
        if marca != "none":
            srs.marker.size = 4
            srs.marker.graphicalProperties.solidFill = color
            srs.marker.graphicalProperties.line.solidFill = color
        srs.smooth = False
        ch.series.append(srs)
    cs = Series(Reference(wb["Censos"], min_col=4, min_row=fila_c0, max_row=fila_cn),
                Reference(wb["Censos"], min_col=2, min_row=fila_c0, max_row=fila_cn), title="DATOS CENSALES")
    cs.graphicalProperties.line.solidFill = "000000"
    cs.graphicalProperties.line.width = 19050
    cs.marker.symbol = "circle"
    cs.marker.size = 7
    cs.marker.graphicalProperties.solidFill = "ED7D31"
    cs.marker.graphicalProperties.line.solidFill = "ED7D31"
    cs.smooth = False
    ch.series.append(cs)
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.scaling.min = int(censos[0][0]) - 2
    ch.x_axis.scaling.max = p["anio_ini"] + int(p["periodo"]) + 2
    ch.x_axis.number_format = "0"
    p_min = min(float(c_[1]) for c_ in censos)
    ch.y_axis.scaling.min = max(0, int(p_min * 0.85 // 100) * 100)
    ch.y_axis.numFmt = "#,##0"
    ch.legend.position = "r"
    ws.add_chart(ch, "K7" if compv else "J7")

    # -------------------------------------------------------------- Caudales
    c_ = d.get("caudales")
    if c_:
        _hoja_caudales(wb, c_, subt, logos, fila_p0, n_filas, int(p["anio_ini"]))

    # ------------------------------------------------------- Edad y sexo (componentes)
    es = d.get("edad_sexo")
    if es:
        _hoja_edad_sexo(wb, es, subt, logos, lugar)
        _hoja_componentes(wb, es, subt, logos, lugar)

    # ------------------------------------------------------------- Normativa
    ws = wb.create_sheet("Normativa")
    _encabezado(ws, "NORMATIVA Y REFERENCIAS", subt, logos, 4)
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 90
    n = d["norma"]
    f = PRIMERA_FILA
    for lab, val in [("Ámbito", n["ambito"]), ("Norma aplicada", n["codigo"]), ("Título", n["titulo"]),
                     ("Entidad", n["entidad"]), ("Período de diseño", n["nota_periodo"])]:
        _celda(ws, f"B{f}", lab, F_B, FILL_GRIS)
        _celda(ws, f"C{f}", val, F_TXT)
        ws.row_dimensions[f].height = 30
        f += 1
    f += 1
    _celda(ws, f"B{f}", "Referencias", F_B, borde=False)
    for ref in n["referencias"]:
        f += 1
        _celda(ws, f"C{f}", "• " + ref, Font(name=FONT, size=9), borde=False)

    for hoja in wb.worksheets:
        if hoja._images:
            _fijar_alturas(hoja)
        hoja.page_setup.orientation = "landscape"
        hoja.page_setup.fitToWidth = 1
        hoja.sheet_properties.pageSetUpPr.fitToPage = True
        hoja.print_options.horizontalCentered = True

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _hoja_edad_sexo(wb, es, subt, logos, lugar):
    ws = wb.create_sheet("EdadSexo")
    _encabezado(ws, "POBLACIÓN POR EDAD Y SEXO", subt, logos, 11)
    anchos = [3, 12, 12, 12, 12, 10, 3, 12, 12, 12, 10]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    gr = es["grupos"]
    a0, af = int(es["anio_base"]), int(es["anio_fin"])
    bloques = [(a0, 2, "Fuente: " + es.get("fuente", "INEC CPV 2022")), (af, 8, "Proyección por componentes (app)")]
    filas_tot = {}
    for anio, col0, nota in bloques:
        c = [get_column_letter(col0 + j) for j in range(5)]
        f = PRIMERA_FILA
        ws.merge_cells(f"{c[0]}{f}:{c[3 if col0 == 8 else 4]}{f}")
        _celda(ws, f"{c[0]}{f}", f"Año {anio}", F_HDR, FILL_HDR, align=CENTRO)
        hdr = ["Edad", "Hombres", "Mujeres", "Total", "IM"] if col0 == 2 else ["Edad", "Hombres", "Mujeres", "IM"]
        _hdr(ws, f + 1, col0, hdr)
        g = gr[gr["Año"] == anio]
        r0 = f + 2
        for k, (_, row) in enumerate(g.iterrows()):
            r = r0 + k
            _celda(ws, f"{c[0]}{r}", row["Grupo"], F_TXT, align=CENTRO)
            fnt = F_INPUT if col0 == 2 else F_TXT
            _celda(ws, f"{c[1]}{r}", round(float(row["Hombres"]), 1), fnt, fmt="#,##0", align=CENTRO)
            _celda(ws, f"{c[2]}{r}", round(float(row["Mujeres"]), 1), fnt, fmt="#,##0", align=CENTRO)
            if col0 == 2:
                _celda(ws, f"{c[3]}{r}", f"={c[1]}{r}+{c[2]}{r}", F_TXT, fmt="#,##0", align=CENTRO)
                _celda(ws, f"{c[4]}{r}", f"=IF({c[2]}{r}=0,\"\",{c[1]}{r}/{c[2]}{r}*100)", F_TXT, fmt="0.0", align=CENTRO)
            else:
                _celda(ws, f"{c[3]}{r}", f"=IF({c[2]}{r}=0,\"\",{c[1]}{r}/{c[2]}{r}*100)", F_TXT, fmt="0.0", align=CENTRO)
        rn = r0 + len(g) - 1
        rt = rn + 1
        _celda(ws, f"{c[0]}{rt}", "Total", F_B, FILL_SUB, align=CENTRO)
        _celda(ws, f"{c[1]}{rt}", f"=SUM({c[1]}{r0}:{c[1]}{rn})", F_B, FILL_SUB, "#,##0", CENTRO)
        _celda(ws, f"{c[2]}{rt}", f"=SUM({c[2]}{r0}:{c[2]}{rn})", F_B, FILL_SUB, "#,##0", CENTRO)
        if col0 == 2:
            _celda(ws, f"{c[3]}{rt}", f"=SUM({c[3]}{r0}:{c[3]}{rn})", F_B, FILL_SUB, "#,##0", CENTRO)
            _celda(ws, f"{c[4]}{rt}", f"={c[1]}{rt}/{c[2]}{rt}*100", F_B, FILL_SUB, "0.0", CENTRO)
        else:
            _celda(ws, f"{c[3]}{rt}", f"={c[1]}{rt}/{c[2]}{rt}*100", F_B, FILL_SUB, "0.0", CENTRO)
        _celda(ws, f"{c[0]}{rt+1}", nota, Font(name=FONT, size=8, italic=True), borde=False, align=Alignment())
        filas_tot[anio] = (r0, rn)
    # columnas auxiliares para las pirámides (hombres en negativo)
    r0, rn = filas_tot[a0]
    aux = 14
    ws.cell(row=PRIMERA_FILA + 1, column=aux, value="Edad").font = F_B
    for j, t in enumerate([f"Hombres {a0}", f"Mujeres {a0}", f"Hombres {af}", f"Mujeres {af}"]):
        ws.cell(row=PRIMERA_FILA + 1, column=aux + 1 + j, value=t).font = F_B
    for k in range(rn - r0 + 1):
        r = r0 + k
        ws.cell(row=r, column=aux, value=f"=B{r}")
        ws.cell(row=r, column=aux + 1, value=f"=-C{r}").number_format = "#,##0;#,##0"
        ws.cell(row=r, column=aux + 2, value=f"=D{r}").number_format = "#,##0"
        ws.cell(row=r, column=aux + 3, value=f"=-I{r}").number_format = "#,##0;#,##0"
        ws.cell(row=r, column=aux + 4, value=f"=J{r}").number_format = "#,##0"
    for j, (anio, cols) in enumerate([(a0, (aux + 1, aux + 2)), (af, (aux + 3, aux + 4))]):
        ch = BarChart()
        ch.type = "bar"
        ch.grouping = "clustered"
        ch.overlap = 100
        ch.gapWidth = 10
        ch.title = f"Pirámide de población {anio} – {lugar}"
        for col, color in zip(cols, ["2E75B6", "D9467A"]):
            ref = Reference(ws, min_col=col, min_row=PRIMERA_FILA + 1, max_row=rn)
            ch.add_data(ref, titles_from_data=True)
            ch.series[-1].graphicalProperties.solidFill = color
            ch.series[-1].graphicalProperties.line.solidFill = color
        ch.set_categories(Reference(ws, min_col=aux, min_row=r0, max_row=rn))
        ch.x_axis.delete = False
        ch.y_axis.delete = False
        ch.y_axis.numFmt = "#,##0;#,##0"
        ch.y_axis.majorGridlines = None
        ch.x_axis.tickLblPos = "low"
        ch.legend.position = "b"
        ch.height, ch.width = 10, 13
        ws.add_chart(ch, f"B{rn + 5 + j * 22}")
    for col in range(aux, aux + 5):
        ws.column_dimensions[get_column_letter(col)].hidden = False
        ws.column_dimensions[get_column_letter(col)].width = 12
    ws.cell(row=PRIMERA_FILA, column=aux, value="Datos auxiliares para las pirámides (hombres en negativo)").font = \
        Font(name=FONT, size=8, italic=True, color="7F7F7F")


def _hoja_componentes(wb, es, subt, logos, lugar):
    ws = wb.create_sheet("Componentes")
    _encabezado(ws, "PROYECCIÓN POR COMPONENTES (TIPO SPECTRUM – DEMPROJ)", subt, logos, 12)
    sup = es["sup"]
    an = es["anual"]
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 34
    for col in range(3, 22):
        ws.column_dimensions[get_column_letter(col)].width = 13
    f = PRIMERA_FILA
    _hdr(ws, f, 2, ["Supuesto", f"Inicial ({sup['anio_base']})", f"Final ({sup['anio_final']})"])
    filas = [("Tasa global de fecundidad (hijos por mujer)", sup["tgf_ini"], sup["tgf_fin"], "0.00"),
             ("Esperanza de vida al nacer – hombres (años)", sup["e0h_ini"], sup["e0h_fin"], "0.0"),
             ("Esperanza de vida al nacer – mujeres (años)", sup["e0m_ini"], sup["e0m_fin"], "0.0"),
             ("Relación de sexos al nacer (H por 100 M)", sup["rsn"], sup.get("rsn_fin") or sup["rsn"], "0.0"),
             ("Migración neta (% anual)", sup["mig_ini"], sup["mig_fin"], "0.000")]
    for i, (lab, a, b, fm) in enumerate(filas):
        r = f + 1 + i
        _celda(ws, f"B{r}", lab, F_B, FILL_GRIS)
        _celda(ws, f"C{r}", a, F_INPUT, fmt=fm, align=CENTRO)
        _celda(ws, f"D{r}", b, F_INPUT, fmt=fm, align=CENTRO)
    r = f + len(filas) + 2
    par = es.get("paridez")
    grupos_f = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]
    if par and par[-1] > 0:
        _hdr(ws, r, 2, ["Edad de la madre", "Indicador INEC", "Diferencia", "ASFR (%)"])
        for i, (g, v) in enumerate(zip(grupos_f, par)):
            rr = r + 1 + i
            _celda(ws, f"B{rr}", g, F_TXT, align=CENTRO)
            _celda(ws, f"C{rr}", v, F_INPUT, fmt="0.0000", align=CENTRO)
            _celda(ws, f"D{rr}", f"=C{rr}" if i == 0 else f"=C{rr}-C{rr-1}", F_TXT, fmt="0.0000", align=CENTRO)
            _celda(ws, f"E{rr}", f"=D{rr}/$C${r+7}*100", F_TXT, fmt="0.00", align=CENTRO)
        _celda(ws, f"B{r+8}", "Suma", F_B, FILL_SUB, align=CENTRO)
        _celda(ws, f"E{r+8}", f"=SUM(E{r+1}:E{r+7})", F_B, FILL_SUB, "0.00", CENTRO)
        _celda(ws, f"B{r+9}", "Indicador: promedio de hijas/os nacidas/os vivos actualmente, por edad de la madre "
               "(INEC CPV 2022).", Font(name=FONT, size=8, italic=True), borde=False, align=Alignment())
        r = r + 11
    else:
        _hdr(ws, r, 2, ["Distribución de la fecundidad (ASFR)", "%"])
        tot = sum(sup["asfr_pct"]) or 1
        for i, (g, v) in enumerate(zip(grupos_f, sup["asfr_pct"])):
            _celda(ws, f"B{r+1+i}", g, F_TXT, align=CENTRO)
            _celda(ws, f"C{r+1+i}", v / tot * 100, F_INPUT, fmt="0.00", align=CENTRO)
        r = r + 9
    notas = ["Método de componentes: P(x+1,t+1) = P(x,t)·S(x) + M(x);  nacimientos B = Σ f(x)·Mujeres(x).",
             "Mortalidad: tabla de vida modelo (sistema logito de Brass, estándar general) ajustada a e0.",
             "Valores entre el año inicial y el final interpolados linealmente; migración repartida por edad con "
             "perfil típico (mayoría 15-34 años).",
             "Referencias de supuestos: Naciones Unidas, World Population Prospects 2024 (Ecuador 2022); "
             "población base INEC CPV 2022."]
    for t in notas:
        _celda(ws, f"B{r}", t, Font(name=FONT, size=9, italic=True), borde=False, align=Alignment())
        r += 1
    r += 1
    cols = ["Año", "Total", "Hombres", "Mujeres", "Índice de masculinidad", "Nacimientos", "Defunciones",
            "Migración neta", "Tasa bruta de natalidad (‰)", "Tasa bruta de mortalidad (‰)", "Crecimiento (%)",
            "TGF", "e0 hombres", "e0 mujeres", "0-14 (%)", "15-64 (%)", "65+ (%)", "Razón de dependencia",
            "Edad mediana"]
    _hdr(ws, r, 2, cols)
    ws.row_dimensions[r].height = 42
    r0 = r + 1
    fmts = {"Año": "0", "Total": "#,##0", "Hombres": "#,##0", "Mujeres": "#,##0", "Nacimientos": "#,##0.0",
            "Defunciones": "#,##0.0", "Migración neta": "#,##0.0", "TGF": "0.00"}
    for k, (_, row) in enumerate(an.iterrows()):
        for j, cname in enumerate(cols):
            v = row[cname]
            v = None if pd.isna(v) else (int(v) if cname == "Año" else round(float(v), 4))
            _celda(ws, f"{get_column_letter(2 + j)}{r0 + k}", v, F_TXT, fmt=fmts.get(cname, "0.0"), align=CENTRO)
    rn = r0 + len(an) - 1
    ch = LineChart()
    ch.title = f"Población total y por sexo – {lugar}"
    ch.y_axis.title = "Habitantes"
    ch.add_data(Reference(ws, min_col=3, max_col=5, min_row=r0 - 1, max_row=rn), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=2, min_row=r0, max_row=rn))
    for srs, col in zip(ch.series, ["1F3864", "2E75B6", "D9467A"]):
        srs.graphicalProperties.line.solidFill = col
        srs.graphicalProperties.line.width = 22000
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.y_axis.numFmt = "#,##0"
    ch.legend.position = "b"
    ch.height, ch.width = 9, 18
    ws.add_chart(ch, "F7")


def _hoja_caudales(wb, c_, subt, logos, fila_p0, n_filas, anio_ini):
    """Tabla anual de caudales (mismas columnas del formato del ingeniero) ligada a la hoja Proyeccion."""
    rural = c_["ambito"] == "Rural"
    ws = wb.create_sheet("Caudales")
    if rural:
        cols = ["Año", "Población", "% de cobertura", "Población con servicio (hab)", "Dotación (l/hab/día)",
                "% de fugas", "Caudal medio diario (l/s)", "Caudal máximo diario (l/s)",
                "Caudal máximo horario (l/s)", "Captación aguas superficiales (l/s)",
                "Captación aguas subterráneas (l/s)", "Conducción aguas superficiales (l/s)",
                "Conducción aguas subterráneas (l/s)", "Red de distribución (l/s)", "Planta de tratamiento (l/s)",
                "Almacenamiento (m³)"]
        titulo = "CAUDALES DE DISEÑO – ÁREA RURAL (NORMA CO 10.07-602)"
    else:
        cols = ["Año", "Población", "% de cobertura", "Población con servicio (hab)", "Dotación (l/hab/día)",
                "Caudal medio diario (l/s)", "Caudal máximo diario (l/s)", "Caudal máximo horario (l/s)",
                "Dotación contra incendios (l/s)", "Captación aguas superficiales (l/s)",
                "Captación aguas subterráneas (l/s)", "Conducción aguas superficiales (l/s)",
                "Conducción aguas subterráneas (l/s)", "Red de distribución (l/s)",
                "Planta de tratamiento agua superficial (l/s)", "Planta de tratamiento agua subterránea (l/s)",
                "Volumen de regulación (m³)", "Volumen contra incendios (m³)", "Volumen de emergencia (m³)",
                "Volumen de reserva (m³)"]
        titulo = "CAUDALES DE DISEÑO – ÁREA URBANA (NORMA CO 10.07-601)"
    ncol = len(cols) + 1
    _encabezado(ws, titulo, subt, logos, ncol)
    ws.column_dimensions["A"].width = 3
    for j in range(len(cols)):
        ws.column_dimensions[get_column_letter(2 + j)].width = 11
    # parámetros
    f = PRIMERA_FILA
    if rural:
        params = [("Nivel de servicio (Tabla 5.2)", c_["nivel"], "@"), ("Clima", c_["clima"], "@"),
                  ("Dotación (Tabla 5.3), l/hab/día", c_["dotacion"], "0"), ("Fugas (Tabla 5.4), %", c_["fugas"], "0"),
                  ("Cobertura, %", c_["cobertura"], "0"), ("KMD (4.5.2)", 1.25, "0.00"), ("KMH (4.5.3)", 3, "0.00"),
                  ("Horas de bombeo al día", c_["horas"], "0")]
    else:
        params = [("Clima", c_["clima_u"], "@"), ("Dotación (Tabla V.3), l/hab/día", c_["dot_u"], "0"),
                  ("Cobertura, %", c_["cobertura"], "0"), ("Kmax.día", c_["k1"], "0.00"),
                  ("Kmax.hor", c_["k2"], "0.00"), ("Región (incendios)", c_["region"], "@"),
                  ("Red = QMH + incendio (1 = sí)", 1 if c_["red_inc"] else 0, "0")]
    ws.merge_cells(start_row=f, start_column=2, end_row=f, end_column=4)
    _celda(ws, f"B{f}", "Parámetro", F_HDR, FILL_HDR, align=CENTRO)
    _celda(ws, f"E{f}", "Valor", F_HDR, FILL_HDR, align=CENTRO)
    ref = {}
    for k, (lab, v, fm) in enumerate(params):
        r = f + 1 + k
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
        _celda(ws, f"B{r}", lab, F_B, FILL_GRIS)
        _celda(ws, f"E{r}", v, F_INPUT, FILL_IN, fm, CENTRO)
        ref[lab] = f"$E${r}"
    r_h = f + len(params) + 2
    _hdr(ws, r_h, 2, cols)
    ws.row_dimensions[r_h].height = 64
    for j in range(len(cols)):
        ws.cell(row=r_h, column=2 + j).alignment = Alignment(horizontal="center", vertical="center",
                                                             wrap_text=True)
    r0 = r_h + 1
    for k in range(n_filas):
        r = r0 + k
        L = {c: get_column_letter(2 + j) for j, c in enumerate(cols)}
        _celda(ws, f"{L['Año']}{r}", f"=Proyeccion!$B${fila_p0 + k}", F_LINK, fmt="0", align=CENTRO)
        _celda(ws, f"{L['Población']}{r}", f"=Proyeccion!$H${fila_p0 + k}", F_LINK, fmt="#,##0", align=CENTRO)
        cob = ref["Cobertura, %"]
        _celda(ws, f"{L['% de cobertura']}{r}", f"={cob}", F_TXT, fmt="0", align=CENTRO)
        P, CB = L["Población"], L["% de cobertura"]
        _celda(ws, f"{L['Población con servicio (hab)']}{r}", f"=ROUND({P}{r}*{CB}{r}/100,0)", F_TXT,
               fmt="#,##0", align=CENTRO)
        PS, DT = L["Población con servicio (hab)"], L["Dotación (l/hab/día)"]
        frm = {}
        if rural:
            frm[DT] = f"={ref['Dotación (Tabla 5.3), l/hab/día']}"
            FG = L["% de fugas"]
            frm[FG] = f"={ref['Fugas (Tabla 5.4), %']}"
            QM, QD, QH = L["Caudal medio diario (l/s)"], L["Caudal máximo diario (l/s)"], L["Caudal máximo horario (l/s)"]
            frm[QM] = f"=ROUND((1+{FG}{r}/100)*{PS}{r}*{DT}{r}/86400,2)"
            frm[QD] = f"=ROUND({ref['KMD (4.5.2)']}*{QM}{r},2)"
            frm[QH] = f"=ROUND({ref['KMH (4.5.3)']}*{QM}{r},2)"
            frm[L["Captación aguas superficiales (l/s)"]] = f"=ROUND(1.2*{QD}{r},2)"
            frm[L["Captación aguas subterráneas (l/s)"]] = f"=ROUND(1.2*{QD}{r},2)"
            frm[L["Conducción aguas superficiales (l/s)"]] = f"=ROUND(1.1*{QD}{r},2)"
            frm[L["Conducción aguas subterráneas (l/s)"]] = f"=ROUND(1.05*{QD}{r}*24/{ref['Horas de bombeo al día']},2)"
            frm[L["Red de distribución (l/s)"]] = f"={QH}{r}"
            frm[L["Planta de tratamiento (l/s)"]] = f"=ROUND(1.1*{QD}{r},2)"
            frm[L["Almacenamiento (m³)"]] = f"=ROUND(MAX(10,0.5*{QM}{r}*86.4),2)"
        else:
            frm[DT] = f"={ref['Dotación (Tabla V.3), l/hab/día']}"
            QM, QD, QH = L["Caudal medio diario (l/s)"], L["Caudal máximo diario (l/s)"], L["Caudal máximo horario (l/s)"]
            QI = L["Dotación contra incendios (l/s)"]
            frm[QM] = f"=ROUND({PS}{r}*{DT}{r}/86400,2)"
            frm[QD] = f"=ROUND({ref['Kmax.día']}*{QM}{r},2)"
            frm[QH] = f"=ROUND({ref['Kmax.hor']}*{QM}{r},2)"
            frm[QI] = f"=IF({PS}{r}<=10000,10,IF({PS}{r}<=25000,20,IF({PS}{r}<=50000,40,IF({PS}{r}<=100000,50,75))))"
            frm[L["Captación aguas superficiales (l/s)"]] = f"=ROUND(1.2*{QD}{r},2)"
            frm[L["Captación aguas subterráneas (l/s)"]] = f"=ROUND(1.05*{QD}{r},2)"
            frm[L["Conducción aguas superficiales (l/s)"]] = f"=ROUND(1.1*{QD}{r},2)"
            frm[L["Conducción aguas subterráneas (l/s)"]] = f"=ROUND(1.05*{QD}{r},2)"
            frm[L["Red de distribución (l/s)"]] = f"=ROUND({QH}{r}+{QI}{r}*{ref['Red = QMH + incendio (1 = sí)']},2)"
            frm[L["Planta de tratamiento agua superficial (l/s)"]] = f"=ROUND(1.1*{QD}{r},2)"
            frm[L["Planta de tratamiento agua subterránea (l/s)"]] = f"=ROUND(1.1*{QD}{r},2)"
            VR, VI, VE = (L["Volumen de regulación (m³)"], L["Volumen contra incendios (m³)"],
                          L["Volumen de emergencia (m³)"])
            um = f"IF({ref['Región (incendios)']}=\"Costa\",3000,5000)"
            frm[VR] = f"=ROUND(86.4*IF({PS}{r}<5000,0.3,0.25)*{QM}{r},2)"
            frm[VI] = (f"=IF({PS}{r}<={um},0,IF({PS}{r}<=20000,ROUND(50*SQRT({PS}{r}/1000),2),"
                       f"ROUND(100*SQRT({PS}{r}/1000),2)))")
            frm[VE] = f"=IF({PS}{r}>5000,ROUND(0.25*{VR}{r},2),0)"
            frm[L["Volumen de reserva (m³)"]] = f"={VR}{r}+{VI}{r}+{VE}{r}"
        for col, fr in frm.items():
            fm = "0" if col in (DT, L.get("% de fugas")) else "0.00"
            _celda(ws, f"{col}{r}", fr, F_TXT, fmt=fm, align=CENTRO)
        if k == n_filas - 1:
            for j in range(len(cols)):
                c = ws.cell(row=r, column=2 + j)
                c.fill = FILL_SUB
                c.font = Font(name=FONT, size=10, bold=True, color=c.font.color.rgb if c.font.color else None)
    rn = r0 + n_filas - 1
    nota = rn + 2
    if rural:
        nota = _ecuaciones(ws, nota, [("Caudal medio (4.5.1)", "qm_r"), ("Fugas (Tabla 5.4)", "f"),
                                      ("Máx. diario (4.5.2)", "qmd_r"), ("Máx. horario (4.5.3)", "qmh_r"),
                                      ("Fuente (5.1)", "fuente")], col_ini=2, paso_cols=3,
                           titulo="Ecuaciones de la Norma CO 10.07-602")
        nota = _ecuaciones(ws, nota, [("Captación (5.2)", "capt"), ("Conducción por gravedad (5.3.1)", "cond"),
                                      ("Conducción por bombeo (5.3.1)", "bomb"), ("Planta (5.4)", "planta"),
                                      ("Almacenamiento (5.5)", "alm"), ("Red (5.6)", "red_r")],
                           col_ini=2, paso_cols=3)
        notas = []
    else:
        nota = _ecuaciones(ws, nota, [("Caudal medio (4.1.5.1)", "qmed_u"), ("Máx. diario", "qmd_u"),
                                      ("Máx. horario", "qmh_u"), ("Volumen contra incendios (4.1.7.2)", "vinc")],
                           col_ini=2, paso_cols=4, titulo="Ecuaciones de la Norma CO 10.07-601")
        notas = ["Norma CO 10.07-601: Tablas V.3 (dotación), V.4 (incendios), V.5 (caudales por elemento) y 4.1.7 "
                 "(volúmenes de regulación, incendios y emergencia)."]
    notas.append("Población: enlazada con la hoja Proyeccion (población de diseño de cada año). Fila resaltada = "
                 "año final del período de diseño.")
    for k, t_ in enumerate(notas):
        _celda(ws, f"B{nota + k}", t_, Font(name=FONT, size=8, italic=True), borde=False, align=Alignment())
    ws.freeze_panes = f"C{r0}"
