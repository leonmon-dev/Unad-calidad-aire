import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st
from matplotlib.figure import Figure
from scipy import stats

st.set_page_config(page_title="Calidad del aire en Colombia", page_icon="🌫️", layout="wide",
                   initial_sidebar_state="expanded")
sns.set_theme(style="whitegrid")


def buscar_csv() -> Path:
    """Usa dataset.csv; si no existe, el único CSV que haya junto a app.py (el original de datos.gov.co)."""
    carpeta = Path(__file__).parent
    por_defecto = carpeta / "dataset.csv"
    if por_defecto.exists():
        return por_defecto
    otros = sorted(carpeta.glob("*.csv"))
    return otros[0] if otros else por_defecto


RUTA_DATOS = buscar_csv()
URL_DATOS = "https://www.datos.gov.co/Ambiente-y-Desarrollo-Sostenible/Calidad-Del-Aire-En-Colombia-Promedio-Anual-/kekd-7v7h"
LIMITE_ANUAL = 25   # Resolución 2254 de 2017 (µg/m³ por año)
GUIA_OMS = 5        # Guía de la OMS 2021 (µg/m³ por año)
META_15 = 15        # Meta intermedia usada en la Tarea 3
BINS = [-np.inf, 10, 15, 25, np.inf]
ETIQUETAS = ["Bajo (≤10)", "Moderado (10-15)", "Alto (15-25)", "Excede norma (>25)"]
PALETA_RANGOS = {"Bajo (≤10)": "#2a9d8f", "Moderado (10-15)": "#8ab17d",
                 "Alto (15-25)": "#f4a261", "Excede norma (>25)": "#e76f51"}
PALETA_TIPO = {"Fija": "#264653", "Indicativa": "#e9c46a"}
AZUL = "#264653"
AZUL_DEPTO = "#457b9d"
COLUMNAS = ["ID Estacion", "Estación", "Latitud", "Longitud", "Variable", "Tiempo de exposición (horas)", "Año",
            "Promedio", "Percentil 98", "No. de datos", "Representatividad Temporal", "Nombre del Departamento",
            "Tipo de Estación"]


# ---------------------------------------------------------------------- utilidades
def num(n, decimales=0):
    """Formato latino: punto para miles y coma para decimales (1.234,56)."""
    if pd.isna(n):
        return "—"
    texto = f"{n:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def fmt_p(p):
    """p-valor legible: evita escribir 0,0000."""
    if pd.isna(p):
        return "p no disponible"
    return "p < 0,0001" if p < 0.0001 else f"p = {num(p, 4)}"


def nueva_figura(titulo, xlabel="", ylabel="", tam=(6, 3.8)):
    fig = Figure(figsize=tam)
    ax = fig.subplots()
    ax.set_title(titulo, fontsize=11)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return fig, ax


def clasificar(serie):
    """Nivel de PM2.5 según los cortes de la Tarea 3 (cada corte incluye su valor límite)."""
    return pd.cut(serie, bins=BINS, labels=ETIQUETAS, right=True)


def fig_tendencia(d, titulo):
    """Media y mediana por año, con barras de registros por año al fondo."""
    anual = d.groupby("Año")["Promedio"].agg(media="mean", mediana="median", registros="count")
    fig, ax = nueva_figura(titulo, xlabel="Año", ylabel="PM2.5 anual (µg/m³)", tam=(6, 4))
    ax2 = ax.twinx()
    ax2.bar(anual.index, anual["registros"], color="lightgray", alpha=0.5)
    ax2.set_ylabel("Registros por año (barras grises)", color="gray")
    ax2.grid(False)
    ax.set_zorder(ax2.get_zorder() + 1)
    ax.patch.set_visible(False)
    ax.plot(anual.index, anual["media"], marker="o", color=AZUL, label="Media")
    ax.plot(anual.index, anual["mediana"], marker="s", linestyle="--", color="#e76f51", label="Mediana")
    ax.axhline(LIMITE_ANUAL, color="red", linestyle=":", label=f"Límite anual ({LIMITE_ANUAL})")
    ax.axhline(GUIA_OMS, color="green", linestyle=":", label=f"Guía OMS ({GUIA_OMS})")
    ax.set_ylim(0, max(LIMITE_ANUAL + 3, anual["media"].max() * 1.1))
    ax.set_xticks(anual.index)
    ax.set_xticklabels(anual.index, rotation=60)
    ax.legend(fontsize=9, loc="upper right")
    fig.tight_layout()
    return fig


