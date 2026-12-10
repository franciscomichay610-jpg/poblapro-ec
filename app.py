"""PoblaPro EC – Proyección poblacional y tasa de crecimiento para sistemas de agua potable.

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import calculos as calc
from core.excel_export import generar_excel
from core.normas import (ENLACES_INEC, NORMAS, REFERENCIAS, REGLAS_TASA, TASA_REGION,
                         region_natural, zona_planificacion)
from core.util import fmt_num, fmt_pct
from core import pagina_componentes as pcomp
from core import caudales_norma as cn
from core import formato_ingeniero as formato

BASE = Path(__file__).parent
DATA = BASE / "data"
LOGOS_DIR = BASE / "assets" / "logos"
# Colores y marcadores como el gráfico de referencia del curso
COLORES = {"Aritmético": "#7030A0", "Geométrico": "#70AD47", "Exponencial": "#FF0000", "Componentes": "#2E75B6"}
MARCAS = {"Aritmético": "square", "Geométrico": "diamond", "Exponencial": "circle", "Componentes": "circle"}
METODOS = ["Aritmético", "Geométrico", "Exponencial"]
METODOS_DISENO = METODOS + ["Componentes"]

st.set_page_config(page_title="PoblaPro EC – Proyección poblacional", page_icon="💧", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2rem;}
.tarjeta {border:1px solid rgba(46,117,182,.35); border-radius:12px; padding:1rem 1.2rem;
          background: rgba(46,117,182,.06); margin-bottom:.8rem}
.tarjeta h4 {margin:0 0 .3rem 0}
.kpi {font-size:1.6rem; font-weight:700; color:#1F3864}
.nota {font-size:.85rem; opacity:.8}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- datos
@st.cache_data
def cargar_parroquias() -> pd.DataFrame:
    df = pd.read_csv(DATA / "parroquias_inec.csv", dtype={"codigo_dpa": str})
    p01 = DATA / "censo_2001_parroquias.csv"
    if p01.exists():
        c01 = pd.read_csv(p01, dtype={"codigo_dpa": str})[["codigo_dpa", "pob_2001"]]
        df = df.merge(c01, on="codigo_dpa", how="left")
    else:
        df["pob_2001"] = pd.NA
    return df


def estado_inicial():
    hoy = date.today().year
    defaults = {
        "modo": "Base de datos INEC",
        "ambito": "Rural",
        "censos": pd.DataFrame({"Año": [2010, 2022], "Población (hab)": [None, None],
                                "Fuente": ["INEC – CPV 2010", "INEC – CPV 2022"]}),
        "ficha": {},
        "anio_ini": hoy,
        "periodo": NORMAS["Rural"]["periodo_defecto"],
        "ajuste": 0.0,
        "metodo": "Geométrico",
        "fila_inec": None,
        "region": "Sierra",
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


estado_inicial()
DF = cargar_parroquias()
HAY_2001 = DF["pob_2001"].notna().any()


def censos_lista():
    df = st.session_state.censos.dropna(subset=["Año", "Población (hab)"])
    return [(int(a), float(p)) for a, p in zip(df["Año"], df["Población (hab)"]) if p and p > 0]


def censos_con_fuente():
    df = st.session_state.censos.dropna(subset=["Año", "Población (hab)"]).sort_values("Año")
    return [(int(r["Año"]), float(r["Población (hab)"]), r.get("Fuente") or "") for _, r in df.iterrows()
            if r["Población (hab)"] > 0]



def serie_poblacion(desde: int, hasta: int) -> pd.Series:
    """Población año por año con el método adoptado (la misma de la proyección de diseño)."""
    cl = sorted(censos_lista())
    anio0, p0 = cl[-1]
    aj = st.session_state.get("ajuste", 0.0)
    df = calc.proyectar(p0, anio0, st.session_state.tasa, desde, hasta, aj).set_index("Año")
    met = st.session_state.get("metodo", "Geométrico")
    if met == "Componentes" and st.session_state.get("comp"):
        rc = pcomp.resultado(hasta)
        if rc is not None:
            comp_s = rc["anual"].set_index("Año")["Total"] * (1 + aj)
            return comp_s.reindex(df.index).fillna(df["Geométrico"]).round()
    col = met if met in df.columns else "Geométrico"
    return df[col].round()

def tasa_calculada():
    """Tasa geométrica promedio de los censos (decimal) o None si no hay datos suficientes."""
    try:
        return calc.tasas_promedio(calc.validar_censos(censos_lista()))["geometrico"]
    except ValueError:
        fi = st.session_state.fila_inec or {}
        v = fi.get("tasa_2010_2022")
        return v / 100 if v is not None and pd.notna(v) else None


def editor_tasa(clave: str):
    """Recuadro para fijar la tasa de diseño (en %) desde cualquier pantalla."""
    region = st.session_state.region
    t_reg = TASA_REGION[region]
    tc = tasa_calculada()
    negativa = tc is not None and tc < 0
    if "tasa" not in st.session_state:
        st.session_state.tasa = t_reg if (negativa or tc is None) else tc
        st.session_state.sel_tasa_guardada = None
    with st.container(border=True):
        st.markdown("#### 🎯 Tasa de crecimiento de diseño (i)")
        if negativa:
            st.warning(f"La tasa calculada es **negativa ({fmt_pct(tc, 2)})**: con ella la población disminuye y "
                       f"no sirve para diseñar. La norma rural (CPE INEN 5 Parte 9-2) indica no extrapolar tasas "
                       f"negativas y adoptar la tasa referencial de la región **{region}: {fmt_pct(t_reg, 1)}**. "
                       f"Escribe abajo la tasa que vas a usar.")
        c1, c2 = st.columns([1, 2])
        v = c1.number_input("Tasa de diseño i (%)", min_value=-5.0, max_value=10.0,
                            value=round(float(st.session_state.tasa) * 100, 3), step=0.1, format="%.3f",
                            key=clave, help="Esta es la tasa que se usa en la proyección, en los caudales y en el "
                                            "Excel exportado. Puedes cambiarla cuando quieras.")
        if abs(v - round(float(st.session_state.tasa) * 100, 3)) > 1e-9:
            st.session_state.tasa = v / 100
            st.session_state.tasa_manual = v
            st.session_state.sel_tasa_guardada = "Manual"
            if negativa:
                st.session_state.criterio = (f"Tasa calculada negativa ({fmt_pct(tc, 3)}); no se extrapola. "
                                             f"Se adopta i = {fmt_pct(v / 100, 3)} (referencia CPE INEN 5 Parte 9-2, "
                                             f"región {region}: {fmt_pct(t_reg, 1)}).")
            else:
                st.session_state.criterio = f"Tasa i = {fmt_pct(v / 100, 3)} adoptada por el proyectista."
        if "criterio" not in st.session_state:
            st.session_state.criterio = (
                f"Tasa calculada negativa ({fmt_pct(tc, 3)}); no se extrapola. Se adopta la tasa referencial de "
                f"la región {region} ({fmt_pct(t_reg, 1)}) según CPE INEN 5 Parte 9-2." if negativa
                else "Tasa geométrica promedio calculada con los censos.")
        t = st.session_state.tasa
        if t < 0:
            c2.error("La tasa de diseño es negativa: cámbiala (por ejemplo a 1 %) para poder proyectar.")
        else:
            c2.success(f"Se proyectará con **i = {fmt_pct(t, 3)}**. Esta tasa sale en el Excel exportado.")


# --------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("## 💧 PoblaPro EC")
    st.caption("Proyección poblacional para sistemas de agua potable – Ecuador")
    pagina = st.radio("Navegación", [
        "🏠 Inicio", "📍 Ubicación y censos", "📈 Tasa de crecimiento", "🔮 Proyección",
        "👪 Edad y sexo (Spectrum)", "💧 Caudales de diseño", "⬇️ Exportar Excel", "📚 Normativa y fórmulas"],
        label_visibility="collapsed")
    st.divider()
    f = st.session_state.ficha
    if f.get("Parroquia"):
        st.markdown(f"**{f.get('Parroquia')}** ({f.get('Tipo de parroquia','')})  \n"
                    f"{f.get('Cantón','')} · {f.get('Provincia','')}")
    st.markdown(f"Ámbito: **{st.session_state.ambito}**")
    st.caption(NORMAS[st.session_state.ambito]["codigo"])
    st.divider()
    st.markdown("**Fuentes oficiales INEC**")
    for nombre, url in list(ENLACES_INEC.items())[:3]:
        st.link_button(nombre, url, width="stretch")


# =========================================================================== INICIO
if pagina == "🏠 Inicio":
    st.title("💧 Proyección poblacional y tasa de crecimiento")
    st.markdown("Herramienta abierta para estimar la **población futura** de cualquier parroquia, comunidad "
                "o barrio del Ecuador y obtener la **población de diseño** de sistemas de agua potable, "
                "de acuerdo con la normativa ecuatoriana para el **área rural** y **urbana**.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Parroquias en la base", fmt_num(len(DF)))
    c2.metric("Censos incluidos", "2001 · 2010 · 2022" if HAY_2001 else "2010 · 2022")
    c3.metric("Métodos", "3 + componentes")
    c4.metric("Normas", "INEN 9-1 / 9-2")

    st.subheader("¿Cómo se usa?")
    pasos = [
        ("1. Ubicación y censos", "Elige la parroquia de la base del INEC (datos automáticos) o ingresa "
         "los datos de cualquier población a mano."),
        ("2. Tasa de crecimiento", "Se calcula la tasa con los métodos aritmético, geométrico y exponencial, "
         "y se adopta la tasa de diseño según la norma (las tasas negativas no se extrapolan)."),
        ("3. Proyección", "Define el año inicial y el período de diseño; obtienes la tabla año por año y el gráfico."),
        ("4. Caudales y Excel", "Tabla anual de caudales por norma (rural o urbana) en el formato del ingeniero, "
         "y Excel editable con fórmulas, "
         "gráfico y los logos de tu institución."),
    ]
    cols = st.columns(4)
    for col, (t, d) in zip(cols, pasos):
        col.markdown(f"<div class='tarjeta'><h4>{t}</h4>{d}</div>", unsafe_allow_html=True)

    st.subheader("Ámbito del proyecto")
    amb = st.radio("Selecciona el ámbito (define la norma que se aplica)", ["Rural", "Urbano"],
                   index=["Rural", "Urbano"].index(st.session_state.ambito), horizontal=True)
    if amb != st.session_state.ambito:
        st.session_state.ambito = amb
        st.session_state.periodo = NORMAS[amb]["periodo_defecto"]
        st.rerun()
    n = NORMAS[amb]
    st.info(f"**{n['codigo']}** – {n['titulo']}.")


# ============================================================== UBICACIÓN Y CENSOS
elif pagina == "📍 Ubicación y censos":
    st.title("📍 Ubicación del proyecto y datos censales")
    modo = st.radio("Origen de los datos", ["Base de datos INEC", "Ingreso manual (cualquier población)"],
                    index=0 if st.session_state.modo == "Base de datos INEC" else 1, horizontal=True)
    st.session_state.modo = modo
    f = st.session_state.ficha

    if modo == "Base de datos INEC":
        c1, c2, c3 = st.columns(3)
        provs = sorted(DF["provincia"].unique())
        prov_def = f.get("Provincia") if f.get("Provincia") in provs else "Loja"
        prov = c1.selectbox("Provincia", provs, index=provs.index(prov_def))
        cants = sorted(DF.loc[DF.provincia == prov, "canton"].unique())
        capital = DF.loc[DF.provincia == prov].sort_values("codigo_dpa")["canton"].iat[0]
        cant_def = f.get("Cantón") if f.get("Cantón") in cants else capital
        cant = c2.selectbox("Cantón", cants, index=cants.index(cant_def))
        sub = DF[(DF.provincia == prov) & (DF.canton == cant)].sort_values("codigo_dpa")
        parrs = sub["parroquia"].tolist()
        parr_def = f.get("Parroquia") if f.get("Parroquia") in parrs else parrs[0]
        parr = c3.selectbox("Parroquia", parrs, index=parrs.index(parr_def),
                            format_func=lambda x: f"{x} ({sub.loc[sub.parroquia == x, 'tipo'].iat[0]})")
        fila = sub[sub.parroquia == parr].iloc[0]

        if st.button("📥 Cargar datos del INEC para esta parroquia", type="primary"):
            filas = []
            if pd.notna(fila.get("pob_2001")):
                filas.append((2001, fila["pob_2001"], "INEC – CPV 2001 (correspondencia DPA 2022)"))
            if pd.notna(fila["pob_2010"]):
                filas.append((2010, fila["pob_2010"], "INEC – CPV 2010 (Tabla 5.2, CPV 2022)"))
            filas.append((2022, fila["pob_2022"], "INEC – CPV 2022 (Tabla 1.2)"))
            st.session_state.censos = pd.DataFrame(filas, columns=["Año", "Población (hab)", "Fuente"])
            st.session_state.fila_inec = fila.to_dict()
            st.session_state.region = region_natural(prov)
            st.session_state.ambito = "Rural" if fila["tipo"] == "Rural" else "Urbano"
            st.session_state.periodo = NORMAS[st.session_state.ambito]["periodo_defecto"]
            f.update({"Provincia": prov, "Cantón": cant, "Parroquia": parr,
                      "Código DPA (INEC)": fila["codigo_dpa"],
                      "Tipo de parroquia": fila["tipo"],
                      "Región natural": st.session_state.region,
                      "Zona de planificación": zona_planificacion(prov, cant),
                      "Área parroquial (km²)": f"{fila['area_km2']:.2f}" if pd.notna(fila["area_km2"]) else "",
                      "Densidad 2022 (hab/km²)": (f"{fila['pob_2022']/fila['area_km2']:.1f}"
                                                   if pd.notna(fila["area_km2"]) else ""),
                      "Hombres / Mujeres 2022": f"{int(fila['hombres_2022'])} / {int(fila['mujeres_2022'])}"})
            st.success(f"Datos de **{parr}** cargados ({fila['codigo_dpa']}).")
            st.rerun()

        if st.session_state.fila_inec and st.session_state.fila_inec.get("parroquia") == parr:
            fi = st.session_state.fila_inec
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Población 2022", fmt_num(fi["pob_2022"]))
            k2.metric("Población 2010", fmt_num(fi["pob_2010"]) if pd.notna(fi["pob_2010"]) else "—")
            k3.metric(f"Tasa parroquia {fi['parroquia']} 2010–2022",
                      f"{fi['tasa_2010_2022']:.2f} %".replace(".", ",")
                      if pd.notna(fi["tasa_2010_2022"]) else "—",
                      help="Tasa de crecimiento promedio anual de la parroquia publicada por el INEC "
                           "(CPV 2022, Tabla 5.2). Si es negativa, la norma no permite extrapolarla.")
            k4.metric(f"Tasa cantón {fi['canton']} 2010–2022",
                      f"{fi['tasa_canton']:.2f} %".replace(".", ",")
                      if pd.notna(fi["tasa_canton"]) else "—",
                      help="Tasa de crecimiento promedio anual de TODO el cantón (INEC, CPV 2022, Tabla 5.1). "
                           "Incluye la ciudad cabecera, por lo que suele reflejar el crecimiento urbano. "
                           "Sirve como referencia o alternativa cuando la tasa parroquial no es confiable.")
            editor_tasa("tasa_ubic_inec")
        if not HAY_2001:
            st.caption("ℹ️ El censo 2001 por parroquia se incorporará a la base en la próxima versión; "
                       "mientras tanto puedes añadirlo a mano en la tabla de censos.")
    else:
        st.session_state.fila_inec = None
        st.info("✍️ Llena la ubicación aquí y **baja hasta «Datos censales»** (al final de esta página) "
                "para escribir los años y la población de cada censo.")
        c1, c2, c3 = st.columns(3)
        f["Provincia"] = c1.text_input("Provincia", f.get("Provincia", ""))
        f["Cantón"] = c2.text_input("Cantón", f.get("Cantón", ""))
        f["Parroquia"] = c3.text_input("Parroquia", f.get("Parroquia", ""))
        c1, c2, c3 = st.columns(3)
        f["Código DPA (INEC)"] = c1.text_input("Código DPA (6 dígitos, opcional)", f.get("Código DPA (INEC)", ""))
        f["Tipo de parroquia"] = c2.selectbox("Tipo de parroquia", ["Rural", "Urbana"],
                                              index=0 if f.get("Tipo de parroquia", "Rural") == "Rural" else 1)
        regs = list(TASA_REGION)
        st.session_state.region = c3.selectbox("Región natural", regs,
                                               index=regs.index(st.session_state.region))
        f["Región natural"] = st.session_state.region
        f["Zona de planificación"] = zona_planificacion(f["Provincia"], f["Cantón"])

    st.subheader("Detalle del lugar y del proyecto")
    c1, c2 = st.columns(2)
    with c1:
        f["Proyecto"] = st.text_input("Nombre del proyecto", f.get(
            "Proyecto", "Estudio y diseño del sistema de abastecimiento de agua potable"))
        f["Localidad / cabecera servida"] = st.text_input(
            "Localidad servida (cabecera, comunidad o barrios)", f.get("Localidad / cabecera servida", ""))
        f["Barrios / comunidades"] = st.text_area("Barrios o comunidades incluidos",
                                                  f.get("Barrios / comunidades", ""), height=80)
        f["Coordenadas UTM (WGS84 17S)"] = st.text_input("Coordenadas UTM WGS84 17S (E, N)",
                                                         f.get("Coordenadas UTM (WGS84 17S)", ""))
        f["Altitud (m s.n.m.)"] = st.text_input("Altitud (m s.n.m.)", f.get("Altitud (m s.n.m.)", ""))
    with c2:
        f["Institución"] = st.text_input("Universidad / institución", f.get("Institución", ""))
        f["Carrera / asignatura"] = st.text_input("Carrera / asignatura", f.get("Carrera / asignatura", ""))
        f["Docente"] = st.text_input("Docente / ingeniero responsable", f.get("Docente", ""))
        f["Autores"] = st.text_input("Autor(es)", f.get("Autores", ""))
        f["Fecha"] = st.text_input("Fecha", f.get("Fecha", date.today().strftime("%d/%m/%Y")))

    st.subheader("📊 Datos censales")
    st.caption("**Doble clic en una celda** para escribir el año o la población. Para añadir un censo usa la "
               "fila vacía de abajo (o el botón **+**); para borrar, marca la casilla de la izquierda y pulsa 🗑️. "
               "El método exponencial requiere al menos 3 censos.")
    ed = st.data_editor(st.session_state.censos, num_rows="dynamic", width="stretch",
                        column_config={
                            "Año": st.column_config.NumberColumn(min_value=1950, max_value=2100, step=1, format="%d"),
                            "Población (hab)": st.column_config.NumberColumn(min_value=0, step=1, format="%d"),
                            "Fuente": st.column_config.TextColumn(width="large")},
                        key="editor_censos")
    st.session_state.censos = ed
    n = len(censos_lista())
    if modo != "Base de datos INEC" and n >= 2:
        editor_tasa("tasa_ubic_manual")
    if n < 2:
        st.warning("Ingresa al menos dos censos para continuar.")
    elif n == 2:
        st.info("Con 2 censos se calculan los tres métodos, pero la norma recomienda 3 o más para el exponencial.")


# ============================================================== TASA DE CRECIMIENTO
elif pagina == "📈 Tasa de crecimiento":
    st.title("📈 Tasa de crecimiento promedio anual")
    try:
        cl = calc.validar_censos(censos_lista())
    except ValueError as e:
        st.warning(f"{e} Ve a **📍 Ubicación y censos**.")
        st.stop()

    editor_tasa("tasa_pag_tasa")
    st.subheader("Tasas históricas calculadas con los censos")
    st.caption("Estas tasas describen lo que pasó entre los censos y **solo sirven de referencia**. "
               "La proyección usa la **tasa de diseño i** del recuadro de arriba.")

    with st.expander("📐 Fórmulas utilizadas (NB 688, Tabla 2.2)", expanded=False):
        st.caption("La tasa i (en %) se obtiene despejándola de las mismas ecuaciones de proyección, "
                   "con P0 = censo anterior, Pf = censo posterior y t = años entre ambos censos.")
        c1, c2, c3 = st.columns(3)
        c1.markdown("**Aritmético**")
        c1.latex(r"P_f=P_0\left(1+\frac{i\cdot t}{100}\right)")
        c1.latex(r"i=\frac{\left(\frac{P_f}{P_0}-1\right)\cdot 100}{t}")
        c2.markdown("**Geométrico**")
        c2.latex(r"P_f=P_0\left(1+\frac{i}{100}\right)^{t}")
        c2.latex(r"i=\left[\left(\frac{P_f}{P_0}\right)^{\frac{1}{t}}-1\right]\cdot 100")
        c3.markdown("**Exponencial**")
        c3.latex(r"P_f=P_0\cdot e^{\left(\frac{i\cdot t}{100}\right)}")
        c3.latex(r"i=\frac{\ln\left(\frac{P_f}{P_0}\right)\cdot 100}{t}")
        st.caption("Con más de dos censos, la tasa de cada método es el promedio de las tasas de cada período.")

    tt = calc.tabla_tasas(cl)
    st.dataframe(tt.style.format({"ka (hab/año)": lambda v: fmt_num(v, 2),
                                  "Aritmética (%)": lambda v: fmt_num(v, 3),
                                  "Geométrica (%)": lambda v: fmt_num(v, 3),
                                  "Exponencial (%)": lambda v: fmt_num(v, 3),
                                  "P inicial": fmt_num, "P final": fmt_num}),
                 width="stretch", hide_index=True)
    tp = calc.tasas_promedio(cl)
    c1, c2, c3 = st.columns(3)
    for col, (m, k) in zip((c1, c2, c3), [("Aritmético", "aritmetico"), ("Geométrico", "geometrico"),
                                          ("Exponencial", "exponencial")]):
        col.metric(f"Tasa promedio – {m}", fmt_pct(tp[k], 3))

    aj = calc.ajuste_metodos(cl)
    if not aj.empty:
        mejor = aj.iloc[0]["Método"]
        st.markdown(f"**Ajuste al comportamiento histórico:** el método que mejor reproduce los censos es "
                    f"**{mejor}** (error medio {aj.iloc[0]['Error (%)']:.2f} %).")
        st.dataframe(aj.style.format({"Error (%)": lambda v: fmt_num(v, 2)}), hide_index=True)

    st.divider()
    st.subheader("Otras opciones de tasa (comparación)")
    st.caption("También puedes elegir aquí la tasa de diseño entre las calculadas, las del INEC o la de la norma.")
    ambito = st.session_state.ambito
    region = st.session_state.region
    fi = st.session_state.fila_inec or {}
    tasa_reg = TASA_REGION[region]
    opciones = {
        f"Calculada – método geométrico ({fmt_pct(tp['geometrico'],3)})": tp["geometrico"],
        f"Calculada – método aritmético ({fmt_pct(tp['aritmetico'],3)})": tp["aritmetico"],
        f"Calculada – método exponencial ({fmt_pct(tp['exponencial'],3)})": tp["exponencial"],
        f"Referencial por región – {region} ({fmt_pct(tasa_reg,1)}) · CPE INEN 5 Parte 9-2": tasa_reg,
    }
    if fi.get("tasa_canton") is not None and pd.notna(fi.get("tasa_canton")):
        opciones[f"INEC – tasa del cantón {fi['canton']} ({fi['tasa_canton']:.3f} %)"] = fi["tasa_canton"] / 100
    if fi.get("tasa_provincia") is not None and pd.notna(fi.get("tasa_provincia")):
        opciones[f"INEC – tasa de la provincia {fi['provincia']} ({fi['tasa_provincia']:.3f} %)"] = fi["tasa_provincia"] / 100
    opciones["Manual"] = None

    negativa = tp["geometrico"] < 0
    if negativa:
        idx_def = 3
    else:
        idx_def = 0
    claves = list(opciones)
    previa = st.session_state.get("sel_tasa_guardada")
    if previa == "Manual" or (previa in claves):
        idx = claves.index(previa)
    else:
        idx = idx_def
    sel = st.radio("Criterio de selección (haz clic para cambiar la tasa de diseño)", claves, index=idx)
    st.session_state.sel_tasa_guardada = sel
    if opciones[sel] is None:
        tasa = st.number_input("Tasa manual (%)", value=float(st.session_state.get("tasa_manual", 1.0)),
                               step=0.05, format="%.3f") / 100
        st.session_state.tasa_manual = tasa * 100
        criterio = "Tasa ingresada manualmente por el proyectista."
    else:
        tasa = opciones[sel]
        criterio = sel
    if tasa < 0:
        st.warning("La tasa seleccionada es negativa; elige otro criterio para el diseño.")
    if negativa and opciones[sel] == tasa_reg:
        criterio = (f"Tasa calculada negativa ({fmt_pct(tp['geometrico'],3)}); no se extrapola. Se adopta la "
                    f"tasa referencial de la región {region} ({fmt_pct(tasa_reg,1)}) según CPE INEN 5 Parte 9-2.")
    st.session_state.tasa = tasa
    st.session_state.criterio = criterio
    st.session_state.metodo = st.selectbox(
        "Método adoptado para la población de diseño", METODOS_DISENO,
        index=METODOS_DISENO.index(st.session_state.metodo),
        help="«Componentes» usa la proyección por edad y sexo (tipo Spectrum) de la pantalla 👪 Edad y sexo.")
    if st.session_state.metodo == "Componentes":
        st.info("La población de diseño saldrá del método de componentes (pantalla **👪 Edad y sexo**), con sus "
                "supuestos de fecundidad, mortalidad y migración; la tasa i no se usa en ese método.")
    st.markdown(f"<div class='tarjeta'><h4>Tasa de diseño adoptada: "
                f"<span class='kpi'>{fmt_pct(tasa,3)}</span></h4>{criterio}</div>", unsafe_allow_html=True)


# ====================================================================== PROYECCIÓN
elif pagina == "🔮 Proyección":
    st.title("🔮 Proyección de la población")
    try:
        cl = calc.validar_censos(censos_lista())
    except ValueError as e:
        st.warning(f"{e} Ve a **📍 Ubicación y censos**.")
        st.stop()
    if "tasa" not in st.session_state:
        st.warning("Primero define la tasa en **📈 Tasa de crecimiento**.")
        st.stop()
    anio0, p0 = cl[-1]
    n = NORMAS[st.session_state.ambito]
    c1, c2, c3, c4 = st.columns(4)
    st.session_state.anio_ini = c1.number_input("Año inicial del proyecto", min_value=anio0,
                                                max_value=2100, value=max(anio0, st.session_state.anio_ini))
    st.session_state.periodo = c2.number_input("Período de diseño (años)", 5, 50, int(st.session_state.periodo))
    st.session_state.ajuste = c3.number_input("Ajuste flotante/migratoria (%)", 0.0, 100.0,
                                              float(st.session_state.ajuste * 100), 0.5) / 100
    t_ed = c4.number_input("Tasa adoptada i (%)", min_value=-5.0, max_value=10.0,
                           value=round(float(st.session_state.tasa) * 100, 3), step=0.05, format="%.3f",
                           help="Puedes cambiarla aquí directamente; también desde 📈 Tasa de crecimiento.")
    if abs(t_ed - round(float(st.session_state.tasa) * 100, 3)) > 1e-9:
        st.session_state.tasa = t_ed / 100
        st.session_state.tasa_manual = t_ed
        st.session_state.sel_tasa_guardada = "Manual"
        st.session_state.criterio = (f"Tasa de {fmt_pct(t_ed/100, 3)} fijada por el proyectista "
                                     f"(criterio técnico / norma).")
    if st.session_state.tasa < 0:
        st.warning("La tasa adoptada es negativa: la norma no permite extrapolar tasas negativas.")
    st.caption(f"📘 {n['nota_periodo']}")
    a_ini, a_fin = int(st.session_state.anio_ini), int(st.session_state.anio_ini + st.session_state.periodo)

    df = calc.proyectar(p0, anio0, st.session_state.tasa, a_ini, a_fin, st.session_state.ajuste)
    met = st.session_state.metodo
    rc = pcomp.resultado(a_fin) if st.session_state.get("comp") else None
    metodos_vista = list(METODOS)
    if rc is not None:
        serie = rc["anual"].set_index("Año")["Total"]
        df["Componentes"] = df["Año"].map(serie) * (1 + st.session_state.ajuste)
        metodos_vista.append("Componentes")
    if met == "Componentes" and rc is None:
        st.warning("Elegiste el método **Componentes**, pero aún no lo calculas: abre **👪 Edad y sexo (Spectrum)**. "
                   "Mientras tanto se muestra el método geométrico.")
        met = "Geométrico"
    df["Población de diseño"] = df[met]
    pf = df["Población de diseño"].iloc[-1]
    if met == "Componentes" and pf < p0:
        st.warning(f"Con los supuestos del método de componentes la población **disminuye** "
                   f"({fmt_num(p0)} → {fmt_num(pf)} hab). La norma no permite diseñar con decrecimiento: úsalo "
                   f"como análisis demográfico y adopta para el diseño un método con la tasa normativa.")
    k1, k2, k3 = st.columns(3)
    k1.metric(f"Población {anio0} (último censo)", fmt_num(p0))
    k2.metric(f"Población {a_ini} (inicio)", fmt_num(df["Población de diseño"].iloc[0]))
    k3.metric(f"Población de diseño {a_fin}", fmt_num(pf), f"Método {met.lower()}")

    if st.session_state.ambito == "Rural":
        pa_ = float(df["Población de diseño"].iloc[0])
        ratio = pf / pa_ if pa_ else 0
        (st.success if ratio <= 1.25 else st.error)(
            f"Norma CO 10.07-602 (4.1): la población futura no debe superar 1,25 veces la población presente → "
            f"Pf / Pa = {fmt_num(pf)} / {fmt_num(pa_)} = **{fmt_num(ratio, 3)}** → "
            f"**{'CUMPLE' if ratio <= 1.25 else 'NO CUMPLE'}**")

    fig = go.Figure()
    estilo = {"Exponencial": "dash"}
    for m in metodos_vista:
        fig.add_trace(go.Scatter(x=df["Año"], y=df[m], name=m.upper() if m != "Componentes" else
                                 "COMPONENTES DEMOGRÁFICAS", mode="lines+markers" if m != "Exponencial" else "lines",
                                 line=dict(color=COLORES[m], width=3 if m == met else 2, dash=estilo.get(m)),
                                 marker=dict(size=6, symbol=MARCAS[m])))
    fig.add_trace(go.Scatter(x=[a for a, _ in cl], y=[p for _, p in cl], name="DATOS CENSALES",
                             mode="lines+markers", line=dict(color="#000000", width=2),
                             marker=dict(size=10, color="#ED7D31")))
    if st.checkbox("Mostrar tendencia histórica (tasas propias de cada método, sin ajuste normativo)"):
        h = calc.proyectar_historico(cl, cl[0][0], a_fin)
        for m in METODOS:
            fig.add_trace(go.Scatter(x=h["Año"], y=h[m], name=f"{m} (histórico)", mode="lines",
                                     line=dict(color=COLORES[m], dash="dot", width=1.5)))
    fig.update_layout(height=520, title=dict(text=f"<b>PROYECCIÓN DE POBLACIÓN ({a_ini}-{a_fin})</b>",
                                             x=0.5, xanchor="center"),
                      xaxis_title="AÑO", yaxis_title="PROYECCIÓN DE POBLACIÓN", hovermode="x unified",
                      legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,0.8)", bordercolor="#70AD47",
                                  borderwidth=1), separators=",.",
                      xaxis=dict(showgrid=True, gridcolor="#E5E7EB"), yaxis=dict(gridcolor="#E5E7EB",
                                                                               griddash="dash"))
    st.plotly_chart(fig, width="stretch")

    with st.expander("📐 Fórmulas y cálculo del último año", expanded=True):
        i_pct = st.session_state.tasa * 100
        t_f = a_fin - anio0
        P0s, Is = fmt_num(p0), fmt_num(i_pct, 3).replace(",", "{,}")
        R = {m: fmt_num(df[m].iloc[-1]) for m in METODOS}
        c1, c2, c3 = st.columns(3)
        c1.markdown("**Aritmético**")
        c1.latex(r"P_f=P_0\left(1+\frac{i\cdot t}{100}\right)")
        c1.latex(rf"P_f={P0s}\left(1+\frac{{{Is}\cdot {t_f}}}{{100}}\right)={R['Aritmético']}")
        c2.markdown("**Geométrico**")
        c2.latex(r"P_f=P_0\left(1+\frac{i}{100}\right)^{t}")
        c2.latex(rf"P_f={P0s}\left(1+\frac{{{Is}}}{{100}}\right)^{{{t_f}}}={R['Geométrico']}")
        c3.markdown("**Exponencial**")
        c3.latex(r"P_f=P_0\cdot e^{\left(\frac{i\cdot t}{100}\right)}")
        c3.latex(rf"P_f={P0s}\cdot e^{{\left(\frac{{{Is}\cdot {t_f}}}{{100}}\right)}}={R['Exponencial']}")
        st.caption(f"P0 = {fmt_num(p0)} hab (censo {anio0}); i = {fmt_num(i_pct, 3)} %; "
                   f"t = {a_fin} − {anio0} = {t_f} años. Fuente de las fórmulas: NB 688, Tabla 2.2.")

    vista = df[["Año", "n", "t"] + metodos_vista + ["Población de diseño"]]
    st.dataframe(vista.style.format({c: fmt_num for c in metodos_vista + ["Población de diseño"]}),
                 width="stretch", hide_index=True, height=420)
    st.session_state.proyeccion = df


# ======================================================================= EDAD Y SEXO
elif pagina == "👪 Edad y sexo (Spectrum)":
    fi = st.session_state.fila_inec or {}
    codigo = fi.get("codigo_dpa") or (st.session_state.ficha.get("Código DPA (INEC)") or "").strip() or None
    cl = censos_lista()
    total_censo = sorted(cl)[-1][1] if cl else None
    tasa_obs = None
    if len(cl) >= 2:
        tasa_obs = calc.tasas_promedio(calc.validar_censos(cl))["geometrico"]
    a_fin_proy = int(st.session_state.anio_ini + st.session_state.periodo)
    mc = None
    if cl and "tasa" in st.session_state:
        a0c, p0c = sorted(cl)[-1]
        mc = calc.proyectar(p0c, a0c, st.session_state.tasa, 2022,
                            max(st.session_state.get("comp", {}).get("anio_final", a_fin_proy), a_fin_proy))
    pcomp.mostrar({"codigo": codigo, "total_censo": total_censo, "parroquia": st.session_state.ficha.get("Parroquia"),
                   "anio_proy_fin": a_fin_proy, "tasa_observada": tasa_obs, "metodos_clasicos": mc})


# ======================================================================= CAUDALES
elif pagina == "💧 Caudales de diseño":
    st.title("💧 Caudales de diseño")
    if len(censos_lista()) < 2 or "tasa" not in st.session_state:
        st.warning("Primero carga los censos (📍) y define la tasa (📈).")
        st.stop()
    amb = st.session_state.ambito
    a_ini = int(st.session_state.anio_ini)
    a_fin = a_ini + int(st.session_state.periodo)
    cv = st.session_state.setdefault("caud", {})
    st.markdown(f"Ámbito **{amb}** · {NORMAS[amb]['codigo']} · Período de diseño **{a_ini}–{a_fin}** · "
                f"Método de población: **{st.session_state.metodo}**")

    c1, c2 = st.columns([1, 1])
    v_desde = min(int(cv.get("desde", min(a_ini, sorted(censos_lista())[-1][0]))), a_ini)
    v_hasta = min(max(int(cv.get("hasta", a_fin)), a_fin), a_fin + 60)
    a_desde = int(c1.number_input("Mostrar desde el año", 1950, a_ini, v_desde))
    a_hasta = int(c2.number_input("Mostrar hasta el año", a_fin, a_fin + 60, v_hasta))
    cv.update(desde=a_desde, hasta=a_hasta)
    serie = serie_poblacion(a_desde, a_hasta)

    if amb == "Rural":
        st.subheader("Parámetros – Norma CO 10.07-602 (área rural)")
        p1, p2, p3, p4 = st.columns(4)
        niveles = list(cn.NIVELES_RURAL)
        nivel = p1.selectbox("Nivel de servicio (Tabla 5.2)", niveles, index=niveles.index(cv.get("nivel", "IIb")),
                             format_func=lambda n: f"{n} – {cn.NIVELES_RURAL[n]}")
        clima = p2.selectbox("Clima", ["Frío", "Cálido"], index=["Frío", "Cálido"].index(cv.get("clima", "Frío")))
        cob = p3.number_input("Cobertura (%)", 50.0, 100.0, float(cv.get("cobertura", 100.0)), 1.0,
                              help="El TDR pide alcanzar al menos 95 % de cobertura.")
        horas = p4.number_input("Horas de bombeo al día", 1.0, 24.0, float(cv.get("horas", 24.0)), 1.0,
                                help="Para la conducción de aguas subterráneas (bombeo), norma 5.3.1.")
        dot = cn.dotacion_rural(nivel, clima)
        fug = cn.FUGAS_RURAL[nivel]
        cv.update(ambito="Rural", nivel=nivel, clima=clima, cobertura=cob, horas=horas, kmd=1.25, kmh=3.0,
                  dotacion=dot, fugas=fug)
        k1_, k2_, k3_, k4_ = st.columns(4)
        k1_.metric("Dotación (Tabla 5.3)", f"{dot} l/hab/día")
        k2_.metric("Fugas (Tabla 5.4)", f"{fug} %")
        k3_.metric("KMD (4.5.2)", "1,25")
        k4_.metric("KMH (4.5.3)", "3")
        with st.expander("📐 Ecuaciones y criterios de la norma rural", expanded=False):
            e1, e2, e3 = st.columns(3)
            e1.latex(r"Q_m=\frac{f\cdot P\cdot D}{86\,400}")
            e1.latex(r"f=1+\frac{\%\,fugas}{100}")
            e2.latex(r"Q_{MD}=1{,}25\cdot Q_m")
            e2.latex(r"Q_{MH}=3\cdot Q_m")
            e3.latex(r"Q_{fuente}\geq 2\cdot Q_{MD}")
            st.markdown("| Elemento | Caudal | Numeral |\n|---|---|---|\n"
                        "| Captación (superficial y subterránea) | 1,2 · QMD | 5.2 |\n"
                        "| Conducción por gravedad | 1,1 · QMD | 5.3.1 |\n"
                        "| Conducción por bombeo | 1,05 · QMD · 24 / N horas | 5.3.1 |\n"
                        "| Planta de tratamiento | 1,10 · QMD | 5.4 |\n"
                        "| Almacenamiento | 50 % del volumen medio diario (mín. 10 m³) | 5.5 |\n"
                        "| Red de distribución | QMH | 5.6 |")
            st.caption("La norma rural no considera caudal ni volumen contra incendios.")
        tabla = cn.tabla_rural(serie, a_ini, nivel, clima, cob, 1.25, 3.0, horas)
        col_qmd, col_qm, col_qmh = "Caudal máximo diario (l/s)", "Caudal medio diario (l/s)", "Caudal máximo horario (l/s)"
    else:
        st.subheader("Parámetros – Norma CO 10.07-601 (área urbana)")
        p_fin = float(serie.get(a_fin, serie.iloc[-1]))
        rango = cn.rango_pob_urbana(p_fin)
        p1, p2, p3, p4 = st.columns(4)
        clima = p1.selectbox("Clima", ["Frío", "Templado", "Cálido"],
                             index=["Frío", "Templado", "Cálido"].index(cv.get("clima_u", "Frío")))
        lo, hi = cn.DOTACION_URBANA[rango][clima]
        dot = p2.number_input(f"Dotación (Tabla V.3: {lo}–{hi} l/hab/día)", 50.0, 400.0,
                              float(cv.get("dot_u", hi)), 5.0)
        k1 = p3.number_input("Kmax.día (1,3–1,5)", 1.3, 1.5, float(cv.get("k1", 1.4)), 0.05)
        k2 = p4.number_input("Kmax.hor (2–2,3)", 2.0, 2.3, float(cv.get("k2", 2.1)), 0.05)
        q1, q2, q3 = st.columns(3)
        cob = q1.number_input("Cobertura (%)", 50.0, 100.0, float(cv.get("cobertura", 100.0)), 1.0)
        region = q2.selectbox("Región (volumen de incendios 4.1.7.2)", ["Sierra", "Costa"],
                              index=["Sierra", "Costa"].index(cv.get("region", "Sierra")))
        red_inc = q3.checkbox("Red = máximo horario + incendio (Tabla V.5)", value=cv.get("red_inc", True))
        if dot < lo or dot > hi:
            st.warning(f"La dotación está fuera del rango de la Tabla V.3 para {rango} hab y clima {clima.lower()}.")
        cv.update(ambito="Urbano", clima_u=clima, dot_u=dot, k1=k1, k2=k2, cobertura=cob, region=region,
                  red_inc=red_inc)
        with st.expander("📐 Ecuaciones y criterios de la norma urbana", expanded=False):
            e1, e2 = st.columns(2)
            e1.latex(r"Q_{med}=\frac{q\cdot N}{86\,400}")
            e2.latex(r"Q_{máx.día}=K_{máx.día}\cdot Q_{med}\qquad Q_{máx.hor}=K_{máx.hor}\cdot Q_{med}")
            st.markdown("| Elemento | Caudal (Tabla V.5) |\n|---|---|\n"
                        "| Captación aguas superficiales | QMD + 20 % |\n| Captación aguas subterráneas | QMD + 5 % |\n"
                        "| Conducción aguas superficiales | QMD + 10 % |\n| Conducción aguas subterráneas | QMD + 5 % |\n"
                        "| Red de distribución | QMH + incendio |\n| Planta de tratamiento | QMD + 10 % |")
            st.markdown("Volúmenes (4.1.7): regulación 30 % (< 5 000 hab) o 25 % (> 5 000 hab) del volumen medio "
                        "diario; incendios 0 hasta 5 000 hab en la Sierra (3 000 en la Costa), 50√p hasta 20 000 hab "
                        "y 100√p sobre 20 000 hab (p en miles); emergencia 25 % de la regulación sobre 5 000 hab; "
                        "reserva = suma.")
        tabla = cn.tabla_urbana(serie, a_ini, dot, cob, k1, k2, region, red_inc)
        col_qmd, col_qm, col_qmh = "Caudal máximo diario (l/s)", "Caudal medio diario (l/s)", "Caudal máximo horario (l/s)"

    st.session_state.tabla_caudales = tabla
    fila_f = tabla[tabla["Año"] == a_fin]
    if not fila_f.empty:
        ff = fila_f.iloc[0]
        st.subheader(f"Caudales de diseño al final del período ({a_fin})")
        m = st.columns(4)
        m[0].metric("Población de diseño", f"{fmt_num(ff['Población'])} hab")
        m[1].metric("Qm", f"{fmt_num(ff[col_qm], 2)} l/s")
        m[2].metric("QMD", f"{fmt_num(ff[col_qmd], 2)} l/s")
        m[3].metric("QMH", f"{fmt_num(ff[col_qmh], 2)} l/s")
        resumen = [(c_, ff[c_]) for c_ in tabla.columns[9 if amb == "Rural" else 8:] if pd.notna(ff[c_])]
        if amb == "Rural":
            resumen.insert(0, ("Caudal mínimo de la fuente = 2·QMD (5.1)", round(2 * ff[col_qmd], 2)))
        st.dataframe(pd.DataFrame(resumen, columns=["Elemento", "Valor"]).style.format(
            {"Valor": lambda v: fmt_num(v, 2)}), hide_index=True, width="stretch")
        if amb == "Rural":
            pa = float(tabla.loc[tabla["Año"] == a_ini, "Población"].iloc[0]) if (tabla["Año"] == a_ini).any() else None
            if pa:
                ratio = ff["Población"] / pa
                (st.success if ratio <= 1.25 else st.error)(
                    f"Comprobación norma 4.1: Pf / Pa = {fmt_num(ff['Población'])} / {fmt_num(pa)} = "
                    f"**{fmt_num(ratio, 3)}** {'≤' if ratio <= 1.25 else '>'} 1,25 → "
                    f"**{'CUMPLE' if ratio <= 1.25 else 'NO CUMPLE'}**")

    st.subheader("Tabla anual (formato del ingeniero)")
    st.caption("Fila gris = año inicial; fila verde = año final del período. Los caudales de los elementos se "
               "calculan desde el año inicial del proyecto (como en el formato de clase).")

    def _resaltar(fila):
        if fila["Año"] == a_fin:
            return ["background-color: #E2EFDA; font-weight: bold"] * len(fila)
        if fila["Año"] == a_ini:
            return ["background-color: #F2F2F2"] * len(fila)
        return [""] * len(fila)

    fmts = {c_: (lambda v: "" if pd.isna(v) else fmt_num(v, 2)) for c_ in tabla.columns}
    for c_ in ("Año",):
        fmts[c_] = lambda v: str(int(v))
    for c_ in ("Población", "Población con servicio (hab)"):
        fmts[c_] = lambda v: fmt_num(v)
    st.dataframe(tabla.style.apply(_resaltar, axis=1).format(fmts), hide_index=True, width="stretch", height=460)

    fig = go.Figure()
    for c_, colr in [(col_qm, "#7F7F7F"), (col_qmd, "#2E75B6"), (col_qmh, "#C00000")]:
        fig.add_trace(go.Scatter(x=tabla["Año"], y=tabla[c_], name=c_.replace(" (l/s)", ""), line=dict(color=colr)))
    fig.add_vrect(x0=a_ini, x1=a_fin, fillcolor="#70AD47", opacity=0.08, line_width=0,
                  annotation_text="Período de diseño", annotation_position="top left")
    fig.update_layout(height=360, yaxis_title="l/s", hovermode="x unified", legend=dict(orientation="h", y=-0.2),
                      separators=",.")
    st.plotly_chart(fig, width="stretch")
    st.info("En **⬇️ Exportar Excel** puedes descargar esta tabla en el **formato del ingeniero** "
            f"(FORMATO_CAUDALES_DE_DISEÑO_{'RURAL' if amb == 'Rural' else 'URBANO'}) lleno con fórmulas.")


# ======================================================================== EXPORTAR
elif pagina == "⬇️ Exportar Excel":
    st.title("⬇️ Exportar a Excel editable")
    if len(censos_lista()) < 2:
        st.warning("Primero carga o ingresa al menos dos censos en **📍 Ubicación y censos**.")
        st.stop()
    editor_tasa("tasa_exportar")
    st.markdown("El Excel conserva **fórmulas vivas**: si cambias un censo, la tasa adoptada o el método, "
                "toda la proyección, el gráfico y los caudales se recalculan solos.")
    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    fijos = sorted(p for p in LOGOS_DIR.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    if fijos:
        st.caption("Logos por defecto: " + ", ".join(p.name for p in fijos))
    subidos = st.file_uploader("Logos para el encabezado (PNG/JPG, máx. 5)", type=["png", "jpg", "jpeg"],
                               accept_multiple_files=True)
    logos = [s.getvalue() for s in subidos] if subidos else [p.read_bytes() for p in fijos]
    if logos:
        st.image(logos, width=110)

    fi = st.session_state.fila_inec or {}
    region = st.session_state.region
    amb = st.session_state.ambito
    f = st.session_state.ficha
    ficha = {"§DATOS DEL PROYECTO": None,
             "Proyecto": f.get("Proyecto"), "Institución": f.get("Institución"),
             "Carrera / asignatura": f.get("Carrera / asignatura"), "Docente": f.get("Docente"),
             "Autores": f.get("Autores"), "Fecha": f.get("Fecha"),
             "§UBICACIÓN GEOGRÁFICA": None, "País": "Ecuador",
             "Zona de planificación": f.get("Zona de planificación"), "Región natural": region,
             "Provincia": f.get("Provincia"), "Cantón": f.get("Cantón"), "Parroquia": f.get("Parroquia"),
             "Tipo de parroquia": f.get("Tipo de parroquia"), "Código DPA (INEC)": f.get("Código DPA (INEC)"),
             "Localidad / cabecera servida": f.get("Localidad / cabecera servida"),
             "Barrios / comunidades": f.get("Barrios / comunidades"),
             "Coordenadas UTM (WGS84 17S)": f.get("Coordenadas UTM (WGS84 17S)"),
             "Altitud (m s.n.m.)": f.get("Altitud (m s.n.m.)"),
             "Área parroquial (km²)": f.get("Área parroquial (km²)"),
             "Densidad 2022 (hab/km²)": f.get("Densidad 2022 (hab/km²)"),
             "Hombres / Mujeres 2022": f.get("Hombres / Mujeres 2022"),
             "§CRITERIOS DE DISEÑO": None, "Ámbito": amb, "Norma aplicada": NORMAS[amb]["codigo"],
             "Período de diseño (años)": int(st.session_state.periodo),
             "Método adoptado": st.session_state.metodo,
             "Tasa adoptada": fmt_pct(st.session_state.tasa, 3)}
    d = {
        "ficha": ficha,
        "censos": censos_con_fuente(),
        "tasas": {"inec_parroquia": fi.get("tasa_2010_2022", 0) / 100 if fi.get("tasa_2010_2022") is not None else None,
                  "inec_canton": fi.get("tasa_canton") / 100 if fi.get("tasa_canton") is not None else None,
                  "inec_provincia": fi.get("tasa_provincia") / 100 if fi.get("tasa_provincia") is not None else None,
                  "region": region, "tasa_region": TASA_REGION[region],
                  "adoptada": st.session_state.tasa, "criterio": st.session_state.get("criterio", ""),
                  "metodo": st.session_state.metodo},
        "proyeccion": {"anio_ini": int(st.session_state.anio_ini), "periodo": int(st.session_state.periodo),
                       "ajuste": st.session_state.ajuste},
        "caudales": (st.session_state.caud if st.session_state.get("caud", {}).get("ambito") == amb else None),
        "norma": {**NORMAS[amb], "ambito": amb, "reglas": REGLAS_TASA, "referencias": REFERENCIAS},
        "logos": logos,
    }
    a_ini_x = int(st.session_state.anio_ini)
    a_fin_x = a_ini_x + int(st.session_state.periodo)
    rc = pcomp.resultado(a_fin_x) if st.session_state.get("comp") else None
    if rc is not None:
        serie = rc["anual"].set_index("Año")["Total"]
        anios = list(range(a_ini_x, a_fin_x + 1))
        if all(a in serie.index for a in anios):
            d["proyeccion"]["componentes"] = [float(serie[a]) for a in anios]
        d["edad_sexo"] = {"sup": rc["sup"], "anual": rc["anual"], "grupos": rc["grupos"],
                          "anio_base": rc["sup"]["anio_base"], "anio_fin": a_fin_x,
                          "fuente": st.session_state.comp.get("fuente", ""),
                          "paridez": st.session_state.comp.get("paridez")}
    elif st.session_state.metodo == "Componentes":
        st.warning("El método adoptado es **Componentes**, pero no se ha calculado. Abre **👪 Edad y sexo**.")
    for k in ("inec_parroquia", "inec_canton", "inec_provincia"):
        v = d["tasas"][k]
        if v is not None and pd.isna(v):
            d["tasas"][k] = None
    nombre = f"Proyeccion_{(f.get('Parroquia') or 'poblacion').replace(' ', '_')}.xlsx"
    st.download_button("📥 Descargar Excel", generar_excel(d), file_name=nombre, type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.caption("Hojas: Ficha · Censos · Tasas · Proyeccion · Caudales (si abriste 💧 Caudales) · "
               "EdadSexo y Componentes (si abriste 👪 Edad y sexo) · Normativa")

    st.divider()
    st.subheader("📋 Formato de caudales del ingeniero")
    cv = st.session_state.get("caud", {})
    if cv.get("ambito") != amb:
        st.info("Abre primero **💧 Caudales de diseño** para fijar los parámetros de la norma.")
    else:
        cl_ = sorted(censos_lista())
        anio0_, p0_ = cl_[-1]
        met_ = st.session_state.metodo
        pob_ = {"p0": int(round(p0_)), "anio0": anio0_, "i": round(st.session_state.tasa * 100, 6),
                "ajuste": st.session_state.ajuste, "metodo": met_}
        vals_ = None
        if met_ == "Componentes":
            vals_ = serie_poblacion(anio0_, anio0_ + 90).to_dict()
        if amb == "Rural":
            datos_f = formato.llenar_rural(a_ini_x, pob_, {"cobertura": cv["cobertura"], "dotacion": cv["dotacion"],
                                                          "fugas": cv["fugas"], "kmd": 1.25, "kmh": 3,
                                                          "horas": cv["horas"]}, vals_)
            nombre_f = f"FORMATO_CAUDALES_DE_DISENO_RURAL_{(f.get('Parroquia') or 'poblacion').replace(' ', '_')}.xlsx"
            st.caption("Hoja Q_RURAL del ingeniero, sin cambios de diseño: 65 años desde el año inicial del proyecto, "
                       "con fórmulas de la Norma CO 10.07-602.")
        else:
            datos_f = formato.llenar_urbano(anio0_, a_ini_x, pob_, {"cobertura": cv["cobertura"],
                                                                   "dotacion": cv["dot_u"], "k1": cv["k1"],
                                                                   "k2": cv["k2"], "region": cv["region"],
                                                                   "red_inc": cv["red_inc"]}, vals_)
            nombre_f = f"FORMATO_CAUDALES_DE_DISENO_URBANO_{(f.get('Parroquia') or 'poblacion').replace(' ', '_')}.xlsx"
            st.caption("Hojas BASES DE DISEÑO y Q_URBANO del ingeniero, sin cambios de diseño: 70 años desde el censo; "
                       "caudales de los elementos desde el año inicial (Norma CO 10.07-601).")
        st.download_button("📥 Descargar formato del ingeniero lleno", datos_f, file_name=nombre_f,
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ====================================================================== NORMATIVA
elif pagina == "📚 Normativa y fórmulas":
    st.title("📚 Normativa y fórmulas")
    for amb, n in NORMAS.items():
        st.markdown(f"<div class='tarjeta'><h4>Ámbito {amb}: {n['codigo']}</h4>{n['titulo']}<br>"
                    f"<span class='nota'>{n['entidad']} · {n['nota_periodo']}</span></div>",
                    unsafe_allow_html=True)
    st.subheader("Criterios para la tasa de crecimiento")
    for r in REGLAS_TASA:
        st.markdown(f"- {r}")
    st.subheader("Modelos de proyección")
    c1, c2, c3 = st.columns(3)
    c1.markdown("**Aritmético**")
    c1.latex(r"P_f=P_0\left(1+\frac{i\cdot t}{100}\right)")
    c2.markdown("**Geométrico**")
    c2.latex(r"P_f=P_0\left(1+\frac{i}{100}\right)^{t}")
    c3.markdown("**Exponencial**")
    c3.latex(r"P_f=P_0\cdot e^{\left(\frac{i\cdot t}{100}\right)}")
    st.caption("P0 = población inicial (último censo); t = años entre el censo y el año proyectado; "
               "i = índice de crecimiento poblacional anual en porcentaje (NB 688, Tabla 2.2).")
    st.subheader("Caudales de diseño por elemento")
    cr, cu = st.columns(2)
    cr.markdown("**Rural – Norma CO 10.07-602**\n\n"
                "| Elemento | Caudal | Numeral |\n|---|---|---|\n"
                "| Fuente | ≥ 2 · QMD | 5.1 |\n| Captación | 1,2 · QMD | 5.2 |\n"
                "| Conducción (gravedad) | 1,1 · QMD | 5.3.1 |\n| Conducción (bombeo) | 1,05 · QMD · 24/N | 5.3.1 |\n"
                "| Planta | 1,10 · QMD | 5.4 |\n| Almacenamiento | 50 % Vmd (mín. 10 m³) | 5.5 |\n"
                "| Red | QMH | 5.6 |\n\nKMD = 1,25 y KMH = 3 (4.5.2 y 4.5.3). Dotaciones Tabla 5.3 "
                "(frío/cálido): Ia 25/30, Ib 50/65, IIa 60/85, IIb 75/100 l/hab·día. Fugas Tabla 5.4: Ia–Ib 10 %, "
                "IIa–IIb 20 %.")
    cu.markdown("**Urbano – Norma CO 10.07-601 (Tabla V.5)**\n\n"
                "| Elemento | Caudal |\n|---|---|\n"
                "| Captación superficial | QMD + 20 % |\n| Captación subterránea | QMD + 5 % |\n"
                "| Conducción superficial | QMD + 10 % |\n| Conducción subterránea | QMD + 5 % |\n"
                "| Red de distribución | QMH + incendio |\n| Planta de tratamiento | QMD + 10 % |\n\n"
                "Kmax.día 1,3–1,5; Kmax.hor 2–2,3. Dotación Tabla V.3; incendios Tabla V.4; volúmenes 4.1.7 "
                "(regulación, incendios, emergencia).")

    st.subheader("Referencias")
    for r in REFERENCIAS:
        st.markdown(f"- {r}")
    st.subheader("Enlaces oficiales del INEC")
    for nombre, url in ENLACES_INEC.items():
        st.markdown(f"- [{nombre}]({url})")
