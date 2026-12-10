"""Llena los formatos de caudales del ingeniero (FORMATO_CAUDALES_DE_DISEÑO_RURAL / _URBANO)
sin cambiar su diseño: solo se escriben valores y fórmulas en sus celdas."""
from __future__ import annotations

import io
from pathlib import Path

from openpyxl import load_workbook

DIR = Path(__file__).resolve().parent.parent / "assets" / "formatos"


def _formula_poblacion(celda_anio: str, pob: dict) -> str | float:
    """Fórmula de población con el método adoptado (ecuaciones NB 688, i en %)."""
    p0, a0, i, aj, met = pob["p0"], pob["anio0"], pob["i"], pob.get("ajuste", 0.0), pob["metodo"]
    t = f"({celda_anio}-{a0})"
    factor = f"*(1+{aj})" if aj else ""
    if met == "Aritmético":
        return f"=ROUND({p0}*(1+{i}*{t}/100){factor},0)"
    if met == "Exponencial":
        return f"=ROUND({p0}*EXP({i}*{t}/100){factor},0)"
    return f"=ROUND({p0}*(1+{i}/100)^{t}{factor},0)"


def llenar_rural(anio_ini: int, pob: dict, par: dict, valores_pob: dict | None = None) -> bytes:
    """pob: p0, anio0, i (%), ajuste, metodo.  par: cobertura (%), dotacion, fugas (%), kmd, kmh, horas.
    valores_pob: {año: población} para el método de componentes (se escriben como valores)."""
    wb = load_workbook(DIR / "FORMATO_CAUDALES_DE_DISENO_RURAL.xlsx")
    ws = wb["Q_RURAL"]
    ws["J3"] = par.get("kmd", 1.25)
    ws["J4"] = par.get("kmh", 3)
    horas = par.get("horas", 24)
    for k, r in enumerate(range(7, 72)):
        ws[f"B{r}"] = anio_ini + k
        if pob["metodo"] == "Componentes" and valores_pob:
            ws[f"C{r}"] = round(valores_pob.get(anio_ini + k, 0))
        else:
            ws[f"C{r}"] = _formula_poblacion(f"B{r}", pob)
        ws[f"D{r}"] = par.get("cobertura", 100) / 100
        ws[f"E{r}"] = f"=ROUND(C{r}*D{r},0)"
        ws[f"F{r}"] = par["dotacion"]
        ws[f"G{r}"] = par["fugas"]
        ws[f"H{r}"] = f"=ROUND((1+G{r}/100)*E{r}*F{r}/86400,2)"
        ws[f"I{r}"] = f"=ROUND($J$3*H{r},2)"
        ws[f"J{r}"] = f"=ROUND($J$4*H{r},2)"
        ws[f"K{r}"] = f"=ROUND(1.2*I{r},2)"
        ws[f"L{r}"] = f"=ROUND(1.2*I{r},2)"
        ws[f"M{r}"] = f"=ROUND(1.1*I{r},2)"
        ws[f"N{r}"] = f"=ROUND(1.05*I{r},2)" if horas == 24 else f"=ROUND(1.05*I{r}*24/{horas},2)"
        ws[f"O{r}"] = f"=J{r}"
        ws[f"P{r}"] = f"=ROUND(1.1*I{r},2)"
        ws[f"Q{r}"] = f"=ROUND(MAX(10,0.5*H{r}*86.4),2)"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def llenar_urbano(anio_censo: int, anio_ini: int, pob: dict, par: dict,
                  valores_pob: dict | None = None) -> bytes:
    """par: cobertura, dotacion, k1, k2, region ('Sierra'/'Costa'), red_inc (bool)."""
    wb = load_workbook(DIR / "FORMATO_CAUDALES_DE_DISENO_URBANO.xlsx")
    ws = wb["Q_URBANO"]
    ws["K3"] = par.get("k1", 1.4)
    ws["K4"] = par.get("k2", 2.1)
    for r in range(15, 29):          # apuntes sueltos del formato de clase
        ws[f"A{r}"] = None
        ws[f"B{r}"] = None
    umbral = 5000 if par.get("region", "Sierra") == "Sierra" else 3000
    for k, r in enumerate(range(9, 79)):
        anio = anio_censo + k
        ws[f"C{r}"] = anio - anio_ini
        ws[f"D{r}"] = anio_censo if k == 0 else f"=1+D{r-1}"
        if pob["metodo"] == "Componentes" and valores_pob:
            ws[f"E{r}"] = round(valores_pob.get(anio, 0))
        else:
            ws[f"E{r}"] = _formula_poblacion(f"D{r}", pob)
        ws[f"F{r}"] = par.get("cobertura", 100)
        ws[f"G{r}"] = f"=+E{r}*F{r}/100"
        ws[f"H{r}"] = par["dotacion"]
        ws[f"I{r}"] = f"=ROUND(G{r}*H{r}/86400,2)"
        ws[f"J{r}"] = f"=ROUND($K$3*I{r},2)"
        ws[f"K{r}"] = f"=ROUND($K$4*I{r},2)"
        # Tabla V.4: n.º de incendios × dotación por incendio
        ws[f"L{r}"] = (f"=IF(G{r}<=10000,10,IF(G{r}<=25000,20,IF(G{r}<=50000,40,"
                       f"IF(G{r}<=100000,50,75))))")
        if anio >= anio_ini:
            ws[f"M{r}"] = f"=ROUND(+J{r}*1.2,2)"
            ws[f"N{r}"] = f"=ROUND(1.05*J{r},2)"
            ws[f"O{r}"] = f"=ROUND(1.1*J{r},2)"
            ws[f"P{r}"] = f"=ROUND(J{r}*1.05,2)"
            ws[f"Q{r}"] = f"=ROUND(K{r}+L{r},2)" if par.get("red_inc", True) else f"=K{r}"
            ws[f"R{r}"] = f"=ROUND(J{r}*1.1,2)"
            ws[f"S{r}"] = f"=R{r}"
            ws[f"T{r}"] = f"=ROUND(86.4*IF(G{r}<5000,0.3,0.25)*I{r},2)"
            ws[f"U{r}"] = (f"=IF(G{r}<={umbral},0,IF(G{r}<=20000,ROUND(50*SQRT(G{r}/1000),2),"
                           f"ROUND(100*SQRT(G{r}/1000),2)))")
            ws[f"V{r}"] = f"=IF(G{r}>5000,ROUND(0.25*T{r},2),0)"
        ws[f"W{r}"] = f"=+T{r}+U{r}+V{r}"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
