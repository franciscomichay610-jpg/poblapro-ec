"""Pantalla 'Por edad y sexo (tipo Spectrum)': método de componentes con supuestos editables."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import componentes as comp
from core.util import fmt_num

AZUL_H = "#2E75B6"
ROSA_M = "#D9467A"

# Valores referenciales (Naciones Unidas, World Population Prospects 2024 – Ecuador, año 2022)
# Valores por defecto (los usados en el proyecto Chuquiribamba con Spectrum; editables)
REF = {"tgf": 1.80, "e0h": 75.0, "e0m": 80.0, "rsn": 105.0}
ANIOS_SPECTRUM = 30   # Spectrum: 2022 → 2052


@st.cache_data(show_spinner=False)
def cargar_edad_sexo() -> pd.DataFrame:
    from pathlib import Path
    data = Path(__file__).resolve().parent.parent / "data"
    ancho = data / "edad_sexo_2022_ancho.csv"
    if not ancho.exists():
        return pd.read_csv(data / "edad_sexo_2022.csv", dtype={"codigo": str})
    # Formato compacto (tools/compactar_edad_sexo.py): una fila por parroquia y "0000" = total nacional
    w = pd.read_csv(ancho, dtype={"codigo": str})
    grupos = comp.GRUPOS[:-1] + ["80-84", "85+"]
    filas = [(r.codigo, g, getattr(r, f"h{i + 1}"), getattr(r, f"m{i + 1}"))
             for r in w.itertuples(index=False) for i, g in enumerate(grupos)]
    return pd.DataFrame(filas, columns=["codigo", "grupo", "hombres", "mujeres"])


@st.cache_data(show_spinner=False)
def correr(sup_tuple) -> dict:
    s = comp.Supuestos(**dict(sup_tuple))
    return comp.proyectar(s)


def _sup_tuple(d: dict):
    return tuple((k, tuple(v) if isinstance(v, list) else v) for k, v in sorted(d.items()))


def supuestos_actuales(anio_final: int | None = None) -> dict | None:
    """Supuestos guardados en la sesión (o None si no hay población base)."""
    c = st.session_state.get("comp")
    if not c or sum(c["hombres"]) + sum(c["mujeres"]) <= 0:
        return None
    d = {k: c[k] for k in ("anio_base", "anio_final", "hombres", "mujeres", "tgf_ini", "tgf_fin", "asfr_pct",
                           "rsn", "rsn_fin", "e0h_ini", "e0h_fin", "e0m_ini", "e0m_fin", "mig_ini", "mig_fin")}
    if anio_final is not None:
        d["anio_final"] = max(int(anio_final), d["anio_base"] + 1)
    d["hombres"] = [float(x) for x in d["hombres"]]
    d["mujeres"] = [float(x) for x in d["mujeres"]]
    d["asfr_pct"] = [float(x) for x in d["asfr_pct"]]
    return d


def resultado(anio_final: int | None = None) -> dict | None:
    d = supuestos_actuales(anio_final)
    if d is None:
        return None
    r = correr(_sup_tuple(d))
    return {"anual": r["anual"].copy(), "grupos": r["grupos"].copy(), "sup": d}


# Indicador INEC "Promedio de hijas/os nacidas/os que están vivas/os actualmente" por grupo de edad
# de la madre (CPV 2022, visualizador de cubos). Se precarga solo para las parroquias ya revisadas.
PARIDEZ_CONOCIDA = {   # Chuquiribamba, área rural (valores exactos del visualizador INEC, sin redondear)
    "110152": [0.0909090909090909, 0.571428571428571, 1.58181818181818, 1.81481481481481,
               2.45762711864407, 2.94444444444444, 3.2037037037037]}


def poblacion_inec(codigo, total_censo):
    """Población 2022 por sexo en 17 grupos (80-84 y 85+ sumados en 80+, como pide Spectrum)."""
    df = cargar_edad_sexo()
    fila = df[df["codigo"] == codigo] if codigo else df.iloc[0:0]
    if len(fila) == 18:
        h, m = fila["hombres"].tolist(), fila["mujeres"].tolist()
        h = h[:16] + [h[16] + h[17]]
        m = m[:16] + [m[16] + m[17]]
        return h, m, "INEC – CPV 2022, Tabla 2.1 (80-84 y 85+ sumados en 80+, como en Spectrum)"
    nac = df[df["codigo"].str.len() == 4].groupby("grupo", sort=False)[["hombres", "mujeres"]].sum()
    nh, nm = nac["hombres"].tolist(), nac["mujeres"].tolist()
    nh, nm = nh[:16] + [nh[16] + nh[17]], nm[:16] + [nm[16] + nm[17]]
    tot = float(total_censo or 0)
    esc = tot / (sum(nh) + sum(nm)) if tot else 0
    return ([round(x * esc) for x in nh], [round(x * esc) for x in nm],
            "Estimada: total del último censo repartido con la estructura por edad nacional (CPV 2022)")


def _restablecer_base():
    c = st.session_state.comp
    h, m, f = poblacion_inec(c.get("codigo"), c.get("total_censo"))
    c["hombres"], c["mujeres"], c["fuente"] = h, m, f
    st.session_state.pop("ed_base", None)


def _inicializar(codigo: str | None, total_censo: float | None, anio_proy_fin: int):
    """Crea o actualiza los supuestos cuando cambia la parroquia."""
    c = st.session_state.get("comp")
    if c and c.get("codigo") == codigo and (codigo or c.get("manual_ok")):
        return
    h, m, fuente = poblacion_inec(codigo, total_censo)
    _limpiar_widgets()
    st.session_state.comp = {
        "codigo": codigo, "fuente": fuente, "anio_base": 2022,
        "anio_final": max(2022 + ANIOS_SPECTRUM, anio_proy_fin),
        "hombres": h, "mujeres": m,
        "tgf_ini": REF["tgf"], "tgf_fin": REF["tgf"],
        "paridez": list(PARIDEZ_CONOCIDA.get(codigo, [0.0] * 7)),
        "asfr_pct": comp.asfr_desde_paridez(PARIDEZ_CONOCIDA[codigo]) if codigo in PARIDEZ_CONOCIDA
        else list(comp.ASFR_DEFECTO),
        "rsn": REF["rsn"], "rsn_fin": REF["rsn"], "e0h_ini": REF["e0h"], "e0h_fin": REF["e0h"],
        "e0m_ini": REF["e0m"], "e0m_fin": REF["e0m"], "mig_ini": 0.0, "mig_fin": 0.0,
        "manual_ok": codigo is None, "total_censo": total_censo,
    }


WKEYS = ["cmp_tgf_ini", "cmp_tgf_fin", "cmp_e0h_ini", "cmp_e0h_fin", "cmp_e0m_ini", "cmp_e0m_fin",
         "cmp_rsn", "cmp_rsn_fin", "cmp_mig_ini", "cmp_mig_fin", "cmp_anio_final", "ed_base", "ed_asfr",
         "ed_paridez", "modo_tgf", "modo_e0", "modo_rsn", "modo_mig", "fec_archivo_leido"]


def _limpiar_widgets():
    for k in WKEYS:
        st.session_state.pop(k, None)


def _num(col, label, campo, minv, maxv, paso, fmt):
    """number_input ligado a st.session_state.comp[campo] mediante una clave estable."""
    c = st.session_state.comp
    k = f"cmp_{campo}"
    if k not in st.session_state:
        st.session_state[k] = float(c[campo])
    c[campo] = col.number_input(label, float(minv), float(maxv), step=float(paso), format=fmt, key=k)
    return c[campo]


def _fijar(**valores):
    """Callback de botones: actualiza supuestos y los widgets asociados."""
    c = st.session_state.comp
    for campo, v in valores.items():
        c[campo] = v
        if f"cmp_{campo}" in st.session_state:
            st.session_state[f"cmp_{campo}"] = float(v)
        if campo == "asfr_pct":
            st.session_state.pop("ed_asfr", None)


def _modo(col, clave, ayuda=""):
    """Radio Constante / Interpolar (como los botones Duplicate e Interpolate de Spectrum)."""
    if clave not in st.session_state:
        st.session_state[clave] = "Constante"
    return col.radio("Valores en el tiempo", ["Constante", "Interpolar"], key=clave, horizontal=True, help=ayuda)


def _fila_anual(series: dict, a0: int, af: int, dec: int):
    """Muestra una fila por parámetro con un valor por año, como la tabla de Spectrum."""
    anios = list(range(a0, af + 1))
    datos = {}
    for nombre, (v0, v1) in series.items():
        vals = np.linspace(v0, v1, len(anios))
        datos[nombre] = [fmt_num(v, dec) for v in vals]
    df = pd.DataFrame(datos, index=[str(a) for a in anios]).T
    st.dataframe(df, width="stretch")


def piramide(grupos: pd.DataFrame, anio: int, base: pd.DataFrame | None = None, titulo: str = "") -> go.Figure:
    g = grupos[grupos["Año"] == anio].set_index("Grupo").reindex(comp.GRUPOS)
    tot = g["Hombres"].sum() + g["Mujeres"].sum()
    fig = go.Figure()
    fig.add_trace(go.Bar(y=comp.GRUPOS, x=-g["Hombres"], orientation="h", name="Hombres", marker_color=AZUL_H,
                         customdata=np.c_[g["Hombres"], g["Hombres"] / tot * 100],
                         hovertemplate="%{y}: %{customdata[0]:,.0f} hombres (%{customdata[1]:.1f} %)<extra></extra>"))
    fig.add_trace(go.Bar(y=comp.GRUPOS, x=g["Mujeres"], orientation="h", name="Mujeres", marker_color=ROSA_M,
                         customdata=np.c_[g["Mujeres"], g["Mujeres"] / tot * 100],
                         hovertemplate="%{y}: %{customdata[0]:,.0f} mujeres (%{customdata[1]:.1f} %)<extra></extra>"))
    if base is not None:
        b = base.set_index("Grupo").reindex(comp.GRUPOS)
        fig.add_trace(go.Scatter(y=comp.GRUPOS, x=-b["Hombres"], mode="lines", name=f"{int(b['Año'].iat[0])}",
                                 line=dict(color="#1F2937", width=1.5, dash="dot", shape="hvh")))
        fig.add_trace(go.Scatter(y=comp.GRUPOS, x=b["Mujeres"], mode="lines", showlegend=False,
                                 line=dict(color="#1F2937", width=1.5, dash="dot", shape="hvh")))
    mx = max(g["Hombres"].max(), g["Mujeres"].max(),
             (base["Hombres"].max() if base is not None else 0), (base["Mujeres"].max() if base is not None else 0))
    ticks = np.linspace(-mx, mx, 7).round(-1 if mx < 1000 else -2)
    fig.update_layout(barmode="overlay", bargap=0.08, height=520, title=titulo or f"Pirámide de población {anio}",
                      xaxis=dict(tickvals=ticks, ticktext=[fmt_num(abs(t)) for t in ticks], title="Habitantes"),
                      yaxis=dict(title="Edad"), legend=dict(orientation="h", y=-0.15), separators=",.")
    return fig


def mostrar(ctx: dict):
    """ctx: codigo, total_censo, parroquia, anio_proy_fin, a_ini, tasa, ajuste, metodos_clasicos(df)"""
    st.title("👪 Proyección por edad y sexo (método de componentes)")
    st.caption("Mismo enfoque que el módulo **DemProj de Spectrum**: parte de la población por edad y sexo y la "
               "proyecta año a año con **nacimientos** (fecundidad), **defunciones** (esperanza de vida) y "
               "**migración**. Llena las pestañas en orden; todo es editable.")
    _inicializar(ctx["codigo"], ctx["total_censo"], ctx["anio_proy_fin"])
    c = st.session_state.comp

    c1, c2, c3 = st.columns([1, 1, 2])
    c1.number_input("Año base", value=c["anio_base"], disabled=True, help="Censo 2022 del INEC")
    if "cmp_anio_final" not in st.session_state:
        st.session_state.cmp_anio_final = int(c["anio_final"])
    c["anio_final"] = int(c2.number_input("Año final de la proyección", c["anio_base"] + 1, c["anio_base"] + 80,
                                          key="cmp_anio_final", help="Spectrum permite hasta 50 años o más."))
    c3.info(f"📍 **{ctx['parroquia'] or 'Población ingresada a mano'}** · Fuente de la población base: {c['fuente']}")

    t1, t2, t3, t4, t5 = st.tabs(["1️⃣ Población base", "2️⃣ Fecundidad", "3️⃣ Mortalidad",
                                  "4️⃣ Migración", "📊 Resultados"])

    # ------------------------------------------------------------ 1. Población base
    with t1:
        st.markdown("#### Población del primer año por sexo y grupos de edad")
        st.caption("Se carga sola desde el INEC (Tabla 2.1) en los mismos 17 grupos que pide Spectrum (último: 80+). "
                   "Puedes editar una celda o pegar desde Excel; si algo se cambia por error, usa «Restablecer».")
        base = pd.DataFrame({"Grupo": comp.GRUPOS, "Hombres": c["hombres"], "Mujeres": c["mujeres"]})
        ca, cb = st.columns([1, 1.4])
        with ca:
            ed = st.data_editor(base, hide_index=True, height=680, key="ed_base", disabled=["Grupo"],
                                column_config={"Hombres": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
                                               "Mujeres": st.column_config.NumberColumn(min_value=0, step=1, format="%d")})
            c["hombres"] = ed["Hombres"].fillna(0).astype(float).tolist()
            c["mujeres"] = ed["Mujeres"].fillna(0).astype(float).tolist()
            th, tm = sum(c["hombres"]), sum(c["mujeres"])
            k1, k2, k3 = st.columns(3)
            k1.metric("Hombres", fmt_num(th))
            k2.metric("Mujeres", fmt_num(tm))
            k3.metric("Total", fmt_num(th + tm))
            tc = c.get("total_censo")
            if tc and abs(th + tm - tc) > 0.5:
                st.warning(f"El total de la tabla ({fmt_num(th + tm)}) no coincide con el censo ({fmt_num(tc)}). "
                           "Revisa si se modificó alguna celda por error.")
            st.button("↺ Restablecer datos del INEC", on_click=_restablecer_base, key="rest_base",
                      help="Vuelve a cargar la población 2022 por edad y sexo del INEC.")
        with cb:
            gb = pd.DataFrame({"Año": c["anio_base"], "Grupo": comp.GRUPOS, "Hombres": c["hombres"],
                               "Mujeres": c["mujeres"]})
            st.plotly_chart(piramide(gb, c["anio_base"], titulo=f"Pirámide de población {c['anio_base']}"),
                            width="stretch")
        st.markdown("#### Relación hombres – mujeres (índice de masculinidad)")
        im = [h / m * 100 if m else np.nan for h, m in zip(c["hombres"], c["mujeres"])]
        tot_im = th / tm * 100 if tm else np.nan
        cx, cy = st.columns([2, 1])
        fig = go.Figure(go.Bar(x=comp.GRUPOS, y=im, marker_color=[AZUL_H if v >= 100 else ROSA_M for v in im],
                               hovertemplate="%{x}: %{y:.1f} hombres por cada 100 mujeres<extra></extra>"))
        fig.add_hline(y=100, line_dash="dash", line_color="#6B7280", annotation_text="100 = igual número")
        fig.update_layout(height=320, yaxis_title="Hombres por cada 100 mujeres", xaxis_title="Grupo de edad",
                          margin=dict(t=20), separators=",.")
        cx.plotly_chart(fig, width="stretch")
        cy.metric("Índice de masculinidad total", f"{fmt_num(tot_im, 1)}")
        cy.caption("IM = (Hombres / Mujeres) × 100. Menor a 100: hay más mujeres. En parroquias rurales con "
                   "emigración suele bajar en las edades de 20 a 40 años, porque migran más los hombres.")

    # ------------------------------------------------------------ 2. Fecundidad
    with t2:
        st.markdown("#### Tasa global de fecundidad (TGF)")
        st.caption("Número promedio de hijos que tendría una mujer durante su vida fértil (15–49 años). "
                   "Para Chuquiribamba se usó **1,80** (INEC, visualizador de cubos, censos 2010–2022). "
                   "Referencia nacional Ecuador 2022: 1,86 (Naciones Unidas, WPP 2024).")
        f0, f1, f2 = st.columns([1.2, 1, 1])
        modo = _modo(f0, "modo_tgf", "Constante: el mismo valor todos los años (Duplicate). Interpolar: cambia en "
                                     "línea recta entre el valor inicial y el final (Interpolate).")
        _num(f1, f"TGF {c['anio_base']}" if modo == "Interpolar" else "TGF (todos los años)", "tgf_ini",
             0.5, 8.0, 0.05, "%.2f")
        if modo == "Interpolar":
            _num(f2, f"TGF {c['anio_final']}", "tgf_fin", 0.5, 8.0, 0.05, "%.2f")
        else:
            c["tgf_fin"] = c["tgf_ini"]
        _fila_anual({"TGF": (c["tgf_ini"], c["tgf_fin"])}, c["anio_base"], c["anio_final"], 2)

        st.markdown("#### Distribución de la fecundidad por edad (ASFR)")
        st.caption("Ingresa el indicador del INEC **«Promedio de hijas/os nacidas/os que están vivas/os "
                   "actualmente»** por grupo de edad de la madre (CPV 2022, visualizador de cubos). La app calcula "
                   "la diferencia entre grupos y el porcentaje, igual que tu hoja de Excel; ese porcentaje es el "
                   "que va en la pestaña *ASFR* de Spectrum.")
        g1, g2 = st.columns([1.2, 1])
        with g1:
            pdf = pd.DataFrame({"Edad de la madre": comp.GRUPOS_FERT, "Indicador": c.get("paridez", [0.0] * 7)})
            arch = st.file_uploader("Sube el archivo exportado del visualizador del INEC (xlsx o csv)",
                                    type=["xlsx", "csv"], key="up_fecundidad",
                                    help="En el visualizador de cubos del INEC filtra tu parroquia, elige el indicador "
                                         "«Promedio de hijas/os nacidas/os que están vivas/os actualmente» y usa "
                                         "«Exportar datos». El archivo trae los valores con todos sus decimales.")
            if arch is not None and st.session_state.get("fec_archivo_leido") != arch.file_id:
                try:
                    c["paridez"] = comp.leer_indicador_inec(arch.getvalue(), arch.name)
                    st.session_state.fec_archivo_leido = arch.file_id
                    st.session_state.pop("ed_paridez", None)
                    st.rerun()
                except ValueError as e:
                    st.error(f"No se pudo leer el archivo: {e}")
            if st.session_state.get("fec_archivo_leido"):
                st.success("Indicador cargado desde el archivo del INEC (valores completos).")
            st.caption("O escribe / pega el indicador **con todos sus decimales** (Ctrl+C en Excel y Ctrl+V aquí).")
            pe = st.data_editor(pdf, hide_index=True, disabled=["Edad de la madre"], key="ed_paridez",
                                column_config={"Indicador": st.column_config.NumberColumn(
                                    min_value=0.0, step=1e-12, format="%.6f")})
            c["paridez"] = pe["Indicador"].fillna(0).astype(float).tolist()
            if c["paridez"][-1] > 0:
                tp = comp.tabla_paridez(c["paridez"])
                c["asfr_pct"] = tp["Distribución (%)"].tolist()
                st.dataframe(tp.style.format({"Indicador": lambda v: fmt_num(v, 6),
                                              "Diferencia": lambda v: fmt_num(v, 6),
                                              "Distribución (%)": lambda v: fmt_num(v, 4)}),
                             hide_index=True, width="stretch")
                st.markdown(f"Suma = **{fmt_num(tp['Distribución (%)'].sum(), 2)} %**")
                if all(abs(v * 10 - round(v * 10)) < 1e-9 for v in c["paridez"]):
                    st.warning("Los valores parecen **redondeados a un decimal** (así los muestra la pantalla del "
                               "INEC). Para que el porcentaje sea exacto, sube el archivo exportado o pega los "
                               "valores completos.")
                if (tp["Diferencia"] < 0).any():
                    st.warning("Hay diferencias negativas: el indicador debe crecer con la edad. Revisa los datos.")
            else:
                st.info("Ingresa el indicador de los 7 grupos. Mientras tanto se usa una distribución referencial.")
                c["asfr_pct"] = list(comp.ASFR_DEFECTO)
            st.latex(r"\%ASFR_x=\frac{I_x-I_{x-5}}{I_{45-49}}\cdot 100")
        with g2:
            vals = c["asfr_pct"]
            norm = np.array(vals) / (sum(vals) or 1)
            fig = go.Figure(go.Bar(x=comp.GRUPOS_FERT, y=norm * 100, marker_color=ROSA_M,
                                   text=[fmt_num(v * 100, 2) for v in norm], textposition="outside",
                                   hovertemplate="%{x}: %{y:.2f} %<extra></extra>"))
            fig.update_layout(height=380, title="Distribución de la fecundidad por edad (%)",
                              yaxis_title="% de los nacimientos", xaxis_title="Edad de la madre",
                              separators=",.")
            st.plotly_chart(fig, width="stretch")

    # ------------------------------------------------------------ 3. Mortalidad
    with t3:
        st.markdown("#### Esperanza de vida al nacer (e₀)")
        st.caption("Años que viviría en promedio una persona que nace ese año. Para Chuquiribamba se usó "
                   "**75 (hombres) y 80 (mujeres)** en 2022. Referencias INEC: Loja 2025 ≈ 77,4 / 83,4 años; "
                   "Ecuador 2050 ≈ 80 / 86 años (Estimaciones y Proyecciones, revisión 2024). Con e₀ se arma la "
                   "**tabla de vida modelo** (sistema logito de Brass).")
        m0, m1, m2, m3, m4 = st.columns([1.2, 1, 1, 1, 1])
        modo = _modo(m0, "modo_e0", "Constante = Duplicate en Spectrum; Interpolar = Interpolate.")
        if modo == "Interpolar":
            _num(m1, f"Hombres {c['anio_base']}", "e0h_ini", 30, 95, 0.1, "%.1f")
            _num(m2, f"Hombres {c['anio_final']}", "e0h_fin", 30, 95, 0.1, "%.1f")
            _num(m3, f"Mujeres {c['anio_base']}", "e0m_ini", 30, 95, 0.1, "%.1f")
            _num(m4, f"Mujeres {c['anio_final']}", "e0m_fin", 30, 95, 0.1, "%.1f")
        else:
            _num(m1, "Hombres (todos los años)", "e0h_ini", 30, 95, 0.1, "%.1f")
            _num(m3, "Mujeres (todos los años)", "e0m_ini", 30, 95, 0.1, "%.1f")
            c["e0h_fin"], c["e0m_fin"] = c["e0h_ini"], c["e0m_ini"]
        _fila_anual({"Hombres": (c["e0h_ini"], c["e0h_fin"]), "Mujeres": (c["e0m_ini"], c["e0m_fin"])},
                    c["anio_base"], c["anio_final"], 1)

        st.markdown("#### Relación de sexos al nacer")
        st.caption("Nacimientos de **niños por cada 100 niñas** (no es la relación hombres–mujeres de toda la "
                   "población). Spectrum usa 105 por defecto; lo normal es 103 a 105.")
        r0, r1, r2 = st.columns([1.2, 1, 1])
        modo = _modo(r0, "modo_rsn")
        if modo == "Interpolar":
            _num(r1, f"RSN {c['anio_base']}", "rsn", 80, 120, 0.5, "%.1f")
            _num(r2, f"RSN {c['anio_final']}", "rsn_fin", 80, 120, 0.5, "%.1f")
        else:
            _num(r1, "RSN (todos los años)", "rsn", 80, 120, 0.5, "%.1f")
            c["rsn_fin"] = c["rsn"]
        _fila_anual({"Relación al nacer": (c["rsn"], c["rsn_fin"])}, c["anio_base"], c["anio_final"], 2)
        if c["rsn"] < 100 or c["rsn_fin"] < 100:
            st.warning("Un valor menor a 100 significa que nacen más niñas que niños, lo que no ocurre en la "
                       "práctica. Si copiaste el índice de masculinidad de toda la población (p. ej. 89), revisa: "
                       "aquí va la relación de sexos **al nacer** (≈ 105).")

        th_, tm_ = comp.tabla_vida(c["e0h_ini"]), comp.tabla_vida(c["e0m_ini"])
        edades = np.arange(0, 101)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=edades, y=th_.lx[:101] * 100000, name=f"Hombres (e₀ = {fmt_num(c['e0h_ini'],1)})",
                                 line=dict(color=AZUL_H, width=3)))
        fig.add_trace(go.Scatter(x=edades, y=tm_.lx[:101] * 100000, name=f"Mujeres (e₀ = {fmt_num(c['e0m_ini'],1)})",
                                 line=dict(color=ROSA_M, width=3)))
        fig.update_layout(height=360, title="Sobrevivientes l(x) de 100 000 nacidos – tabla de vida modelo",
                          xaxis_title="Edad", yaxis_title="l(x)", legend=dict(orientation="h", y=-0.2),
                          separators=",.")
        st.plotly_chart(fig, width="stretch")
        res = pd.DataFrame({
            "Indicador": ["Probabilidad de morir antes de 1 año (‰)", "Probabilidad de llegar a 65 años (%)",
                          "Probabilidad de llegar a 80 años (%)"],
            "Hombres": [(1 - th_.lx[1]) * 1000, th_.lx[65] * 100, th_.lx[80] * 100],
            "Mujeres": [(1 - tm_.lx[1]) * 1000, tm_.lx[65] * 100, tm_.lx[80] * 100]})
        st.dataframe(res.style.format({"Hombres": lambda v: fmt_num(v, 1), "Mujeres": lambda v: fmt_num(v, 1)}),
                     hide_index=True)

    # ------------------------------------------------------------ 4. Migración
    with t4:
        st.markdown("#### Migración neta (inmigrantes − emigrantes)")
        st.caption("En % anual de la población. Negativo = sale más gente de la que llega. Se reparte por edad con "
                   "un perfil típico (la mayoría entre 15 y 34 años) y mitad hombres, mitad mujeres.")
        g0, g1, g2 = st.columns([1.2, 1, 1])
        modo = _modo(g0, "modo_mig")
        if modo == "Interpolar":
            _num(g1, f"Tasa {c['anio_base']} (%)", "mig_ini", -10, 10, 0.05, "%.3f")
            _num(g2, f"Tasa {c['anio_final']} (%)", "mig_fin", -10, 10, 0.05, "%.3f")
        else:
            _num(g1, "Tasa (todos los años, %)", "mig_ini", -10, 10, 0.05, "%.3f")
            c["mig_fin"] = c["mig_ini"]
        tot = sum(c["hombres"]) + sum(c["mujeres"])
        st.markdown(f"Equivale a unas **{fmt_num(c['mig_ini'] / 100 * tot)} personas** en el primer año.")
        tasa_obs = ctx.get("tasa_observada")
        if tasa_obs is not None:
            with st.expander("🔎 Estimar la migración con los censos", expanded=tasa_obs < 0):
                d = supuestos_actuales()
                est = comp.migracion_desde_censos(comp.Supuestos(**d), tasa_obs * 100) if d else 0.0
                st.markdown(f"Crecimiento observado entre censos: **{fmt_num(tasa_obs * 100, 3)} %** anual. "
                            f"Con la fecundidad y mortalidad actuales, el crecimiento natural explica una parte; "
                            f"el resto es migración: **{fmt_num(est, 3)} % anual**.")
                st.latex(r"r_{migración}=r_{observado}-r_{natural}")
                st.button(f"Usar migración = {fmt_num(est, 3)} %", key="usar_mig", on_click=_fijar,
                          kwargs={"mig_ini": round(est, 3), "mig_fin": round(est, 3)})
                st.caption("Ojo: con emigración la población proyectada baja. Para diseñar infraestructura "
                           "la norma no permite proyectar decrecimiento; úsalo para analizar la tendencia.")

    # ------------------------------------------------------------ 5. Resultados
    with t5:
        r = resultado()
        if r is None:
            st.warning("Ingresa la población base en la pestaña 1.")
            return
        an, gr = r["anual"], r["grupos"]
        a0, af = int(an["Año"].iat[0]), int(an["Año"].iat[-1])
        k1, k2, k3, k4 = st.columns(4)
        k1.metric(f"Población {a0}", fmt_num(an["Total"].iat[0]))
        k2.metric(f"Población {af}", fmt_num(an["Total"].iat[-1]),
                  f"{fmt_num((an['Total'].iat[-1] / an['Total'].iat[0] - 1) * 100, 1)} %")
        k3.metric(f"Índice de masculinidad {af}", fmt_num(an["Índice de masculinidad"].iat[-1], 1))
        k4.metric(f"Edad mediana {af}", f"{fmt_num(an['Edad mediana'].iat[-1])} años")

        st.markdown("#### Población total y por sexo")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=an["Año"], y=an["Total"], name="Total", line=dict(color="#1F3864", width=3)))
        fig.add_trace(go.Scatter(x=an["Año"], y=an["Hombres"], name="Hombres", line=dict(color=AZUL_H)))
        fig.add_trace(go.Scatter(x=an["Año"], y=an["Mujeres"], name="Mujeres", line=dict(color=ROSA_M)))
        fig.update_layout(height=380, hovermode="x unified", yaxis_title="Habitantes",
                          legend=dict(orientation="h", y=-0.2), separators=",.")
        st.plotly_chart(fig, width="stretch")

        st.markdown("#### Pirámide de población")
        anio_sel = st.slider("Año", a0, af, af, key="anio_piramide")
        base_g = gr[gr["Año"] == a0]
        st.plotly_chart(piramide(gr, anio_sel, base=base_g if anio_sel != a0 else None,
                                 titulo=f"Pirámide {anio_sel} (línea punteada = {a0})"), width="stretch")

        st.markdown("#### Nacimientos, defunciones y migración")
        fig = go.Figure()
        fig.add_trace(go.Bar(x=an["Año"], y=an["Nacimientos"], name="Nacimientos", marker_color="#70AD47"))
        fig.add_trace(go.Bar(x=an["Año"], y=-an["Defunciones"], name="Defunciones (−)", marker_color="#7F7F7F"))
        fig.add_trace(go.Bar(x=an["Año"], y=an["Migración neta"], name="Migración neta", marker_color="#ED7D31"))
        fig.update_layout(barmode="relative", height=340, yaxis_title="Personas por año",
                          legend=dict(orientation="h", y=-0.2), separators=",.")
        st.plotly_chart(fig, width="stretch")

        st.markdown("#### Estructura por edad")
        fig = go.Figure()
        for col, color in [("0-14 (%)", "#70AD47"), ("15-64 (%)", "#2E75B6"), ("65+ (%)", "#C00000")]:
            fig.add_trace(go.Scatter(x=an["Año"], y=an[col], name=col.replace(" (%)", " años"), stackgroup="u",
                                     line=dict(color=color)))
        fig.update_layout(height=320, yaxis=dict(title="% de la población", range=[0, 100]),
                          legend=dict(orientation="h", y=-0.2), separators=",.")
        st.plotly_chart(fig, width="stretch")

        st.markdown("#### Comparación con los métodos clásicos")
        mc = ctx.get("metodos_clasicos")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=an["Año"], y=an["Total"], name="Componentes (edad y sexo)",
                                 line=dict(color="#7030A0", width=4)))
        if mc is not None:
            for m, col in [("Aritmético", "#2E75B6"), ("Geométrico", "#C00000"), ("Exponencial", "#70AD47")]:
                fig.add_trace(go.Scatter(x=mc["Año"], y=mc[m], name=m, line=dict(color=col, dash="dash")))
        fig.update_layout(height=380, hovermode="x unified", yaxis_title="Habitantes",
                          legend=dict(orientation="h", y=-0.2), separators=",.")
        st.plotly_chart(fig, width="stretch")
        st.caption("Para usar este resultado como población de diseño, elige el método **Componentes** en "
                   "📈 Tasa de crecimiento → *Método adoptado*.")

        st.markdown("#### Indicadores por año")
        cols = ["Año", "Total", "Hombres", "Mujeres", "Índice de masculinidad", "Nacimientos", "Defunciones",
                "Migración neta", "Tasa bruta de natalidad (‰)", "Tasa bruta de mortalidad (‰)", "Crecimiento (%)",
                "TGF", "e0 hombres", "e0 mujeres", "0-14 (%)", "15-64 (%)", "65+ (%)", "Razón de dependencia",
                "Edad mediana"]
        fmt = {k: (lambda v: "" if pd.isna(v) else fmt_num(v)) for k in ["Total", "Hombres", "Mujeres",
                                                                         "Nacimientos", "Defunciones", "Migración neta"]}
        fmt.update({k: (lambda v: "" if pd.isna(v) else fmt_num(v, 1)) for k in cols[4:] if k not in fmt})
        fmt["Año"] = lambda v: str(int(v))
        st.dataframe(an[cols].style.format(fmt), hide_index=True, height=420, width="stretch")

        st.markdown("#### Población por grupos de edad y sexo")
        anio_t = st.selectbox("Año de la tabla", list(range(a0, af + 1)), index=af - a0, key="anio_tabla")
        tg = gr[gr["Año"] == anio_t][["Grupo", "Hombres", "Mujeres"]].copy()
        tg["Total"] = tg["Hombres"] + tg["Mujeres"]
        tg["IM"] = tg["Hombres"] / tg["Mujeres"] * 100
        st.dataframe(tg.style.format({"Hombres": fmt_num, "Mujeres": fmt_num, "Total": fmt_num,
                                      "IM": lambda v: fmt_num(v, 1)}), hide_index=True, width="stretch")
