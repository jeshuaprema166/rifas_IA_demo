import streamlit as st
import streamlit.components.v1 as components
import sqlite3
import json
import random
import hashlib
import io
import os
import re
import unicodedata
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from datetime import datetime, date, time, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont
import qrcode

try:
    from zoneinfo import ZoneInfo
    TZ_VENEZUELA = ZoneInfo("America/Caracas")
except Exception:
    TZ_VENEZUELA = timezone(timedelta(hours=-4))

try:
    from google import genai
    from google.genai import types
    GENAI_DISPONIBLE = True
except ImportError:
    GENAI_DISPONIBLE = False

try:
    from gtts import gTTS
    GTTS_DISPONIBLE = True
except ImportError:
    GTTS_DISPONIBLE = False

# ==============================================================================
# DETECCIÓN TEMPRANA DE MODO DE VISTA (?vista=consulta) Y CONFIGURACIÓN DE PÁGINA
# ==============================================================================
def obtener_parametro_vista() -> str:
    try:
        val = st.query_params.get("vista", "")
        if isinstance(val, list):
            val = val[0] if val else ""
        return str(val).strip().lower()
    except Exception:
        return ""

VISTA_ACTUAL = obtener_parametro_vista()
ES_VISTA_CONSULTA = (VISTA_ACTUAL == "consulta")

st.set_page_config(
    page_title="Consulta Oficial de Boletos | RifaAI Pro" if ES_VISTA_CONSULTA else "Galíndez Motos | RifaAI Pro - Sathya",
    page_icon="🎟️",
    layout="centered" if ES_VISTA_CONSULTA else "wide",
    initial_sidebar_state="collapsed" if ES_VISTA_CONSULTA else "expanded"
)

DB_PATH = "rifas_galindez_multirifa_v5.db"

# Estilos CSS personalizados para cabecera corporativa, vista pública aislada, tarjetas, matriz y chat WhatsApp
st.markdown("""
<style>
    .cintillo-autor {
        background-color: #fef3c7;
        color: #78350f;
        border: 1.5px solid #f59e0b;
        padding: 10px 16px;
        border-radius: 10px;
        font-size: 15px;
        font-weight: 700;
        line-height: 1.45;
        margin-bottom: 12px;
        text-align: center;
    }
    .cintillo-modo-demo {
        background-color: #ede9fe;
        color: #4c1d95;
        border: 1.5px solid #8b5cf6;
        padding: 10px 16px;
        border-radius: 10px;
        font-size: 15px;
        font-weight: 700;
        margin-bottom: 12px;
        text-align: center;
    }
    .cintillo-modo-real {
        background-color: #ecfdf5;
        color: #065f46;
        border: 1.5px solid #10b981;
        padding: 8px 16px;
        border-radius: 10px;
        font-size: 14.5px;
        font-weight: 700;
        margin-bottom: 12px;
        text-align: center;
    }
    .empresa-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff;
        padding: 20px 24px;
        border-radius: 12px;
        border-bottom: 5px solid #f59e0b;
        margin-bottom: 16px;
        text-align: center;
    }
    .sorteo-pill-header {
        display: inline-block;
        background-color: #f59e0b;
        color: #0f172a;
        font-weight: 800;
        font-size: 14px;
        padding: 4px 14px;
        border-radius: 999px;
        margin-bottom: 8px;
        letter-spacing: 0.4px;
    }
    .empresa-titulo {
        font-size: 34px;
        font-weight: 800;
        margin: 0;
        line-height: 1.15;
        color: #ffffff;
    }
    .empresa-eslogan {
        font-size: 21px;
        font-weight: 600;
        color: #fde68a;
        margin-top: 5px;
    }
    .empresa-rif-ciudad {
        font-size: 17px;
        font-weight: 600;
        color: #f8fafc;
        margin-top: 8px;
    }
    .empresa-tlfs {
        font-size: 17px;
        font-weight: 700;
        color: #93c5fd;
        margin-top: 4px;
    }
    .sorteo-banner {
        background-color: rgba(255, 255, 255, 0.14);
        border: 1.5px solid rgba(253, 230, 138, 0.55);
        border-radius: 10px;
        padding: 12px 16px;
        margin-top: 14px;
        font-size: 17px;
        font-weight: 500;
        color: #ffffff;
        line-height: 1.6;
    }
    .premios-triples-strip {
        background-color: rgba(15, 23, 42, 0.45);
        border: 1px solid rgba(147, 197, 253, 0.45);
        border-radius: 8px;
        padding: 8px 12px;
        margin-top: 10px;
        font-size: 15.5px;
        color: #fef3c7;
        font-weight: 600;
    }
    /* Estilos Vista Aislada de Consulta Pública */
    .consulta-sorteo-card {
        background-color: #f8fafc;
        border: 1.5px solid #cbd5e1;
        border-left: 5px solid #1e3a8a;
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 10px;
        color: #0f172a;
        font-size: 15px;
        line-height: 1.5;
    }
    .consulta-footer {
        text-align: center;
        color: #475569;
        font-size: 13.5px;
        margin-top: 24px;
        padding-top: 12px;
        border-top: 1px solid #e2e8f0;
    }
    /* Estilos de Matriz de Boletos y Barra de Resumen Rápido */
    .matriz-panel-wrapper {
        background-color: #ffffff;
        border: 2px solid #1e3a8a;
        border-radius: 12px;
        padding: 14px 16px;
        margin: 12px 0 16px 0;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
    }
    .matriz-resumen-bar {
        background: linear-gradient(90deg, #f8fafc 0%, #eff6ff 100%);
        border: 1.5px solid #cbd5e1;
        border-left: 6px solid #1e3a8a;
        border-radius: 10px;
        padding: 12px 16px;
        margin-bottom: 12px;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        font-size: 15.5px;
        color: #0f172a;
    }
    .matriz-stat-total {
        font-weight: 800;
        color: #1e3a8a;
    }
    .matriz-stat-vendido {
        font-weight: 800;
        color: #dc2626;
        background-color: #fee2e2;
        padding: 3px 10px;
        border-radius: 7px;
        border: 1px solid #fca5a5;
    }
    .matriz-stat-apartado {
        font-weight: 800;
        color: #b91c1c;
        background-color: #ffedd5;
        padding: 3px 10px;
        border-radius: 7px;
        border: 1px solid #fdba74;
    }
    .matriz-stat-disponible {
        font-weight: 800;
        color: #0f172a;
        background-color: #f1f5f9;
        padding: 3px 10px;
        border-radius: 7px;
        border: 1px solid #94a3b8;
    }
    .matriz-stat-cierre {
        font-weight: 800;
        color: #065f46;
        background-color: #dcfce7;
        padding: 3px 10px;
        border-radius: 7px;
        border: 1px solid #86efac;
    }
    .matriz-leyenda {
        display: flex;
        flex-wrap: wrap;
        gap: 14px;
        align-items: center;
        font-size: 14px;
        font-weight: 700;
        margin-bottom: 10px;
        color: #1e293b;
    }
    .leyenda-chip-vendido {
        display: inline-block;
        width: 14px;
        height: 14px;
        background-color: #fee2e2;
        border: 2px solid #dc2626;
        border-radius: 4px;
        vertical-align: middle;
        margin-right: 5px;
    }
    .leyenda-chip-apartado {
        display: inline-block;
        width: 14px;
        height: 14px;
        background-color: #ffedd5;
        border: 2px dashed #dc2626;
        border-radius: 4px;
        vertical-align: middle;
        margin-right: 5px;
    }
    .leyenda-chip-disponible {
        display: inline-block;
        width: 14px;
        height: 14px;
        background-color: #ffffff;
        border: 2px solid #0f172a;
        border-radius: 4px;
        vertical-align: middle;
        margin-right: 5px;
    }
    .dato-orden {
        font-size: 16.5px;
        color: #111827;
        margin-bottom: 6px;
        line-height: 1.45;
    }
    .badge-demo-orden {
        display: inline-block;
        background-color: #ede9fe;
        color: #5b21b6;
        border: 1px solid #8b5cf6;
        font-size: 12px;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 6px;
        margin-left: 6px;
        vertical-align: middle;
    }
    .badge-real-orden {
        display: inline-block;
        background-color: #dcfce7;
        color: #166534;
        border: 1px solid #22c55e;
        font-size: 12px;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 6px;
        margin-left: 6px;
        vertical-align: middle;
    }
    .auditoria-ia-box {
        background-color: #f1f5f9;
        border-left: 4px solid #2563eb;
        padding: 10px 12px;
        border-radius: 6px;
        font-size: 16px;
        font-weight: 600;
        color: #000000 !important;
        margin-top: 8px;
    }
    .cuentas-box {
        background-color: #f8fafc;
        border: 1.5px solid #cbd5e1;
        border-radius: 8px;
        padding: 12px 14px;
        font-size: 15px;
        color: #0f172a;
        margin-bottom: 12px;
        line-height: 1.55;
    }
    .estado-horario-activo {
        background-color: #dcfce7;
        border: 1.5px solid #16a34a;
        color: #14532d;
        padding: 12px 16px;
        border-radius: 10px;
        font-size: 16px;
        font-weight: 700;
        margin: 10px 0 14px 0;
    }
    .estado-horario-fuera {
        background-color: #ffedd5;
        border: 1.5px solid #ea580c;
        color: #7c2d12;
        padding: 12px 16px;
        border-radius: 10px;
        font-size: 16px;
        font-weight: 700;
        margin: 10px 0 14px 0;
    }
    .estado-horario-pausa {
        background-color: #fef3c7;
        border: 1.5px solid #d97706;
        color: #78350f;
        padding: 12px 16px;
        border-radius: 10px;
        font-size: 16px;
        font-weight: 700;
        margin: 10px 0 14px 0;
    }
    .vigilancia-badge {
        background-color: #eff6ff;
        border: 1px solid #93c5fd;
        color: #1e3a8a;
        padding: 6px 12px;
        border-radius: 8px;
        font-size: 13.5px;
        font-weight: 600;
        display: inline-block;
        margin-bottom: 8px;
    }
    .reporte-voz-box {
        background-color: #f0fdf4;
        border: 1.5px solid #22c55e;
        border-left: 5px solid #16a34a;
        color: #14532d;
        padding: 12px 16px;
        border-radius: 10px;
        font-size: 15.5px;
        line-height: 1.55;
        margin: 8px 0 14px 0;
    }
    /* Estilos Simulador Visual de WhatsApp */
    .wa-phone-frame {
        max-width: 680px;
        margin: 12px auto 18px auto;
        border-radius: 16px;
        overflow: hidden;
        border: 2px solid #cbd5e1;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.12);
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }
    .wa-topbar {
        background-color: #075e54;
        color: #ffffff;
        padding: 12px 16px;
        display: flex;
        align-items: center;
        gap: 12px;
    }
    .wa-avatar {
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background-color: #128c7e;
        border: 1.5px solid #a7f3d0;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        font-size: 18px;
        color: #ffffff;
        flex-shrink: 0;
    }
    .wa-contact-name {
        font-size: 16px;
        font-weight: 700;
        line-height: 1.2;
        color: #ffffff;
    }
    .wa-contact-status {
        font-size: 12.5px;
        color: #a7f3d0;
        margin-top: 2px;
    }
    .wa-chat-body {
        background-color: #efeae2;
        background-image: radial-gradient(#d6cfc2 0.8px, transparent 0.8px);
        background-size: 16px 16px;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 12px;
    }
    .wa-date-pill {
        align-self: center;
        background-color: #e1f3fb;
        color: #475569;
        font-size: 12px;
        font-weight: 600;
        padding: 4px 12px;
        border-radius: 8px;
        box-shadow: 0 1px 1px rgba(0,0,0,0.06);
    }
    .wa-bubble-client {
        align-self: flex-start;
        background-color: #ffffff;
        color: #111b21;
        padding: 9px 13px;
        border-radius: 0 12px 12px 12px;
        max-width: 82%;
        font-size: 14.5px;
        line-height: 1.45;
        box-shadow: 0 1px 2px rgba(0,0,0,0.1);
    }
    .wa-bubble-system {
        align-self: flex-end;
        background-color: #d9fdd3;
        color: #111b21;
        padding: 10px 14px;
        border-radius: 12px 0 12px 12px;
        max-width: 88%;
        font-size: 14.5px;
        line-height: 1.48;
        box-shadow: 0 1px 2px rgba(0,0,0,0.1);
    }
    .wa-meta-client {
        font-size: 11px;
        color: #667781;
        text-align: right;
        margin-top: 4px;
    }
    .wa-meta-system {
        font-size: 11px;
        color: #667781;
        text-align: right;
        margin-top: 5px;
    }
    .wa-checks {
        color: #53bdeb;
        font-weight: 800;
        margin-left: 3px;
    }
    .wa-attachment-tag {
        background-color: #f0f2f5;
        border-left: 3px solid #25d366;
        padding: 6px 10px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: 600;
        color: #3b4a54;
        margin-bottom: 6px;
    }
</style>
""", unsafe_allow_html=True)

if ES_VISTA_CONSULTA:
    st.markdown("""
    <style>
        [data-testid="stSidebar"], [data-testid="collapsedControl"], #MainMenu {
            display: none !important;
        }
    </style>
    """, unsafe_allow_html=True)

# ==============================================================================
# UTILIDADES DE URL DE CONSULTA, FUENTES UNICODE, HORARIOS Y SÍNTESIS DE VOZ
# ==============================================================================
def construir_url_consulta(url_base: str) -> str:
    """Construye limpiamente el enlace de consulta pública terminado en ?vista=consulta sin duplicarlo."""
    limpia = (url_base or "").strip()
    if not limpia:
        return "?vista=consulta"
    if not limpia.startswith(("http://", "https://")):
        limpia = "https://" + limpia
    parsed = urlparse(limpia)
    ruta = parsed.path.rstrip("/")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    qs["vista"] = ["consulta"]
    nueva_query = urlencode(qs, doseq=True)
    return urlunparse((parsed.scheme, parsed.netloc, ruta, parsed.params, nueva_query, ""))

def formatear_hora_12h(t_obj: time, incluir_segundos: bool = False) -> str:
    hora_12 = t_obj.hour % 12 or 12
    sufijo = "AM" if t_obj.hour < 12 else "PM"
    if incluir_segundos:
        return f"{hora_12}:{t_obj.minute:02d}:{t_obj.second:02d} {sufijo}"
    return f"{hora_12}:{t_obj.minute:02d} {sufijo}"

def formatear_hora_hablada(t_obj: time) -> str:
    hora_12 = t_obj.hour % 12 or 12
    if t_obj.hour < 12:
        franja = "de la mañana"
    elif t_obj.hour < 19:
        franja = "de la tarde"
    else:
        franja = "de la noche"
    if t_obj.minute == 0:
        return f"{hora_12} en punto {franja}"
    return f"{hora_12} y {t_obj.minute:02d} {franja}"

def obtener_hora_venezuela() -> datetime:
    return datetime.now(TZ_VENEZUELA)

def construir_texto_reporte_voz(
    empresa: str,
    etiqueta_sorteo: str,
    premio: str,
    vendidos: int,
    apartados: int,
    total_nros: int,
    pendientes: int,
    recaudado_usd: float,
    recaudado_bs: float
) -> str:
    ahora_ve = obtener_hora_venezuela()
    hora_hablada = formatear_hora_hablada(ahora_ve.time())

    if pendientes == 0:
        texto_cola = "No hay órdenes pendientes en cola por aprobar."
    elif pendientes == 1:
        texto_cola = "Hay 1 orden en cola esperando revisión del supervisor."
    else:
        texto_cola = f"Hay {pendientes} órdenes en cola esperando revisión del supervisor."

    texto_apartados = f" Además, hay {apartados} números pre-reservados en revisión." if apartados > 0 else ""
    usd_entero = int(round(recaudado_usd))
    bs_entero = int(round(recaudado_bs))

    return (
        f"Reporte ejecutivo de {empresa}, {etiqueta_sorteo}, actualizado a las {hora_hablada}, hora de Venezuela. "
        f"En el sorteo activo de {premio}, se han vendido {vendidos} boletos de un total de {total_nros}.{texto_apartados} "
        f"{texto_cola} "
        f"La recaudación validada alcanza los {usd_entero} dólares estadounidenses, equivalentes a {bs_entero} bolívares."
    )

