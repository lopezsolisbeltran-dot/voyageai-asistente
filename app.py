import re
import os
import streamlit as st
from google import genai
from google.genai import types
from groq import Groq

# 1. Configuración de la página
st.set_page_config(
    page_title="VoyageAI | Asistente Turístico Inteligente",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 2. Estilos CSS personalizados (Blanco y tonos azules, sin emojis)
st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    .hero-box {
        background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%);
        padding: 2rem 2.5rem;
        border-radius: 14px;
        color: #FFFFFF;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 20px rgba(30, 58, 138, 0.15);
    }
    .hero-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.18);
        color: #EFF6FF;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        margin-bottom: 0.75rem;
        border: 1px solid rgba(255, 255, 255, 0.3);
    }
    .hero-title {
        font-size: 2rem;
        font-weight: 700;
        margin: 0 0 0.4rem 0;
        color: #FFFFFF;
    }
    .hero-subtitle {
        font-size: 1rem;
        color: #DBEAFE;
        margin: 0;
    }
    .metric-card {
        background: #F8FAFC;
        border: 1px solid #BFDBFE;
        border-left: 4px solid #1D4ED8;
        border-radius: 10px;
        padding: 1rem 1.2rem;
        text-align: left;
    }
    .metric-label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #475569;
        font-weight: 600;
        margin-bottom: 0.25rem;
    }
    .metric-value {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0F172A;
    }
    .trust-note {
        font-size: 0.82rem;
        color: #475569;
        background: #EFF6FF;
        border: 1px solid #BFDBFE;
        border-radius: 8px;
        padding: 0.75rem 1rem;
        margin-top: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# 3. Estado de la sesión
if "usuario_email" not in st.session_state:
    st.session_state.usuario_email = None
if "plan_generado" not in st.session_state:
    st.session_state.plan_generado = None
if "resumen_viaje" not in st.session_state:
    st.session_state.resumen_viaje = None
if "mensajes" not in st.session_state:
    st.session_state.mensajes = []

# 4. Validación de correo electrónico
def es_correo_valido(correo):
    patron = r"^[\w\.-]+@[\w\.-]+\.\w{2,}$"
    return re.match(patron, correo.strip()) is not None

# 5. Pantalla de acceso (requiere correo antes de iniciar)
if not st.session_state.usuario_email:
    st.markdown("""
    <div class="hero-box">
        <div class="hero-badge">SISTEMA MULTI-IA</div>
        <div class="hero-title">VoyageAI — Asistente Turístico Inteligente</div>
        <div class="hero-subtitle">Planifica itinerarios personalizados y presupuestos estimados en segundos.</div>
    </div>
    """, unsafe_allow_html=True)

    col_izq, col_centro, col_der = st.columns([1, 2, 1])
    with col_centro:
        with st.container(border=True):
            st.markdown("### Acceso al planificador")
            st.write("Ingresa tu correo electrónico para comenzar a crear tus itinerarios personalizados.")
            with st.form("form_acceso"):
                correo_input = st.text_input("Correo electrónico", placeholder="nombre@ejemplo.com")
                ingresar_btn = st.form_submit_button("Iniciar sesión", type="primary", use_container_width=True)

                if ingresar_btn:
                    if es_correo_valido(correo_input):
                        st.session_state.usuario_email = correo_input.strip()
                        st.rerun()
                    else:
                        st.error("Por favor, ingresa un correo electrónico válido.")
    st.stop()

# 6. Conexión con las APIs (Google Gemini y Groq)
gemini_key = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY"))
groq_key = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY"))

gemini_client = genai.Client(api_key=gemini_key) if gemini_key else None
groq_client = Groq(api_key=groq_key) if groq_key else None

if not gemini_client and not groq_client:
    st.error("Error: No se encontraron claves de API en `.streamlit/secrets.toml`.")
    st.stop()

# 7. Instrucciones del sistema
SYSTEM_INSTRUCTION = """
Eres VoyageAI, un Asistente Turístico Inteligente profesional y confiable.
Tu objetivo es recomendar destinos, crear itinerarios organizados día por día, proponer actividades
y calcular presupuestos aproximados.

REGLAS IMPORTANTES:
1. Responde siempre en español con un tono profesional, claro y conciso.
2. No utilices emojis en tus respuestas.
3. Usa Markdown limpio (títulos, listas y una tabla clara para el presupuesto).
4. Siempre que muestres precios o presupuestos, indica explícitamente que son
   "estimaciones aproximadas" sujetas a temporada y disponibilidad.
5. Si el usuario no indica un destino, sugiere 3 opciones ideales según su perfil antes de armar el itinerario.
"""

# 8. Funciones de streaming por proveedor
def obtener_modelo_groq():
    if "groq_model_id" in st.session_state:
        return st.session_state.groq_model_id
    try:
        modelos = groq_client.models.list().data
        excluidos = ("whisper", "guard", "tts", "playai", "embed")
        validos = [
            m.id for m in modelos
            if not any(x in m.id.lower() for x in excluidos)
        ]
        for prefijo in ("llama", "qwen", "gpt", "gemma"):
            for m_id in validos:
                if prefijo in m_id.lower():
                    st.session_state.groq_model_id = m_id
                    return m_id
        if validos:
            st.session_state.groq_model_id = validos[0]
            return validos[0]
    except Exception:
        pass
    return "llama-3.1-8b-instant"

def stream_groq(prompt_usuario):
    modelo_activo = obtener_modelo_groq()
    stream = groq_client.chat.completions.create(
        model=modelo_activo,
        messages=[
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": prompt_usuario}
        ],
        temperature=0.7,
        stream=True
    )
    for chunk in stream:
        contenido = chunk.choices[0].delta.content
        if contenido:
            yield contenido

def stream_gemini(prompt_usuario):
    response_stream = gemini_client.models.generate_content_stream(
        model="gemini-3.8-flash",
        contents=prompt_usuario,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.7,
        )
    )
    for chunk in response_stream:
        if chunk.text:
            yield chunk.text

