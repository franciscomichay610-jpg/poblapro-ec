"""Caudales de diseño año por año según la norma ecuatoriana.

Rural  : Norma CO 10.07-602 (CPE INEN 5 Parte 9-2) – Quinta y Sexta parte.
Urbano : Norma CO 10.07-601 (CPE INEN 5 Parte 9-1) – tablas V.3, V.4, V.5 y numeral 4.1.7.

Las columnas reproducen los formatos FORMATO_CAUDALES_DE_DISEÑO_RURAL / _URBANO del curso.
"""
from __future__ import annotations

import math

import pandas as pd

# ----------------------------------------------------------------------------- RURAL
DOTACION_RURAL = {  # Tabla 5.3 (l/hab/día): (clima frío, clima cálido)
    "Ia": (25, 30), "Ib": (50, 65), "IIa": (60, 85), "IIb": (75, 100)}
FUGAS_RURAL = {"Ia": 10, "Ib": 10, "IIa": 20, "IIb": 20}  # Tabla 5.4 (%)
NIVELES_RURAL = {
    "Ia": "Grifos públicos; letrinas sin arrastre de agua",
    "Ib": "Grifos públicos más unidades de agua para lavado de ropa y baño",
    "IIa": "Conexiones domiciliarias con un grifo por casa",
    "IIb": "Conexiones domiciliarias con más de un grifo por casa y alcantarillado sanitario",
}
COLS_RURAL = ["Año", "Población", "% de cobertura", "Población con servicio (hab)", "Dotación (l/hab/día)",
              "Porcentaje de fugas", "Caudal medio diario (l/s)", "Caudal máximo diario (l/s)",
              "Caudal máximo horario (l/s)", "Captación aguas superficiales (l/s)",
              "Captación aguas subterráneas (l/s)", "Conducción aguas superficiales (l/s)",
              "Conducción aguas subterráneas (l/s)", "Red de distribución (l/s)", "Planta de tratamiento (l/s)",
              "Almacenamiento (m³)"]


def dotacion_rural(nivel: str, clima: str) -> int:
    return DOTACION_RURAL[nivel][0 if clima == "Frío" else 1]


def tabla_rural(poblacion: pd.Series, anio_ini: int, nivel="IIb", clima="Frío", cobertura=100.0,
                kmd=1.25, kmh=3.0, horas_bombeo=24.0, dotacion=None, fugas=None) -> pd.DataFrame:
    """poblacion: Serie indexada por año. Devuelve la tabla del formato Q_RURAL."""
    D = dotacion if dotacion is not None else dotacion_rural(nivel, clima)
    F = fugas if fugas is not None else FUGAS_RURAL[nivel]
    filas = []
    for anio, p in poblacion.items():
        ps = round(p * cobertura / 100)
        qm = round((1 + F / 100) * ps * D / 86400, 2)          # 4.5.1  Qm = f·P·D/86400
        qmd = round(kmd * qm, 2)                                 # 4.5.2
        qmh = round(kmh * qm, 2)                                 # 4.5.3
        activo = anio >= anio_ini
        fila = [int(anio), round(p), cobertura, ps, D, F, qm, qmd, qmh]
        if activo:
            fila += [round(1.2 * qmd, 2), round(1.2 * qmd, 2),     # 5.2 captación
                     round(1.1 * qmd, 2),                          # 5.3.1 conducción por gravedad
                     round(1.05 * qmd * 24 / horas_bombeo, 2),     # 5.3.1 conducción por bombeo
                     qmh,                                          # 5.6 red
                     round(1.10 * qmd, 2),                         # 5.4 planta
                     round(max(10.0, 0.5 * qm * 86.4), 2)]         # 5.5 almacenamiento (m³)
        else:
            fila += [None] * 7
        filas.append(fila)
    return pd.DataFrame(filas, columns=COLS_RURAL)


