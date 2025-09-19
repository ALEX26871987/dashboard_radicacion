import streamlit as st
import pandas as pd
import mysql.connector
import plotly.express as px
from PIL import Image
import os
import io
from streamlit_autorefresh import st_autorefresh

# -------------------------------
# AUTORELOAD PARA MANTENER LA APP ACTIVA
# -------------------------------
# Refresca cada 5 minutos (300000 ms)
st_autorefresh(interval=300000, key="frec_auto")

# -------------------------------
# CONFIGURACIÓN GENERAL
# -------------------------------
st.set_page_config(page_title="Dashboard Radicación", layout="wide")

# --- MOSTRAR LOGOS EN LA PARTE SUPERIOR ---
logo_path_inc = os.path.join("logos", "inc.png")
logo_path_vco = os.path.join("logos", "vco.png")

if os.path.exists(logo_path_inc) and os.path.exists(logo_path_vco):
    logo_inc = Image.open(logo_path_inc)
    logo_vco = Image.open(logo_path_vco)
    col1_logo, col2_logo, _ = st.columns([1, 1, 6])
    with col1_logo:
        st.image(logo_inc, width=120)
    with col2_logo:
        st.image(logo_vco, width=120)

# --- Estilos personalizados (tema claro) ---
st.markdown(
    """
    <style>
    .stApp { background-color: #f9f9f9; }
    section[data-testid="stSidebar"] { background-color: #ffffff; }
    h1, h2, h3 { color: #2c3e50; }
    div.stButton > button {
        background-color: #3498db;
        color: white;
        border-radius: 8px;
        height: 3em;
        width: 100%;
        font-weight: bold;
    }
    div.stButton > button:hover {
        background-color: #2980b9;
        color: #eaeaea;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# -------------------------------
# CONEXIÓN A BASE DE DATOS
# -------------------------------
def cargar_datos():
    try:
        conexion = mysql.connector.connect(
            host="172.16.2.74",
            user="andresok",
            password="Savcoinc1.",
            database="pacientes"
        )

        cursor = conexion.cursor()
        cursor.execute("SHOW TABLES LIKE 'tb_control_radicacion';")
        resultado = cursor.fetchone()
        if not resultado:
            st.warning("La tabla 'tb_control_radicacion' no existe en la base de datos.")
            return pd.DataFrame()

        query = """
            SELECT idcontrolradicacion, mesFact, aseguradora, cuenta, fechacreacion,
                   cantidadfacturas, valorfacturas, fecharadicacion,
                   responsable, Estado, CONTRATO, observaciones
            FROM tb_control_radicacion
        """
        df = pd.read_sql(query, conexion)
        return df

    except mysql.connector.Error as e:
        st.error(f"Error de conexión o consulta: {e}")
        return pd.DataFrame()

    finally:
        if 'conexion' in locals() and conexion.is_connected():
            conexion.close()

# -------------------------------
# CARGA DE DATOS
# -------------------------------
df = cargar_datos()

if df.empty:
    st.stop()

# -------------------------------
# BARRA LATERAL - FILTROS
# -------------------------------
st.sidebar.title("Filtros")

meses = st.sidebar.multiselect("Mes Facturación", options=sorted(df["mesFact"].unique()))
estados = st.sidebar.multiselect("Estado", options=df["Estado"].unique())
contratos = st.sidebar.multiselect("Contrato", options=df["CONTRATO"].unique())
responsables = st.sidebar.multiselect("Responsable", options=df["responsable"].unique())

aplicar = st.sidebar.button("Aplicar filtros")

# -------------------------------
# FILTRADO DE DATOS
# -------------------------------
if aplicar:
    df_filtrado = df.copy()
    if meses:
        df_filtrado = df_filtrado[df_filtrado["mesFact"].isin(meses)]
    if estados:
        df_filtrado = df_filtrado[df_filtrado["Estado"].isin(estados)]
    if contratos:
        df_filtrado = df_filtrado[df_filtrado["CONTRATO"].isin(contratos)]
    if responsables:
        df_filtrado = df_filtrado[df_filtrado["responsable"].isin(responsables)]
    st.success("Filtros aplicados")
else:
    df_filtrado = df.copy()
    st.info("Muestra todos los datos (aplica filtros para refinar)")

# -------------------------------
# RESUMEN DE RADICACIÓN
# -------------------------------
total_radicado = df_filtrado[df_filtrado["fecharadicacion"].notna()]["valorfacturas"].sum()
total_pendiente = df_filtrado[df_filtrado["fecharadicacion"].isna()]["valorfacturas"].sum()

col_radicado, col_pendiente = st.columns(2)
with col_radicado:
    st.metric("Total Radicado", f"${total_radicado:,.0f}")
with col_pendiente:
    st.metric("Total Pendiente", f"${total_pendiente:,.0f}")

# -------------------------------
# GRÁFICOS
# -------------------------------
st.title("Dashboard de Radicación")

col1, col2 = st.columns(2)

# Gráfico de barras por Estado
with col1:
    df_estado = df_filtrado.groupby("Estado")["cantidadfacturas"].sum().reset_index()
    fig_estado = px.bar(
        df_estado,
        x="Estado",
        y="cantidadfacturas",
        title="Cantidad de Facturas por Estado",
        color="Estado",
        hover_data={"cantidadfacturas": True}
    )
    fig_estado.update_traces(
        text=df_estado["cantidadfacturas"],
        textposition='inside',
        marker_line_color='black',
        marker_line_width=1.5,
        opacity=0.8
    )
    fig_estado.update_layout(
        yaxis_title="Cantidad de Facturas",
        xaxis_title="Estado",
        uniformtext_minsize=8,
        uniformtext_mode='hide',
        plot_bgcolor='rgba(0,0,0,0)',
        bargap=0.2
    )
    st.plotly_chart(fig_estado, use_container_width=True)

# Gráfico Radicado vs Pendiente por Mes
with col2:
    df_filtrado = df_filtrado.copy()
    df_filtrado.loc[:, "Estado_Radicacion"] = df_filtrado["fecharadicacion"].apply(
        lambda x: "Radicado" if pd.notna(x) else "Pendiente"
    )

    df_mes = df_filtrado.groupby(["mesFact", "Estado_Radicacion"])["valorfacturas"].sum().reset_index()
    df_total_mes = df_mes.groupby("mesFact")["valorfacturas"].sum().reset_index().rename(columns={"valorfacturas": "total_mes"})
    df_mes = df_mes.merge(df_total_mes, on="mesFact")
    df_mes["porcentaje"] = df_mes["valorfacturas"] / df_mes["total_mes"] * 100

    fig_mes = px.bar(
        df_mes,
        x="mesFact",
        y="valorfacturas",
        color="Estado_Radicacion",
        barmode="group",
        text=df_mes["porcentaje"].apply(lambda x: f"{x:.1f}%"),
        title="Distribución de Valor Radicado y Pendiente por Mes",
        color_discrete_map={"Radicado": "#2ecc71", "Pendiente": "#e74c3c"},
        hover_data={"valorfacturas": ':.0f', "porcentaje": ':.1f'}
    )

    fig_mes.update_traces(
        textposition='inside',
        marker_line_color='black',
        marker_line_width=1.5,
        opacity=0.8
    )
    fig_mes.update_layout(
        yaxis_title="Valor Facturas",
        xaxis_title="Mes",
        legend_title="Estado",
        uniformtext_minsize=8,
        uniformtext_mode='hide',
        plot_bgcolor='rgba(0,0,0,0)',
        bargap=0.2
    )
    fig_mes.update_yaxes(tickprefix="$", separatethousands=True)
    st.plotly_chart(fig_mes, use_container_width=True)

# -------------------------------
# FILTRO ADICIONAL POR CUENTA (TEXT INPUT)
# -------------------------------
st.subheader("Buscar por Cuenta")
cuenta_buscar = st.text_input("Digite la cuenta:")

df_filtrado_cuenta = df_filtrado.copy()
if cuenta_buscar:
    df_filtrado_cuenta = df_filtrado_cuenta[df_filtrado_cuenta["cuenta"].str.contains(cuenta_buscar, case=False, na=False)]

# -------------------------------
# DATOS FILTRADOS
# -------------------------------
st.subheader("Datos filtrados")
columnas_mostrar = [
    "idcontrolradicacion", "mesFact", "aseguradora", "cuenta", "fechacreacion",
    "cantidadfacturas", "valorfacturas", "fecharadicacion",
    "responsable", "Estado", "CONTRATO", "observaciones"
]
st.dataframe(df_filtrado_cuenta[columnas_mostrar], use_container_width=True)

# -------------------------------
# BOTÓN DESCARGA EXCEL
# -------------------------------
output = io.BytesIO()
with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
    df_filtrado_cuenta.to_excel(writer, index=False, sheet_name='Datos Filtrados')
processed_data = output.getvalue()

st.download_button(
    label="Descargar Excel",
    data=processed_data,
    file_name="radicacion_filtrada.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