def generar_audio_latino_gtts(texto: str) -> bytes | None:
    if not GTTS_DISPONIBLE:
        return None
    try:
        tts = gTTS(text=texto, lang="es", tld="com.mx", slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.getvalue()
    except Exception:
        return None

def renderizar_reproductor_voz_latina(texto_reporte: str, trigger_id: int):
    texto_js = json.dumps(texto_reporte)
    html_voz = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: linear-gradient(135deg, #065f46 0%, #047857 100%);
                color: #ffffff; padding: 10px 14px; border-radius: 10px;
                display: flex; align-items: center; justify-content: space-between; gap: 10px;
                box-shadow: 0 2px 8px rgba(6, 95, 70, 0.22);">
        <div style="display:flex; align-items:center; gap:10px;">
            <span style="font-size:20px;">🎙️</span>
            <div>
                <div style="font-weight:700; font-size:14px;">Reporte Ejecutivo en Voz (Español Latinoamericano)</div>
                <div id="voz-estado-{trigger_id}" style="font-size:12px; color:#a7f3d0;">Iniciando lectura de audio...</div>
            </div>
        </div>
        <div style="display:flex; gap:8px;">
            <button onclick="reproducirReporte_{trigger_id}()"
                style="background:#fbbf24; color:#78350f; border:none; border-radius:7px;
                       padding:6px 12px; font-weight:700; font-size:13px; cursor:pointer;">
                ▶️ Repetir
            </button>
            <button onclick="detenerReporte_{trigger_id}()"
                style="background:rgba(255,255,255,0.2); color:#ffffff; border:1px solid rgba(255,255,255,0.4);
                       border-radius:7px; padding:6px 10px; font-weight:600; font-size:13px; cursor:pointer;">
                ⏹️ Detener
            </button>
        </div>
    </div>
    <script>
        const textoHablar_{trigger_id} = {texto_js};
        const estadoEl_{trigger_id} = document.getElementById("voz-estado-{trigger_id}");

        function elegirVozLatina() {{
            const voces = window.speechSynthesis.getVoices() || [];
            const preferencias = ["es-VE", "es-CO", "es-MX", "es-419", "es-US", "es-AR", "es-CL", "es-PE"];
            const sinEspana = voces.filter(v => {{
                const lang = (v.lang || "").toLowerCase();
                const name = (v.name || "").toLowerCase();
                return lang.startsWith("es") && !lang.includes("es-es") && !lang.includes("es_es") && !name.includes("spain") && !name.includes("españa");
            }});

            for (const pref of preferencias) {{
                const encontrada = sinEspana.find(v => (v.lang || "").toLowerCase().replace("_", "-").startsWith(pref.toLowerCase()));
                if (encontrada) return encontrada;
            }}
            if (sinEspana.length > 0) return sinEspana[0];
            return null;
        }}

        function reproducirReporte_{trigger_id}() {{
            if (!("speechSynthesis" in window)) {{
                estadoEl_{trigger_id}.textContent = "Lectura visual disponible abajo.";
                return;
            }}
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(textoHablar_{trigger_id});
            const vozLatina = elegirVozLatina();
            if (vozLatina) {{
                utter.voice = vozLatina;
                utter.lang = vozLatina.lang;
            }} else {{
                utter.lang = "es-MX";
            }}
            utter.rate = 1.0;
            utter.pitch = 1.0;
            utter.onstart = () => {{
                estadoEl_{trigger_id}.textContent = "🔊 Reproduciendo reporte (" + (utter.lang || "es-MX") + ")...";
            }};
            utter.onend = () => {{
                estadoEl_{trigger_id}.textContent = "✅ Lectura finalizada.";
            }};
            utter.onerror = () => {{
                estadoEl_{trigger_id}.textContent = "ℹ️ Toca 'Repetir' si el navegador bloqueó el inicio automático.";
            }};
            window.speechSynthesis.speak(utter);
        }}

        function detenerReporte_{trigger_id}() {{
            if ("speechSynthesis" in window) {{
                window.speechSynthesis.cancel();
                estadoEl_{trigger_id}.textContent = "⏹️ Audio detenido.";
            }}
        }}

        if ("speechSynthesis" in window) {{
            window.speechSynthesis.onvoiceschanged = () => {{}};
            setTimeout(reproducirReporte_{trigger_id}, 180);
        }}
    </script>
    """
    components.html(html_voz, height=68)

def evaluar_estado_horario(hora_apertura: time, hora_cierre: time, modo_selector: str) -> tuple:
    ahora_ve = obtener_hora_venezuela()
    hora_actual = ahora_ve.time()

    if "Forzar: En Horario" in modo_selector:
        return "EN_HORARIO", ahora_ve, "Manual del Supervisor"
    elif "Forzar: Fuera de Horario" in modo_selector:
        return "FUERA_HORARIO", ahora_ve, "Manual del Supervisor"
    elif "Pausa Temporal" in modo_selector:
        return "PAUSA_TEMPORAL", ahora_ve, "Manual del Supervisor"

    if hora_apertura <= hora_cierre:
        en_turno = hora_apertura <= hora_actual <= hora_cierre
    else:
        en_turno = hora_actual >= hora_apertura or hora_actual <= hora_cierre

    estado = "EN_HORARIO" if en_turno else "FUERA_HORARIO"
    return estado, ahora_ve, "Automático (Reloj Venezuela UTC-4)"

def wa_a_html(texto: str) -> str:
    seguro = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    seguro = re.sub(r"\*(.+?)\*", r"<b>\1</b>", seguro)
    return seguro.replace("\n", "<br>")

def obtener_fuente(tamano: int, negrita: bool = False):
    rutas_bold = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf"
    ]
    rutas_reg = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "C:\\Windows\\Fonts\\arial.ttf"
    ]
    candidatas = rutas_bold if negrita else rutas_reg
    for ruta in candidatas:
        if os.path.exists(ruta):
            try:
                return ImageFont.truetype(ruta, tamano), True
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=tamano), False
    except Exception:
        return ImageFont.load_default(), False

def texto_seguro(texto: str, soporta_unicode: bool) -> str:
    if soporta_unicode:
        return texto
    reemplazos = {"—": "-", "•": "*", "–": "-", "→": "->"}
    for k, v in reemplazos.items():
        texto = texto.replace(k, v)
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )

def dibujar_texto_centrado(draw: ImageDraw.ImageDraw, ancho_lienzo: int, y: int, texto: str, fuente, color):
    caja = draw.textbbox((0, 0), texto, font=fuente)
    ancho_texto = caja[2] - caja[0]
    x = max(20, (ancho_lienzo - ancho_texto) // 2)
    draw.text((x, y), texto, fill=color, font=fuente)

# ==============================================================================
# CÁLCULO DE TARIFA ESCALONADA Y FORMATEO DE NÚMEROS
# ==============================================================================
def calcular_total_usd(cantidad: int, precio_unitario: float, precio_promo: float) -> float:
    if cantidad <= 1:
        return float(precio_unitario)
    return float(cantidad * precio_promo)

def formatear_numero_ticket(indice: int, total_numeros: int) -> str:
    digitos = len(str(total_numeros - 1))
    return f"{indice:0{digitos}d}"

def construir_resumen_premios(cfg: dict) -> tuple[str, str]:
    n = int(cfg.get("num_premios", 1))
    items = []
    if n >= 1 and cfg.get("p1_desc"):
        items.append((cfg["p1_desc"], cfg.get("p1_triple", "Triple A")))
    if n >= 2 and cfg.get("p2_desc"):
        items.append((cfg["p2_desc"], cfg.get("p2_triple", "Triple B")))
    if n >= 3 and cfg.get("p3_desc"):
        items.append((cfg["p3_desc"], cfg.get("p3_triple", "Triple C")))

    if not items:
        return (
            f"Premio Único → {cfg.get('p1_triple', 'Triple A')}",
            f"• *Premio Único:* {cfg.get('premio_principal', '')} → *{cfg.get('p1_triple', 'Triple A')}*"
        )

    linea_cab = "  |  ".join([f"Premio {i+1}: {desc} → {trp}" for i, (desc, trp) in enumerate(items)])
    lineas_wa = "\n".join([f"• *Premio {i+1}:* {desc} → *{trp}*" for i, (desc, trp) in enumerate(items)])
    return linea_cab, lineas_wa

# ==============================================================================
# CAPA DE BASE DE DATOS (SQLITE CON AISLAMIENTO POR SORTEO_ID Y PRE-RESERVAS)
# ==============================================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS empresa_config (
            id INTEGER PRIMARY KEY,
            nombre_empresa TEXT,
            eslogan_empresa TEXT,
            ubicacion_empresa TEXT,
            rif_empresa TEXT,
            tlf_empresa TEXT
        )
    """)
    c.execute("SELECT COUNT(*) FROM empresa_config WHERE id = 1")
    if c.fetchone()[0] == 0:
        c.execute("""
            INSERT INTO empresa_config (
                id, nombre_empresa, eslogan_empresa, ubicacion_empresa, rif_empresa, tlf_empresa
            ) VALUES (1, 'Galíndez Motos', 'Alegrando Corazones ❤️', 'Santa Bárbara de Barinas', 'J-00000000-0', '+58 414-7015053')
        """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS sorteos_config (
            sorteo_id INTEGER PRIMARY KEY,
            nombre_sorteo TEXT,
            premio_principal TEXT,
            loteria TEXT,
            fecha_sorteo TEXT,
            hora_sorteo TEXT,
            total_numeros INTEGER DEFAULT 1000,
            precio_1 REAL DEFAULT 55.0,
            precio_promo REAL DEFAULT 50.0,
            tasa_bcv REAL DEFAULT 65.50,
            tasa_cop REAL DEFAULT 4200.0,
            num_premios INTEGER DEFAULT 3,
            p1_desc TEXT,
            p1_triple TEXT,
            p2_desc TEXT,
            p2_triple TEXT,
            p3_desc TEXT,
            p3_triple TEXT
        )
    """)

    defaults_sorteos = [
        (
            1, "Sorteo 1 (Principal)",
            "Toyota Autana 2006 Full Sonido + Moto Suzuki 2026 + $1,000",
            "Lotería Oficial / Triple Zulia", "Sáb. 05 Dic 2026", "10:10 PM",
            1000, 55.0, 50.0, 65.50, 4200.0, 3,
            "Toyota Autana 2006 Full Sonido", "Triple A",
            "Moto Suzuki 2026 0 Km", "Triple B",
            "$1,000 USD en Efectivo", "Triple C"
        ),
        (
            2, "Sorteo 2 (Express)",
            "Moto Bera SBR 2026 + $300 en Efectivo",
            "Triple Táchira", "Mié. 09 Dic 2026", "07:10 PM",
            1000, 20.0, 18.0, 65.50, 4200.0, 2,
            "Moto Bera SBR 2026", "Triple A",
            "$300 USD en Efectivo", "Triple B",
            "Bono Sorpresa $100", "Triple C"
        ),
        (
            3, "Sorteo 3 (Fin de Semana)",
            "Combo Hogar Full + $500 USD",
            "Chance / Triple Caracas", "Dom. 13 Dic 2026", "08:00 PM",
            1000, 15.0, 12.0, 65.50, 4200.0, 1,
            "Combo Hogar Full + $500 USD", "Triple A",
            "Segundo Premio", "Triple B",
            "Tercer Premio", "Triple C"
        )
    ]

    for row_def in defaults_sorteos:
        c.execute("SELECT COUNT(*) FROM sorteos_config WHERE sorteo_id = ?", (row_def[0],))
        if c.fetchone()[0] == 0:
            c.execute("""
                INSERT INTO sorteos_config (
                    sorteo_id, nombre_sorteo, premio_principal, loteria, fecha_sorteo, hora_sorteo,
                    total_numeros, precio_1, precio_promo, tasa_bcv, tasa_cop,
                    num_premios, p1_desc, p1_triple, p2_desc, p2_triple, p3_desc, p3_triple
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, row_def)

    c.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_v5 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sorteo_id INTEGER DEFAULT 1,
            codigo_orden TEXT UNIQUE,
            cliente_nombre TEXT,
            cliente_cedula TEXT,
            cliente_telefono TEXT,
            cantidad_tickets INTEGER,
            modo_asignacion TEXT DEFAULT 'ALEATORIO',
            numeros_solicitados TEXT DEFAULT '',
            monto_esperado_usd REAL,
            monto_esperado_ves REAL,
            monto_esperado_cop REAL,
            banco_origen TEXT,
            moneda_pago TEXT,
            monto_detectado REAL,
            referencia TEXT,
            fecha_comprobante TEXT,
            semaforo TEXT,
            motivo_alerta TEXT,
            estado TEXT,
            numeros_asignados TEXT,
            hash_seguridad TEXT,
            es_demo INTEGER DEFAULT 0,
            creado_en TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS boletos_v5 (
            sorteo_id INTEGER,
            numero TEXT,
            estado TEXT DEFAULT 'DISPONIBLE',
            orden_id INTEGER,
            PRIMARY KEY (sorteo_id, numero)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS cuentas_receptoras (
            id INTEGER PRIMARY KEY,
            pm_activo INTEGER DEFAULT 1,
            pm_banco TEXT,
            pm_rif TEXT,
            pm_telefono TEXT,
            pm_titular TEXT,
            cop_activo INTEGER DEFAULT 1,
            cop_metodo TEXT,
            cop_cuenta TEXT,
            cop_titular TEXT,
            usd_activo INTEGER DEFAULT 1,
            usd_metodo TEXT,
            usd_cuenta TEXT,
            usd_titular TEXT
        )
    """)

    c.execute("SELECT COUNT(*) FROM cuentas_receptoras WHERE id = 1")
    if c.fetchone()[0] == 0:
        c.execute("""
            INSERT INTO cuentas_receptoras (
                id, pm_activo, pm_banco, pm_rif, pm_telefono, pm_titular,
                cop_activo, cop_metodo, cop_cuenta, cop_titular,
                usd_activo, usd_metodo, usd_cuenta, usd_titular
            ) VALUES (
                1, 1, '0134 - Banesco', 'J-00000000-0', '0414-7015053', 'Galíndez Motos',
                1, 'Nequi / Bancolombia', '300-1234567', 'Galíndez Motos',
                1, 'Zelle / Binance Pay', 'pagos@galindezmotos.com', 'Galíndez Motos'
            )
        """)

    c.execute("SELECT sorteo_id, total_numeros FROM sorteos_config")
    for sid, tot in c.fetchall():
        c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ?", (sid,))
        if c.fetchone()[0] != tot:
            c.execute("DELETE FROM boletos_v5 WHERE sorteo_id = ?", (sid,))
            numeros = [(sid, formatear_numero_ticket(i, tot), "DISPONIBLE", None) for i in range(tot)]
            c.executemany("INSERT INTO boletos_v5 (sorteo_id, numero, estado, orden_id) VALUES (?, ?, ?, ?)", numeros)

    conn.commit()
    conn.close()

def obtener_config_empresa() -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM empresa_config WHERE id = 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {
        "nombre_empresa": "Galíndez Motos",
        "eslogan_empresa": "Alegrando Corazones ❤️",
        "ubicacion_empresa": "Santa Bárbara de Barinas",
        "rif_empresa": "J-00000000-0",
        "tlf_empresa": "+58 414-7015053"
    }

def guardar_config_empresa(datos: dict):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE empresa_config SET
            nombre_empresa = ?,
            eslogan_empresa = ?,
            ubicacion_empresa = ?,
            rif_empresa = ?,
            tlf_empresa = ?
        WHERE id = 1
    """, (
        datos["nombre_empresa"],
        datos["eslogan_empresa"],
        datos["ubicacion_empresa"],
        datos["rif_empresa"],
        datos["tlf_empresa"]
    ))
    conn.commit()
    conn.close()

def obtener_config_sorteo(sorteo_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM sorteos_config WHERE sorteo_id = ?", (sorteo_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {}

def guardar_config_sorteo(sorteo_id: int, datos: dict):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE sorteos_config SET
            nombre_sorteo = ?,
            premio_principal = ?,
            loteria = ?,
            fecha_sorteo = ?,
            hora_sorteo = ?,
            total_numeros = ?,
            precio_1 = ?,
            precio_promo = ?,
            tasa_bcv = ?,
            tasa_cop = ?,
            num_premios = ?,
            p1_desc = ?,
            p1_triple = ?,
            p2_desc = ?,
            p2_triple = ?,
            p3_desc = ?,
            p3_triple = ?
        WHERE sorteo_id = ?
    """, (
        datos["nombre_sorteo"],
        datos["premio_principal"],
        datos["loteria"],
        datos["fecha_sorteo"],
        datos["hora_sorteo"],
        int(datos["total_numeros"]),
        float(datos["precio_1"]),
        float(datos["precio_promo"]),
        float(datos["tasa_bcv"]),
        float(datos["tasa_cop"]),
        int(datos["num_premios"]),
        datos["p1_desc"],
        datos["p1_triple"],
        datos["p2_desc"],
        datos["p2_triple"],
        datos["p3_desc"],
        datos["p3_triple"],
        sorteo_id
    ))

    c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ?", (sorteo_id,))
    actuales = c.fetchone()[0]
    nuevo_total = int(datos["total_numeros"])
    if actuales != nuevo_total:
        c.execute("DELETE FROM boletos_v5 WHERE sorteo_id = ?", (sorteo_id,))
        numeros = [(sorteo_id, formatear_numero_ticket(i, nuevo_total), "DISPONIBLE", None) for i in range(nuevo_total)]
        c.executemany("INSERT INTO boletos_v5 (sorteo_id, numero, estado, orden_id) VALUES (?, ?, ?, ?)", numeros)

    conn.commit()
    conn.close()

def obtener_cuentas_receptoras() -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM cuentas_receptoras WHERE id = 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {}

def guardar_cuentas_receptoras(datos: dict):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE cuentas_receptoras SET
            pm_activo = ?, pm_banco = ?, pm_rif = ?, pm_telefono = ?, pm_titular = ?,
            cop_activo = ?, cop_metodo = ?, cop_cuenta = ?, cop_titular = ?,
            usd_activo = ?, usd_metodo = ?, usd_cuenta = ?, usd_titular = ?
        WHERE id = 1
    """, (
        int(datos["pm_activo"]), datos["pm_banco"], datos["pm_rif"], datos["pm_telefono"], datos["pm_titular"],
        int(datos["cop_activo"]), datos["cop_metodo"], datos["cop_cuenta"], datos["cop_titular"],
        int(datos["usd_activo"]), datos["usd_metodo"], datos["usd_cuenta"], datos["usd_titular"]
    ))
    conn.commit()
    conn.close()

def obtener_boletos_sorteo_matriz(sorteo_id: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT b.numero, b.estado, COALESCE(o.cliente_nombre, ''), COALESCE(o.codigo_orden, '')
        FROM boletos_v5 b
        LEFT JOIN ordenes_v5 o ON b.orden_id = o.id
        WHERE b.sorteo_id = ?
        ORDER BY b.numero ASC
    """, (sorteo_id,))
    filas = c.fetchall()
    conn.close()
    return filas

def verificar_referencia_duplicada(referencia: str) -> bool:
    if not referencia:
        return False
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id FROM ordenes_v5 
        WHERE UPPER(TRIM(referencia)) = UPPER(TRIM(?)) 
          AND estado IN ('EN_REVISION', 'APROBADO')
    """, (referencia,))
    existe = c.fetchone() is not None
    conn.close()
    return existe

def evaluar_numeros_solicitados(sorteo_id: int, texto_entrada: str, total_numeros: int) -> dict:
    tokens = [t.strip() for t in re.split(r"[,;\s\-]+", texto_entrada or "") if t.strip()]
    validos_formateados = []
    fuera_de_rango = []
    invalidos = []

    for tok in tokens:
        if not tok.isdigit():
            invalidos.append(tok)
            continue
        val = int(tok)
        if val < 0 or val >= total_numeros:
            fuera_de_rango.append(tok)
            continue
        num_fmt = formatear_numero_ticket(val, total_numeros)
        if num_fmt not in validos_formateados:
            validos_formateados.append(num_fmt)

    disponibles = []
    ocupados = []
    if validos_formateados:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        for nf in validos_formateados:
            c.execute(
                "SELECT estado FROM boletos_v5 WHERE sorteo_id = ? AND numero = ?",
                (sorteo_id, nf)
            )
            row = c.fetchone()
            if row and row[0] == "DISPONIBLE":
                disponibles.append(nf)
            else:
                ocupados.append((nf, row[0] if row else "NO EXISTE"))
        conn.close()

    return {
        "validos": validos_formateados,
        "disponibles": disponibles,
        "ocupados": ocupados,
        "fuera_de_rango": fuera_de_rango,
        "invalidos": invalidos
    }

def prereservar_boletos_manuales(sorteo_id: int, orden_id: int, lista_numeros: list) -> bool:
    if not lista_numeros:
        return True
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    for num in lista_numeros:
        c.execute(
            "SELECT estado FROM boletos_v5 WHERE sorteo_id = ? AND numero = ?",
            (sorteo_id, num)
        )
        row = c.fetchone()
        if not row or row[0] != "DISPONIBLE":
            conn.close()
            return False

    for num in lista_numeros:
        c.execute(
            "UPDATE boletos_v5 SET estado = 'APARTADO', orden_id = ? WHERE sorteo_id = ? AND numero = ?",
            (orden_id, sorteo_id, num)
        )
    conn.commit()
    conn.close()
    return True

def aprobar_y_asignar_boletos(sorteo_id: int, orden_id: int, cantidad: int, modo_asignacion: str, numeros_solicitados_str: str) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    confirmados = []
    if modo_asignacion == "MANUAL" and numeros_solicitados_str:
        solicitados = [n.strip() for n in numeros_solicitados_str.split(",") if n.strip()]
        for num in solicitados:
            c.execute(
                "UPDATE boletos_v5 SET estado = 'PAGADO', orden_id = ? WHERE sorteo_id = ? AND numero = ? AND estado IN ('APARTADO', 'DISPONIBLE')",
                (orden_id, sorteo_id, num)
            )
            if c.rowcount > 0:
                confirmados.append(num)

    faltantes = cantidad - len(confirmados)
    if faltantes > 0:
        c.execute("SELECT numero FROM boletos_v5 WHERE sorteo_id = ? AND estado = 'DISPONIBLE'", (sorteo_id,))
        disponibles = [row[0] for row in c.fetchall()]
        if len(disponibles) < faltantes:
            conn.close()
            return []
        aleatorios = random.sample(disponibles, faltantes)
        for num in aleatorios:
            c.execute(
                "UPDATE boletos_v5 SET estado = 'PAGADO', orden_id = ? WHERE sorteo_id = ? AND numero = ?",
                (orden_id, sorteo_id, num)
            )
            confirmados.append(num)

    conn.commit()
    conn.close()
    return sorted(confirmados)

def liberar_boletos_orden(sorteo_id: int, orden_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "UPDATE boletos_v5 SET estado = 'DISPONIBLE', orden_id = NULL WHERE sorteo_id = ? AND orden_id = ? AND estado = 'APARTADO'",
        (sorteo_id, orden_id)
    )
    conn.commit()
    conn.close()

def limpiar_solo_datos_demo():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, sorteo_id FROM ordenes_v5 WHERE es_demo = 1")
    demos = c.fetchall()
    for oid, sid in demos:
        c.execute(
            "UPDATE boletos_v5 SET estado = 'DISPONIBLE', orden_id = NULL WHERE sorteo_id = ? AND orden_id = ?",
            (sid, oid)
        )
    c.execute("DELETE FROM ordenes_v5 WHERE es_demo = 1")
    conn.commit()
    conn.close()

def contar_ordenes_demo() -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM ordenes_v5 WHERE es_demo = 1")
    total = c.fetchone()[0]
    conn.close()
    return total

def cargar_escenarios_demo(sorteo_id: int, cfg_sorteo: dict):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    hoy = date.today().isoformat()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    precio_1 = float(cfg_sorteo["precio_1"])
    precio_promo = float(cfg_sorteo["precio_promo"])
    tasa_bcv = float(cfg_sorteo["tasa_bcv"])
    tasa_cop = float(cfg_sorteo["tasa_cop"])
    total_nros = int(cfg_sorteo["total_numeros"])

    prefijo_s = f"S{sorteo_id}"

    # Caso 1: Ya APROBADO (2 tickets aleatorios) con boleto QR generado
    m1_usd = calcular_total_usd(2, precio_1, precio_promo)
    cod1 = f"DEMO-{prefijo_s}-1001"
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v5 (
            sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, modo_asignacion, numeros_solicitados,
            monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, es_demo, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, 'ALEATORIO', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', 1, ?)
    """, (
        sorteo_id, cod1, "María Fernanda Gómez (Demo)", "V-19.234.567", "0414-7123456",
        2, m1_usd, m1_usd * tasa_bcv, m1_usd * tasa_cop,
        "Banco de Venezuela (0102)", "VES", round(m1_usd * tasa_bcv, 2), f"{sorteo_id}89451", hoy,
        "VERDE", "Comprobante nítido, monto exacto y cuenta receptora verificada.", ahora
    ))
    conn.commit()
    c.execute("SELECT id, estado FROM ordenes_v5 WHERE codigo_orden = ?", (cod1,))
    row1 = c.fetchone()
    if row1 and row1[1] == "EN_REVISION":
        nums = aprobar_y_asignar_boletos(sorteo_id, row1[0], 2, "ALEATORIO", "")
        if nums:
            nums_str = ",".join(nums)
            firma = hashlib.sha256(f"{cod1}-{nums_str}-GALINDEZ".encode()).hexdigest()
            c.execute("UPDATE ordenes_v5 SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ? WHERE id = ?", (nums_str, firma, row1[0]))
            conn.commit()

    # Caso 2: Semáforo VERDE con número SOLICITADO MANUALMENTE por el cliente (pre-reservado)
    num_manual_demo = formatear_numero_ticket(min(123, total_nros - 1), total_nros)
    m2_usd = calcular_total_usd(1, precio_1, precio_promo)
    cod2 = f"DEMO-{prefijo_s}-1002"
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v5 (
            sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, modo_asignacion, numeros_solicitados,
            monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, es_demo, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, 'MANUAL', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', 1, ?)
    """, (
        sorteo_id, cod2, "José Gregorio Zambrano (Demo)", "V-15.876.543", "0424-7654321",
        1, num_manual_demo, m2_usd, m2_usd * tasa_bcv, m2_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), f"{sorteo_id}45210", hoy,
        "VERDE", f"Pago Móvil validado. Número solicitado [{num_manual_demo}] pre-reservado.", ahora
    ))
    conn.commit()
    c.execute("SELECT id FROM ordenes_v5 WHERE codigo_orden = ?", (cod2,))
    row2 = c.fetchone()
    if row2:
        prereservar_boletos_manuales(sorteo_id, row2[0], [num_manual_demo])

    # Caso 3: Semáforo AMARILLO (3 tickets aleatorios en Pesos COP con ligera variación)
    m3_usd = calcular_total_usd(3, precio_1, precio_promo)
    monto_cop_ligero = round((m3_usd * tasa_cop) - 1000, 0)
    cod3 = f"DEMO-{prefijo_s}-1003"
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v5 (
            sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, modo_asignacion, numeros_solicitados,
            monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, es_demo, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, 'ALEATORIO', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', 1, ?)
    """, (
        sorteo_id, cod3, "Andrés Felipe Contreras (Demo)", "V-24.567.890", "0412-9988776",
        3, m3_usd, m3_usd * tasa_bcv, m3_usd * tasa_cop,
        "Nequi Colombia", "COP", monto_cop_ligero, f"M{sorteo_id}9823", hoy,
        "AMARILLO", "Diferencia mínima de redondeo en Pesos COP (-1.000 COP). Confirmar abono.", ahora
    ))

    # Caso 4: Semáforo ROJO (Intento de fraude reciclando referencia)
    m4_usd = calcular_total_usd(2, precio_1, precio_promo)
    cod4 = f"DEMO-{prefijo_s}-1004"
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v5 (
            sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, modo_asignacion, numeros_solicitados,
            monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, es_demo, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, 'ALEATORIO', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', 1, ?)
    """, (
        sorteo_id, cod4, "Usuario Sospechoso (Demo Fraude)", "V-11.223.344", "0416-1122334",
        2, m4_usd, m4_usd * tasa_bcv, m4_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), f"{sorteo_id}45210", hoy,
        "ROJO", f"ALERTA DE FRAUDE: La referencia #{sorteo_id}45210 ya fue usada en la orden {cod2}.", ahora
    ))

    conn.commit()
    conn.close()

