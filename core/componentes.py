"""Proyección por el método de componentes (cohortes), al estilo del módulo DemProj de Spectrum.

Ecuación compensadora, por sexo y edad, año a año:
    P(x+1, t+1) = P(x, t) · S(x) + M(x+1, t)          (envejecimiento, supervivencia, migración)
    P(0, t+1)   = B(t) · (proporción del sexo) · L0/l0 + M(0, t)
    B(t)        = Σ f(x) · W(x)                       (nacimientos = fecundidad por edad × mujeres)

Supuestos (editables en la app, con valor inicial y final interpolados linealmente):
  - TGF: tasa global de fecundidad (hijos por mujer) y su distribución por edad (ASFR, %).
  - RSN: relación de sexos al nacer (hombres por cada 100 mujeres).
  - e0: esperanza de vida al nacer por sexo → tabla de vida modelo (sistema logito de Brass,
        estándar general), igual que Spectrum, que usa tablas de vida modelo.
  - Migración neta: tasa anual (% de la población) con un perfil por edad típico.

Internamente se trabaja por edades simples 0…79 y 80+ (grupo abierto, igual que Spectrum); la población base por grupos
quinquenales se reparte uniformemente dentro de cada grupo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

GRUPOS = ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49",
          "50-54", "55-59", "60-64", "65-69", "70-74", "75-79", "80+"]
GRUPOS_FERT = GRUPOS[3:10]  # 15-19 … 45-49
EDAD_MAX = 80               # grupo abierto 80+ (como Spectrum)
N = EDAD_MAX + 1            # edades 0..79 y 80+

# Estándar general de Brass (logitos Ys) – Brass (1971)
_BRASS_EDADES = [0, 1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85]
_BRASS_YS = [-np.inf, -0.8670, -0.7152, -0.6552, -0.6194, -0.6015, -0.5498, -0.5131, -0.4551,
             -0.3829, -0.3150, -0.2496, -0.1817, -0.1073, -0.0212, 0.0791, 0.1972, 0.3408,
             0.5199, 0.7409, 1.0127, 1.3755]

# Distribución porcentual referencial de la fecundidad por edad (patrón tipo Ecuador/América Latina)
ASFR_DEFECTO = [14.0, 25.0, 24.0, 19.0, 12.0, 5.0, 1.0]

# Perfil por edad de los migrantes (grupos quinquenales, se normaliza). Concentrado en 15-34 años.
PERFIL_MIGRACION = [6, 4, 4, 11, 19, 16, 11, 8, 6, 4, 3, 2.5, 2, 1.5, 1, 0.5, 0.5]


# ------------------------------------------------------------------ tabla de vida modelo
def _ys_simple(edades: np.ndarray) -> np.ndarray:
    """Logitos estándar para edades simples (interpolación lineal y extrapolación > 85)."""
    xs = np.array(_BRASS_EDADES[1:], dtype=float)
    ys = np.array(_BRASS_YS[1:], dtype=float)
    out = np.interp(edades, xs, ys)
    pendiente = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
    mayores = edades > xs[-1]
    out[mayores] = ys[-1] + pendiente * (edades[mayores] - xs[-1]) * 1.15
    return out


@dataclass
class TablaVida:
    e0: float
    alfa: float
    lx: np.ndarray            # sobrevivientes l(x), edades 0..110 (l0 = 1)
    Lx: np.ndarray            # años-persona vividos L(x)

    def supervivencia(self) -> tuple[np.ndarray, float]:
        """S(x) para pasar de la edad x a x+1 (x = 0..79; el último es el grupo abierto 80+)
        y la supervivencia de los nacimientos hasta la edad 0 al final del año (L0/l0)."""
        L = self.Lx
        T = np.cumsum(L[::-1])[::-1]
        S = np.empty(N)
        S[:EDAD_MAX] = L[1:EDAD_MAX + 1] / np.maximum(L[:EDAD_MAX], 1e-12)
        S[EDAD_MAX - 1] = T[EDAD_MAX] / max(T[EDAD_MAX - 1], 1e-12)   # 79 → 80+
        S[EDAD_MAX] = T[EDAD_MAX + 1] / max(T[EDAD_MAX], 1e-12)       # 80+ permanece en 80+
        return S, float(L[0])


def tabla_vida(e0: float, beta: float = 1.0) -> TablaVida:
    """Tabla de vida modelo (logito de Brass) con esperanza de vida e0. Busca α por bisección."""
    edades = np.arange(0, 111, dtype=float)
    ys = _ys_simple(edades[1:])

    def construir(alfa):
        y = alfa + beta * ys
        l = np.empty(111)
        l[0] = 1.0
        l[1:] = 1.0 / (1.0 + np.exp(2.0 * y))
        l[-1] = 0.0
        l = np.minimum.accumulate(l)
        L = np.empty(111)
        L[0] = 0.3 * l[0] + 0.7 * l[1]
        L[1:-1] = (l[1:-1] + l[2:]) / 2
        L[-1] = 0.0
        return l, L, L.sum()

    lo, hi = -3.0, 3.0
    for _ in range(80):
        mid = (lo + hi) / 2
        _, _, e = construir(mid)
        if e > e0:
            lo = mid
        else:
            hi = mid
    l, L, e = construir((lo + hi) / 2)
    return TablaVida(e0=e, alfa=(lo + hi) / 2, lx=l, Lx=L)


# ------------------------------------------------------------------ utilidades
def a_edades_simples(por_grupo: list[float]) -> np.ndarray:
    v = np.zeros(N)
    for g, val in enumerate(por_grupo):
        if g < len(GRUPOS) - 1:
            v[g * 5:(g + 1) * 5] = float(val) / 5
        else:
            v[EDAD_MAX] = float(val)
    return v


def a_grupos(simple: np.ndarray) -> np.ndarray:
    out = np.zeros(len(GRUPOS))
    for g in range(len(GRUPOS) - 1):
        out[g] = simple[g * 5:(g + 1) * 5].sum()
    out[-1] = simple[EDAD_MAX]
    return out


def interp_anual(v_ini: float, v_fin: float, anios: int) -> np.ndarray:
    return np.linspace(v_ini, v_fin, anios + 1)


# ------------------------------------------------------------------ supuestos y proyección
@dataclass
class Supuestos:
    anio_base: int
    anio_final: int
    hombres: list[float]
    mujeres: list[float]
    tgf_ini: float = 1.80
    tgf_fin: float = 1.80
    asfr_pct: list[float] = field(default_factory=lambda: list(ASFR_DEFECTO))
    rsn: float = 105.0        # relación de sexos al nacer inicial
    rsn_fin: float | None = None  # final (None = constante)
    e0h_ini: float = 75.0
    e0h_fin: float = 75.0
    e0m_ini: float = 80.0
    e0m_fin: float = 80.0
    mig_ini: float = 0.0      # tasa de migración neta, % anual de la población
    mig_fin: float = 0.0


def proyectar(s: Supuestos) -> dict:
    """Devuelve dict con DataFrames: 'anual' (indicadores por año), 'grupos' (largo: año, sexo, grupo, pob)."""
    n_anios = s.anio_final - s.anio_base
    if n_anios < 1:
        raise ValueError("El año final debe ser mayor que el año base.")
    H = a_edades_simples(s.hombres)
    M = a_edades_simples(s.mujeres)
    tgf = interp_anual(s.tgf_ini, s.tgf_fin, n_anios)
    e0h = interp_anual(s.e0h_ini, s.e0h_fin, n_anios)
    e0m = interp_anual(s.e0m_ini, s.e0m_fin, n_anios)
    mig = interp_anual(s.mig_ini, s.mig_fin, n_anios) / 100
    asfr = np.array(s.asfr_pct, dtype=float)
    asfr = asfr / asfr.sum() if asfr.sum() > 0 else np.array(ASFR_DEFECTO) / 100
    perfil = a_edades_simples(PERFIL_MIGRACION)
    perfil = perfil / perfil.sum()
    rsn = interp_anual(s.rsn, s.rsn if s.rsn_fin is None else s.rsn_fin, n_anios)

    cache = {}

    def sv(e0):
        k = round(float(e0), 2)
        if k not in cache:
            cache[k] = tabla_vida(k).supervivencia()
        return cache[k]

    filas, largos = [], []

    def registrar(anio, H, M, nac=np.nan, muer=np.nan, migr=np.nan, tgf_a=np.nan, e0h_a=np.nan, e0m_a=np.nan,
                  rsn_a=np.nan):
        th, tm = H.sum(), M.sum()
        tot = th + tm
        gh, gm = a_grupos(H), a_grupos(M)
        pob = gh + gm
        p014, p1564, p65 = pob[:3].sum(), pob[3:13].sum(), pob[13:].sum()
        acum = np.cumsum(H + M)
        mediana = float(np.searchsorted(acum, tot / 2))
        filas.append({
            "Año": anio, "Total": tot, "Hombres": th, "Mujeres": tm,
            "Índice de masculinidad": th / tm * 100 if tm else np.nan,
            "Nacimientos": nac, "Defunciones": muer, "Migración neta": migr,
            "TGF": tgf_a, "e0 hombres": e0h_a, "e0 mujeres": e0m_a, "RSN": rsn_a,
            "0-14 (%)": p014 / tot * 100, "15-64 (%)": p1564 / tot * 100, "65+ (%)": p65 / tot * 100,
            "Razón de dependencia": (p014 + p65) / p1564 * 100 if p1564 else np.nan,
            "Edad mediana": mediana,
            "Mujeres 15-49": M[15:50].sum(),
        })
        for i, g in enumerate(GRUPOS):
            largos.append((anio, g, gh[i], gm[i]))

    registrar(s.anio_base, H, M, tgf_a=tgf[0], e0h_a=e0h[0], e0m_a=e0m[0], rsn_a=rsn[0])
    for k in range(n_anios):
        Sh, L0h = sv((e0h[k] + e0h[k + 1]) / 2)
        Sm, L0m = sv((e0m[k] + e0m[k + 1]) / 2)
        # envejecimiento y supervivencia
        Hn, Mn = np.zeros(N), np.zeros(N)
        Hn[1:N] = H[:N - 1] * Sh[:N - 1]
        Mn[1:N] = M[:N - 1] * Sm[:N - 1]
        Hn[EDAD_MAX] += H[EDAD_MAX] * Sh[EDAD_MAX]
        Mn[EDAD_MAX] += M[EDAD_MAX] * Sm[EDAD_MAX]
        # nacimientos con exposición media de las mujeres 15-49
        f_simple = np.zeros(N)
        for g in range(7):
            f_simple[15 + g * 5:20 + g * 5] = (tgf[k] + tgf[k + 1]) / 2 * asfr[g] / 5
        expuestas = (M + np.concatenate(([0], Mn[1:]))) / 2
        B = float((f_simple * expuestas).sum())
        r_k = (rsn[k] + rsn[k + 1]) / 2
        p_h = r_k / (100 + r_k)
        Hn[0] = B * p_h * L0h
        Mn[0] = B * (1 - p_h) * L0m
        muertes = (H.sum() + M.sum() + B) - (Hn.sum() + Mn.sum())
        # migración neta
        tasa = (mig[k] + mig[k + 1]) / 2
        tot = H.sum() + M.sum()
        migr = tasa * tot
        Hn = np.maximum(Hn + migr * 0.5 * perfil, 0)
        Mn = np.maximum(Mn + migr * 0.5 * perfil, 0)
        H, M = Hn, Mn
        registrar(s.anio_base + k + 1, H, M, nac=B, muer=muertes, migr=migr,
                  tgf_a=tgf[k + 1], e0h_a=e0h[k + 1], e0m_a=e0m[k + 1], rsn_a=rsn[k + 1])

    anual = pd.DataFrame(filas)
    anual["Crecimiento (%)"] = anual["Total"].pct_change() * 100
    anual["Tasa bruta de natalidad (‰)"] = anual["Nacimientos"] / anual["Total"].shift(1) * 1000
    anual["Tasa bruta de mortalidad (‰)"] = anual["Defunciones"] / anual["Total"].shift(1) * 1000
    grupos = pd.DataFrame(largos, columns=["Año", "Grupo", "Hombres", "Mujeres"])
    return {"anual": anual, "grupos": grupos}


def migracion_desde_censos(s: Supuestos, tasa_observada: float) -> float:
    """Estima la tasa de migración neta (% anual) como: crecimiento observado − crecimiento natural.

    tasa_observada: tasa de crecimiento intercensal (% anual, p. ej. la del INEC 2010-2022).
    El crecimiento natural se obtiene proyectando 5 años sin migración con los supuestos actuales.
    """
    s0 = Supuestos(**{**s.__dict__, "anio_final": s.anio_base + 5, "mig_ini": 0.0, "mig_fin": 0.0})
    r = proyectar(s0)["anual"]
    natural = ((r["Total"].iloc[-1] / r["Total"].iloc[0]) ** (1 / 5) - 1) * 100
    return tasa_observada - natural


def tabla_paridez(paridez: list[float]) -> pd.DataFrame:
    """Tabla de cálculo igual a la hoja de Excel: indicador, diferencia y distribución (%)."""
    p = [float(x) for x in paridez]
    dif = [p[0]] + [p[i] - p[i - 1] for i in range(1, len(p))]
    total = p[-1] if p and p[-1] > 0 else (sum(max(d, 0) for d in dif) or 1)
    return pd.DataFrame({"Edad de la madre": GRUPOS_FERT, "Indicador": p, "Diferencia": dif,
                         "Distribución (%)": [d / total * 100 for d in dif]})


def asfr_desde_paridez(paridez: list[float]) -> list[float]:
    """Distribución % de la fecundidad por edad a partir del promedio de hijos nacidos vivos
    por grupo de edad de la madre (15-19 … 45-49): diferencias sucesivas normalizadas a 100."""
    p = [0.0] + [float(x) for x in paridez]
    dif = [max(p[i + 1] - p[i], 0.0) for i in range(7)]
    s = sum(dif)
    return [d / s * 100 for d in dif] if s > 0 else list(ASFR_DEFECTO)


def leer_indicador_inec(contenido: bytes, nombre: str) -> list[float]:
    """Lee el indicador de fecundidad por grupo de edad (15-19 … 45-49) de un archivo exportado del
    visualizador del INEC (xlsx o csv), con todos sus decimales. Busca en cada fila una etiqueta de
    grupo de edad («De 15-19», «15 - 19», etc.) y toma el primer número a su derecha que no sea un año."""
    import io
    import re

    filas = []
    if nombre.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
        for ws in wb.worksheets:
            for fila in ws.iter_rows(values_only=True):
                filas.append(list(fila))
    else:
        import csv
        texto = contenido.decode("utf-8-sig", errors="replace")
        sep = max([",", ";", "\t"], key=texto.count)
        for fila in csv.reader(io.StringIO(texto), delimiter=sep):
            filas.append(fila)

    def a_num(v):
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str):
            t = v.strip().replace(" ", "")
            if re.fullmatch(r"-?\d+([.,]\d+)?", t):
                return float(t.replace(",", "."))
        return None

    valores = {}
    for fila in filas:
        for j, celda in enumerate(fila):
            if not isinstance(celda, str):
                continue
            m = re.search(r"(\d{2})\s*[-–a]\s*(\d{2})", celda)
            if not m:
                continue
            grupo = f"{int(m.group(1))}-{int(m.group(2))}"
            if grupo not in GRUPOS_FERT or grupo in valores:
                continue
            for v in fila[j + 1:]:
                x = a_num(v)
                if x is not None and not (1900 <= x <= 2100) and 0 <= x < 20:
                    valores[grupo] = x
                    break
    faltan = [g for g in GRUPOS_FERT if g not in valores]
    if faltan:
        raise ValueError("No se encontraron los grupos " + ", ".join(faltan) + " en el archivo.")
    return [valores[g] for g in GRUPOS_FERT]