# ---------------------------------------------------------------------------- URBANO
DOTACION_URBANA = {  # Tabla V.3: rangos (l/hab/día) por población y clima
    "Hasta 5 000": {"Frío": (120, 150), "Templado": (130, 160), "Cálido": (170, 200)},
    "5 000 a 50 000": {"Frío": (180, 200), "Templado": (190, 220), "Cálido": (200, 230)},
    "Más de 50 000": {"Frío": (200, 200), "Templado": (220, 220), "Cálido": (230, 230)},
}
INCENDIO_URBANO = [  # Tabla V.4: (hasta miles de hab, n.º incendios, dotación por incendio l/s)
    (5, 1, 10), (10, 1, 10), (25, 2, 10), (50, 2, 20), (100, 2, 25), (200, 3, 25), (500, 3, 25),
    (1000, 3, 25), (2000, 3, 25)]
COLS_URBANO = ["Año", "Población", "% de cobertura", "Población con servicio (hab)", "Dotación (l/hab/día)",
               "Caudal medio diario (l/s)", "Caudal máximo diario (l/s)", "Caudal máximo horario (l/s)",
               "Dotación contra incendios (l/s)", "Captación aguas superficiales (l/s)",
               "Captación aguas subterráneas (l/s)", "Conducción aguas superficiales (l/s)",
               "Conducción aguas subterráneas (l/s)", "Red de distribución (l/s)",
               "Planta de tratamiento agua superficial (l/s)", "Planta de tratamiento agua subterránea (l/s)",
               "Volumen de regulación (m³)", "Volumen contra incendios (m³)", "Volumen de emergencia (m³)",
               "Volumen de reserva (m³)"]


def rango_pob_urbana(p: float) -> str:
    return "Hasta 5 000" if p <= 5000 else ("5 000 a 50 000" if p <= 50000 else "Más de 50 000")


def incendio_urbano(p: float) -> tuple[int, int]:
    """(n.º de incendios simultáneos, dotación por incendio l/s) – Tabla V.4."""
    miles = p / 1000
    for lim, n, q in INCENDIO_URBANO:
        if miles <= lim:
            return n, q
    return INCENDIO_URBANO[-1][1:]


def tabla_urbana(poblacion: pd.Series, anio_ini: int, dotacion: float, cobertura=100.0, k1=1.4, k2=2.1,
                 region="Sierra", red_con_incendio=True) -> pd.DataFrame:
    filas = []
    for anio, p in poblacion.items():
        ps = round(p * cobertura / 100)
        qm = round(ps * dotacion / 86400, 2)                     # 4.1.5.1 Qmed = q·N/86400
        qmd = round(k1 * qm, 2)
        qmh = round(k2 * qm, 2)
        n_inc, q_inc = incendio_urbano(ps)
        qi = n_inc * q_inc
        activo = anio >= anio_ini
        fila = [int(anio), round(p), cobertura, ps, dotacion, qm, qmd, qmh]
        if activo:
            v_reg = round((0.30 if ps < 5000 else 0.25) * qm * 86.4, 2)          # 4.1.7.1
            umbral = 5000 if region == "Sierra" else 3000                         # 4.1.7.2 a)
            if ps <= umbral:
                v_inc = 0.0
            elif ps <= 20000:
                v_inc = round(50 * math.sqrt(ps / 1000), 2)                       # 4.1.7.2 b)
            else:
                v_inc = round(100 * math.sqrt(ps / 1000), 2)                      # 4.1.7.2 c)
            v_eme = round(0.25 * v_reg, 2) if ps > 5000 else 0.0                  # 4.1.7.3
            fila += [qi, round(1.2 * qmd, 2), round(1.05 * qmd, 2), round(1.1 * qmd, 2), round(1.05 * qmd, 2),
                     round(qmh + (qi if red_con_incendio else 0), 2),             # Tabla V.5
                     round(1.1 * qmd, 2), round(1.1 * qmd, 2),
                     v_reg, v_inc, v_eme, round(v_reg + v_inc + v_eme, 2)]        # 4.1.7.5
        else:
            fila += [qi] + [None] * 11
        filas.append(fila)
    return pd.DataFrame(filas, columns=COLS_URBANO)
