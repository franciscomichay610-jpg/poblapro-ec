"""Cálculos de tasa de crecimiento y proyección poblacional.

Fórmulas del proyecto (NB 688, Tabla 2.2), con i = índice de crecimiento anual en %:
  Aritmético : Pf = P0 * (1 + i*t/100)     ->  i = (Pf/P0 - 1) * 100 / t
  Geométrico : Pf = P0 * (1 + i/100)^t     ->  i = ((Pf/P0)^(1/t) - 1) * 100
  Exponencial: Pf = P0 * e^(i*t/100)       ->  i = ln(Pf/P0) * 100 / t
donde t = año proyectado - año del censo base (último censo).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd


@dataclass
class TasasPeriodo:
    t_ini: int
    t_fin: int
    p_ini: float
    p_fin: float

    @property
    def dt(self) -> int:
        return self.t_fin - self.t_ini

    @property
    def ka(self) -> float:
        """Incremento aritmético (hab/año)."""
        return (self.p_fin - self.p_ini) / self.dt

    @property
    def r_arit(self) -> float:
        """Tasa aritmética relativa a la población inicial (decimal)."""
        return self.ka / self.p_ini

    @property
    def r_geom(self) -> float:
        return (self.p_fin / self.p_ini) ** (1 / self.dt) - 1

    @property
    def k_exp(self) -> float:
        return (math.log(self.p_fin) - math.log(self.p_ini)) / self.dt


def validar_censos(censos: list[tuple[int, float]]) -> list[tuple[int, float]]:
    limpios = sorted({int(a): float(p) for a, p in censos if a and p and p > 0}.items())
    if len(limpios) < 2:
        raise ValueError("Se necesitan al menos dos censos con población mayor que cero.")
    return limpios


def tasas_por_periodo(censos: list[tuple[int, float]]) -> list[TasasPeriodo]:
    c = validar_censos(censos)
    return [TasasPeriodo(c[i][0], c[i + 1][0], c[i][1], c[i + 1][1]) for i in range(len(c) - 1)]


def tabla_tasas(censos) -> pd.DataFrame:
    filas = []
    for p in tasas_por_periodo(censos):
        filas.append({
            "Período": f"{p.t_ini}–{p.t_fin}",
            "Años": p.dt,
            "P inicial": int(round(p.p_ini)),
            "P final": int(round(p.p_fin)),
            "ka (hab/año)": p.ka,
            "Aritmética (%)": p.r_arit * 100,
            "Geométrica (%)": p.r_geom * 100,
            "Exponencial (%)": p.k_exp * 100,
        })
    return pd.DataFrame(filas)


def tasas_promedio(censos) -> dict[str, float]:
    """Promedio de las tasas de cada par de censos (decimal)."""
    per = tasas_por_periodo(censos)
    n = len(per)
    return {
        "aritmetico": sum(p.r_arit for p in per) / n,
        "geometrico": sum(p.r_geom for p in per) / n,
        "exponencial": sum(p.k_exp for p in per) / n,
        "ka": sum(p.ka for p in per) / n,
    }


def proyectar(p0: float, anio0: int, tasa: float, anio_ini: int, anio_fin: int,
              factor_ajuste: float = 0.0) -> pd.DataFrame:
    """Proyección con una tasa i (decimal) aplicada a los tres modelos.

    factor_ajuste: porcentaje (decimal) de población flotante/migratoria que se suma.
    """
    filas = []
    for anio in range(anio_ini, anio_fin + 1):
        t = anio - anio0
        i = tasa * 100  # índice de crecimiento en %
        a = p0 * (1 + i * t / 100)
        g = p0 * (1 + i / 100) ** t
        e = p0 * math.exp(i * t / 100)
        f = 1 + factor_ajuste
        filas.append({"Año": anio, "n": anio - anio_ini, "t": t,
                      "Aritmético": a * f, "Geométrico": g * f, "Exponencial": e * f})
    return pd.DataFrame(filas)


def proyectar_historico(censos, anio_ini: int, anio_fin: int) -> pd.DataFrame:
    """Proyección referencial con las tasas propias de cada método (sin ajuste normativo)."""
    c = validar_censos(censos)
    anio0, p0 = c[-1]
    tp = tasas_promedio(c)
    filas = []
    for anio in range(anio_ini, anio_fin + 1):
        t = anio - anio0
        filas.append({"Año": anio,
                      "Aritmético": p0 + tp["ka"] * t,
                      "Geométrico": p0 * (1 + tp["geometrico"]) ** t,
                      "Exponencial": p0 * math.exp(tp["exponencial"] * t)})
    return pd.DataFrame(filas)


def ajuste_metodos(censos) -> pd.DataFrame:
    """Compara cuánto se aleja cada método de los censos observados (solo con 3+ censos).

    Usa el primer censo como base y reproduce los siguientes con la tasa promedio de cada
    método. Menor error = mejor ajuste al comportamiento histórico (criterio de la norma).
    """
    c = validar_censos(censos)
    if len(c) < 3:
        return pd.DataFrame()
    tp = tasas_promedio(c)
    a0, p0 = c[0]
    filas = []
    for anio, p in c[1:]:
        t = anio - a0
        est = {"Aritmético": p0 + tp["ka"] * t,
               "Geométrico": p0 * (1 + tp["geometrico"]) ** t,
               "Exponencial": p0 * math.exp(tp["exponencial"] * t)}
        for m, v in est.items():
            filas.append({"Método": m, "Año": anio, "Observado": p, "Estimado": v,
                          "Error (%)": abs(v - p) / p * 100})
    df = pd.DataFrame(filas)
    return df.groupby("Método", as_index=False)["Error (%)"].mean().sort_values("Error (%)")


def caudales(poblacion: float, dotacion: float, kmd: float, kmh: float,
             perdidas: float = 0.0) -> dict[str, float]:
    """Caudales en l/s. dotacion en l/hab/día; perdidas en decimal (se suma a la dotación)."""
    dot_bruta = dotacion / (1 - perdidas) if perdidas < 1 else dotacion
    qm = poblacion * dot_bruta / 86400
    return {"Dotación bruta (l/hab/día)": dot_bruta, "Qm (l/s)": qm,
            "QMD (l/s)": qm * kmd, "QMH (l/s)": qm * kmh}