# ==============================================================================
# GENERADOR DE CAPTURE DE PAGO MÓVIL DE MUESTRA (USA LA CUENTA RECEPTORA ACTIVA)
# ==============================================================================
def generar_capture_muestra(monto_bs: float, empresa: str, cuentas: dict, etiqueta_sorteo: str) -> bytes:
    ancho, alto = 430, 725
    img = Image.new("RGB", (ancho, alto), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, ancho, 92], fill=(180, 20, 45))
    f_tit, u_ok = obtener_fuente(20, negrita=True)
    f_sub, _ = obtener_fuente(14, negrita=False)
    f_val, _ = obtener_fuente(16, negrita=True)
    f_big, _ = obtener_fuente(26, negrita=True)

    draw.text((25, 22), texto_seguro("COMPROBANTE PAGO MÓVIL", u_ok), fill=(255, 255, 255), font=f_tit)
    draw.text((25, 54), texto_seguro("Banco de Venezuela • Operación Exitosa", u_ok), fill=(255, 220, 220), font=f_sub)

    draw.rectangle([20, 112, ancho - 20, 675], fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    draw.text((40, 130), "MONTO TRANSFERIDO:", fill=(100, 116, 139), font=f_sub)
    draw.text((40, 152), f"Bs. {monto_bs:,.2f}", fill=(22, 163, 74), font=f_big)

    ref_demo = f"{random.randint(100000, 999999)}"
    fecha_hoy = datetime.now().strftime("%d/%m/%Y %H:%M")

    banco_dest = cuentas.get("pm_banco") or "0134 - Banesco"
    tlf_dest = cuentas.get("pm_telefono") or "0414-7015053"
    titular_dest = cuentas.get("pm_titular") or empresa[:28]

    campos = [
        ("Nro. de Referencia:", ref_demo),
        ("Fecha y Hora:", fecha_hoy),
        ("Banco Origen:", "0102 - Banco de Venezuela"),
        ("Banco Destino:", banco_dest[:32]),
        ("Teléfono Destino:", tlf_dest),
        ("Beneficiario:", titular_dest[:30]),
        ("Concepto:", f"Boletos {etiqueta_sorteo}"[:30]),
        ("Estado:", "APROBADO / LIQUIDADO")
    ]

    y = 212
    for etiqueta, valor in campos:
        draw.line([40, y - 8, ancho - 40, y - 8], fill=(226, 232, 240), width=1)
        draw.text((40, y), texto_seguro(etiqueta, u_ok), fill=(100, 116, 139), font=f_sub)
        draw.text((40, y + 18), texto_seguro(valor, u_ok), fill=(15, 23, 42), font=f_val)
        y += 55

    draw.text((45, 692), texto_seguro("Imagen de prueba OCR • RifaAI Pro", u_ok), fill=(100, 116, 139), font=f_sub)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# MOTOR DE INTELIGENCIA ARTIFICIAL (CONECTADO A LAS CUENTAS RECEPTORAS)
# ==============================================================================
def analizar_comprobante_ia(api_key: str, imagen: Image.Image, monto_bs: float, monto_cop: float, monto_usd: float, cuentas: dict) -> dict:
    lista_cuentas = []
    if cuentas.get("pm_activo"):
        lista_cuentas.append(
            f"- Bolívares (VES / Pago Móvil): Banco {cuentas.get('pm_banco')}, Teléfono {cuentas.get('pm_telefono')}, RIF {cuentas.get('pm_rif')}, Titular: {cuentas.get('pm_titular')}"
        )
    if cuentas.get("cop_activo"):
        lista_cuentas.append(
            f"- Pesos Colombianos (COP): {cuentas.get('cop_metodo')}, Cuenta/Celular {cuentas.get('cop_cuenta')}, Titular: {cuentas.get('cop_titular')}"
        )
    if cuentas.get("usd_activo"):
        lista_cuentas.append(
            f"- Dólares (USD): {cuentas.get('usd_metodo')}, Cuenta/Correo {cuentas.get('usd_cuenta')}, Titular: {cuentas.get('usd_titular')}"
        )
    texto_cuentas_oficiales = "\n".join(lista_cuentas) if lista_cuentas else "No especificadas"

    prompt = f"""
    Eres un auditor financiero experto en comprobantes bancarios de Venezuela y Colombia (Pago Móvil, transferencias, Zelle, Binance, Nequi, Bancolombia).
    Analiza la imagen adjunta y verifica DOS condiciones críticas:

    1. MONTO ESPERADO (tolerancia +-2%):
       - Si pagó en Bolívares (VES): {monto_bs:.2f} Bs
       - Si pagó en Pesos Colombianos (COP): {monto_cop:,.0f} COP
       - Si pagó en Dólares (USD / Zelle / Binance): ${monto_usd:.2f} USD

    2. CUENTAS RECEPTORAS OFICIALES AUTORIZADAS (El dinero debe haber sido enviado a alguna de estas cuentas):
{texto_cuentas_oficiales}

    Fecha de referencia actual: {date.today().isoformat()}.

    Extrae los datos y clasifica el riesgo en un semáforo:
    - "VERDE": Es un comprobante bancario legítimo, nítido, el monto coincide con alguna de las monedas esperadas, tiene número de referencia visible y el destino (banco, teléfono, cuenta o titular) coincide con nuestras cuentas receptoras oficiales (o no las contradice).
    - "AMARILLO": Imagen algo borrosa, monto con ligera diferencia o destino parcialmente visible que requiere revisión visual del supervisor.
    - "ROJO": No es un comprobante de pago, la referencia está cortada/ilegible, muestra operación fallida, el monto es muy inferior o el pago fue enviado a un destinatario/cuenta diferente a nuestras cuentas receptoras oficiales.

    Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
    {{
        "es_comprobante_valido": true,
        "banco_origen": "Nombre del banco o billetera",
        "destino_detectado": "Banco, telefono o titular receptor leido en la imagen",
        "moneda_detectada": "VES",
        "monto_detectado": 0.00,
        "referencia_bancaria": "Ultimos 6 a 8 digitos",
        "fecha_comprobante": "YYYY-MM-DD",
        "semaforo": "VERDE",
        "motivo_alerta": "Explicacion breve del diagnostico en español incluyendo verificacion de cuenta receptora"
    }}
    """
    client = genai.Client(api_key=api_key.strip())
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[imagen, prompt],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1
        )
    )
    return json.loads(response.text)