def fig_rangos(d, titulo):
    """Porcentaje de registros en cada nivel de PM2.5."""
    reparto = d["Rango PM2.5"].value_counts(normalize=True).reindex(ETIQUETAS).fillna(0) * 100
    fig, ax = nueva_figura(titulo, xlabel="% de los registros", tam=(6, 3.6))
    ax.barh(reparto.index[::-1], reparto.values[::-1], color=[PALETA_RANGOS[e] for e in reparto.index[::-1]])
    ax.bar_label(ax.containers[0], labels=[f"{v:.1f} %".replace(".", ",") for v in reparto.values[::-1]], padding=3)
    ax.set_xlim(0, max(reparto.max() * 1.2, 5))
    fig.tight_layout()
    return fig


def normalizar(texto):
    """Quita tildes, pasa a mayúsculas y elimina espacios sobrantes (igual que en la Tarea 3)."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return texto.upper().strip()


@st.cache_data(show_spinner="Cargando datos...")
def cargar_datos(marca_archivo):
    """Misma depuración de la Tarea 3: sin duplicados, departamentos normalizados, PM2.5 a 24 h.
    `marca_archivo` (fecha de modificación) hace que la caché se renueve si cambia el CSV."""
    crudo = pd.read_csv(RUTA_DATOS, thousands=",")
    faltan = [c for c in COLUMNAS if c not in crudo.columns]
    if faltan:
        raise ValueError(f"Faltan estas columnas en {RUTA_DATOS.name}: " + ", ".join(faltan))
    sin_dup = crudo.drop_duplicates().copy()
    sin_dup["dep_clave"] = sin_dup["Nombre del Departamento"].map(normalizar)
    # nombre que ve el usuario: la escritura más frecuente de cada departamento
    nombres = sin_dup.groupby("dep_clave")["Nombre del Departamento"].agg(lambda s: s.mode().iat[0])
    pm = sin_dup[(sin_dup["Variable"] == "PM2.5") & (sin_dup["Tiempo de exposición (horas)"] == 24)].copy()
    pm["Departamento"] = pm["dep_clave"].map(nombres)
    pm["Rango PM2.5"] = clasificar(pm["Promedio"])
    pm["Representatividad Temporal"] = pm["Representatividad Temporal"].fillna(0)
    resumen = {
        "filas_crudas": len(crudo),
        "duplicadas": len(crudo) - len(sin_dup),
        "deptos_crudos": crudo["Nombre del Departamento"].nunique(),
        "deptos_limpios": sin_dup["dep_clave"].nunique(),
    }
    return pm, resumen


def welch_o_nan(a, b):
    """Prueba t de Welch si ambos grupos tienen más de un dato; si no, None."""
    if len(a) > 1 and len(b) > 1:
        return stats.ttest_ind(a, b, equal_var=False)
    return None


@st.cache_data(show_spinner="Calculando las pruebas...")
def pruebas_globales(marca_archivo):
    """Pruebas sobre toda la base PM2.5 24 h: no dependen de los filtros, así que se calculan una vez."""
    pm, _ = cargar_datos(marca_archivo)
    fija = pm.loc[pm["Tipo de Estación"] == "Fija", "Promedio"].dropna()
    indic = pm.loc[pm["Tipo de Estación"] == "Indicativa", "Promedio"].dropna()
    welch = welch_o_nan(fija, indic)
    if welch is None:
        return None
    ic = welch.confidence_interval(0.95)

    # Sensibilidad 1: solo registros con buena cobertura (representatividad >= 75 %)
    buena = pm[pm["Representatividad Temporal"] >= 75]
    f75 = buena.loc[buena["Tipo de Estación"] == "Fija", "Promedio"]
    i75 = buena.loc[buena["Tipo de Estación"] == "Indicativa", "Promedio"]
    w75 = welch_o_nan(f75, i75)

    # Sensibilidad 2: una sola cifra por estación (promedio de sus años) para no repetir estaciones
    por_estacion = pm.groupby(["ID Estacion", "Tipo de Estación"])["Promedio"].mean().reset_index()
    fe = por_estacion.loc[por_estacion["Tipo de Estación"] == "Fija", "Promedio"]
    ie = por_estacion.loc[por_estacion["Tipo de Estación"] == "Indicativa", "Promedio"]
    w_est = welch_o_nan(fe, ie)

    ant = pm.loc[pm["dep_clave"] == "ANTIOQUIA", "Promedio"]
    bog = pm.loc[pm["dep_clave"] == "BOGOTA, D.C.", "Promedio"]
    w2 = welch_o_nan(ant, bog)

    rep = pm.groupby("Tipo de Estación")["Representatividad Temporal"].mean()
    return {
        "n_fija": len(fija), "n_indic": len(indic), "media_fija": fija.mean(), "media_indic": indic.mean(),
        "brecha": fija.mean() - indic.mean(), "t": welch.statistic, "p": welch.pvalue,
        "ic_bajo": ic.low, "ic_alto": ic.high,
        "p_mw": stats.mannwhitneyu(fija, indic).pvalue,
        "n_f75": len(f75), "n_i75": len(i75), "p75": w75.pvalue if w75 is not None else np.nan,
        "n_est_f": len(fe), "n_est_i": len(ie), "p_est": w_est.pvalue if w_est is not None else np.nan,
        "rep_fija": rep.get("Fija", np.nan), "rep_indic": rep.get("Indicativa", np.nan),
        "ant_media": ant.mean(), "bog_media": bog.mean(), "n_ant": len(ant), "n_bog": len(bog),
        "p_ab": w2.pvalue if w2 is not None else np.nan,
    }


try:
    marca = RUTA_DATOS.stat().st_mtime
    pm, calidad = cargar_datos(marca)
except FileNotFoundError:
    st.error("No encuentro el archivo de datos (dataset.csv). Debe estar en la misma carpeta que app.py "
             f"(es el CSV de Calidad del Aire en Colombia, promedio anual, de datos.gov.co: {URL_DATOS}).")
    st.stop()
except ValueError as e:
    st.error(str(e))
    st.stop()

if pm.empty:
    st.error("El archivo no tiene filas de PM2.5 medido en 24 horas.")
    st.stop()

# cifras de toda la base que usan los textos
total = len(pm)
media_total = pm["Promedio"].mean()
mediana_total = pm["Promedio"].median()
pct_excede = (pm["Promedio"] > LIMITE_ANUAL).mean() * 100
pct_oms = (pm["Promedio"] <= GUIA_OMS).mean() * 100
pct_sobre15 = (pm["Promedio"] > META_15).mean() * 100
serie_anual = pm.groupby("Año")["Promedio"].mean()
n_anual = pm.groupby("Año").size()
anio_pico = int(serie_anual.idxmax())
anio_ini, anio_fin = int(pm["Año"].min()), int(pm["Año"].max())
v_pico, v_fin = serie_anual.max(), serie_anual.loc[anio_fin]
baja = v_fin < v_pico
top3 = pm.nlargest(3, "Promedio")
top3_ind = top3[top3["Tipo de Estación"] == "Indicativa"]
if len(top3_ind) > 0 and top3_ind["Representatividad Temporal"].mean() < 75:
    frase_picos = (f"Los tres valores más altos ({num(top3['Promedio'].min(), 1)} a {num(top3['Promedio'].max(), 1)} "
                   f"µg/m³) tienen una particularidad: {len(top3_ind)} vienen de estaciones indicativas que midieron "
                   f"apenas el {num(top3_ind['Representatividad Temporal'].mean(), 0)} % del año, así que no "
                   "representan un año completo.")
else:
    frase_picos = (f"Los tres valores más altos van de {num(top3['Promedio'].min(), 1)} a "
                   f"{num(top3['Promedio'].max(), 1)} µg/m³.")
pr = pruebas_globales(marca)

# ---------------------------------------------------------------------- encabezado
st.title("Calidad del aire en Colombia: material particulado PM2.5")
if baja:
    linea_tendencia = (f"el promedio anual pasó de {num(v_pico, 1)} µg/m³ en {anio_pico} a {num(v_fin, 1)} en "
                       f"{anio_fin}, aunque en ese tiempo los registros subieron de {num(n_anual.loc[anio_ini])} a "
                       f"{num(n_anual.loc[anio_fin])} por año, así que parte del cambio puede venir de medir más lugares")
else:
    linea_tendencia = (f"el promedio anual no es más bajo en {anio_fin} ({num(v_fin, 1)} µg/m³) que en su punto "
                       f"más alto, {anio_pico} ({num(v_pico, 1)} µg/m³)")
linea_medicion = ""
if pr is not None:
    linea_medicion = (f"- **Medición:** las estaciones fijas promedian {num(pr['media_fija'], 1)} µg/m³ y las "
                      f"indicativas {num(pr['media_indic'], 1)}; ver la sección 3 para saber si esa diferencia es de fiar.\n")
st.info(
    "**En breve (toda la base):**\n\n"
    f"- **Nivel:** el promedio es {num(media_total, 1)} µg/m³; {num(pct_oms, 1)} % de los registros cumple la guía de "
    f"la OMS ({GUIA_OMS}) y {num(pct_excede, 0)} % supera el límite colombiano ({LIMITE_ANUAL}).\n"
    f"- **Tendencia:** {linea_tendencia}.\n"
    f"{linea_medicion}"
    "\nEn la barra lateral puedes filtrar por departamento, tipo de estación, años y cobertura."
)
st.caption("Un **registro** es una estación en un año. El PM2.5 son partículas tan finas que llegan hasta los "
           "pulmones; se mide en µg/m³.")
with st.expander("Sobre los datos y su limpieza"):
    st.markdown(
        f"Fuente: IDEAM, [datos.gov.co]({URL_DATOS}). El archivo trae {num(calidad['filas_crudas'])} filas y "
        f"{num(calidad['duplicadas'])} eran copias exactas "
        f"({num(calidad['duplicadas'] / calidad['filas_crudas'] * 100, 1)} %). Además, "
        f"{calidad['deptos_crudos']} nombres de departamento se redujeron a {calidad['deptos_limpios']}. "
        f"Aquí se usa solo el PM2.5 medido en 24 horas: {num(total)} registros de {anio_ini} a {anio_fin}. "
        f"Referencias: {GUIA_OMS} µg/m³ es la guía anual de la OMS (2021) y {LIMITE_ANUAL} µg/m³, el límite anual "
        "de la Resolución 2254 de 2017."
    )

# ---------------------------------------------------------------------- sidebar
deptos_ordenados = pm["Departamento"].value_counts().index.tolist()
tipos_todos = sorted(pm["Tipo de Estación"].dropna().unique())
estado_inicial = {"deptos": [], "tipos": tipos_todos, "anios": (anio_ini, anio_fin), "rep_min": 0}
for clave, valor in estado_inicial.items():
    st.session_state.setdefault(clave, valor)


def restablecer():
    for clave, valor in estado_inicial.items():
        st.session_state[clave] = valor


with st.sidebar:
    st.header("Filtros")
    st.caption("Cambian las secciones 1 y 2. Las secciones 3 y 4 usan toda la base.")
    sel_deptos = st.multiselect("Departamento", deptos_ordenados, key="deptos",
                                placeholder="Todos los departamentos",
                                help="Déjalo vacío para ver todos. Están ordenados de más a menos registros.")
    tipos = st.multiselect("Tipo de estación", tipos_todos, key="tipos",
                           help="Fija: mide todo el año. Indicativa: mide por temporadas cortas.")
    if anio_ini < anio_fin:
        anios = st.slider("Años", anio_ini, anio_fin, key="anios")
    else:
        anios = (anio_ini, anio_fin)
    rep_min = st.slider("Cobertura mínima del año (%)", 0, 100, step=5, key="rep_min",
                        help="Qué parte del año midió la estación. Con 75 % se descartan las que solo "
                             "midieron unas semanas.")
    st.button("Restablecer filtros", on_click=restablecer)

deptos = sel_deptos or deptos_ordenados
mask = (
    pm["Departamento"].isin(deptos)
    & pm["Tipo de Estación"].isin(tipos)
    & pm["Año"].between(anios[0], anios[1])
    & (pm["Representatividad Temporal"] >= rep_min)
)
f = pm[mask]
with st.sidebar:
    st.caption(f"Mostrando {num(len(f))} de {num(total)} registros ({num(len(f) / total * 100, 0)} %).")

if f.empty:
    st.warning("Con estos filtros no queda ningún registro. Amplía la selección en la barra lateral.")
    st.stop()

# ---------------------------------------------------------------------- 1. exploración
st.header("1. Exploración de datos")
st.caption("Esta sección usa los datos filtrados.")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Registros", num(len(f)))
dif = f["Promedio"].mean() - media_total
c2.metric("PM2.5 medio", f"{num(f['Promedio'].mean(), 1)} µg/m³",
          delta=None if abs(dif) < 0.05 else f"{dif:+.1f} frente a toda la base".replace(".", ","),
          delta_color="inverse", help="Promedio de los promedios anuales de las estaciones.")
c3.metric("Desviación estándar", f"{num(f['Promedio'].std(), 1)} µg/m³",
          help="Qué tanto se alejan las estaciones de ese valor medio.")
c4.metric("Superan la norma anual", f"{num((f['Promedio'] > LIMITE_ANUAL).mean() * 100, 1)} %",
          help=f"Registros por encima de {LIMITE_ANUAL} µg/m³, el límite anual de la norma colombiana.")

COLS_TABLA = ["Año", "Estación", "Departamento", "Tipo de Estación", "Promedio", "Percentil 98",
              "No. de datos", "Representatividad Temporal"]
with st.expander("Ver la tabla de datos filtrada"):
    tabla = f[COLS_TABLA].sort_values(["Año", "Departamento"])
    st.dataframe(
        tabla, hide_index=True, width="stretch",
        column_config={
            "Promedio": st.column_config.NumberColumn("PM2.5 anual (µg/m³)", format="%.1f"),
            "Percentil 98": st.column_config.NumberColumn("Picos (percentil 98)", format="%.1f",
                                                          help="El valor que solo el 2 % de los días supera."),
            "No. de datos": "Días con medición",
            "Representatividad Temporal": st.column_config.NumberColumn("Cobertura del año (%)", format="%.0f"),
            "Tipo de Estación": "Tipo",
        },
    )
    st.download_button("Descargar esta tabla (CSV)", tabla.to_csv(index=False).encode("utf-8"),
                       "pm25_filtrado.csv", "text/csv")

# ---------------------------------------------------------------------- 2. visualizaciones
st.header("2. Visualizaciones")
st.caption("Esta sección usa los datos filtrados.")
col_a, col_b = st.columns(2)

with col_a:
    st.pyplot(fig_tendencia(f, "¿Ha bajado el PM2.5 con los años?"))
    st.caption("Las barras grises muestran cuántos registros hay cada año: la red de estaciones creció, "
               "así que parte de la bajada puede venir de que se midieron más lugares. "
               f"Las líneas punteadas son el límite colombiano ({LIMITE_ANUAL}) y la guía de la OMS ({GUIA_OMS}).")

with col_b:
    top = f["Departamento"].value_counts().head(10).index
    por_depto = (f[f["Departamento"].isin(top)].groupby("Departamento")["Promedio"]
                 .agg(["mean", "count"]).sort_values("mean"))
    fig, ax = nueva_figura("PM2.5 medio por departamento (10 con más registros)",
                           xlabel="PM2.5 anual (µg/m³)", tam=(6, 4))
    ax.barh(por_depto.index, por_depto["mean"], color=AZUL_DEPTO)
    ax.bar_label(ax.containers[0], labels=[f"n={int(n)}" for n in por_depto["count"]], padding=3, fontsize=9)
    ax.axvline(LIMITE_ANUAL, color="red", linestyle=":", label=f"Límite anual ({LIMITE_ANUAL})")
    ax.set_xlim(0, max(LIMITE_ANUAL + 2, por_depto["mean"].max() * 1.2))
    ax.legend(fontsize=9, loc="lower right")
    fig.tight_layout()
    st.pyplot(fig)
    st.caption("Cada barra es el PM2.5 medio del departamento y n, cuántos registros lo respaldan. "
               "Con pocos registros el promedio es menos fiable, y un departamento puede parecer más o menos "
               "contaminado según dónde estén sus estaciones.")

col_c, col_d = st.columns(2)

with col_c:
    st.pyplot(fig_rangos(f, "¿Cómo se reparten los registros según el nivel de PM2.5?"))
    st.caption("Cortes: hasta 10, hasta 15, hasta 25 y más de 25 µg/m³ (cada corte incluye su valor límite). "
               f"La guía de la OMS es {GUIA_OMS} y el límite colombiano, {LIMITE_ANUAL}.")

with col_d:
    fig, ax = nueva_figura("PM2.5 anual según tipo de estación", ylabel="PM2.5 anual (µg/m³)", tam=(6, 3.6))
    orden_tipo = [t for t in PALETA_TIPO if t in f["Tipo de Estación"].unique()]
    sns.boxplot(data=f, x="Tipo de Estación", y="Promedio", order=orden_tipo, hue="Tipo de Estación",
                hue_order=orden_tipo, palette=PALETA_TIPO, legend=False, ax=ax)
    ax.axhline(LIMITE_ANUAL, color="red", linestyle=":")
    ax.set_xlabel("")
    ax.set_xticks(range(len(orden_tipo)))
    ax.set_xticklabels([f"{t}\n(n={int((f['Tipo de Estación'] == t).sum())})" for t in orden_tipo])
    fig.tight_layout()
    st.pyplot(fig)
    st.caption("La caja agrupa la mitad central de los registros y la línea interior marca el valor del medio. "
               f"Los puntos sueltos son registros muy por encima del resto. La línea roja es el límite de {LIMITE_ANUAL}.")

col_e, col_f = st.columns(2)

with col_e:
    fig, ax = nueva_figura("Nivel medio del año y picos de contaminación",
                           xlabel="PM2.5 anual (µg/m³)", ylabel="Picos: percentil 98 (µg/m³)", tam=(6, 3.8))
    sns.scatterplot(data=f, x="Promedio", y="Percentil 98", hue="Tipo de Estación", palette=PALETA_TIPO,
                    alpha=0.7, edgecolor="gray", linewidth=0.3, ax=ax)
    ax.legend(fontsize=9, title="Tipo")
    if len(f) > 2:
        r = f["Promedio"].corr(f["Percentil 98"])
        ax.set_title(f"Nivel medio del año y picos (r = {r:.2f})".replace(".", ","), fontsize=11)
    fig.tight_layout()
    st.pyplot(fig)
    st.caption("Cada punto es un registro. La lectura completa de este gráfico está en la sección 4.")

with col_f:
    st.markdown("**Dónde están las estaciones**")
    estaciones = f.dropna(subset=["Latitud", "Longitud"]).groupby(["Estación", "Latitud", "Longitud"])["Promedio"].mean().reset_index()
    estaciones["color"] = clasificar(estaciones["Promedio"]).astype(str).map(PALETA_RANGOS)
    st.map(estaciones, latitude="Latitud", longitude="Longitud", color="color", size=2500, zoom=4)
    leyenda = " · ".join(f"<span style='color:{c}'>●</span> {n}" for n, c in PALETA_RANGOS.items())
    st.markdown(f"<small>{leyenda}</small>", unsafe_allow_html=True)
    sin_coord = f["Estación"].nunique() - estaciones["Estación"].nunique()
    st.caption("Cada punto es una estación y el color es su PM2.5 medio." +
               (f" {sin_coord} estaciones sin coordenadas no aparecen." if sin_coord > 0 else ""))

# ---------------------------------------------------------------------- 3. validación estadística
st.header("3. Validación estadística")
st.caption("Esta sección usa toda la base, sin filtros, para que el resultado no cambie al mover la barra lateral.")
st.subheader("¿Miden distinto las estaciones fijas y las indicativas?")

if pr is None:
    st.warning("No hay suficientes registros de estaciones fijas e indicativas para esta comparación.")
else:
    st.markdown(
        f"Las estaciones fijas promedian **{num(pr['media_fija'], 1)} µg/m³** (n = {num(pr['n_fija'])}) y las "
        f"indicativas **{num(pr['media_indic'], 1)} µg/m³** (n = {num(pr['n_indic'])}): una diferencia de "
        f"**{num(abs(pr['brecha']), 1)} µg/m³**. Con un margen de confianza del 95 %, la diferencia "
        f"(fijas menos indicativas) está entre {num(pr['ic_bajo'], 1)} y {num(pr['ic_alto'], 1)} µg/m³."
    )
    sig = pr["p"] < 0.05
    robustas = [p < 0.05 for p in (pr["p75"], pr["p_est"]) if not np.isnan(p)]
    if sig and robustas and all(robustas):
        st.info(
            f"Es una diferencia que probablemente no es casualidad ({fmt_p(pr['p'])}; por debajo de 0,05 se "
            "considera poco probable que sea azar). Se mantiene al comparar solo estaciones con buena cobertura "
            "del año y al contar cada estación una sola vez, así que no se explica solo por cuánto tiempo midió "
            f"cada tipo de estación (las fijas cubren en promedio {num(pr['rep_fija'], 0)} % del año y las "
            f"indicativas {num(pr['rep_indic'], 0)} %)."
        )
    elif sig and any(robustas):
        mantiene, pierde = [], []
        if not np.isnan(pr["p75"]):
            frase = "al comparar solo registros con buena cobertura del año"
            if pr["p75"] < 0.05:
                mantiene.append(frase + f" (aunque ahí hay apenas {num(pr['n_i75'])} registros de indicativas, "
                                        "así que pesa poco)")
            else:
                pierde.append(frase)
        if not np.isnan(pr["p_est"]):
            frase = "al contar cada estación una sola vez"
            (mantiene if pr["p_est"] < 0.05 else pierde).append(frase)
        st.info(
            f"A primera vista la diferencia probablemente no es casualidad ({fmt_p(pr['p'])}), pero las pruebas de "
            f"robustez no coinciden: se mantiene {' y '.join(mantiene)}, y desaparece {' y '.join(pierde)}. "
            f"Las fijas cubren en promedio {num(pr['rep_fija'], 0)} % del año y las indicativas "
            f"{num(pr['rep_indic'], 0)} %. Con esto no alcanza para decir que el aire sea distinto entre los dos "
            "tipos de estación, ni que todo se deba a **cómo se mide**: la lectura prudente es que la diferencia "
            "es frágil y hay que tomarla con cuidado."
        )
    elif sig:
        st.info(
            f"A primera vista la diferencia probablemente no es casualidad ({fmt_p(pr['p'])}), pero deja de "
            "verse cuando se compara solo con estaciones de buena cobertura o cuando se cuenta cada estación una "
            f"vez. Las fijas cubren en promedio {num(pr['rep_fija'], 0)} % del año y las indicativas "
            f"{num(pr['rep_indic'], 0)} %. Por eso la lectura prudente es que la diferencia viene de **cómo se "
            "mide** y no de que el aire sea distinto."
        )
    else:
        st.info(
            f"La diferencia es pequeña frente a la variación normal entre estaciones ({fmt_p(pr['p'])}; mayor que "
            "0,05). No hay evidencia suficiente para decir que miden distinto."
        )

    with st.expander("Detalle técnico y pruebas de robustez (opcional)"):
        st.markdown(
            f"- **Prueba t de Welch** (no supone varianzas iguales): t = {num(pr['t'], 2)}, {fmt_p(pr['p'])}.\n"
            f"- **Prueba de Mann-Whitney** (no supone forma normal): {fmt_p(pr['p_mw'])}.\n"
            f"- **Solo registros con cobertura de al menos 75 % del año** ({num(pr['n_f75'])} fijas y "
            f"{num(pr['n_i75'])} indicativas): {fmt_p(pr['p75'])}.\n"
            f"- **Una sola cifra por estación** ({num(pr['n_est_f'])} fijas y {num(pr['n_est_i'])} indicativas), "
            f"para no contar varias veces la misma estación: {fmt_p(pr['p_est'])}."
        )
        st.caption("Los registros de una misma estación en distintos años no son independientes entre sí; "
                   "por eso se repite la prueba con una cifra por estación.")

st.subheader("¿Antioquia y Bogotá tienen el mismo nivel de PM2.5?")
st.caption("Se comparan porque son los dos departamentos con más registros.")
if pr is not None and not np.isnan(pr["p_ab"]):
    texto_ab = (
        f"Antioquia promedia **{num(pr['ant_media'], 1)} µg/m³** (n = {num(pr['n_ant'])}) y Bogotá "
        f"**{num(pr['bog_media'], 1)} µg/m³** (n = {num(pr['n_bog'])}). "
    )
    if pr["p_ab"] < 0.05:
        texto_ab += (f"La diferencia probablemente no es casualidad ({fmt_p(pr['p_ab'])}).")
    else:
        texto_ab += (f"La diferencia ({fmt_p(pr['p_ab'])}) cabe dentro de la variación normal: "
                     "las dos grandes zonas urbanas tienen niveles comparables.")
    st.info(texto_ab)
    st.caption("Bogotá es una sola ciudad y Antioquia incluye municipios fuera del Valle de Aburrá, "
               "así que la comparación es entre territorios distintos.")
else:
    st.warning("No hay suficientes registros de Antioquia y Bogotá para esta comparación.")

# ---------------------------------------------------------------------- 4. hallazgos
st.header("4. Hallazgos para quien decide")
st.caption("Cifras de toda la base, sin filtros.")
if baja:
    frase_tendencia = (f"El promedio anual bajó de {num(v_pico, 1)} µg/m³ en {anio_pico} a {num(v_fin, 1)} en "
                       f"{anio_fin}, pero los registros pasaron de {num(n_anual.loc[anio_ini])} en {anio_ini} a "
                       f"{num(n_anual.loc[anio_fin])} en {anio_fin}: la red creció, y parte del descenso puede "
                       "venir de medir lugares nuevos que no siempre son los más contaminados.")
else:
    frase_tendencia = (f"El promedio anual de {anio_fin} ({num(v_fin, 1)} µg/m³) no es más bajo que el de su punto "
                       f"más alto, {anio_pico} ({num(v_pico, 1)} µg/m³), así que los datos no muestran una mejora.")
st.markdown(
    f"""