def generar_respuesta_stream(prompt_usuario, motor_elegido):
    if motor_elegido == "Google Gemini 3.8 Flash":
        orden = [("gemini", gemini_client), ("groq", groq_client)]
    else:
        orden = [("groq", groq_client), ("gemini", gemini_client)]

    for nombre, cliente in orden:
        if not cliente:
            continue
        try:
            if nombre == "groq":
                yield from stream_groq(prompt_usuario)
            else:
                yield from stream_gemini(prompt_usuario)
            return
        except Exception:
            continue

    yield "Los servicios de IA están experimentando alta demanda en este momento. Intenta de nuevo en unos segundos."

# 9. Encabezado principal
st.markdown("""
<div class="hero-box">
    <div class="hero-badge">ARQUITECTURA MULTI-IA: GOOGLE GEMINI + GROQ</div>
    <div class="hero-title">VoyageAI — Asistente Turístico Inteligente</div>
    <div class="hero-subtitle">Diseña itinerarios personalizados, descubre actividades locales y calcula presupuestos estimados en segundos.</div>
</div>
""", unsafe_allow_html=True)

# 10. Barra lateral
with st.sidebar:
    st.caption(f"Sesión activa: {st.session_state.usuario_email}")
    if st.button("Cerrar sesión", use_container_width=True):
        st.session_state.usuario_email = None
        st.session_state.plan_generado = None
        st.session_state.resumen_viaje = None
        st.session_state.mensajes = []
        st.rerun()

    st.markdown("---")
    st.markdown("### Motor de Inteligencia Artificial")
    motor_ia = st.selectbox(
        "Selecciona el motor",
        [
            "Automático (Más rápido)",
            "Groq (Ultra rápido)",
            "Google Gemini 3.8 Flash"
        ]
    )

    st.markdown("### Configura tu viaje")
    destino = st.text_input(
        "Destino",
        placeholder="Ej. Tokio, Oaxaca, París... (vacío = recomendaciones)"
    )
    dias = st.slider("Duración (días)", min_value=1, max_value=14, value=4)
    estilo = st.selectbox(
        "Estilo de viaje",
        ["Relajado", "Aventura", "Cultural e histórico", "Gastronómico", "Económico / Mochilero", "Familiar"]
    )
    presupuesto = st.text_input(
        "Presupuesto estimado",
        placeholder="Ej. $15,000 MXN o $1,200 USD"
    )
    instrucciones_extra = st.text_area(
        "Intereses o requisitos especiales",
        placeholder="Ej. Comida local, parques, transporte público, museos..."
    )

    col_btn1, col_btn2 = st.columns([2, 1])
    with col_btn1:
        generar_btn = st.button("Generar plan", type="primary", use_container_width=True)
    with col_btn2:
        limpiar_btn = st.button("Limpiar", use_container_width=True)

    if limpiar_btn:
        st.session_state.plan_generado = None
        st.session_state.resumen_viaje = None
        st.session_state.mensajes = []
        st.rerun()

    st.markdown("---")
    st.caption("Conexión segura Multi-IA. Los presupuestos son únicamente estimaciones orientativas.")

# 11. Pestañas principales
tab_plan, tab_chat = st.tabs(["Plan de Viaje y Presupuesto", "Asistente Interactivo"])