# ==============================================================================
# GENERADOR DE BOLETO DIGITAL PNG (CON DETALLE DE PREMIOS POR TRIPLE)
# ==============================================================================
def generar_imagen_ticket(orden: dict, empresa: str, cfg_sorteo: dict) -> bytes:
    ancho, alto = 860, 525
    img = Image.new("RGB", (ancho, alto), color=(255, 251, 235))
    draw = ImageDraw.Draw(img)

    draw.rectangle([10, 10, ancho - 10, alto - 10], outline=(217, 119, 6), width=4)
    draw.rectangle([10, 10, ancho - 10, 146], fill=(30, 58, 138))
    draw.line([10, 146, ancho - 10, 146], fill=(245, 158, 11), width=4)

    font_cab_titulo, u_ok = obtener_fuente(25, negrita=True)
    font_cab_linea1, _ = obtener_fuente(16, negrita=True)
    font_cab_linea2, _ = obtener_fuente(14, negrita=True)

    font_md, _ = obtener_fuente(18, negrita=True)
    font_reg, _ = obtener_fuente(16, negrita=False)
    font_sm, _ = obtener_fuente(13, negrita=False)
    font_num, _ = obtener_fuente(26, negrita=True)

    etiqueta_s = cfg_sorteo.get("nombre_sorteo", "Sorteo Oficial")
    premio_rifa = cfg_sorteo.get("premio_principal", "")
    loteria = cfg_sorteo.get("loteria", "")
    fecha_s = cfg_sorteo.get("fecha_sorteo", "")
    hora_s = cfg_sorteo.get("hora_sorteo", "")
    linea_premios_cab, _ = construir_resumen_premios(cfg_sorteo)

    t_cabecera = texto_seguro(f"{empresa.upper()} — {etiqueta_s.upper()}", u_ok)
    t_subcab1 = texto_seguro(f"Sorteo: {premio_rifa[:64]}", u_ok)
    t_subcab2 = texto_seguro(f"Lotería: {loteria}  |  {fecha_s} ({hora_s})", u_ok)
    t_subcab3 = texto_seguro(linea_premios_cab[:88], u_ok)

    dibujar_texto_centrado(draw, ancho, 18, t_cabecera, font_cab_titulo, (254, 243, 199))
    dibujar_texto_centrado(draw, ancho, 54, t_subcab1, font_cab_linea1, (255, 255, 255))
    dibujar_texto_centrado(draw, ancho, 82, t_subcab2, font_cab_linea2, (191, 219, 254))
    dibujar_texto_centrado(draw, ancho, 110, t_subcab3, font_cab_linea2, (253, 230, 138))

    t_part = texto_seguro(f"PARTICIPANTE: {orden['cliente_nombre'].upper()}", u_ok)
    t_doc = texto_seguro(f"Cédula: {orden['cliente_cedula']}   |   Teléfono: {orden['cliente_telefono']}   |   Orden: {orden['codigo_orden']}", u_ok)
    t_pago = texto_seguro(f"Pago Validado: {orden['banco_origen']} (Ref: #{orden['referencia']})", u_ok)

    draw.text((28, 162), t_part, fill=(15, 23, 42), font=font_md)
    draw.text((28, 192), t_doc, fill=(30, 41, 59), font=font_reg)
    draw.text((28, 221), t_pago, fill=(6, 95, 70), font=font_md)

    draw.rectangle([28, 258, 580, 420], fill=(239, 246, 255), outline=(147, 197, 253), width=2)
    etiqueta_modo = "TUS NÚMEROS ELEGIDOS:" if orden.get("modo_asignacion") == "MANUAL" else "TUS NÚMEROS DE LA SUERTE:"
    draw.text((44, 268), texto_seguro(etiqueta_modo, u_ok), fill=(30, 58, 138), font=font_md)

    nums = orden["numeros_asignados"].split(",")
    texto_nums = "   ".join([f"[{n}]" for n in nums])
    if len(texto_nums) > 36:
        mitad = len(nums) // 2
        linea1 = "  ".join([f"[{n}]" for n in nums[:mitad]])
        linea2 = "  ".join([f"[{n}]" for n in nums[mitad:]])
        draw.text((44, 308), linea1, fill=(15, 23, 42), font=font_num)
        draw.text((44, 352), linea2, fill=(15, 23, 42), font=font_num)
    else:
        draw.text((44, 326), texto_nums, fill=(15, 23, 42), font=font_num)

    firma = orden.get("hash_seguridad") or "VALIDO-SATHYA"
    draw.text((28, 442), texto_seguro(f"Sello Digital de Seguridad: {firma[:28]}...", u_ok), fill=(71, 85, 105), font=font_sm)
    draw.text((28, 468), texto_seguro("Sistema RifaAI Pro • Tecnología Producciones e Inversiones Sathya", u_ok), fill=(30, 58, 138), font=font_sm)

    draw.rectangle([604, 164, 826, 420], fill=(255, 255, 255), outline=(217, 119, 6), width=2)
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(f"VALIDO|{empresa}|S{orden.get('sorteo_id', 1)}|{orden['codigo_orden']}|{orden['cliente_cedula']}|{orden['numeros_asignados']}|{firma[:12]}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").resize((198, 198))
    img.paste(qr_img, (616, 174))
    draw.text((626, 386), texto_seguro("ESCANEA PARA VERIFICAR", u_ok), fill=(180, 83, 9), font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# INICIALIZAR BASE DE DATOS
# ==============================================================================
init_db()
cfg_empresa_db = obtener_config_empresa()

# ==============================================================================
# VISTA AISLADA EXCLUSIVA PARA COMPRADORES (?vista=consulta)
# ==============================================================================
def renderizar_vista_consulta_publica():
    emp_nom = cfg_empresa_db.get("nombre_empresa", "Galíndez Motos")
    emp_esl = (cfg_empresa_db.get("eslogan_empresa") or "").strip()
    emp_ubi = cfg_empresa_db.get("ubicacion_empresa", "Santa Bárbara de Barinas")
    emp_rif = cfg_empresa_db.get("rif_empresa", "J-00000000-0")
    emp_tlf = cfg_empresa_db.get("tlf_empresa", "+58 414-7015053")

    bloque_esl = f'<div class="empresa-eslogan">({emp_esl})</div>' if emp_esl else ''
    st.markdown(
        '<div class="empresa-header">'
        '<div class="sorteo-pill-header">🔍 PORTAL OFICIAL DE VERIFICACIÓN DE BOLETOS</div>'
        f'<div class="empresa-titulo">{emp_nom}</div>'
        f'{bloque_esl}'
        f'<div class="empresa-rif-ciudad">RIF {emp_rif} - {emp_ubi}</div>'
        f'<div class="empresa-tlfs">Atención al Participante: {emp_tlf}</div>'
        '</div>',
        unsafe_allow_html=True
    )

    # Resumen informativo sobrio de los sorteos activos
    with st.expander("📋 Ver Información de los Sorteos Oficiales Activos", expanded=True):
        for sid in [1, 2, 3]:
            cfg_s = obtener_config_sorteo(sid)
            if cfg_s:
                tot_n = int(cfg_s.get("total_numeros", 1000))
                rango_s = "000 al 999" if tot_n == 1000 else ("0000 al 9999" if tot_n == 10000 else "00000 al 99999")
                linea_pr, _ = construir_resumen_premios(cfg_s)
                st.markdown(
                    f"<div class='consulta-sorteo-card'>"
                    f"<b>🎟️ {cfg_s.get('nombre_sorteo')}</b> — <b>{cfg_s.get('premio_principal')}</b><br>"
                    f"🎱 Lotería: <b>{cfg_s.get('loteria')}</b> &nbsp;|&nbsp; 📅 {cfg_s.get('fecha_sorteo')} ({cfg_s.get('hora_sorteo')}) &nbsp;|&nbsp; Rango: {rango_s}<br>"
                    f"🏅 {linea_pr}"
                    f"</div>",
                    unsafe_allow_html=True
                )

    st.subheader("🔎 Consulta y Descarga tu Boleto Oficial con Código QR")
    col_q1, col_q2 = st.columns([2.1, 1.2], gap="medium")
    with col_q1:
        busqueda_pub = st.text_input(
            "Ingresa tu Cédula de Identidad o Teléfono registrado:",
            placeholder="Ej: V-19.234.567 o 0414-7123456"
        )
    with col_q2:
        opciones_filtro_sorteo = ["Todos los sorteos activos"] + [
            f"Sorteo {sid}: {obtener_config_sorteo(sid).get('nombre_sorteo', f'Sorteo {sid}')}"
            for sid in [1, 2, 3]
        ]
        filtro_sorteo_pub = st.selectbox("Filtrar por sorteo:", options=opciones_filtro_sorteo)

    if busqueda_pub:
        termino_limpio = re.sub(r"[^0-9A-Za-z]", "", busqueda_pub).upper()
        if len(termino_limpio) < 5:
            st.warning("⚠️ Por seguridad y privacidad, ingresa al menos 5 dígitos de tu Cédula o Teléfono para consultar tus boletos.")
        else:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()

            query_sql = """
                SELECT id, sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
                       banco_origen, referencia, modo_asignacion, numeros_asignados, hash_seguridad
                FROM ordenes_v5
                WHERE estado = 'APROBADO'
                  AND (
                      REPLACE(REPLACE(REPLACE(UPPER(cliente_cedula), '.', ''), '-', ''), ' ', '') LIKE ?
                      OR REPLACE(REPLACE(REPLACE(cliente_telefono, '-', ''), ' ', ''), '+', '') LIKE ?
                  )
            """
            params = [f"%{termino_limpio}%", f"%{termino_limpio}%"]

            if filtro_sorteo_pub != "Todos los sorteos activos":
                sid_filtro = int(filtro_sorteo_pub.split(":")[0].replace("Sorteo", "").strip())
                query_sql += " AND sorteo_id = ?"
                params.append(sid_filtro)

            query_sql += " ORDER BY sorteo_id ASC, id DESC"
            c.execute(query_sql, params)
            resultados_pub = [dict(row) for row in c.fetchall()]
            conn.close()

            if resultados_pub:
                st.success(f"🎉 Se encontraron **{len(resultados_pub)}** boleto(s) confirmado(s) y validado(s):")
                for r in resultados_pub:
                    cfg_r = obtener_config_sorteo(int(r.get("sorteo_id", 1)))
                    with st.container(border=True):
                        st.markdown(
                            f"### 🎟️ {cfg_r.get('nombre_sorteo', 'Sorteo Oficial')} — Orden `{r['codigo_orden']}`\n"
                            f"**Participante:** {r['cliente_nombre']} &nbsp;|&nbsp; "
                            f"**Números Confirmados:** **`{r['numeros_asignados']}`**"
                        )
                        img_ticket_pub = generar_imagen_ticket(r, emp_nom, cfg_r)
                        st.image(img_ticket_pub, use_container_width=True)
                        st.download_button(
                            label=f"⬇️ Descargar Boleto Digital QR ({r['codigo_orden']})",
                            data=img_ticket_pub,
                            file_name=f"Boleto_{emp_nom.replace(' ', '')}_{r['codigo_orden']}.png",
                            mime="image/png",
                            key=f"dl_pub_{r['id']}",
                            use_container_width=True,
                            type="primary"
                        )
            else:
                st.info(
                    "ℹ️ No se encontraron boletos aprobados asociados a ese número de Cédula o Teléfono en el sorteo seleccionado. "
                    "Si acabas de enviar tu comprobante, por favor aguarda unos minutos mientras nuestro equipo valida el pago."
                )

    st.markdown(
        f"<div class='consulta-footer'>"
        f"🔒 Portal de Verificación Oficial • <b>{emp_nom}</b><br>"
        f"Tecnología RifaAI Pro • Producciones e Inversiones Sathya"
        f"</div>",
        unsafe_allow_html=True
    )

if ES_VISTA_CONSULTA:
    renderizar_vista_consulta_publica()
    st.stop()

# ==============================================================================
# APLICACIÓN OPERATIVA COMPLETA (CUANDO NO ES ?vista=consulta)
# ==============================================================================
cuentas_activas = obtener_cuentas_receptoras()

# ==============================================================================
# BARRA LATERAL: SELECTOR DE SORTEO ACTIVO (1-3), CONFIGURACIÓN Y LICENCIA
# ==============================================================================
with st.sidebar:
    st.markdown("## 🎯 Sorteo Activo (Hasta 3 Simultáneos)")
    sorteo_activo_id = st.radio(
        "Selecciona el sorteo que deseas operar:",
        options=[1, 2, 3],
        format_func=lambda sid: f"🎟️ {obtener_config_sorteo(sid).get('nombre_sorteo', f'Sorteo {sid}')}",
        horizontal=False
    )

    cfg_actual = obtener_config_sorteo(sorteo_activo_id)

    st.divider()
    st.markdown("## 🏢 Datos de la Empresa")
    nombre_empresa = st.text_input("Nombre Comercial", value=cfg_empresa_db.get("nombre_empresa", "Galíndez Motos"))
    eslogan_empresa = st.text_input("Eslogan (Opcional)", value=cfg_empresa_db.get("eslogan_empresa", "Alegrando Corazones ❤️"))
    ubicacion_empresa = st.text_input("Ciudad / Ubicación", value=cfg_empresa_db.get("ubicacion_empresa", "Santa Bárbara de Barinas"))
    rif_empresa = st.text_input("RIF", value=cfg_empresa_db.get("rif_empresa", "J-00000000-0"))
    tlf_empresa = st.text_input("Teléfonos de Atención", value=cfg_empresa_db.get("tlf_empresa", "+58 414-7015053"))

    if (
        nombre_empresa.strip() != cfg_empresa_db.get("nombre_empresa")
        or eslogan_empresa.strip() != cfg_empresa_db.get("eslogan_empresa")
        or ubicacion_empresa.strip() != cfg_empresa_db.get("ubicacion_empresa")
        or rif_empresa.strip() != cfg_empresa_db.get("rif_empresa")
        or tlf_empresa.strip() != cfg_empresa_db.get("tlf_empresa")
    ):
        guardar_config_empresa({
            "nombre_empresa": nombre_empresa.strip() or "Galíndez Motos",
            "eslogan_empresa": eslogan_empresa.strip(),
            "ubicacion_empresa": ubicacion_empresa.strip(),
            "rif_empresa": rif_empresa.strip(),
            "tlf_empresa": tlf_empresa.strip()
        })

    st.divider()
    st.markdown(f"## 🚙 Configuración del Sorteo #{sorteo_activo_id}")
    with st.form(f"form_config_sorteo_{sorteo_activo_id}"):
        nombre_sorteo_in = st.text_input("Identificador del Sorteo:", value=cfg_actual.get("nombre_sorteo", f"Sorteo {sorteo_activo_id}"))
        premio_rifa_in = st.text_input("Título / Resumen del Premio:", value=cfg_actual.get("premio_principal", ""))
        loteria_ref_in = st.text_input("Por Lotería de:", value=cfg_actual.get("loteria", ""))

        col_fh1, col_fh2 = st.columns(2)
        with col_fh1:
            fecha_sorteo_in = st.text_input("Fecha:", value=cfg_actual.get("fecha_sorteo", ""))
        with col_fh2:
            hora_sorteo_in = st.text_input("Hora:", value=cfg_actual.get("hora_sorteo", ""))

        opciones_rango = [
            "1,000 Números (Rango 000 al 999)",
            "10,000 Números (Rango 0000 al 9999)",
            "100,000 Números (Rango 00000 al 99999)"
        ]
        tot_guardado = int(cfg_actual.get("total_numeros", 1000))
        idx_rango = 0 if tot_guardado == 1000 else (1 if tot_guardado == 10000 else 2)
        opcion_rango_in = st.selectbox(
            "Cantidad y Rango de Números",
            options=opciones_rango,
            index=idx_rango
        )
        if "1,000" in opcion_rango_in:
            nuevo_tot_nros = 1000
        elif "10,000" in opcion_rango_in:
            nuevo_tot_nros = 10000
        else:
            nuevo_tot_nros = 100000

        st.markdown("#### 🏆 Premios y Asignación por Triple")
        num_premios_in = st.selectbox(
            "¿Cuántos premios activos tiene este sorteo?",
            options=[1, 2, 3],
            index=max(0, min(2, int(cfg_actual.get("num_premios", 3)) - 1))
        )

        p1_desc_in = st.text_input("Premio 1:", value=cfg_actual.get("p1_desc", ""))
        p1_triple_in = st.text_input("Adjudicado a (Premio 1):", value=cfg_actual.get("p1_triple", "Triple A"))

        p2_desc_in = st.text_input("Premio 2 (si aplica):", value=cfg_actual.get("p2_desc", ""))
        p2_triple_in = st.text_input("Adjudicado a (Premio 2):", value=cfg_actual.get("p2_triple", "Triple B"))

        p3_desc_in = st.text_input("Premio 3 (si aplica):", value=cfg_actual.get("p3_desc", ""))
        p3_triple_in = st.text_input("Adjudicado a (Premio 3):", value=cfg_actual.get("p3_triple", "Triple C"))

        st.markdown("#### 💵 Tarifas y Tasas de este Sorteo")
        col_p1, col_p2 = st.columns(2)
        with col_p1:
            precio_1_in = st.number_input("1 Ticket ($)", min_value=1.0, value=float(cfg_actual.get("precio_1", 55.0)), step=1.0)
        with col_p2:
            precio_promo_in = st.number_input("2+ Tickets c/u ($)", min_value=1.0, value=float(cfg_actual.get("precio_promo", 50.0)), step=1.0)

        col_t1, col_t2 = st.columns(2)
        with col_t1:
            tasa_bcv_in = st.number_input("Tasa Bs / $", min_value=1.0, value=float(cfg_actual.get("tasa_bcv", 65.50)), step=0.5)
        with col_t2:
            tasa_cop_in = st.number_input("Tasa COP / $", min_value=100.0, value=float(cfg_actual.get("tasa_cop", 4200.0)), step=50.0)

        btn_guardar_sorteo = st.form_submit_button(f"💾 Guardar Datos del Sorteo #{sorteo_activo_id}", type="primary", use_container_width=True)
        if btn_guardar_sorteo:
            guardar_config_sorteo(sorteo_activo_id, {
                "nombre_sorteo": nombre_sorteo_in.strip() or f"Sorteo {sorteo_activo_id}",
                "premio_principal": premio_rifa_in.strip(),
                "loteria": loteria_ref_in.strip(),
                "fecha_sorteo": fecha_sorteo_in.strip(),
                "hora_sorteo": hora_sorteo_in.strip(),
                "total_numeros": nuevo_tot_nros,
                "precio_1": precio_1_in,
                "precio_promo": precio_promo_in,
                "tasa_bcv": tasa_bcv_in,
                "tasa_cop": tasa_cop_in,
                "num_premios": num_premios_in,
                "p1_desc": p1_desc_in.strip(),
                "p1_triple": p1_triple_in.strip(),
                "p2_desc": p2_desc_in.strip(),
                "p2_triple": p2_triple_in.strip(),
                "p3_desc": p3_desc_in.strip(),
                "p3_triple": p3_triple_in.strip()
            })
            st.success(f"✅ Configuración del Sorteo #{sorteo_activo_id} guardada.")
            st.rerun()

    cfg_actual = obtener_config_sorteo(sorteo_activo_id)
    etiqueta_sorteo = cfg_actual["nombre_sorteo"]
    premio_rifa = cfg_actual["premio_principal"]
    loteria_ref = cfg_actual["loteria"]
    fecha_sorteo = cfg_actual["fecha_sorteo"]
    hora_sorteo = cfg_actual["hora_sorteo"]
    total_numeros = int(cfg_actual["total_numeros"])
    etiqueta_rango = "000 al 999" if total_numeros == 1000 else ("0000 al 9999" if total_numeros == 10000 else "00000 al 99999")
    precio_1_ticket = float(cfg_actual["precio_1"])
    precio_promo_2 = float(cfg_actual["precio_promo"])
    tasa_bcv = float(cfg_actual["tasa_bcv"])
    tasa_cop = float(cfg_actual["tasa_cop"])
    linea_premios_cab, bloque_premios_wa = construir_resumen_premios(cfg_actual)

    num_operadores = st.number_input(
        "Nro. de Operadores actuales (WhatsApp)",
        min_value=2,
        max_value=20,
        value=5,
        step=1
    )

    st.divider()
    st.markdown("## ⚙️ Conexión IA y Separación Demo / Real")
    clave_secreta = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
    api_key = st.text_input(
        "🔑 API Key Google Gemini",
        value=clave_secreta,
        type="password",
        help="Opcional en modo demo. Úsala para leer captures reales con IA."
    )

    if st.button(f"📥 Cargar Escenarios Demo en Sorteo #{sorteo_activo_id}", use_container_width=True):
        cargar_escenarios_demo(sorteo_activo_id, cfg_actual)
        st.success(f"¡4 escenarios de prueba cargados en {etiqueta_sorteo}!")
        st.rerun()

    if st.button("🧹 Limpiar Solo Datos Demo (Conservar Operación Real)", use_container_width=True):
        limpiar_solo_datos_demo()
        st.success("✅ Datos de demostración eliminados. Las ventas reales siguen intactas.")
        st.rerun()

    st.divider()
    st.markdown("### 🔐 Control de Licencia (Sathya)")
    licencia_activa = st.toggle("Licencia Comercial Activa (30 días)", value=True)
    if licencia_activa:
        st.success("Estado: ACTIVA • Ventas habilitadas")
    else:
        st.error("Estado: VENCIDA • Ventas congeladas (Histórico intacto)")

    confirmar_reset = st.checkbox("Confirmar reinicio total (Demo + Real)", value=False)
    if st.button("🗑️ Reiniciar TODA la Base de Datos", use_container_width=True, disabled=not confirmar_reset):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM ordenes_v5")
        c.execute("UPDATE boletos_v5 SET estado = 'DISPONIBLE', orden_id = NULL")
        conn.commit()
        conn.close()
        st.rerun()

# ==============================================================================
# 1. CINTILLO AMARILLO DE AUTORÍA + INDICADOR DE MODO DEMO VS OPERACIÓN REAL
# 2. ENCABEZADO CORPORATIVO CENTRADO CON PREMIOS POR TRIPLE
# ==============================================================================
total_demos_activas = contar_ordenes_demo()
eslogan_limpio = eslogan_empresa.strip()
bloque_eslogan = f'<div class="empresa-eslogan">({eslogan_limpio})</div>' if eslogan_limpio else ''

if total_demos_activas > 0:
    banner_entorno = (
        f'<div class="cintillo-modo-demo">'
        f'🧪 ENTORNO MIXTO / DEMOSTRACIÓN: Hay {total_demos_activas} orden(es) de prueba etiquetadas como [DEMO]. '
        f'Usa el botón «🧹 Limpiar Solo Datos Demo» en la barra lateral para dejar solo la operación real.'
        f'</div>'
    )
else:
    banner_entorno = (
        '<div class="cintillo-modo-real">'
        '✅ OPERACIÓN REAL LIMPIA: Sin datos de prueba cargados en el sistema.'
        '</div>'
    )

html_cabecera = (
    '<div class="cintillo-autor">'
    '<div>🎟️ RifaAI Pro — Automatización Inteligente Multi-Rifa (Hasta 3 Sorteos Simultáneos)</div>'
    '<div>Auditoría OCR + Control Antifraude • Producciones e Inversiones Sathya</div>'
    '</div>'
    f'{banner_entorno}'
    '<div class="empresa-header">'
    f'<div class="sorteo-pill-header">🎯 OPERANDO: {etiqueta_sorteo.upper()} (ID #{sorteo_activo_id})</div>'
    f'<div class="empresa-titulo">{nombre_empresa}</div>'
    f'{bloque_eslogan}'
    f'<div class="empresa-rif-ciudad">RIF {rif_empresa} - {ubicacion_empresa}</div>'
    f'<div class="empresa-tlfs">Tlfs.: {tlf_empresa}</div>'
    '<div class="sorteo-banner">'
    f'🏆 <b>Sorteo de:</b> {premio_rifa}<br>'
    f'🎱 <b>Por Lotería de:</b> {loteria_ref} &nbsp;|&nbsp; '
    f'📅 <b>Fecha:</b> {fecha_sorteo} &nbsp;|&nbsp; ⏰ <b>Hora:</b> {hora_sorteo} &nbsp;|&nbsp; '
    f'🎟️ <b>Emisión:</b> {total_numeros:,} Nros. ({etiqueta_rango})'
    f'<div class="premios-triples-strip">🏅 {linea_premios_cab}</div>'
    '</div>'
    '</div>'
)
st.markdown(html_cabecera, unsafe_allow_html=True)

# ==============================================================================
# INTERRUPTOR DE VIGILANCIA EN VIVO + BOTÓN MATRIZ DE BOLETOS + ESCUCHAR REPORTE
# ==============================================================================
if "voz_trigger_count" not in st.session_state:
    st.session_state["voz_trigger_count"] = 0
if "mostrar_matriz" not in st.session_state:
    st.session_state["mostrar_matriz"] = False
if "matriz_zoom" not in st.session_state:
    st.session_state["matriz_zoom"] = 100

col_top_vig, col_top_mat, col_top_voz = st.columns([1.45, 1.0, 1.0], gap="medium")
with col_top_vig:
    modo_vigilancia = st.toggle(
        "📡 Modo Vigilancia en Vivo (15s)",
        value=False,
        help="Actívalo para monitorear ventas y órdenes entrantes en tiempo real sin tocar la pantalla. Apágalo mientras escribes o editas datos."
    )
with col_top_mat:
    etiqueta_btn_matriz = "✖️ Cerrar Matriz de Boletos" if st.session_state["mostrar_matriz"] else "🔢 Matriz de Boletos"
    if st.button(
        etiqueta_btn_matriz,
        use_container_width=True,
        help="Muestra la cuadrícula visual de números vendidos (rojo) y disponibles (negro) con zoom +/- y resumen de cierre."
    ):
        st.session_state["mostrar_matriz"] = not st.session_state["mostrar_matriz"]
        st.rerun()
with col_top_voz:
    btn_escuchar_reporte = st.button(
        "🔊 Escuchar Reporte",
        type="primary",
        use_container_width=True,
        help="Genera y lee en voz alta en español latinoamericano el resumen actual del sorteo seleccionado."
    )

# ==============================================================================
# PANEL DESPLEGABLE: MATRIZ DE BOLETOS + RESUMEN DE CIERRE + ZOOM +/- + SCROLL
# ==============================================================================
if st.session_state.get("mostrar_matriz", False):
    boletos_matriz = obtener_boletos_sorteo_matriz(sorteo_activo_id)
    total_mat = len(boletos_matriz)
    vendidos_mat = sum(1 for _, est, _, _ in boletos_matriz if est == "PAGADO")
    apartados_mat = sum(1 for _, est, _, _ in boletos_matriz if est == "APARTADO")
    disponibles_mat = sum(1 for _, est, _, _ in boletos_matriz if est == "DISPONIBLE")
    faltan_cierre = total_mat - vendidos_mat
    avance_pct = round((vendidos_mat / total_mat) * 100, 1) if total_mat > 0 else 0.0

    st.markdown("<div class='matriz-panel-wrapper'>", unsafe_allow_html=True)

    st.markdown(
        f"<div class='matriz-resumen-bar'>"
        f"<span class='matriz-stat-total'>🎟️ {etiqueta_sorteo} — Total: {total_mat:,}</span>"
        f"<span class='matriz-stat-vendido'>🔴 Vendidos: {vendidos_mat:,} ({avance_pct}%)</span>"
        f"<span class='matriz-stat-apartado'>⏳ Apartados: {apartados_mat:,}</span>"
        f"<span class='matriz-stat-disponible'>⬛ Disponibles: {disponibles_mat:,}</span>"
        f"<span class='matriz-stat-cierre'>🏁 Faltan para cierre: {faltan_cierre:,}</span>"
        f"</div>",
        unsafe_allow_html=True
    )

    col_mf1, col_mf2, col_mz_menos, col_mz_info, col_mz_mas = st.columns([2.1, 1.5, 0.55, 0.9, 0.55], gap="small")

    with col_mf1:
        filtro_matriz = st.radio(
            "Filtrar vista de números:",
            options=["Todos", "Solo vendidos / apartados", "Solo disponibles"],
            horizontal=True,
            label_visibility="collapsed"
        )

    with col_mf2:
        if total_mat > 1000:
            num_bloques = (total_mat + 999) // 1000
            digitos_b = len(str(total_mat - 1))
            opciones_bloques = [
                f"Bloque {b+1}: {b*1000:0{digitos_b}d} al {min((b+1)*1000 - 1, total_mat - 1):0{digitos_b}d}"
                for b in range(num_bloques)
            ]
            bloque_sel = st.selectbox("Rango visible:", opciones_bloques, label_visibility="collapsed")
            idx_bloque = opciones_bloques.index(bloque_sel)
            boletos_visibles = boletos_matriz[idx_bloque * 1000 : (idx_bloque + 1) * 1000]
        else:
            st.markdown(
                f"<div style='padding-top:6px; font-weight:700; color:#1e3a8a; font-size:14.5px;'>"
                f"📋 Rango completo: {etiqueta_rango}"
                f"</div>",
                unsafe_allow_html=True
            )
            boletos_visibles = boletos_matriz

    with col_mz_menos:
        if st.button("➖", key="zoom_menos_mat", use_container_width=True, help="Reducir tamaño de la cuadrícula"):
            st.session_state["matriz_zoom"] = max(65, st.session_state["matriz_zoom"] - 15)
            st.rerun()

    with col_mz_info:
        st.markdown(
            f"<div style='text-align:center; padding-top:7px; font-weight:800; color:#0f172a; font-size:14px;'>"
            f"🔍 {st.session_state['matriz_zoom']}%"
            f"</div>",
            unsafe_allow_html=True
        )

    with col_mz_mas:
        if st.button("➕", key="zoom_mas_mat", use_container_width=True, help="Ampliar tamaño de la cuadrícula"):
            st.session_state["matriz_zoom"] = min(190, st.session_state["matriz_zoom"] + 15)
            st.rerun()

    st.markdown(
        "<div class='matriz-leyenda'>"
        "<span><i class='leyenda-chip-vendido'></i>Vendido / Pagado (Rojo)</span>"
        "<span><i class='leyenda-chip-apartado'></i>Apartado en Revisión (Rojo / Ámbar)</span>"
        "<span><i class='leyenda-chip-disponible'></i>Disponible (Negro / Oscuro)</span>"
        "<span style='color:#475569; font-weight:600;'>↔️ Desliza horizontal o verticalmente dentro del recuadro</span>"
        "</div>",
        unsafe_allow_html=True
    )

    if filtro_matriz == "Solo vendidos / apartados":
        boletos_filtrados = [b for b in boletos_visibles if b[1] in ("PAGADO", "APARTADO")]
    elif filtro_matriz == "Solo disponibles":
        boletos_filtrados = [b for b in boletos_visibles if b[1] == "DISPONIBLE"]
    else:
        boletos_filtrados = boletos_visibles

    escala = st.session_state["matriz_zoom"] / 100.0
    celda_min_w = max(38, int(round(56 * escala)))
    fuente_px = max(11, int(round(15 * escala)))
    pad_v = max(4, int(round(8 * escala)))
    pad_h = max(3, int(round(6 * escala)))
    gap_px = max(3, int(round(5 * escala)))

    if not boletos_filtrados:
        st.info("No hay números que coincidan con el filtro seleccionado en este bloque.")
    else:
        celdas_html = []
        for num, est, cli_nom, cod_ord in boletos_filtrados:
            if est == "PAGADO":
                estilo_celda = (
                    "background-color:#fee2e2; color:#dc2626; border:1.5px solid #dc2626; font-weight:800;"
                )
                tooltip = f"Número {num} — VENDIDO a {cli_nom} ({cod_ord})"
            elif est == "APARTADO":
                estilo_celda = (
                    "background-color:#ffedd5; color:#b91c1c; border:1.5px dashed #dc2626; font-weight:800;"
                )
                tooltip = f"Número {num} — APARTADO EN REVISIÓN ({cli_nom} | {cod_ord})"
            else:
                estilo_celda = (
                    "background-color:#ffffff; color:#0f172a; border:1px solid #94a3b8; font-weight:700;"
                )
                tooltip = f"Número {num} — DISPONIBLE"

            celdas_html.append(
                f"<div title='{tooltip}' style='{estilo_celda} "
                f"text-align:center; border-radius:6px; padding:{pad_v}px {pad_h}px; "
                f"font-size:{fuente_px}px; font-family:monospace; user-select:all;'>"
                f"{num}</div>"
            )

        html_matriz_scroll = (
            f"<div style='width:100%; max-height:430px; overflow:auto; "
            f"border:1.5px solid #cbd5e1; border-radius:10px; padding:10px; background-color:#f8fafc;'>"
            f"<div style='display:grid; grid-template-columns:repeat(auto-fill, minmax({celda_min_w}px, 1fr)); "
            f"gap:{gap_px}px; min-width:max-content;'>"
            f"{''.join(celdas_html)}"
            f"</div>"
            f"</div>"
        )
        st.markdown(html_matriz_scroll, unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)

if btn_escuchar_reporte:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ? AND estado = 'PAGADO'", (sorteo_activo_id,))
    vendidos_voz = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ? AND estado = 'APARTADO'", (sorteo_activo_id,))
    apartados_voz = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM ordenes_v5 WHERE sorteo_id = ? AND estado = 'EN_REVISION'", (sorteo_activo_id,))
    pendientes_voz = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v5 WHERE sorteo_id = ? AND estado = 'APROBADO'", (sorteo_activo_id,))
    recaudado_usd_voz = c.fetchone()[0]
    conn.close()

    rec_bs_voz = recaudado_usd_voz * tasa_bcv
    texto_rep = construir_texto_reporte_voz(
        nombre_empresa,
        etiqueta_sorteo,
        premio_rifa,
        vendidos_voz,
        apartados_voz,
        total_numeros,
        pendientes_voz,
        recaudado_usd_voz,
        rec_bs_voz
    )
    st.session_state["voz_trigger_count"] += 1
    st.session_state["reporte_voz_texto"] = texto_rep
    st.session_state["reporte_voz_audio"] = generar_audio_latino_gtts(texto_rep)

if st.session_state.get("reporte_voz_texto"):
    audio_mp3 = st.session_state.get("reporte_voz_audio")
    if audio_mp3:
        st.audio(audio_mp3, format="audio/mp3", autoplay=True)
    else:
        renderizar_reproductor_voz_latina(
            st.session_state["reporte_voz_texto"],
            st.session_state["voz_trigger_count"]
        )

    st.markdown(
        f"<div class='reporte-voz-box'>🗣️ <b>Resumen del Reporte Ejecutivo ({etiqueta_sorteo}):</b><br>{st.session_state['reporte_voz_texto']}</div>",
        unsafe_allow_html=True
    )

intervalo_refresco = "15s" if modo_vigilancia else None

def _renderizar_metricas_contenido():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ? AND estado = 'PAGADO'", (sorteo_activo_id,))
    vendidos = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM boletos_v5 WHERE sorteo_id = ? AND estado = 'APARTADO'", (sorteo_activo_id,))
    apartados = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM ordenes_v5 WHERE sorteo_id = ? AND estado = 'EN_REVISION'", (sorteo_activo_id,))
    pendientes = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v5 WHERE sorteo_id = ? AND estado = 'APROBADO'", (sorteo_activo_id,))
    recaudado_usd = c.fetchone()[0]
    conn.close()

    rec_bs = recaudado_usd * tasa_bcv
    rec_cop = recaudado_usd * tasa_cop
    ahorro_pct = round((1 - (1 / num_operadores)) * 100)

    hora_sync_ve = formatear_hora_12h(obtener_hora_venezuela().time(), incluir_segundos=True)
    estado_texto = "🟢 Vigilancia activa (refresco cada 15s)" if modo_vigilancia else "⏸️ Actualización manual"
    st.markdown(
        f"<div class='vigilancia-badge'>🎯 {etiqueta_sorteo} &nbsp;|&nbsp; {estado_texto} &nbsp;|&nbsp; "
        f"🕒 Última actualización (Hora Venezuela): <b>{hora_sync_ve}</b></div>",
        unsafe_allow_html=True
    )

    fila1_col1, fila1_col2 = st.columns(2)
    with fila1_col1:
        st.metric(
            label=f"Boletos Vendidos (Rango {etiqueta_rango})",
            value=f"{vendidos:,} / {total_numeros:,}"
        )
        if apartados > 0:
            st.markdown(f"<span style='color:#92400e; font-size:14.5px; font-weight:600;'>⏳ {apartados} número(s) pre-reservados en revisión</span>", unsafe_allow_html=True)
    with fila1_col2:
        st.metric(
            label="Órdenes por Aprobar (Semáforo)",
            value=f"{pendientes}"
        )

    fila2_col1, fila2_col2 = st.columns(2)
    with fila2_col1:
        st.metric(
            label="Recaudación Validada",
            value=f"${recaudado_usd:,.2f} USD"
        )
        st.markdown(f"<span style='color:#1f2937; font-size:15px;'>({rec_bs:,.2f} Bs / {rec_cop:,.0f} COP)</span>", unsafe_allow_html=True)
    with fila2_col2:
        st.metric(
            label="Ahorro Operativo Estimado",
            value=f"{ahorro_pct}% (1 vs {num_operadores} Operadores)"
        )

if hasattr(st, "fragment"):
    @st.fragment(run_every=intervalo_refresco)
    def bloque_metricas_vivo():
        _renderizar_metricas_contenido()
    bloque_metricas_vivo()
else:
    _renderizar_metricas_contenido()

st.divider()

# ==============================================================================
# PESTAÑAS PRINCIPALES (5 PESTAÑAS)
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📱 1. Toma de Pedidos / Cliente",
    "🚦 2. Panel Supervisor (1-Clic)",
    "🔍 3. Buscador Público",
    "📘 4. Manuales de Uso",
    "⚙️ 5. Cuentas y WhatsApp"
])