**¿Qué analicé?** Los resúmenes anuales de PM2.5 de {num(total)} estaciones-año en Colombia entre {anio_ini} y
{anio_fin}, publicados por el IDEAM. Antes de sacar conclusiones quité las copias exactas y unifiqué los nombres
de departamento.

**¿Qué encontré?** La media nacional es de {num(media_total, 1)} µg/m³ y la mediana de {num(mediana_total, 1)}.
El {num(pct_oms, 1)} % de los registros cumple la guía de la OMS ({GUIA_OMS} µg/m³) y el {num(pct_sobre15, 0)} %
supera los {META_15} µg/m³. El {num(pct_excede, 0)} % pasa el límite nacional de {LIMITE_ANUAL} µg/m³.

**¿Qué significa?** Cumplir la norma colombiana no es lo mismo que tener aire sano: el límite colombiano
({LIMITE_ANUAL}) es {num(LIMITE_ANUAL / GUIA_OMS)} veces la guía de la OMS ({GUIA_OMS}). {frase_tendencia} {frase_picos}

**¿Qué recomendaría?** Primero, comparar solo estaciones con al menos 75 % de cobertura antes de rankear
ciudades. Segundo, ampliar el monitoreo en la Orinoquía y la Amazonía: en el análisis previo (Tarea 3) casi no
había estaciones allí, como se ve en el mapa. Tercero, revisar la columna de valores máximos, que en ese análisis
mostró un valor de 5.006 µg/m³, imposible para un promedio de 24 horas. Y cuarto, seguir una muestra fija de
estaciones con serie continua para saber cuánto del descenso es real.
"""
)

r_picos = pm["Promedio"].corr(pm["Percentil 98"])
st.markdown(
    "**Nivel medio y picos.** Las estaciones que en promedio tienen más contaminación suelen tener también "
    "los peores días. No es una regla exacta: algunas estaciones, sobre todo las indicativas, se salen de la "
    "línea, así que mirar solo el promedio puede esconder días muy malos. Tampoco sabemos que uno provoque al "
    "otro: los dos números salen de las mismas mediciones diarias, y por eso se mueven juntos. El promedio sirve "
    "para decidir dónde mirar primero; los días críticos hay que revisarlos aparte."
)
st.caption(f"Medido sobre {num(total)} registros. Correlación de Pearson entre el promedio anual y el percentil 98: "
           f"{num(r_picos, 2)}.")

g1, g2 = st.columns(2)
with g1:
    st.pyplot(fig_tendencia(pm, "PM2.5 promedio por año, todas las estaciones"))
with g2:
    st.pyplot(fig_rangos(pm, "Qué tan limpio es el aire en cada registro"))
st.caption("Izquierda: la línea muestra el promedio de cada año y las barras grises, cuántos registros hubo. "
           f"Derecha: el reparto de los registros por nivel. Estar en el nivel verde (hasta 10) no es cumplir la "
           f"guía de la OMS ({GUIA_OMS}): esa meta, más exigente, la cumple el {num(pct_oms, 1)} % de los registros.")

st.divider()
st.caption("Tarea 4, Programación para el análisis de datos (203008069), UNAD. "
           "Oscar Leonardo Palomino Camelo. Datos: IDEAM, Calidad del aire en Colombia (promedio anual).")
