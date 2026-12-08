import streamlit as st
import json
import os
import time
import random
import urllib.parse
from datetime import datetime
from google import genai
from google.genai import types

# ==============================================================================
# 1. CONFIGURACIÓN DE PÁGINA
# ==============================================================================
st.set_page_config(
    page_title="ProjectForge Studio v4.1",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

    # Estilos CSS personalizados para ocultar marcas de herramienta y pulir tarjetas
st.markdown("""
<style>
    /* Ocultar barra superior de Streamlit, botón Deploy y pie de página */
    #MainMenu {visibility: hidden;}
    header {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display: none;}

    /* Mejorar bordes y sombras de tarjetas y métricas */
    div[data-testid="stMetric"] {
        background-color: #131A2A;
        border: 1px solid #232D42;
        padding: 15px;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
    }

    /* Botones más modernos y redondeados */
    .stButton > button, .stLinkButton > a {
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: all 0.2s ease-in-out;
    }
    .stButton > button:hover, .stLinkButton > a:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 15px rgba(124, 58, 237, 0.35);
    }

    /* Reducir espacio muerto superior */
    .block-container {
        padding-top: 2rem;
    }
</style>
""", unsafe_allow_html=True)


# PEGÁ TU CLAVE DE GOOGLE AI STUDIO ADENTRO DE LAS COMILLAS DE ABAJO:
API_KEY = st.secrets.get("GEMINI_API_KEY", "")
# Muro de acceso privado (solo vos y tus amigos con la clave)
if "acceso_autorizado" not in st.session_state:
    st.session_state.acceso_autorizado = False

if not st.session_state.acceso_autorizado:
    st.title("🔒 Acceso Privado — ProjectForge")
    clave_ingresada = st.text_input("Ingresá la contraseña de invitación:", type="password")
    if st.button("Entrar", type="primary"):
        if clave_ingresada == st.secrets.get("APP_PASSWORD", "1234"):
            st.session_state.acceso_autorizado = True
            st.rerun()
        else:
            st.error("❌ Contraseña incorrecta.")
    st.stop()


ARCHIVO_HISTORIAL = "historial_proyectos_v4.json"
ARCHIVO_PERFIL = "perfil_usuario.json"

# ==============================================================================
# 2. FUNCIONES DE PERSISTENCIA (BASE DE DATOS LOCAL EN JSON)
# ==============================================================================
def cargar_json(ruta, defecto):
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return defecto
    return defecto

def guardar_json(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)

def guardar_proyecto(proyecto_dict):
    historial = cargar_json(ARCHIVO_HISTORIAL, [])
    historial = [p for p in historial if p.get("id") != proyecto_dict.get("id")]
    historial.insert(0, proyecto_dict)
    guardar_json(ARCHIVO_HISTORIAL, historial)

def sumar_xp(cantidad):
    perfil = cargar_json(ARCHIVO_PERFIL, {"xp": 0, "proyectos_creados": 0})
    perfil["xp"] = perfil.get("xp", 0) + cantidad
    guardar_json(ARCHIVO_PERFIL, perfil)

def registrar_creacion():
    perfil = cargar_json(ARCHIVO_PERFIL, {"xp": 0, "proyectos_creados": 0})
    perfil["proyectos_creados"] = perfil.get("proyectos_creados", 0) + 1
    perfil["xp"] = perfil.get("xp", 0) + 50
    guardar_json(ARCHIVO_PERFIL, perfil)

# ==============================================================================
# 3. INICIALIZACIÓN DE ESTADO DE SESIÓN
# ==============================================================================
if "proyecto_activo" not in st.session_state:
    st.session_state.proyecto_activo = None
if "preset_aleatorio" not in st.session_state:
    st.session_state.preset_aleatorio = {}
if "semilla_imagen" not in st.session_state:
    st.session_state.semilla_imagen = random.randint(1, 99999)
if "chat_mentor" not in st.session_state:
    st.session_state.chat_mentor = []

# ==============================================================================
# 4. BARRA LATERAL: GAMIFICACIÓN, HISTORIAL Y POMODORO
# ==============================================================================
with st.sidebar:
    perfil = cargar_json(ARCHIVO_PERFIL, {"xp": 0, "proyectos_creados": 0})
    xp_actual = perfil.get("xp", 0)
    nivel_usuario = (xp_actual // 200) + 1
    progreso_nivel = (xp_actual % 200) / 200

    st.markdown(f"### 🏆 Nivel {nivel_usuario} — Creador")
    st.progress(progreso_nivel)
    c_xp1, c_xp2 = st.columns(2)
    c_xp1.metric("⚡ XP Total", f"{xp_actual}")
    c_xp2.metric("📦 Creados", f"{perfil.get('proyectos_creados', 0)}")

    st.markdown("---")

    if st.button("➕ Crear Nuevo Proyecto", type="primary", use_container_width=True):
        st.session_state.proyecto_activo = None
        st.session_state.chat_mentor = []
        st.rerun()

    st.header("🗂️ Historial de Ideas")
    historial = cargar_json(ARCHIVO_HISTORIAL, [])

    if historial:
        for idx, item in enumerate(historial):
            titulo_btn = item.get("titulo", f"Proyecto #{idx+1}")
            if len(titulo_btn) > 28:
                titulo_btn = titulo_btn[:28] + "..."
            
            es_activo = (
                st.session_state.proyecto_activo is not None
                and st.session_state.proyecto_activo.get("id") == item.get("id")
            )
            icono = "🟢" if es_activo else "📌"
            
            if st.button(f"{icono} {titulo_btn}", key=f"btn_hist_{item.get('id', idx)}", use_container_width=True):
                st.session_state.proyecto_activo = item
                st.session_state.chat_mentor = []
                st.rerun()

        st.write("")
        if st.button("🗑️ Limpiar todo el historial", use_container_width=True):
            if os.path.exists(ARCHIVO_HISTORIAL):
                os.remove(ARCHIVO_HISTORIAL)
            st.session_state.proyecto_activo = None
            st.rerun()
    else:
        st.info("Aún no hay proyectos guardados. ¡Creá el primero!")

    st.markdown("---")

    st.header("⏱️ Modo Enfoque (Pomodoro)")
    mins_pomodoro = st.slider("Duración (minutos):", 5, 60, 25, step=5)
    if st.button("▶️ Arrancar Temporizador", use_container_width=True):
        barra = st.progress(0)
        reloj = st.empty()
        total_seg = mins_pomodoro * 60
        for s in range(total_seg, -1, -1):
            m, sec = divmod(s, 60)
            reloj.markdown(f"## ⏳ {m:02d}:{sec:02d}")
            barra.progress((total_seg - s) / total_seg)
            time.sleep(1)
        sumar_xp(100)
        st.balloons()
        st.success("¡Sesión completada! Ganaste +100 XP.")

# ==============================================================================
# 5. ENCABEZADO PRINCIPAL Y BOTÓN SORPRENDEME
# ==============================================================================
col_head1, col_head2 = st.columns([4, 1])
with col_head1:
    st.title("🚀 ProjectForge Studio v4.1")
    st.caption("Plataforma inteligente de ideación, prototipado visual, tutoriales y ejecución paso a paso.")

with col_head2:
    st.write("")
    if st.button("🎲 Sorprendeme", use_container_width=True, help="Carga un perfil aleatorio para inspirarte"):
        presets = [
            {
                "contexto": "Estoy en mi pieza sin hacer nada y quiero crear un juego controlado con gestos de mi cara usando la webcam.",
                "habilidades": "Python básico, sé instalar librerías en VS Code",
                "desventajas": "Presupuesto $0, solo tengo mi PC y cámara web"
            },
            {
                "contexto": "Quiero armar una app web útil que me ayude a organizar mis tareas diarias con recompensas tipo videojuego.",
                "habilidades": "Python inicial, lógica básica, creatividad",
                "desventajas": "Solo tengo 1 hora libre por día y cero presupuesto"
            },
            {
                "contexto": "Quiero hacer una herramienta con Inteligencia Artificial que resuma textos largos o genere ideas de videos.",
                "habilidades": "Python básico, curiosidad por la IA",
                "desventajas": "No quiero pagar servidores ni gastar plata"
            },
            {
                "contexto": "Quiero crear un generador de música o efectos visuales interactivos que reaccionen al micrófono.",
                "habilidades": "Python nivel principiante, me gusta la música",
                "desventajas": "Presupuesto cero, computadora normal"
            }
        ]
        st.session_state.preset_aleatorio = random.choice(presets)
        st.session_state.proyecto_activo = None
        st.rerun()

# ==============================================================================
# 6. FORMULARIO DE CREACIÓN DE PROYECTOS
# ==============================================================================
if st.session_state.proyecto_activo is None:
    st.markdown("### ⚙️ Configurá tu próximo proyecto")
    
    with st.form("form_creador_proyectos", clear_on_submit=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            nivel = st.selectbox(
                "📊 Nivel de complejidad",
                ["Básico (para terminar hoy)", "Intermedio (1 a 2 semanas)", "Grande (proyecto completo)", "A gran escala (startup / plataforma)"]
            )
            area = st.selectbox(
                "🧭 Área o categoría",
                ["Software / Apps Web", "Videojuegos / Entretenimiento", "Inteligencia Artificial", "Productividad / Utilidad", "Automatización / Bots", "Arte Digital / Música"]
            )
        with c2:
            enfoque = st.radio(
                "💡 Tipo de proyecto",
                ["Proyectos ya creados / probados (con tutoriales)", "Ideas originales / nunca antes pensadas"]
            )
            objetivo = st.selectbox(
                "🎯 Objetivo principal",
                ["Salir del sedentarismo / Entretenerme", "Aprender a programar mejor", "Armar portfolio profesional", "Resolver un problema cotidiano"]
            )
        with c3:
            tiempo_diario = st.select_slider(
                "⏳ Tiempo disponible por día",
                options=["30 min", "1 hora", "2 horas", "4 horas", "Todo el día"],
                value="1 hora"
            )
            creatividad = st.slider("🔥 Nivel de locura / originalidad", 1, 10, 7)

        st.markdown("**🛠️ Equipamiento que tenés disponible:**")
        e1, e2, e3, e4 = st.columns(4)
        pc = e1.checkbox("Computadora / Notebook", value=True)
        celu = e2.checkbox("Teléfono Celular", value=True)
        cam = e3.checkbox("Webcam / Micrófono", value=False)
        ard = e4.checkbox("Arduino / Componentes", value=False)

        preset = st.session_state.preset_aleatorio
        contexto = st.text_area(
            "🌍 Contexto, gustos e ideas previas",
            value=preset.get("contexto", ""),
            placeholder="Contá qué tenés ganas de hacer, qué temas te gustan o cómo querés sentirte..."
        )

        col_h, col_d = st.columns(2)
        with col_h:
            habilidades = st.text_input(
                "💪 Tus habilidades actuales",
                value=preset.get("habilidades", ""),
                placeholder="Ej: Sé un poco de Python, manejo VS Code, me gusta diseñar..."
            )
        with col_d:            desventajas = st.text_input(
                "⚠️ Tus desventajas o limitaciones",
                value=preset.get("desventajas", ""),
                placeholder="Ej: Presupuesto $0, poco tiempo, no quiero salir de casa..."
            )

        mentor = st.selectbox(
            "🎭 Estilo del Mentor IA",
            ["Mentor práctico y motivador", "Ingeniero de software directo al grano", "Diseñador de productos creativo", "Profesor paciente paso a paso"]
        )

        boton_enviar = st.form_submit_button("✨ Diseñar Proyecto Completo con IA", type="primary", use_container_width=True)

    # Ejecución al apretar el botón (sin st.rerun() para que se vea al instante)
    if boton_enviar:
        if not API_KEY or API_KEY == "TU_API_KEY_AQUI":
            st.error("⚠️ Te falta pegar tu API Key de Google AI Studio en la línea 21 de `app.py`.")
        else:
            equipos = [nombre for nombre, activo in [("PC", pc), ("Celular", celu), ("Webcam/Mic", cam), ("Arduino", ard)] if activo]
            es_existente = "ya creados" in enfoque.lower()

            prompt_sistema = f"""
            Actuá como un {mentor}.
            Diseñá UN proyecto ultra-detallado y 100% realizable adaptado exactamente a estos parámetros:
            - Nivel: {nivel} | Área: {area} | Tipo: {enfoque}
            - Objetivo: {objetivo} | Tiempo diario: {tiempo_diario} | Nivel de originalidad (1-10): {creatividad}
            - Equipo disponible: {', '.join(equipos) if equipos else 'Solo PC'}
            - Contexto del usuario: {contexto or 'Ganar productividad y salir del aburrimiento en casa'}
            - Habilidades: {habilidades or 'Python básico'}
            - Restricciones obligatorias: {desventajas or 'Presupuesto $0'}

            Devolvé ÚNICAMENTE un objeto JSON válido con esta estructura exacta:
            {{
                "titulo": "Nombre atractivo y claro del proyecto",
                "eslogan": "Subtítulo corto de una línea que explique su valor",
                "es_existente": {str(es_existente).lower()},
                "prompt_imagen_ingles": "Clean modern UI mockup or hardware prototype visualization of this exact project, studio lighting, sleek design, 4k digital render, no text",
                "busqueda_youtube": "Consulta exacta para encontrar un video tutorial paso a paso de este proyecto en YouTube",
                "busqueda_web": "Consulta exacta para encontrar una guía o tutorial escrito en Google",
                "tiempo_estimado": "Ej: 3 a 5 horas",
                "costo": "$0 (100% Gratuito)",
                "dificultad": "Ej: 3/10 (Principiante)",
                "concepto": "Explicación detallada de qué hace el proyecto, cómo funciona por dentro y por qué es ideal para el usuario.",
                "pitch_una_frase": "Frase vendedora para contarle a un amigo qué estás construyendo.",
                "nombres_alternativos": ["Idea de nombre 1", "Idea de nombre 2", "Idea de nombre 3"],
                "materiales": ["Herramienta/Librería 1 (Gratis)", "Herramienta/Librería 2 (Gratis)", "Recurso 3"],
                "estructura_archivos": "mi_proyecto/\\n├── app.py\\n├── datos.json\\n└── README.md",
                "pasos": [
                    "Paso 1: Preparar el entorno e instalar librerías...",
                    "Paso 2: Crear la estructura básica...",
                    "Paso 3: Programar la lógica principal...",
                    "Paso 4: Diseñar la interfaz visual...",
                    "Paso 5: Probar y corregir errores...",
                    "Paso 6: Agregar un detalle final único..."
                ],
                "cronograma_dias": [
                    "Día 1: Configuración y primer prototipo funcional",
                    "Día 2: Lógica completa y pruebas",
                    "Día 3: Mejoras visuales y cierre"
                ],
                "codigo_inicial": "# Código Python funcional y comentado para empezar este proyecto hoy mismo\\nimport os\\nprint('Hola proyecto!')",
                "trampas_comunes": ["Error frecuente 1 y cómo evitarlo", "Error frecuente 2 y cómo evitarlo"],
                "recursos_aprendizaje": ["Tema clave 1 para buscar en documentación", "Tema clave 2 para dominar el proyecto"]
            }}
            """

            with st.spinner("🧠 La IA está diseñando tu proyecto, generando arquitectura, cronograma y código base..."):
                try:
                    client = genai.Client(api_key=API_KEY)
                    modelos_disponibles = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-3.8-flash"]
                    respuesta = None
                    ultimo_error = None

                    for m in modelos_disponibles:
                        try:
                            respuesta = client.models.generate_content(
                                model=m,
                                contents=prompt_sistema,
                                config=types.GenerateContentConfig(
                                    temperature=0.85,
                                    response_mime_type="application/json"
                                )
                            )
                            break
                        except Exception as err_mod:
                            ultimo_error = err_mod
                            time.sleep(1)

                    if respuesta is None:
                        raise ultimo_error

                    texto_json = respuesta.text.strip()

                    if texto_json.startswith("```json"):
                        texto_json = texto_json[7:-3].strip()
                    elif texto_json.startswith("```"):
                        texto_json = texto_json[3:-3].strip()

                    nuevo_proyecto = json.loads(texto_json)
                    nuevo_proyecto["id"] = f"proj_{int(time.time())}"
                    nuevo_proyecto["fecha"] = datetime.now().strftime("%d/%m/%Y %H:%M")
                    nuevo_proyecto["pasos_hechos"] = []

                    guardar_proyecto(nuevo_proyecto)
                    registrar_creacion()
                    st.session_state.proyecto_activo = nuevo_proyecto
                    st.session_state.semilla_imagen = random.randint(1, 99999)
                    st.session_state.chat_mentor = []
                    st.success("✅ ¡Proyecto generado con éxito! Miralo acá abajo 👇")

                except Exception as e:
                    st.error(f"❌ Error exacto al conectar con Gemini: {e}")
                    st.info("💡 Verificá que tu API Key esté bien pegada en la línea 21 y que tengas conexión a internet.")

# ==============================================================================
# 7. PANEL DE VISUALIZACIÓN DEL PROYECTO SELECCIONADO
# ==============================================================================
proj = st.session_state.proyecto_activo

if proj and isinstance(proj, dict):
    st.markdown("---")
    
    col_izq, col_der = st.columns([2, 1])

    with col_izq:
        st.header(f"🎯 {proj.get('titulo', 'Proyecto')}")
        st.markdown(f"**_{proj.get('eslogan', '')}_**")
        st.write(proj.get("concepto", ""))
        st.success(f"🗣️ **Cómo contarlo en 1 frase:** \"{proj.get('pitch_una_frase', '')}\"")

        m1, m2, m3 = st.columns(3)
        m1.metric("⏱️ Tiempo Total", proj.get("tiempo_estimado", "Flexible"))
        m2.metric("💰 Presupuesto", proj.get("costo", "$0"))
        m3.metric("📈 Dificultad", proj.get("dificultad", "Adaptada"))

    with col_der:
        st.markdown("**🎨 Vista Previa Visual (Generada por IA)**")
        prompt_visual = urllib.parse.quote(proj.get("prompt_imagen_ingles", "modern software interface design"))
        url_img = f"https://pollinations.ai{prompt_visual}?width=640&height=420&seed={st.session_state.semilla_imagen}&nologo=true"
        st.image(url_img, caption="Concepto visual aproximado", use_container_width=True)
        
        if st.button("🔄 Generar otra imagen conceptual", use_container_width=True):
            st.session_state.semilla_imagen = random.randint(1, 99999)
            st.rerun()

    # ==========================================================================
    # SECCIÓN DE TUTORIALES EN VIDEO Y PÁGINAS WEB
    # ==========================================================================
    st.markdown("### 🎓 Tutoriales y Guías de Referencia")
    q_yt = proj.get("busqueda_youtube", proj.get("titulo", "python tutorial"))
    q_web = proj.get("busqueda_web", proj.get("titulo", "python tutorial"))

    # Redirección directa al primer video/página exacta usando DuckDuckGo ("!ducky")
    link_yt = "https://duckduckgo.com?" + urllib.parse.urlencode({"q": f"!ducky site:https://youtube.com {q_yt}"})
    link_web = "https://duckduckgo.com?" + urllib.parse.urlencode({"q": f"!ducky {q_web} tutorial"})
    link_gh = "https://duckduckgo.com?" + urllib.parse.urlencode({"q": f"!ducky site:github.com {q_web}"})

    if proj.get("es_existente", True):
        st.info("✅ **Proyecto probado:** Hacé clic en estos botones para ir directo al video, tutorial o código:")
    else:
        st.info("💡 **Idea original:** Mirá estos recursos directos de las tecnologías base para construirlo:")

    btn1, btn2, btn3 = st.columns(3)
    btn1.link_button("▶️ Ir Directo al Video en YouTube", link_yt, use_container_width=True)
    btn2.link_button("🌐 Ir Directo al Tutorial Web", link_web, use_container_width=True)
    btn3.link_button("🐙 Ir Directo al Código en GitHub", link_gh, use_container_width=True)


    st.markdown("---")

    # ==========================================================================
    # PESTAÑAS INTERACTIVAS (6 SECCIONES)
    # ==========================================================================
    t_pasos, t_codigo, t_crono, t_mat, t_riesgos, t_mentor = st.tabs([
        "✅ Checklist Paso a Paso",
        "💻 Código y Estructura",
        "📅 Cronograma por Días",
        "🛠️ Materiales y Nombres",
        "⚠️ Trampas y Recursos",
        "🤖 Chat con Mentor IA"
    ])

    with t_pasos:
        st.subheader("Marcá cada paso a medida que avanzás (+25 XP por paso)")
        lista_pasos = proj.get("pasos", [])
        pasos_hechos = proj.get("pasos_hechos", [])
        nuevos_hechos = []

        for idx, texto_paso in enumerate(lista_pasos):
            estaba_hecho = idx in pasos_hechos
            marcado = st.checkbox(texto_paso, value=estaba_hecho, key=f"chk_{proj.get('id')}_{idx}")
            if marcado:
                nuevos_hechos.append(idx)
                if not estaba_hecho:
                    sumar_xp(25)

        if nuevos_hechos != pasos_hechos:
             
                proj["pasos_hechos"] = nuevos_hechos
                guardar_proyecto(proj)
                st.session_state.proyecto_activo = proj
                st.rerun()

        if lista_pasos:
            porcentaje = len(nuevos_hechos) / len(lista_pasos)
            st.progress(porcentaje)
            st.write(f"**Avance:** {len(nuevos_hechos)} de {len(lista_pasos)} pasos completados ({int(porcentaje * 100)}%)")
            if porcentaje == 1.0:
                st.balloons()
                st.success("🎉 ¡INCREÍBLE! Completaste el 100% del proyecto.")

    with t_codigo:
        col_cod1, col_cod2 = st.columns([1, 2])
        with col_cod1:
            st.subheader("📁 Estructura de carpetas")
            st.code(proj.get("estructura_archivos", "proyecto/\n└── main.py"), language="text")
        with col_cod2:
            st.subheader("🐍 Código base para empezar hoy")
            st.code(proj.get("codigo_inicial", "# Listo para programar"), language="python")

    with t_crono:
        st.subheader("Planificación sugerida según tu tiempo diario")
        for dia in proj.get("cronograma_dias", []):
            st.markdown(f"📌 **{dia}**")

    with t_mat:
        cm1, cm2 = st.columns(2)
        with cm1:
            st.subheader("🧰 Herramientas y Librerías")
            for m in proj.get("materiales", []):
                st.markdown(f"- {m}")
        with cm2:
            st.subheader("🏷️ Nombres Alternativos")
            for n in proj.get("nombres_alternativos", []):
                st.markdown(f"- **{n}**")

    with t_riesgos:
        cr1, cr2 = st.columns(2)
        with cr1:
            st.subheader("🚧 Trampas comunes de principiante")
            for trampa in proj.get("trampas_comunes", []):
                st.warning(trampa)
        with cr2:
            st.subheader("📚 Qué investigar para dominar esto")
            for rec in proj.get("recursos_aprendizaje", []):
                st.info(rec)

    with t_mentor:
        st.subheader(f"Preguntale lo que quieras sobre '{proj.get('titulo')}'")
        st.caption("Ej: '¿Cómo instalo las librerías?', 'Dame el código del paso 2', 'Hacelo más fácil'")

        for msg in st.session_state.chat_mentor:
            with st.chat_message(msg["rol"]):
                st.markdown(msg["texto"])

        pregunta = st.chat_input("Escribí tu duda acá...")
        if pregunta:
            st.session_state.chat_mentor.append({"rol": "user", "texto": pregunta})
            with st.chat_message("user"):
                st.markdown(pregunta)

            with st.chat_message("assistant"):
                with st.spinner("Pensando respuesta..."):
                    try:
                        client = genai.Client(api_key=API_KEY)
                        prompt_chat = f"""
                        Sos un mentor técnico ayudando al usuario a construir este proyecto:
                        Título: {proj.get('titulo')}
                        Concepto: {proj.get('concepto')}
                        Pasos: {proj.get('pasos')}
                        
                        Pregunta del usuario: {pregunta}
                        Respondé de forma clara, práctica, en español y con ejemplos de código si hace falta.
                        """
                        resp_chat = client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=prompt_chat
                        )
                        st.markdown(resp_chat.text)
                        st.session_state.chat_mentor.append({"rol": "assistant", "texto": resp_chat.text})
                    except Exception as err:
                        st.error(f"Error en el chat: {err}")

    st.markdown("---")
    contenido_md = f"# {proj.get('titulo')}\n_{proj.get('eslogan')}_\n\n## Concepto\n{proj.get('concepto')}\n\n## Tutoriales\n- YouTube: {link_yt}\n- Web: {link_web}\n\n## Pasos\n" + "\n".join([f"- [ ] {p}" for p in proj.get("pasos", [])]) + f"\n\n## Código Inicial\n```python\n{proj.get('codigo_inicial')}\n```"
    st.download_button(
        label="📥 Descargar Guía Completa del Proyecto (.md)",
        data=contenido_md,
        file_name=f"{proj.get('id', 'proyecto')}.md",
        mime="text/markdown",
        use_container_width=True
    )

            