# ==============================================================================
# PESTAÑA 1: TOMA DE PEDIDOS / SIMULADOR DE CLIENTE + SELECCIÓN MANUAL O AZAR
# ==============================================================================
with tab1:
    if not licencia_activa:
        st.error("⛔ **LICENCIA VENCIDA:** El módulo de recepción de nuevas ventas está pausado por falta de renovación. Tus datos históricos en las pestañas 2 y 3 siguen intactos.")
    else:
        col_form, col_ia = st.columns([1, 1], gap="large")

        with col_form:
            st.subheader(f"Registro de Participante — {etiqueta_sorteo}")
            tipo_registro = st.radio(
                "🏷️ Tipo de operación:",
                options=["✅ Venta Real", "🧪 Prueba / Simulación Demo"],
                horizontal=True
            )
            es_orden_demo = 1 if "Demo" in tipo_registro else 0

            nombre = st.text_input("Nombre y Apellido", placeholder="Ej: Carlos Pérez")
            cedula = st.text_input("Cédula de Identidad", placeholder="Ej: V-18.456.789")
            telefono = st.text_input("WhatsApp", placeholder="Ej: 0414-7015053")
            cantidad = st.number_input(
                f"Cantidad de boletos (1 = ${precio_1_ticket:.0f} | 2+ = ${precio_promo_2:.0f} c/u)",
                min_value=1,
                max_value=100,
                value=2
            )

            modo_asignacion_ui = st.radio(
                "🎯 Modo de asignación de números:",
                options=[
                    "🎲 Aleatorio por el sistema",
                    "🔢 Solicitado por el cliente"
                ],
                horizontal=True
            )

            numeros_manuales_validos = []
            completar_faltantes_azar = True
            bloqueo_manual = False

            if "Solicitado por el cliente" in modo_asignacion_ui:
                digitos_ej = len(str(total_numeros - 1))
                ejemplo_fmt = ", ".join([f"{n:0{digitos_ej}d}" for n in [7, 123][:int(cantidad)]])
                entrada_manual = st.text_input(
                    f"Ingresa los números deseados (Rango {etiqueta_rango}, separados por coma):",
                    placeholder=f"Ej: {ejemplo_fmt}"
                )
                completar_faltantes_azar = st.checkbox(
                    "Si ingresas menos números que la cantidad comprada, completar el resto al azar",
                    value=True
                )

                eval_manual = evaluar_numeros_solicitados(sorteo_activo_id, entrada_manual, total_numeros)
                numeros_manuales_validos = eval_manual["disponibles"]

                if eval_manual["invalidos"]:
                    st.error(f"❌ Valores no numéricos ignorados: {', '.join(eval_manual['invalidos'])}")
                if eval_manual["fuera_de_rango"]:
                    st.error(f"❌ Números fuera del rango ({etiqueta_rango}): {', '.join(eval_manual['fuera_de_rango'])}")
                if eval_manual["ocupados"]:
                    detalle_oc = ", ".join([f"[{n}] ({est})" for n, est in eval_manual["ocupados"]])
                    st.error(f"⛔ Números ya ocupados en {etiqueta_sorteo}: {detalle_oc}. Elige otros disponibles.")
                    bloqueo_manual = True
                if numeros_manuales_validos:
                    st.success(f"✅ Disponibles para pre-reservar en {etiqueta_sorteo}: **{', '.join([f'[{n}]' for n in numeros_manuales_validos])}**")

                if len(numeros_manuales_validos) > cantidad:
                    st.warning(f"⚠️ Ingresaste {len(numeros_manuales_validos)} números pero la compra es por {cantidad} boleto(s). Ajusta la cantidad o quita números.")
                    bloqueo_manual = True
                elif len(numeros_manuales_validos) < cantidad and not completar_faltantes_azar:
                    st.warning(f"⚠️ Faltan {cantidad - len(numeros_manuales_validos)} número(s) por elegir o activa la opción de completar al azar.")
                    bloqueo_manual = True

            monto_total_usd = calcular_total_usd(cantidad, precio_1_ticket, precio_promo_2)
            monto_total_bs = monto_total_usd * tasa_bcv
            monto_total_cop = monto_total_usd * tasa_cop

            tarifa_aplicada = f"Tarifa Individual (${precio_1_ticket:.0f})" if cantidad == 1 else f"Tarifa Promo (${precio_promo_2:.0f} c/u)"
            st.info(
                f"💰 **Total a transferir ({tarifa_aplicada}):** **`${monto_total_usd:,.2f} USD`**\n\n"
                f"• Pago Móvil: **`{monto_total_bs:,.2f} Bs`**\n"
                f"• Nequi / Bancolombia: **`{monto_total_cop:,.0f} COP`**"
            )

            lineas_cuentas_html = ["<b>🏦 Cuentas Receptoras Oficiales (Configuradas en Pestaña 5):</b>"]
            if cuentas_activas.get("pm_activo"):
                lineas_cuentas_html.append(
                    f"• <b>Pago Móvil (Bs):</b> {cuentas_activas.get('pm_banco')} | Tlf: <b>{cuentas_activas.get('pm_telefono')}</b> | RIF: {cuentas_activas.get('pm_rif')} ({cuentas_activas.get('pm_titular')})"
                )
            if cuentas_activas.get("cop_activo"):
                lineas_cuentas_html.append(
                    f"• <b>Pesos (COP):</b> {cuentas_activas.get('cop_metodo')} | Cuenta: <b>{cuentas_activas.get('cop_cuenta')}</b> ({cuentas_activas.get('cop_titular')})"
                )
            if cuentas_activas.get("usd_activo"):
                lineas_cuentas_html.append(
                    f"• <b>Dólares (USD):</b> {cuentas_activas.get('usd_metodo')} | <b>{cuentas_activas.get('usd_cuenta')}</b> ({cuentas_activas.get('usd_titular')})"
                )
            if len(lineas_cuentas_html) > 1:
                st.markdown(f"<div class='cuentas-box'>{'<br>'.join(lineas_cuentas_html)}</div>", unsafe_allow_html=True)

            capture_muestra_bytes = generar_capture_muestra(monto_total_bs, nombre_empresa, cuentas_activas, etiqueta_sorteo)
            st.download_button(
                label="📥 Descargar Capture Pago Móvil de Muestra (Para probar subida)",
                data=capture_muestra_bytes,
                file_name=f"Capture_S{sorteo_activo_id}_{nombre_empresa.replace(' ', '')}_{int(monto_total_bs)}Bs.png",
                mime="image/png",
                use_container_width=True
            )

            archivo_capture = st.file_uploader(
                "📸 Sube la captura del Pago Móvil / Zelle / Nequi",
                type=["png", "jpg", "jpeg", "webp"]
            )

            modo_simulado = st.checkbox(
                "Simular lectura bancaria si no hay API Key conectada",
                value=(not bool(api_key))
            )

            btn_procesar = st.button("🚀 Enviar Comprobante al Agente IA", type="primary", use_container_width=True)

        with col_ia:
            st.subheader("Auditoría Automática de Pago (Filtro Antifraude)")
            if btn_procesar:
                if not nombre or not cedula or not telefono:
                    st.warning("⚠️ Por favor completa nombre, cédula y teléfono del comprador.")
                elif "Solicitado por el cliente" in modo_asignacion_ui and (bloqueo_manual or (not numeros_manuales_validos and not completar_faltantes_azar)):
                    st.error("⛔ Corrige los números solicitados antes de registrar la orden.")
                elif not archivo_capture and not modo_simulado:
                    st.warning("⚠️ Sube una imagen del comprobante o activa la casilla de simulación.")
                else:
                    with st.spinner("🤖 Extrayendo datos bancarios, verificando cuenta receptora y pre-reservando boletos..."):
                        try:
                            if archivo_capture:
                                img_pil = Image.open(archivo_capture)
                                st.image(img_pil, caption="Comprobante recibido", width=240)

                            if api_key and GENAI_DISPONIBLE and archivo_capture and not modo_simulado:
                                resultado_ia = analizar_comprobante_ia(
                                    api_key, img_pil, monto_total_bs, monto_total_cop, monto_total_usd, cuentas_activas
                                )
                            else:
                                resultado_ia = {
                                    "es_comprobante_valido": True,
                                    "banco_origen": "Banco de Venezuela (0102)",
                                    "destino_detectado": f"{cuentas_activas.get('pm_banco')} ({cuentas_activas.get('pm_titular')})",
                                    "moneda_detectada": "VES",
                                    "monto_detectado": round(monto_total_bs, 2),
                                    "referencia_bancaria": str(random.randint(100000, 999999)),
                                    "fecha_comprobante": date.today().isoformat(),
                                    "semaforo": "VERDE",
                                    "motivo_alerta": f"Monto exacto (${monto_total_usd:.0f} USD), cuenta receptora oficial verificada y referencia única."
                                }

                            ref_detectada = str(resultado_ia.get("referencia_bancaria", ""))
                            banco_detectado = str(resultado_ia.get("banco_origen", "Desconocido"))
                            moneda_det = str(resultado_ia.get("moneda_detectada", "VES"))
                            semaforo = resultado_ia.get("semaforo", "AMARILLO")
                            motivo = resultado_ia.get("motivo_alerta", "")

                            if verificar_referencia_duplicada(ref_detectada):
                                semaforo = "ROJO"
                                motivo = f"ALERTA DE FRAUDE: La referencia #{ref_detectada} ya fue registrada anteriormente en el sistema."
                                resultado_ia["semaforo"] = "ROJO"
                                resultado_ia["motivo_alerta"] = motivo

                            es_manual = "Solicitado por el cliente" in modo_asignacion_ui
                            modo_db = "MANUAL" if es_manual else "ALEATORIO"
                            solicitados_str = ",".join(numeros_manuales_validos) if es_manual else ""

                            if es_manual and numeros_manuales_validos:
                                motivo += f" | Pre-reserva manual en {etiqueta_sorteo}: [{solicitados_str}]."

                            prefijo_cod = f"DEMO-S{sorteo_activo_id}" if es_orden_demo else f"ORD-S{sorteo_activo_id}"
                            codigo_orden = f"{prefijo_cod}-{random.randint(1000, 9999)}"

                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("""
                                INSERT INTO ordenes_v5 (
                                    sorteo_id, codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
                                    cantidad_tickets, modo_asignacion, numeros_solicitados,
                                    monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
                                    banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
                                    semaforo, motivo_alerta, estado, es_demo, creado_en
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?, ?)
                            """, (
                                sorteo_activo_id, codigo_orden, nombre, cedula, telefono,
                                cantidad, modo_db, solicitados_str,
                                monto_total_usd, monto_total_bs, monto_total_cop,
                                banco_detectado, moneda_det, resultado_ia.get("monto_detectado", 0.0),
                                ref_detectada, resultado_ia.get("fecha_comprobante", ""), semaforo,
                                motivo, es_orden_demo, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            ))
                            nueva_orden_id = c.lastrowid
                            conn.commit()
                            conn.close()

                            if es_manual and numeros_manuales_validos:
                                ok_reserva = prereservar_boletos_manuales(sorteo_activo_id, nueva_orden_id, numeros_manuales_validos)
                                if not ok_reserva:
                                    st.warning("⚠️ Uno de los números elegidos acaba de ser tomado hace un instante; al aprobar se completará automáticamente.")

                            if semaforo == "VERDE":
                                st.success(f"🟢 **SEMÁFORO VERDE — Orden {codigo_orden} lista para aprobar**")
                            elif semaforo == "AMARILLO":
                                st.warning(f"🟡 **SEMÁFORO AMARILLO — Orden {codigo_orden} requiere revisión visual**")
                            else:
                                st.error(f"🔴 **SEMÁFORO ROJO — Orden {codigo_orden} bloqueada por seguridad**")

                            st.json(resultado_ia)
                            if semaforo == "ROJO":
                                st.warning("🛑 Orden bloqueada por seguridad. En la **Pestaña 2 (Panel Supervisor)** aparecerá con el botón de aprobación deshabilitado para su rechazo.")
                            else:
                                st.info("👉 Pasa ahora a la **Pestaña 2 (Panel Supervisor)** para aprobar el pago en 1 clic.")

                        except Exception as e:
                            st.error(f"Error al procesar con la IA: {e}")

