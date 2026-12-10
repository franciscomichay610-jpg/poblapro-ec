"""Parámetros normativos y datos geográficos de referencia (Ecuador).

Fuentes: textos de la Norma CO 10.07-602 (área rural) y CO 10.07-601 (poblaciones > 1 000 hab)
entregados en la asignatura. Todos los parámetros son editables en la app.
"""

NORMAS = {
    "Rural": {
        "codigo": "CPE INEN 5 Parte 9-2:1997 (Norma CO 10.07-602)",
        "titulo": ("Norma de diseño para sistemas de abastecimiento de agua potable, "
                   "disposición de excretas y residuos líquidos en el área rural"),
        "entidad": "Ex IEOS / SSA – actual MAATE (antes SENAGUA)",
        "periodo_defecto": 20,
        "nota_periodo": ("Norma CO 10.07-602, Quinta parte, 4.1: período de diseño de 20 años para obras "
                         "civiles. Si se adopta otro, en ningún caso la población futura será mayor que 1,25 "
                         "veces la población presente."),
        "metodo_defecto": "Geométrico",
    },
    "Urbano": {
        "codigo": "CPE INEN 5 Parte 9-1:1992 (Norma CO 10.07-601)",
        "titulo": ("Normas para estudio y diseño de sistemas de agua potable y disposición de "
                   "aguas residuales para poblaciones mayores a 1 000 habitantes"),
        "entidad": "Ex IEOS / SSA – actual MAATE (antes SENAGUA)",
        "periodo_defecto": 25,
        "nota_periodo": ("Norma CO 10.07-601, Tabla V.2: vida útil por elemento (captación 25–50 años, "
                         "conducciones de PVC 20–30, planta 30–40, tanques 30–40, redes de PVC 20–25)."),
        "metodo_defecto": "Geométrico",
    },
}

# Tasa de crecimiento referencial por región cuando no hay datos confiables o la tasa
# calculada es negativa (citada como Tabla de la CPE INEN 5 Parte 9-2).
TASA_REGION = {"Sierra": 0.010, "Costa": 0.015, "Amazonía": 0.015, "Insular": 0.015}

REGLAS_TASA = [
    "Las tasas negativas no se extrapolan para proyectos de infraestructura.",
    "Si la tasa calculada es negativa o no existen datos confiables, se adopta la tasa "
    "referencial por región: Sierra 1,0 %; Costa, Amazonía (Oriente) y Galápagos 1,5 % "
    "(CPE INEN 5 Parte 9-2).",
    "Norma CO 10.07-602 (4.2): la población futura se calcula con el método geométrico.",
    "Referencia complementaria (NB 688, Bolivia): si el índice es negativo, adoptar como mínimo 1 %; en todos "
    "los casos presentar un gráfico con los resultados de los métodos utilizados (Tabla 2.3: de 2 001 a 10 000 "
    "hab se aplican aritmético, geométrico y, opcional, exponencial).",
    "Referencia complementaria (RAS Título B, Colombia): seleccionar el modelo que mejor se ajuste "
    "al comportamiento histórico y ajustar por población flotante y migratoria.",
    "La norma urbana (Parte 9-1) exige comparar al menos tres métodos de proyección.",
]

REFERENCIAS = [
    "INEN – CPE INEN 5 Parte 9-2:1997. Código Ecuatoriano de la Construcción. Área rural.",
    "INEN – CPE INEN 5 Parte 9-1:1992. Código Ecuatoriano de la Construcción. Poblaciones > 1 000 hab.",
    "INEC – VIII Censo de Población y VII de Vivienda 2022. Estructura poblacional (tablas 1.2, 4.2, 5.1, 5.2).",
    "INEC – Bases de datos CPV 2001 y 2010 con correspondencia a la DPA 2022 (censoecuador.gob.ec).",
    "INEC – Clasificador Geográfico Estadístico (DPA), anexo de clasificadores y nomenclaturas CPV 2022.",
    "Ministerio de Medio Ambiente y Agua de Bolivia – NB 688 (Tabla 2.2 y 2.3, métodos de cálculo).",
    "Ministerio de Vivienda de Colombia – RAS Título B (ecuaciones B.2.1 a B.2.5; método por componentes).",
    "Avenir Health / UNAIDS – Spectrum, módulo DemProj (proyección demográfica por componentes).",
    "Naciones Unidas – World Population Prospects 2024; INEC – Estimaciones y Proyecciones de Población, rev. 2024.",
    "Modelo de Términos de Referencia para estudios de agua potable (TDR): 3.1.4 a 3.1.9.",
]