with tab_plan:
    if generar_btn:
        destino_mostrar = destino.strip() if destino.strip() else "Recomendación IA"
        presupuesto_mostrar = presupuesto.strip() if presupuesto.strip() else "Flexible"

        st.session_state.resumen_viaje = {
            "destino": destino_mostrar,
            "dias": f"{dias} días",
            "estilo": estilo,
            "presupuesto": presupuesto_mostrar
        }

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Destino</div><div class="metric-value">{destino_mostrar}</div></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Duración</div><div class="metric-value">{dias} días</div></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Estilo</div><div class="metric-value">{estilo}</div></div>', unsafe_allow_html=True)
        with c4:
            st.markdown(f'<div class="metric-card"><div class="metric-label">Presupuesto</div><div class="metric-value">{presupuesto_mostrar}</div></div>', unsafe_allow_html=True)

        st.markdown("")

        destino_texto = destino.strip() if destino.strip() else "Sin destino definido (recomiéndame 3 opciones primero)"
        prompt = f"""
        Crea un plan de viaje claro, práctico y bien estructurado con estos datos:
        - Destino: {destino_texto}
        - Duración: {dias} días
        - Estilo de viaje: {estilo}
        - Presupuesto objetivo: {presupuesto_mostrar}
        - Intereses adicionales: {instrucciones_extra if instrucciones_extra.strip() else 'Ninguno'}

        Incluye estas 4 secciones de forma directa y fácil de leer (sin emojis):
        1. Resumen del destino (o 3 recomendaciones si no se especificó destino).
        2. Itinerario día por día (Mañana, Tarde y Noche con actividades concretas).
        3. Presupuesto aproximado en tabla (Hospedaje, Comida, Transporte y Actividades), aclarando que son estimaciones aproximadas.
        4. Consejos clave y qué empacar.
        """

        with st.container(border=True):
            st.session_state.plan_generado = st.write_stream(generar_respuesta_stream(prompt, motor_ia))

    elif st.session_state.plan_generado:
        if st.session_state.resumen_viaje:
            r = st.session_state.resumen_viaje
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.markdown(f'<div class="metric-card"><div class="metric-label">Destino</div><div class="metric-value">{r["destino"]}</div></div>', unsafe_allow_html=True)
            with c2:
                st.markdown(f'<div class="metric-card"><div class="metric-label">Duración</div><div class="metric-value">{r["dias"]}</div></div>', unsafe_allow_html=True)
            with c3:
                st.markdown(f'<div class="metric-card"><div class="metric-label">Estilo</div><div class="metric-value">{r["estilo"]}</div></div>', unsafe_allow_html=True)
            with c4:
                st.markdown(f'<div class="metric-card"><div class="metric-label">Presupuesto</div><div class="metric-value">{r["presupuesto"]}</div></div>', unsafe_allow_html=True)
            st.markdown("")

        with st.container(border=True):
            st.markdown(st.session_state.plan_generado)

    else:
        with st.container(border=True):
            st.markdown("#### Bienvenido a VoyageAI")
            st.write("Configura tu destino, duración, estilo de viaje y presupuesto en el panel izquierdo, luego haz clic en **Generar plan** para ver tu itinerario en tiempo real.")
            st.markdown("**¿No sabes a dónde ir?** Deja el campo de destino vacío y te recomendaremos 3 opciones ideales.")

    if st.session_state.plan_generado:
        st.download_button(
            label="Descargar itinerario (.txt)",
            data=st.session_state.plan_generado,
            file_name="itinerario_voyageai.txt",
            mime="text/plain"
        )

    st.markdown('<div class="trust-note"><strong>Aviso:</strong> Los costos, horarios y recomendaciones generados por inteligencia artificial son estimaciones aproximadas. Verifica siempre disponibilidad y tarifas oficiales antes de reservar.</div>', unsafe_allow_html=True)

with tab_chat:
    st.markdown("#### Ajusta tu itinerario o resuelve dudas")
    st.caption("El asistente recuerda el plan que acabas de generar para darte respuestas personalizadas.")

    for msg in st.session_state.mensajes:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if pregunta := st.chat_input("Ej. ¿Qué restaurantes económicos recomiendas para el día 2?"):
        st.session_state.mensajes.append({"role": "user", "content": pregunta})
        with st.chat_message("user"):
            st.markdown(pregunta)

        contexto = (
            f"Plan actual del usuario:\n{st.session_state.plan_generado}\n\nPregunta del usuario: {pregunta}"
            if st.session_state.plan_generado
            else pregunta
        )

        with st.chat_message("assistant"):
            respuesta = st.write_stream(generar_respuesta_stream(contexto, motor_ia))

        st.session_state.mensajes.append({"role": "assistant", "content": respuesta})