# ==============================================================================
# PESTAÑA 2: PANEL DEL ÚNICO SUPERVISOR (CON AUTO-REFRESCO EN MODO VIGILANCIA)
# ==============================================================================
with tab2:
    st.subheader(f"🚦 Cola de Conciliación — {etiqueta_sorteo} (1 Supervisor vs {num_operadores} Operadores)")

    def _renderizar_cola_supervisor_contenido():
        hora_cola_ve = formatear_hora_12h(obtener_hora_venezuela().time(), incluir_segundos=True)
        if modo_vigilancia:
            st.markdown(
                f"<div class='vigilancia-badge'>📡 Cola sincronizada automáticamente cada 15s ({etiqueta_sorteo}) &nbsp;|&nbsp; "
                f"🕒 Última revisión (Hora Venezuela): <b>{hora_cola_ve}</b></div>",
                unsafe_allow_html=True
            )

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM ordenes_v5 WHERE sorteo_id = ? ORDER BY id DESC", (sorteo_activo_id,))
        ordenes = [dict(row) for row in c.fetchall()]
        conn.close()

        if not ordenes:
            st.info(f"Aún no hay órdenes registradas en **{etiqueta_sorteo}**. Usa el botón **'📥 Cargar Escenarios Demo'** en el menú lateral o registra una venta en la Pestaña 1.")
        else:
            for orden in ordenes:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([2.2, 2.2, 1.4])

                    icono = "🟢" if orden["semaforo"] == "VERDE" else ("🟡" if orden["semaforo"] == "AMARILLO" else "🔴")
                    etiqueta_entorno = (
                        "<span class='badge-demo-orden'>🧪 DEMO</span>"
                        if orden.get("es_demo")
                        else "<span class='badge-real-orden'>✅ REAL</span>"
                    )

                    if orden.get("modo_asignacion") == "MANUAL":
                        detalle_asig = f"🔢 Solicitado por cliente: <b>[{orden.get('numeros_solicitados') or 'Por completar'}]</b>"
                    else:
                        detalle_asig = "🎲 Asignación aleatoria al aprobar"

                    with c1:
                        st.markdown(f"### {icono} {orden['codigo_orden']} — {orden['cliente_nombre']} {etiqueta_entorno}", unsafe_allow_html=True)
                        st.markdown(
                            f"<div class='dato-orden'>"
                            f"Cédula: {orden['cliente_cedula']} &nbsp;|&nbsp; Tel: {orden['cliente_telefono']}<br>"
                            f"Solicita: {orden['cantidad_tickets']} boleto(s) &nbsp;|&nbsp; "
                            f"Valor: ${orden['monto_esperado_usd']:,.2f} USD ({orden['monto_esperado_ves']:,.2f} Bs)<br>"
                            f"{detalle_asig}"
                            f"</div>",
                            unsafe_allow_html=True
                        )

                    with c2:
                        st.markdown(
                            f"<div class='dato-orden'>"
                            f"Banco leído en imagen: {orden['banco_origen']}<br>"
                            f"Monto leído en Capture (IA): {orden['monto_detectado']:,.2f} {orden['moneda_pago']} &nbsp;|&nbsp; Ref: #{orden['referencia']}"
                            f"</div>"
                            f"<div class='auditoria-ia-box'>"
                            f"Auditoría IA: {orden['motivo_alerta']}"
                            f"</div>",
                            unsafe_allow_html=True
                        )

                    with c3:
                        st.write("")
                        if orden["estado"] == "EN_REVISION":
                            if st.button("✅ Aprobar y Emitir Ticket", key=f"apr_{orden['id']}", type="primary", use_container_width=True, disabled=(orden["semaforo"] == "ROJO")):
                                nums = aprobar_y_asignar_boletos(
                                    sorteo_activo_id,
                                    orden["id"],
                                    orden["cantidad_tickets"],
                                    orden.get("modo_asignacion", "ALEATORIO"),
                                    orden.get("numeros_solicitados", "")
                                )
                                if nums:
                                    nums_str = ",".join(nums)
                                    firma = hashlib.sha256(f"{orden['codigo_orden']}-{nums_str}-{nombre_empresa}".encode()).hexdigest()
                                    conn = sqlite3.connect(DB_PATH)
                                    c = conn.cursor()
                                    c.execute("""
                                        UPDATE ordenes_v5 
                                        SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ?
                                        WHERE id = ?
                                    """, (nums_str, firma, orden["id"]))
                                    conn.commit()
                                    conn.close()
                                    st.rerun()
                                else:
                                    st.error("No hay suficientes boletos disponibles en este sorteo.")
                            if st.button("❌ Rechazar", key=f"rec_{orden['id']}", use_container_width=True):
                                liberar_boletos_orden(sorteo_activo_id, orden["id"])
                                conn = sqlite3.connect(DB_PATH)
                                c = conn.cursor()
                                c.execute("UPDATE ordenes_v5 SET estado = 'RECHAZADO' WHERE id = ?", (orden["id"],))
                                conn.commit()
                                conn.close()
                                st.rerun()
                        elif orden["estado"] == "APROBADO":
                            st.success(f"APROBADO\nNúmeros: {orden['numeros_asignados']}")
                            img_bytes = generar_imagen_ticket(orden, nombre_empresa, cfg_actual)
                            st.download_button(
                                label="⬇️ Descargar Ticket QR",
                                data=img_bytes,
                                file_name=f"Ticket_S{sorteo_activo_id}_{nombre_empresa.replace(' ', '')}_{orden['codigo_orden']}.png",
                                mime="image/png",
                                key=f"dl_{orden['id']}",
                                use_container_width=True
                            )
                        else:
                            st.error("RECHAZADO (Números liberados)")

                    if orden["estado"] == "APROBADO":
                        with st.expander("🎟️ Ver Ticket Digital Generado (Con Código QR)"):
                            st.image(
                                generar_imagen_ticket(orden, nombre_empresa, cfg_actual),
                                width=680
                            )

    if hasattr(st, "fragment"):
        @st.fragment(run_every=intervalo_refresco)
        def bloque_cola_supervisor_vivo():
            _renderizar_cola_supervisor_contenido()
        bloque_cola_supervisor_vivo()
    else:
        _renderizar_cola_supervisor_contenido()