REGION_PROVINCIA = {
    "AZUAY": "Sierra", "BOLIVAR": "Sierra", "CANAR": "Sierra", "CARCHI": "Sierra",
    "COTOPAXI": "Sierra", "CHIMBORAZO": "Sierra", "IMBABURA": "Sierra", "LOJA": "Sierra",
    "PICHINCHA": "Sierra", "TUNGURAHUA": "Sierra",
    "EL ORO": "Costa", "ESMERALDAS": "Costa", "GUAYAS": "Costa", "LOS RIOS": "Costa",
    "MANABI": "Costa", "SANTA ELENA": "Costa", "SANTO DOMINGO DE LOS TSACHILAS": "Costa",
    "MORONA SANTIAGO": "Amazonía", "NAPO": "Amazonía", "PASTAZA": "Amazonía",
    "ZAMORA CHINCHIPE": "Amazonía", "SUCUMBIOS": "Amazonía", "ORELLANA": "Amazonía",
    "GALAPAGOS": "Insular",
}

ZONA_PROVINCIA = {
    "ESMERALDAS": "Zona 1", "IMBABURA": "Zona 1", "CARCHI": "Zona 1", "SUCUMBIOS": "Zona 1",
    "PICHINCHA": "Zona 2", "NAPO": "Zona 2", "ORELLANA": "Zona 2",
    "COTOPAXI": "Zona 3", "TUNGURAHUA": "Zona 3", "CHIMBORAZO": "Zona 3", "PASTAZA": "Zona 3",
    "MANABI": "Zona 4", "SANTO DOMINGO DE LOS TSACHILAS": "Zona 4",
    "SANTA ELENA": "Zona 5", "GUAYAS": "Zona 5", "BOLIVAR": "Zona 5", "LOS RIOS": "Zona 5",
    "GALAPAGOS": "Zona 5",
    "CANAR": "Zona 6", "AZUAY": "Zona 6", "MORONA SANTIAGO": "Zona 6",
    "EL ORO": "Zona 7", "LOJA": "Zona 7", "ZAMORA CHINCHIPE": "Zona 7",
}


def zona_planificacion(provincia: str, canton: str) -> str:
    from core.util import norm
    c = norm(canton)
    if c in ("GUAYAQUIL", "DURAN", "SAMBORONDON"):
        return "Zona 8"
    if "QUITO" in c:
        return "Zona 9"
    return ZONA_PROVINCIA.get(norm(provincia), "")


def region_natural(provincia: str) -> str:
    from core.util import norm
    return REGION_PROVINCIA.get(norm(provincia), "Sierra")


ENLACES_INEC = {
    "Data Censo Ecuador (bases de datos)": "https://www.censoecuador.gob.ec/data-censo-ecuador/",
    "Visualizador de resultados (cubos)": "https://cubos.inec.gob.ec/AppCensoEcuador/",
    "Redatam INEC": "https://redatam.inec.gob.ec/",
    "Clasificador geográfico (DPA)":
        "https://www.censoecuador.gob.ec/wp-content/uploads/2024/03/6.-ANEXO_CLASIFICADORES_NOMENCLATURAS.xlsx",
    "Censo 2001 (CSV, con correspondencia 2022)":
        "https://www.censoecuador.gob.ec/public/BDD_CPV_2001_NACIONAL_CON_CORRESP_2022_CSV.rar",
    "Censo 2010 (CSV, con correspondencia 2022)":
        "https://www.censoecuador.gob.ec/public/BBD_CPV_2010_NACIONAL_CON_CORRESP_2022_CSV.rar",
}