# ==============================================================================
# PESTAÑA 3: PORTAL DE TRANSPARENCIA PARA COMPRADORES (VISTA INTERNA)
# ==============================================================================
with tab3:
    st.subheader(f"🔍 Consulta Pública de Boletos — {nombre_empresa}")
    busqueda = st.text_input("Introduce tu número de Cédula o Teléfono para verificar tus boletos en todos los sorteos activos (Ej: V-19.234.567):")

    if busqueda:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("""
            SELECT * FROM ordenes_v5 
            WHERE (cliente_cedula LIKE ? OR cliente_telefono LIKE ?)
              AND estado = 'APROBADO'
            ORDER BY sorteo_id ASC, id DESC
        """, (f"%{busqueda.strip()}%", f"%{busqueda.strip()}%"))
        resultados = [dict(row) for row in c.fetchall()]
        conn.close()

        if resultados:
            for r in resultados:
                cfg_r = obtener_config_sorteo(int(r.get("sorteo_id", 1)))
                st.success(
                    f"✅ **{r['cliente_nombre']}** | **{cfg_r.get('nombre_sorteo', 'Sorteo')}** ({r['codigo_orden']}) — "
                    f"Boletos confirmados: **{r['numeros_asignados']}**"
                )
                st.image(
                    generar_imagen_ticket(r, nombre_empresa, cfg_r),
                    width=640
                )
        else:
            st.warning("No se encontraron boletos aprobados con ese dato.")

# ==============================================================================
# PESTAÑA 4: MANUAL GENERAL (DUEÑO DEL NEGOCIO) + MANUAL DEL SUPERVISOR
# ==============================================================================
with tab4:
    st.subheader(f"📘 Centro de Documentación y Manuales — {nombre_empresa}")
    subtab_dueno, subtab_sup = st.tabs([
        "👔 Manual General (Dueño del Negocio)",
        "🧑‍💻 Manual Operativo (Supervisor)"
    ])

    with subtab_dueno:
        st.markdown(f"""
        ### 1. Gestión Multi-Rifa (Hasta 3 Sorteos Simultáneos)
        **RifaAI Pro** permite operar hasta **3 sorteos independientes en paralelo** desde una misma plataforma, cada uno vinculado a su propia lotería, fecha, hora, tarifas y tabla aislada de números:
        * Usa el selector **«🎯 Sorteo Activo (Hasta 3 Simultáneos)»** en la parte superior de la barra lateral para alternar al instante entre el **Sorteo 1**, **Sorteo 2** y **Sorteo 3**.
        * El número `123` del Sorteo 1 nunca colisiona con el número `123` del Sorteo 2.
        * Puedes configurar **1, 2 o 3 premios por sorteo** e indicar exactamente a qué triple juega cada premio (*Premio 1 → Triple A*, *Premio 2 → Triple B*, *Premio 3 → Triple C*).

        ---

        ### 2. Enlace Público Aislado (`?vista=consulta`) para Compradores
        * El sistema cuenta con una **pantalla pública dedicada y aislada** accesible agregando **`?vista=consulta`** al final del enlace web.
        * Cuando un comprador abre ese enlace, ve únicamente la cabecera oficial de **{nombre_empresa}**, la información básica de los sorteos y el buscador por **Cédula o Teléfono** para descargar su Boleto QR aprobado, sin acceso a paneles administrativos ni datos de otros participantes.

        ---

        ### 3. Matriz Visual de Boletos, Reporte en Voz y Separación Demo / Real
        * **🔢 Matriz de Boletos y Barra de Cierre:** Pulsa **«🔢 Matriz de Boletos»** en la barra superior para ver la cuadrícula completa del sorteo activo (`000` al `999`), con los **vendidos en rojo**, los **disponibles en negro**, zoom **`➖` / `➕`** y el conteo exacto de cuántos boletos faltan para cerrar el sorteo.
        * **🔊 Escuchar Reporte (Voz en Español Latinoamericano):** Genera y lee en voz alta el balance exacto del sorteo activo con la hora de Venezuela (`America/Caracas`).
        * **🧹 Separación Demo / Real:** Pulsa **«🧹 Limpiar Solo Datos Demo (Conservar Operación Real)»** en la barra lateral al finalizar una demostración para eliminar las órdenes **`🧪 DEMO`** sin tocar ventas **`✅ REAL`**.

        ---
        *Desarrollado por **Producciones e Inversiones Sathya** — Prof. Jesús Pulido.*
        """)

    with subtab_sup:
        st.markdown(f"""
        ### 1. Operación Diaria por Sorteo y Selección Manual vs. Aleatoria
        * Verifica en la cabecera superior qué sorteo está activo (**{etiqueta_sorteo}**).
        * Usa **«🔢 Matriz de Boletos»** para verificar visualmente qué números están libres (en negro) o vendidos (en rojo), ampliando o reduciendo la cuadrícula con **`➕` / `➖`**.
        * En la **Pestaña 1**, cuando un cliente pide un número específico (ej. `123`), selecciona **«🔢 Solicitado por el cliente»**: el sistema valida al instante si está disponible en ese sorteo y lo deja **pre-reservado (`APARTADO`)** mientras verificas el pago.
        * Si apruebas la orden en la **Pestaña 2**, el número pasa definitivamente a **`PAGADO`** y se emite su Boleto QR; si la rechazas, el número vuelve automáticamente a **`DISPONIBLE`**.

        ---

        ### 2. Guía Rápida del Semáforo de Seguridad
        * 🟢 **SEMÁFORO VERDE (Aprobación Rápida):** Comprobante legítimo, monto exacto, cuenta receptora oficial y referencia única. *Acción: Confirma el abono en tu banco y pulsa Aprobar.*
        * 🟡 **SEMÁFORO AMARILLO (Revisión Visual):** Ligera variación por redondeo cambiario o imagen con brillo. *Acción: Verifica el monto exacto acreditado en tu banco antes de aprobar.*
        * 🔴 **SEMÁFORO ROJO (Bloqueo Antifraude):** Referencia duplicada, destino incorrecto, monto insuficiente o capture inválido. El botón de aprobación queda bloqueado; *Acción: Pulsa **«❌ Rechazar»**.*

        ---

        ### 3. Control de Horario, Filtro por Método de Pago y Enlace Directo `?vista=consulta`
        * **Selector de 4 Estados Operativos:** `🕒 Automático (según reloj Venezuela UTC-4)`, `🟢 Forzar: En Horario`, `🟠 Forzar: Fuera de Horario` y `⏸️ Pausa Temporal (Revisión / Espera)`.
        * **Filtro por Método de Pago (`💳 Método de pago elegido por el cliente`):** Envía primero el **Mensaje Filtro previo** para preguntar si pagará en **Bs**, **COP** o **USD**, y luego selecciona ese medio para que la **Plantilla 2** entregue únicamente los datos de esa cuenta.
        * **Enlace Aislado de Consulta (`?vista=consulta`):** En la Pestaña 5 se construye automáticamente el enlace exclusivo para compradores terminado en `?vista=consulta` y se inserta en las plantillas de WhatsApp.
        """)

# ==============================================================================
# PESTAÑA 5: CUENTAS RECEPTORAS, PLANTILLAS WHATSAPP (1-CLIC) Y SIMULADOR VISUAL
# ==============================================================================
with tab5:
    st.subheader("🏦 1. Configuración de Cuentas Receptoras Oficiales")
    st.info("🛡️ **Conectado al Filtro Antifraude IA:** Gemini verificará automáticamente que los comprobantes recibidos hayan sido enviados a alguna de las cuentas activas aquí registradas.")

    with st.form("form_cuentas_receptoras"):
        col_c1, col_c2, col_c3 = st.columns(3, gap="medium")

        with col_c1:
            st.markdown("#### 🇻🇪 Pago Móvil / Banco (Bs)")
            pm_activo = st.checkbox("Activar Pago Móvil (Bs)", value=bool(cuentas_activas.get("pm_activo", 1)))
            pm_banco = st.text_input("Banco Receptor", value=cuentas_activas.get("pm_banco", "0134 - Banesco"))
            pm_rif = st.text_input("RIF / Cédula Titular", value=cuentas_activas.get("pm_rif", "J-00000000-0"))
            pm_telefono = st.text_input("Teléfono Pago Móvil", value=cuentas_activas.get("pm_telefono", "0414-7015053"))
            pm_titular = st.text_input("Nombre del Comercio / Titular", value=cuentas_activas.get("pm_titular", "Galíndez Motos"))

        with col_c2:
            st.markdown("#### 🇨🇴 Pesos Colombianos (COP)")
            cop_activo = st.checkbox("Activar Cuenta COP", value=bool(cuentas_activas.get("cop_activo", 1)))
            cop_metodo = st.text_input("Plataforma / Banco COP", value=cuentas_activas.get("cop_metodo", "Nequi / Bancolombia"))
            cop_cuenta = st.text_input("Número de Cuenta / Celular", value=cuentas_activas.get("cop_cuenta", "300-1234567"))
            cop_titular = st.text_input("Titular Cuenta COP", value=cuentas_activas.get("cop_titular", "Galíndez Motos"))

        with col_c3:
            st.markdown("#### 💵 Dólares (USD)")
            usd_activo = st.checkbox("Activar Cuenta USD", value=bool(cuentas_activas.get("usd_activo", 1)))
            usd_metodo = st.text_input("Plataforma USD", value=cuentas_activas.get("usd_metodo", "Zelle / Binance Pay"))
            usd_cuenta = st.text_input("Correo / ID Binance", value=cuentas_activas.get("usd_cuenta", "pagos@galindezmotos.com"))
            usd_titular = st.text_input("Titular Cuenta USD", value=cuentas_activas.get("usd_titular", "Galíndez Motos"))

        btn_guardar_cuentas = st.form_submit_button("💾 Guardar Cuentas Receptoras", type="primary", use_container_width=True)
        if btn_guardar_cuentas:
            guardar_cuentas_receptoras({
                "pm_activo": pm_activo,
                "pm_banco": pm_banco.strip(),
                "pm_rif": pm_rif.strip(),
                "pm_telefono": pm_telefono.strip(),
                "pm_titular": pm_titular.strip(),
                "cop_activo": cop_activo,
                "cop_metodo": cop_metodo.strip(),
                "cop_cuenta": cop_cuenta.strip(),
                "cop_titular": cop_titular.strip(),
                "usd_activo": usd_activo,
                "usd_metodo": usd_metodo.strip(),
                "usd_cuenta": usd_cuenta.strip(),
                "usd_titular": usd_titular.strip()
            })
            st.success("✅ Cuentas receptoras actualizadas y conectadas al auditor IA.")
            st.rerun()

    st.divider()
    st.subheader(f"💬 2. Generador de Plantillas de WhatsApp — {etiqueta_sorteo} (1-Clic)")
    st.markdown("Configura el horario, el estado operativo y el método de pago elegido por el cliente. **Toca el icono de copiar** en la esquina superior derecha de cada recuadro.")

    col_h1, col_h2, col_h3, col_h4 = st.columns([1, 1, 1.4, 1.4], gap="medium")
    with col_h1:
        hora_apertura_input = st.time_input(
            "🌅 Hora de apertura",
            value=time(8, 0),
            step=900
        )
    with col_h2:
        hora_cierre_input = st.time_input(
            "🌇 Hora de cierre",
            value=time(19, 0),
            step=900
        )
    with col_h3:
        selector_estado_wa = st.selectbox(
            "🎛️ Estado Operativo (Supervisor)",
            options=[
                "🕒 Automático (según reloj)",
                "🟢 Forzar: En Horario",
                "🟠 Forzar: Fuera de Horario",
                "⏸️ Pausa Temporal (Revisión / Espera)"
            ],
            index=0
        )
    with col_h4:
        metodo_pago_elegido = st.selectbox(
            "💳 Método de pago elegido por el cliente",
            options=[
                "🇻🇪 Pago Móvil (Bs)",
                "🇨🇴 Pesos Colombianos (COP)",
                "💵 Dólares (USD)",
                "📋 Mostrar todas las cuentas"
            ],
            index=0
        )

    hora_inicio_str = formatear_hora_12h(hora_apertura_input)
    hora_cierre_str = formatear_hora_12h(hora_cierre_input)
    rango_horario_str = f"{hora_inicio_str} a {hora_cierre_str}"

    estado_efectivo, ahora_ve, origen_estado = evaluar_estado_horario(
        hora_apertura_input, hora_cierre_input, selector_estado_wa
    )
    hora_ve_str = formatear_hora_12h(ahora_ve.time())

    if estado_efectivo == "EN_HORARIO":
        st.markdown(
            f"<div class='estado-horario-activo'>"
            f"🟢 ESTADO ACTIVO: EN HORARIO DE ATENCIÓN &nbsp;|&nbsp; "
            f"Turno: {rango_horario_str} &nbsp;|&nbsp; "
            f"Hora Venezuela: {hora_ve_str} ({origen_estado})"
            f"</div>",
            unsafe_allow_html=True
        )
    elif estado_efectivo == "FUERA_HORARIO":
        st.markdown(
            f"<div class='estado-horario-fuera'>"
            f"🟠 ESTADO ACTIVO: FUERA DE HORARIO &nbsp;|&nbsp; "
            f"Turno: {rango_horario_str} &nbsp;|&nbsp; "
            f"Hora Venezuela: {hora_ve_str} ({origen_estado})"
            f"</div>",
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f"<div class='estado-horario-pausa'>"
            f"⏸️ ESTADO ACTIVO: PAUSA TEMPORAL (Revisión / Espera) &nbsp;|&nbsp; "
            f"Turno: {rango_horario_str} &nbsp;|&nbsp; "
            f"Hora Venezuela: {hora_ve_str} ({origen_estado})"
            f"</div>",
            unsafe_allow_html=True
        )

    col_u1, col_u2 = st.columns([1, 1], gap="medium")
    with col_u1:
        url_portal_base = st.text_input(
            "🔗 URL Base de tu Aplicación (Dominio principal):",
            value="https://rifasiademo-le9zdhsy56anlxmtlpj26p.streamlit.app"
        )
    url_consulta_auto = construir_url_consulta(url_portal_base)
    with col_u2:
        url_consulta_final = st.text_input(
            "🔍 Enlace Público Aislado para Compradores (?vista=consulta):",
            value=url_consulta_auto,
            help="Este enlace abre exclusivamente la vista pública de consulta y descarga de boletos QR sin mostrar el panel interno."
        )
        url_consulta_final = construir_url_consulta(url_consulta_final)

    txt_pm = (
        f"🇻🇪 *PAGO MÓVIL (Bolívares)*\n"
        f"• Banco: {cuentas_activas.get('pm_banco')}\n"
        f"• Teléfono: {cuentas_activas.get('pm_telefono')}\n"
        f"• RIF/CI: {cuentas_activas.get('pm_rif')}\n"
        f"• Titular: {cuentas_activas.get('pm_titular')}"
    )
    txt_cop = (
        f"🇨🇴 *PESOS COLOMBIANOS (COP)*\n"
        f"• Medio: {cuentas_activas.get('cop_metodo')}\n"
        f"• Cuenta: {cuentas_activas.get('cop_cuenta')}\n"
        f"• Titular: {cuentas_activas.get('cop_titular')}"
    )
    txt_usd = (
        f"💵 *DÓLARES (USD)*\n"
        f"• Medio: {cuentas_activas.get('usd_metodo')}\n"
        f"• Cuenta: {cuentas_activas.get('usd_cuenta')}\n"
        f"• Titular: {cuentas_activas.get('usd_titular')}"
    )

    if "Pago Móvil (Bs)" in metodo_pago_elegido:
        texto_cuentas_wa = txt_pm if cuentas_activas.get("pm_activo") else "⚠️ Pago Móvil (Bs) está desactivado en la configuración superior."
        texto_tarifas_filtradas = (
            f"💰 *Monto en Bolívares (Tasa {tasa_bcv:,.2f} Bs/$):*\n"
            f"• *1 Boleto:* {precio_1_ticket * tasa_bcv:,.2f} Bs (${precio_1_ticket:.0f} USD)\n"
            f"• *Promo 2 o más boletos:* {precio_promo_2 * tasa_bcv:,.2f} Bs c/u (${precio_promo_2:.0f} USD c/u)"
        )
    elif "Pesos Colombianos (COP)" in metodo_pago_elegido:
        texto_cuentas_wa = txt_cop if cuentas_activas.get("cop_activo") else "⚠️ La cuenta en Pesos (COP) está desactivada en la configuración superior."
        texto_tarifas_filtradas = (
            f"💰 *Monto en Pesos Colombianos (Tasa {tasa_cop:,.0f} COP/$):*\n"
            f"• *1 Boleto:* {precio_1_ticket * tasa_cop:,.0f} COP (${precio_1_ticket:.0f} USD)\n"
            f"• *Promo 2 o más boletos:* {precio_promo_2 * tasa_cop:,.0f} COP c/u (${precio_promo_2:.0f} USD c/u)"
        )
    elif "Dólares (USD)" in metodo_pago_elegido:
        texto_cuentas_wa = txt_usd if cuentas_activas.get("usd_activo") else "⚠️ La cuenta en Dólares (USD) está desactivada en la configuración superior."
        texto_tarifas_filtradas = (
            f"💰 *Monto en Dólares (USD):*\n"
            f"• *1 Boleto:* ${precio_1_ticket:.2f} USD\n"
            f"• *Promo 2 o más boletos:* ${precio_promo_2:.2f} USD c/u"
        )
    else:
        lista_todas = []
        if cuentas_activas.get("pm_activo"):
            lista_todas.append(txt_pm)
        if cuentas_activas.get("cop_activo"):
            lista_todas.append(txt_cop)
        if cuentas_activas.get("usd_activo"):
            lista_todas.append(txt_usd)
        texto_cuentas_wa = "\n\n".join(lista_todas) if lista_todas else "⚠️ Configura al menos una cuenta receptora arriba."
        texto_tarifas_filtradas = (
            f"💰 *Tarifas vigentes:* 1 boleto = *${precio_1_ticket:.0f} USD* ({precio_1_ticket * tasa_bcv:,.2f} Bs | {precio_1_ticket * tasa_cop:,.0f} COP) | "
            f"Promo 2+ = *${precio_promo_2:.0f} USD c/u* ({precio_promo_2 * tasa_bcv:,.2f} Bs | {precio_promo_2 * tasa_cop:,.0f} COP)."
        )

    bloque_info_sorteo = (
        f"🎟️ *{etiqueta_sorteo.upper()} — {nombre_empresa.upper()}*\n"
        f"🏆 *Premio General:* {premio_rifa}\n"
        f"🎱 *Lotería:* {loteria_ref}\n"
        f"📅 *Fecha:* {fecha_sorteo} — ⏰ *Hora:* {hora_sorteo}\n"
        f"🔢 *Emisión:* {total_numeros:,} números (Rango {etiqueta_rango})\n\n"
        f"🏅 *PREMIOS Y TRIPLES DEL SORTEO:*\n"
        f"{bloque_premios_wa}\n\n"
        f"💰 *PRECIOS Y TASAS VIGENTES DEL DÍA:*\n"
        f"• *1 Boleto:* ${precio_1_ticket:.0f} USD ({precio_1_ticket * tasa_bcv:,.2f} Bs | {precio_1_ticket * tasa_cop:,.0f} COP)\n"
        f"• *Promo 2 o más boletos:* ${precio_promo_2:.0f} USD c/u ({precio_promo_2 * tasa_bcv:,.2f} Bs c/u | {precio_promo_2 * tasa_cop:,.0f} COP c/u)\n"
        f"• *Tasas de referencia:* {tasa_bcv:,.2f} Bs/$ | {tasa_cop:,.0f} COP/$"
    )

    plantilla_filtro = (
        f"¡Excelente elección! 🎟️ Para enviarte los datos exactos de *{nombre_empresa}* ({etiqueta_sorteo}) y evitar confusiones, "
        f"¿por cuál medio de pago deseas cancelar tus boletos?\n\n"
        f"1️⃣ *Pago Móvil (Bs)* — 1 boleto: {precio_1_ticket * tasa_bcv:,.2f} Bs | Promo 2+: {precio_promo_2 * tasa_bcv:,.2f} Bs c/u\n"
        f"2️⃣ *Nequi / Bancolombia (COP)* — 1 boleto: {precio_1_ticket * tasa_cop:,.0f} COP | Promo 2+: {precio_promo_2 * tasa_cop:,.0f} COP c/u\n"
        f"3️⃣ *Zelle / Binance (USD)* — 1 boleto: ${precio_1_ticket:.0f} USD | Promo 2+: ${precio_promo_2:.0f} USD c/u\n\n"
        f"👉 Respóndenos con el número *1, 2 o 3* (y dinos si prefieres algún número específico o al azar) para pasarte la cuenta de inmediato."
    )

    if estado_efectivo == "EN_HORARIO":
        plantilla_1 = (
            f"¡Hola! 👋 Qué gusto saludarte. Aquí tienes toda la información de nuestro sorteo activo en *{nombre_empresa}*:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"🕒 *Horario de atención:* de {hora_inicio_str} a {hora_cierre_str}.\n"
            f"👉 *Indícanos cuántos boletos deseas* (al azar o tus números favoritos) o verifica tus boletos confirmados en nuestro Portal Oficial:\n"
            f"{url_consulta_final}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Ya te envío los datos oficiales de *{nombre_empresa}* ({etiqueta_sorteo}) para realizar tu pago y asegurar tus boletos:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Recuerda enviarnos el capture legible del comprobante* junto con tu *Nombre, Cédula y cantidad de boletos* para validarlo de inmediato dentro de nuestro horario (de {hora_inicio_str} a {hora_cierre_str}).\n"
            f"🔍 Portal de Consulta de Boletos: {url_consulta_final}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Tu pago para *{etiqueta_sorteo}* está siendo verificado por nuestro supervisor en este momento. "
            f"En breve recibirás tu *boleto oficial con código QR* para el sorteo de *{premio_rifa}* ({fecha_sorteo} — {hora_sorteo}).\n\n"
            f"🔍 También puedes consultar y descargar tu boleto digital con código QR en cualquier momento con tu Cédula o Teléfono en nuestro *Portal Oficial de Consulta*:\n"
            f"{url_consulta_final}\n\n"
            f"🍀 ¡Gracias por participar con *{nombre_empresa}*!"
        )

    elif estado_efectivo == "FUERA_HORARIO":
        plantilla_1 = (
            f"¡Hola! 👋 Recibimos tu mensaje fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Mientras tanto, te comparto toda la información oficial de nuestro sorteo activo, precios y tasas vigentes:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"👉 Puedes ir adelantando tu solicitud por aquí y te atenderemos a primera hora al abrir. Si ya tienes boletos aprobados, consúltalos aquí:\n"
            f"{url_consulta_final}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Recibimos tu mensaje fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Si deseas adelantar tu compra para *{etiqueta_sorteo}*, aquí tienes los datos oficiales del medio seleccionado:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Envíanos tu comprobante* junto con tu *Nombre, Cédula y cantidad de boletos*; nuestro supervisor lo validará a primera hora al abrir (a partir de las {hora_inicio_str}).\n"
            f"🔍 Portal de Consulta de Boletos: {url_consulta_final}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Hemos recibido tu comprobante fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Tu solicitud para *{etiqueta_sorteo}* quedó registrada en cola y nuestro supervisor confirmará tu pago y emitirá tu *boleto oficial con código QR* a primera hora al abrir.\n\n"
            f"🔍 Luego podrás consultar y descargar tu boleto con tu Cédula o Teléfono en nuestro *Portal Oficial de Consulta*:\n"
            f"{url_consulta_final}\n\n"
            f"🍀 ¡Gracias por tu confianza en *{nombre_empresa}*!"
        )

    else:  # PAUSA_TEMPORAL
        plantilla_1 = (
            f"¡Hola! 👋 En este momento nuestro equipo está realizando una *pausa temporal de revisión y auditoría de pagos*. "
            f"Tu mensaje quedó registrado y será atendido en estricto orden de llegada dentro de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}).\n\n"
            f"Mientras tanto, aquí tienes la información oficial de nuestro sorteo activo, precios y tasas vigentes:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"🔍 Portal Oficial de Consulta de Boletos: {url_consulta_final}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Actualmente estamos en una *pausa temporal de verificación*. "
            f"Si deseas adelantar tu pago para *{etiqueta_sorteo}*, aquí tienes los datos oficiales del medio seleccionado:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Envíanos tu comprobante* junto con tu *Nombre, Cédula y cantidad de boletos*; en cuanto retomemos la atención (horario de {hora_inicio_str} a {hora_cierre_str}), nuestro supervisor lo validará en orden de llegada.\n"
            f"🔍 Portal de Consulta de Boletos: {url_consulta_final}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Hemos recibido tu comprobante correctamente. "
            f"En este momento nuestro equipo realiza una *pausa temporal de revisión*, por lo que tu validación y emisión del *boleto oficial con código QR* para *{etiqueta_sorteo}* se procesará en estricto orden de llegada dentro del horario de atención (de {hora_inicio_str} a {hora_cierre_str}).\n\n"
            f"🔍 Podrás consultar y descargar tus boletos confirmados en nuestro *Portal Oficial de Consulta*:\n"
            f"{url_consulta_final}\n\n"
            f"🍀 ¡Gracias por tu paciencia y por participar con *{nombre_empresa}*!"
        )

    st.markdown("#### 📌 Plantilla 1: Información y Precios (Atajo `/sorteo`)")
    st.code(plantilla_1, language=None)

    st.markdown("#### 📌 Mensaje Filtro Previo: Preguntar Método de Pago (Atajo `/medio`)")
    st.code(plantilla_filtro, language=None)

    st.markdown(f"#### 📌 Plantilla 2: Datos de Pago Filtrados — `{metodo_pago_elegido}` (Atajo `/cuentas`)")
    st.code(plantilla_2, language=None)

    st.markdown("#### 📌 Plantilla 3: Confirmación / Seguimiento y Enlace de Descarga QR (Atajo `/boleto`)")
    st.code(plantilla_3, language=None)

    # ==========================================================================
    # SECCIÓN 3 DE PESTAÑA 5: SIMULADOR VISUAL DE CONVERSACIÓN DE WHATSAPP
    # ==========================================================================
    st.divider()
    st.subheader(f"📱 3. Simulador Visual de Conversación de WhatsApp — {etiqueta_sorteo}")
    st.markdown("Selecciona el paso de la conversación para mostrarle al dueño del negocio cómo responde automáticamente el sistema según el **Estado Operativo** y el **Método de Pago** elegidos arriba.")

    paso_demo_wa = st.radio(
        "🎬 Etapa de la demostración interactiva:",
        options=[
            "Paso 1: Consulta inicial de información y precios",
            "Paso 2A: Pregunta filtro de método de pago",
            "Paso 2B: Entrega filtrada de cuenta receptora",
            "Paso 3: Envío de comprobante y emisión de Boleto QR"
        ],
        horizontal=True
    )

    if "Pago Móvil (Bs)" in metodo_pago_elegido:
        msg_cliente_medio = "1️⃣ Voy a pagar por Pago Móvil en Bolívares (Bs)."
        adjunto_cliente = "📎 Capture_PagoMovil_Banesco.jpg"
    elif "Pesos Colombianos (COP)" in metodo_pago_elegido:
        msg_cliente_medio = "2️⃣ Voy a transferir por Nequi / Bancolombia en Pesos (COP)."
        adjunto_cliente = "📎 Comprobante_Nequi_COP.jpg"
    elif "Dólares (USD)" in metodo_pago_elegido:
        msg_cliente_medio = "3️⃣ Voy a pagar en Dólares (USD) por Zelle / Binance."
        adjunto_cliente = "📎 Comprobante_Zelle_USD.jpg"
    else:
        msg_cliente_medio = "Envíame todas las cuentas disponibles para ver cuál me conviene."
        adjunto_cliente = "📎 Comprobante_Pago_Oficial.jpg"

    burbujas_html = [f'<div class="wa-date-pill">HOY • DEMOSTRACIÓN ({etiqueta_sorteo.upper()})</div>']

    burbujas_html.append(
        '<div class="wa-bubble-client">'
        '¡Hola buenas! 👋 Vi la publicación del sorteo. ¿Qué precio tienen los boletos y qué premios juegan?'
        '<div class="wa-meta-client">08:12 AM</div>'
        '</div>'
    )
    burbujas_html.append(
        f'<div class="wa-bubble-system">'
        f'{wa_a_html(plantilla_1)}'
        f'<div class="wa-meta-system">08:12 AM <span class="wa-checks">✓✓</span></div>'
        f'</div>'
    )

    if not paso_demo_wa.startswith("Paso 1:"):
        burbujas_html.append(
            '<div class="wa-bubble-client">'
            '¡Me interesa! Quiero apartar 2 boletos de la promoción 🎟️🎟️'
            '<div class="wa-meta-client">08:13 AM</div>'
            '</div>'
        )
        burbujas_html.append(
            f'<div class="wa-bubble-system">'
            f'{wa_a_html(plantilla_filtro)}'
            f'<div class="wa-meta-system">08:13 AM <span class="wa-checks">✓✓</span></div>'
            f'</div>'
        )

    if paso_demo_wa.startswith("Paso 2B:") or paso_demo_wa.startswith("Paso 3:"):
        burbujas_html.append(
            f'<div class="wa-bubble-client">'
            f'{wa_a_html(msg_cliente_medio)}'
            f'<div class="wa-meta-client">08:14 AM</div>'
            f'</div>'
        )
        burbujas_html.append(
            f'<div class="wa-bubble-system">'
            f'{wa_a_html(plantilla_2)}'
            f'<div class="wa-meta-system">08:14 AM <span class="wa-checks">✓✓</span></div>'
            f'</div>'
        )

    if paso_demo_wa.startswith("Paso 3:"):
        burbujas_html.append(
            f'<div class="wa-bubble-client">'
            f'<div class="wa-attachment-tag">{adjunto_cliente}</div>'
            f'Listo, ya hice la transferencia. Mis datos: Carlos Pérez, C.I. V-18.456.789 (2 boletos).'
            f'<div class="wa-meta-client">08:16 AM</div>'
            f'</div>'
        )
        burbujas_html.append(
            f'<div class="wa-bubble-system">'
            f'{wa_a_html(plantilla_3)}'
            f'<div class="wa-meta-system">08:16 AM <span class="wa-checks">✓✓</span></div>'
            f'</div>'
        )

    inicial_empresa = nombre_empresa.strip()[0].upper() if nombre_empresa.strip() else "G"
    subtitulo_wa = (
        "en línea • Atención Activa"
        if estado_efectivo == "EN_HORARIO"
        else ("fuera de horario • Respuesta automática" if estado_efectivo == "FUERA_HORARIO" else "en pausa temporal • Revisión en curso")
    )

    html_chat_wa = (
        '<div class="wa-phone-frame">'
        '<div class="wa-topbar">'
        f'<div class="wa-avatar">{inicial_empresa}</div>'
        '<div>'
        f'<div class="wa-contact-name">{nombre_empresa} ✅</div>'
        f'<div class="wa-contact-status">{subtitulo_wa}</div>'
        '</div>'
        '</div>'
        f'<div class="wa-chat-body">{"".join(burbujas_html)}</div>'
        '</div>'
    )
    st.markdown(html_chat_wa, unsafe_allow_html=True)

    if paso_demo_wa.startswith("Paso 3:"):
        if estado_efectivo == "EN_HORARIO":
            st.success("✅ **Vista previa del Boleto Digital con Código QR** que recibe el comprador tras la validación en 1 clic:")
            orden_ejemplo_qr = {
                "sorteo_id": sorteo_activo_id,
                "codigo_orden": f"ORD-S{sorteo_activo_id}-DEMO",
                "cliente_nombre": "Carlos Pérez",
                "cliente_cedula": "V-18.456.789",
                "cliente_telefono": "0414-7015053",
                "banco_origen": metodo_pago_elegido.split(" ", 1)[-1],
                "referencia": "894512",
                "modo_asignacion": "ALEATORIO",
                "numeros_asignados": f"{formatear_numero_ticket(147, total_numeros)},{formatear_numero_ticket(832, total_numeros)}",
                "hash_seguridad": hashlib.sha256(f"ORD-DEMO-{nombre_empresa}".encode()).hexdigest()
            }
            img_qr_demo = generar_imagen_ticket(orden_ejemplo_qr, nombre_empresa, cfg_actual)
            st.image(img_qr_demo, caption="Boleto Oficial con Código QR enviado al WhatsApp del cliente", width=660)
        else:
            st.info(
                f"⏳ En estado **{estado_efectivo.replace('_', ' ')}**, el sistema acusa recibo del comprobante y deja la solicitud en cola para emitir el **Boleto Digital QR** en cuanto el supervisor reactive la atención (a partir de las **{hora_inicio_str}**)."
            )