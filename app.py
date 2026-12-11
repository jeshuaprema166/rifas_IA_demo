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
# CONFIGURACIÓN DE PÁGINA (OPTIMIZADA PARA TABLET 10" HORIZONTAL Y VERTICAL)
# ==============================================================================
st.set_page_config(
    page_title="Galíndez Motos | RifaAI Pro - Sathya",
    page_icon="🎟️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = "rifas_galindez_demo_v4.db"

# Estilos CSS personalizados para cabecera corporativa, cintillo, tarjetas y chat WhatsApp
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
    .empresa-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff;
        padding: 20px 24px;
        border-radius: 12px;
        border-bottom: 5px solid #f59e0b;
        margin-bottom: 16px;
        text-align: center;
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
        font-size: 17.5px;
        font-weight: 500;
        color: #ffffff;
        line-height: 1.6;
    }
    .dato-orden {
        font-size: 16.5px;
        color: #111827;
        margin-bottom: 6px;
        line-height: 1.45;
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

# ==============================================================================
# UTILIDADES DE FUENTES UNICODE, HORARIOS, SÍNTESIS DE VOZ LATINA Y CENTRADO
# ==============================================================================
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
    premio: str,
    vendidos: int,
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

    usd_entero = int(round(recaudado_usd))
    bs_entero = int(round(recaudado_bs))

    return (
        f"Reporte ejecutivo de {empresa}, actualizado a las {hora_hablada}, hora de Venezuela. "
        f"En el sorteo activo de {premio}, se han vendido {vendidos} boletos de un total de {total_nros}. "
        f"{texto_cola} "
        f"La recaudación validada alcanza los {usd_entero} dólares estadounidenses, equivalentes a {bs_entero} bolívares."
    )

def generar_audio_latino_gtts(texto: str) -> bytes | None:
    if not GTTS_DISPONIBLE:
        return None
    try:
        # tld="com.mx" o "us" garantiza acento español latinoamericano (nunca tld="es")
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
    reemplazos = {"—": "-", "•": "*", "–": "-"}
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
# CÁLCULO DE TARIFA ESCALONADA (1 x $55 | 2+ x $50 c/u)
# ==============================================================================
def calcular_total_usd(cantidad: int, precio_unitario: float, precio_promo: float) -> float:
    if cantidad <= 1:
        return float(precio_unitario)
    return float(cantidad * precio_promo)

def formatear_numero_ticket(indice: int, total_numeros: int) -> str:
    digitos = len(str(total_numeros - 1))
    return f"{indice:0{digitos}d}"

# ==============================================================================
# CAPA DE BASE DE DATOS (SQLITE CON BLOQUEO DE DUPLICADOS Y CUENTAS RECEPTORAS)
# ==============================================================================
def init_db(total_numeros: int = 1000):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_v4 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_orden TEXT UNIQUE,
            cliente_nombre TEXT,
            cliente_cedula TEXT,
            cliente_telefono TEXT,
            cantidad_tickets INTEGER,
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
            creado_en TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS boletos_v4 (
            numero TEXT PRIMARY KEY,
            estado TEXT DEFAULT 'DISPONIBLE',
            orden_id INTEGER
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

    c.execute("SELECT COUNT(*) FROM boletos_v4")
    actuales = c.fetchone()[0]
    if actuales != total_numeros:
        c.execute("DELETE FROM boletos_v4")
        numeros = [(formatear_numero_ticket(i, total_numeros), "DISPONIBLE", None) for i in range(total_numeros)]
        c.executemany("INSERT INTO boletos_v4 (numero, estado, orden_id) VALUES (?, ?, ?)", numeros)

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

def verificar_referencia_duplicada(referencia: str) -> bool:
    if not referencia:
        return False
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id FROM ordenes_v4 
        WHERE UPPER(TRIM(referencia)) = UPPER(TRIM(?)) 
          AND estado IN ('EN_REVISION', 'APROBADO')
    """, (referencia,))
    existe = c.fetchone() is not None
    conn.close()
    return existe

def asignar_boletos_atomico(orden_id: int, cantidad: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT numero FROM boletos_v4 WHERE estado = 'DISPONIBLE'")
    disponibles = [row[0] for row in c.fetchall()]

    if len(disponibles) < cantidad:
        conn.close()
        return []

    seleccionados = sorted(random.sample(disponibles, cantidad))
    for num in seleccionados:
        c.execute(
            "UPDATE boletos_v4 SET estado = 'PAGADO', orden_id = ? WHERE numero = ?",
            (orden_id, num)
        )
    conn.commit()
    conn.close()
    return seleccionados

def cargar_escenarios_demo(precio_1: float, precio_promo: float, tasa_bcv: float, tasa_cop: float):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    hoy = date.today().isoformat()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Caso 1: Ya APROBADO (2 tickets en $100 USD) con boleto QR pastel generado
    m1_usd = calcular_total_usd(2, precio_1, precio_promo)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v4 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1001", "María Fernanda Gómez", "V-19.234.567", "0414-7123456",
        2, m1_usd, m1_usd * tasa_bcv, m1_usd * tasa_cop,
        "Banco de Venezuela (0102)", "VES", round(m1_usd * tasa_bcv, 2), "894512", hoy,
        "VERDE", "Comprobante nítido, monto exacto (Promo 2 x $100) y cuenta receptora verificada.", ahora
    ))
    conn.commit()
    c.execute("SELECT id FROM ordenes_v4 WHERE codigo_orden = 'ORD-1001'")
    row1 = c.fetchone()
    if row1:
        nums = asignar_boletos_atomico(row1[0], 2)
        if nums:
            nums_str = ",".join(nums)
            firma = hashlib.sha256(f"ORD-1001-{nums_str}-GALINDEZ".encode()).hexdigest()
            c.execute("UPDATE ordenes_v4 SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ? WHERE id = ?", (nums_str, firma, row1[0]))

    # Caso 2: Semáforo VERDE (1 ticket en $55 USD por Pago Móvil)
    m2_usd = calcular_total_usd(1, precio_1, precio_promo)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v4 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1002", "José Gregorio Zambrano", "V-15.876.543", "0424-7654321",
        1, m2_usd, m2_usd * tasa_bcv, m2_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), "452109", hoy,
        "VERDE", "Pago Móvil validado: monto exacto ($55 USD), cuenta destino oficial y fecha de hoy.", ahora
    ))

    # Caso 3: Semáforo AMARILLO (3 tickets en $150 USD por Nequi Pesos COP con ligera variación)
    m3_usd = calcular_total_usd(3, precio_1, precio_promo)
    monto_cop_ligero = round((m3_usd * tasa_cop) - 1000, 0)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v4 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1003", "Andrés Felipe Contreras", "V-24.567.890", "0412-9988776",
        3, m3_usd, m3_usd * tasa_bcv, m3_usd * tasa_cop,
        "Nequi Colombia", "COP", monto_cop_ligero, "M982341", hoy,
        "AMARILLO", "Diferencia mínima de redondeo en Pesos COP (-1.000 COP). Confirmar abono.", ahora
    ))

    # Caso 4: Semáforo ROJO (Intento de fraude reciclando referencia #452109)
    m4_usd = calcular_total_usd(2, precio_1, precio_promo)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v4 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1004", "Usuario Sospechoso (Prueba Fraude)", "V-11.223.344", "0416-1122334",
        2, m4_usd, m4_usd * tasa_bcv, m4_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), "452109", hoy,
        "ROJO", "ALERTA DE FRAUDE: La referencia #452109 ya fue usada en la orden ORD-1002.", ahora
    ))

    conn.commit()
    conn.close()

# ==============================================================================
# GENERADOR DE CAPTURE DE PAGO MÓVIL DE MUESTRA (USA LA CUENTA RECEPTORA ACTIVA)
# ==============================================================================
def generar_capture_muestra(monto_bs: float, empresa: str, cuentas: dict) -> bytes:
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
        ("Concepto:", "Tickets Sorteo Oficial"),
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
# GENERADOR DE BOLETO DIGITAL PNG (BANDA AZUL CENTRADA Y DE ALTA LEGIBILIDAD)
# ==============================================================================
def generar_imagen_ticket(orden: dict, empresa: str, premio_rifa: str, loteria: str, triples: str, fecha_s: str, hora_s: str) -> bytes:
    ancho, alto = 860, 495
    img = Image.new("RGB", (ancho, alto), color=(255, 251, 235))
    draw = ImageDraw.Draw(img)

    # Marco exterior dorado y banda superior azul marino ampliada
    draw.rectangle([10, 10, ancho - 10, alto - 10], outline=(217, 119, 6), width=4)
    draw.rectangle([10, 10, ancho - 10, 128], fill=(30, 58, 138))
    draw.line([10, 128, ancho - 10, 128], fill=(245, 158, 11), width=4)

    font_cab_titulo, u_ok = obtener_fuente(26, negrita=True)
    font_cab_linea1, _ = obtener_fuente(17, negrita=True)
    font_cab_linea2, _ = obtener_fuente(16, negrita=True)

    font_md, _ = obtener_fuente(18, negrita=True)
    font_reg, _ = obtener_fuente(16, negrita=False)
    font_sm, _ = obtener_fuente(13, negrita=False)
    font_num, _ = obtener_fuente(26, negrita=True)

    # Textos centrados y nítidos dentro de la banda azul
    t_cabecera = texto_seguro(f"{empresa.upper()} — BOLETO OFICIAL", u_ok)
    t_subcab1 = texto_seguro(f"Sorteo de: {premio_rifa[:62]}", u_ok)
    t_subcab2 = texto_seguro(f"Lotería: {loteria}  |  {triples}  |  {fecha_s} ({hora_s})", u_ok)

    dibujar_texto_centrado(draw, ancho, 20, t_cabecera, font_cab_titulo, (254, 243, 199))
    dibujar_texto_centrado(draw, ancho, 60, t_subcab1, font_cab_linea1, (255, 255, 255))
    dibujar_texto_centrado(draw, ancho, 90, t_subcab2, font_cab_linea2, (191, 219, 254))

    # Datos del participante
    t_part = texto_seguro(f"PARTICIPANTE: {orden['cliente_nombre'].upper()}", u_ok)
    t_doc = texto_seguro(f"Cédula: {orden['cliente_cedula']}   |   Teléfono: {orden['cliente_telefono']}   |   Orden: {orden['codigo_orden']}", u_ok)
    t_pago = texto_seguro(f"Pago Validado: {orden['banco_origen']} (Ref: #{orden['referencia']})", u_ok)

    draw.text((28, 144), t_part, fill=(15, 23, 42), font=font_md)
    draw.text((28, 174), t_doc, fill=(30, 41, 59), font=font_reg)
    draw.text((28, 203), t_pago, fill=(6, 95, 70), font=font_md)

    # Caja interior azul cielo pastel para resaltar los números asignados
    draw.rectangle([28, 240, 580, 396], fill=(239, 246, 255), outline=(147, 197, 253), width=2)
    draw.text((44, 250), texto_seguro("TUS NÚMEROS DE LA SUERTE:", u_ok), fill=(30, 58, 138), font=font_md)

    nums = orden["numeros_asignados"].split(",")
    texto_nums = "   ".join([f"[{n}]" for n in nums])
    if len(texto_nums) > 36:
        mitad = len(nums) // 2
        linea1 = "  ".join([f"[{n}]" for n in nums[:mitad]])
        linea2 = "  ".join([f"[{n}]" for n in nums[mitad:]])
        draw.text((44, 288), linea1, fill=(15, 23, 42), font=font_num)
        draw.text((44, 332), linea2, fill=(15, 23, 42), font=font_num)
    else:
        draw.text((44, 306), texto_nums, fill=(15, 23, 42), font=font_num)

    # Pie con firma criptográfica
    firma = orden.get("hash_seguridad") or "VALIDO-SATHYA"
    draw.text((28, 416), texto_seguro(f"Sello Digital de Seguridad: {firma[:28]}...", u_ok), fill=(71, 85, 105), font=font_sm)
    draw.text((28, 442), texto_seguro("Sistema RifaAI Pro • Tecnología Producciones e Inversiones Sathya", u_ok), fill=(30, 58, 138), font=font_sm)

    # Código QR sobre tarjeta blanca a la derecha
    draw.rectangle([604, 146, 826, 396], fill=(255, 255, 255), outline=(217, 119, 6), width=2)
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(f"VALIDO|{empresa}|{orden['codigo_orden']}|{orden['cliente_cedula']}|{orden['numeros_asignados']}|{firma[:12]}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").resize((198, 198))
    img.paste(qr_img, (616, 156))
    draw.text((626, 365), texto_seguro("ESCANEA PARA VERIFICAR", u_ok), fill=(180, 83, 9), font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# BARRA LATERAL: DATOS DE LA EMPRESA, TODOS LOS DATOS DE LA RIFA Y LICENCIA
# ==============================================================================
with st.sidebar:
    st.markdown("## 🏢 Datos de la Empresa")
    nombre_empresa = st.text_input("Nombre Comercial", value="Galíndez Motos")
    eslogan_empresa = st.text_input("Eslogan (Opcional)", value="Alegrando Corazones ❤️")
    ubicacion_empresa = st.text_input("Ciudad / Ubicación", value="Santa Bárbara de Barinas")
    rif_empresa = st.text_input("RIF", value="J-00000000-0")
    tlf_empresa = st.text_input("Teléfonos de Atención", value="+58 414-7015053")

    st.divider()
    st.markdown("## 🚙 Datos Completos del Sorteo")
    premio_rifa = st.text_input(
        "Sorteo de:",
        value="Toyota Autana 2006 Full Sonido + Moto Suzuki 2026 + $1,000"
    )
    loteria_ref = st.text_input("Por Lotería de:", value="Lotería Oficial / Triple Zulia")
    triples_ref = st.text_input("Modalidad / Triples:", value="Triple A - Triple B - Triple C")

    col_fh1, col_fh2 = st.columns(2)
    with col_fh1:
        fecha_sorteo = st.text_input("Fecha:", value="Sáb. 05 Dic 2026")
    with col_fh2:
        hora_sorteo = st.text_input("Hora:", value="10:10 PM")

    opcion_rango = st.selectbox(
        "Cantidad y Rango de Números",
        options=[
            "1,000 Números (Rango 000 al 999)",
            "10,000 Números (Rango 0000 al 9999)",
            "100,000 Números (Rango 00000 al 99999)"
        ],
        index=0
    )
    if "1,000" in opcion_rango:
        total_numeros = 1000
        etiqueta_rango = "000 al 999"
    elif "10,000" in opcion_rango:
        total_numeros = 10000
        etiqueta_rango = "0000 al 9999"
    else:
        total_numeros = 100000
        etiqueta_rango = "00000 al 99999"

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        precio_1_ticket = st.number_input("1 Ticket ($)", min_value=1.0, value=55.0, step=1.0)
    with col_p2:
        precio_promo_2 = st.number_input("2+ Tickets c/u ($)", min_value=1.0, value=50.0, step=1.0)

    col_t1, col_t2 = st.columns(2)
    with col_t1:
        tasa_bcv = st.number_input("Tasa Bs / $", min_value=1.0, value=65.50, step=0.5)
    with col_t2:
        tasa_cop = st.number_input("Tasa COP / $", min_value=100.0, value=4200.0, step=50.0)

    num_operadores = st.number_input(
        "Nro. de Operadores actuales (WhatsApp)",
        min_value=2,
        max_value=20,
        value=5,
        step=1
    )

    st.divider()
    st.markdown("## ⚙️ Conexión IA y Demo")
    clave_secreta = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
    api_key = st.text_input(
        "🔑 API Key Google Gemini",
        value=clave_secreta,
        type="password",
        help="Opcional en modo demo. Úsala para leer captures reales con IA."
    )

    if st.button("📥 Cargar 4 Escenarios de Prueba", use_container_width=True):
        init_db(total_numeros)
        cargar_escenarios_demo(precio_1_ticket, precio_promo_2, tasa_bcv, tasa_cop)
        st.success("¡4 escenarios cargados en Pestaña 2!")
        st.rerun()

    st.divider()
    st.markdown("### 🔐 Control de Licencia (Sathya)")
    licencia_activa = st.toggle("Licencia Comercial Activa (30 días)", value=True)
    if licencia_activa:
        st.success("Estado: ACTIVA • Ventas habilitadas")
    else:
        st.error("Estado: VENCIDA • Ventas congeladas (Histórico intacto)")

    confirmar_reset = st.checkbox("Confirmar reinicio de datos", value=False)
    if st.button("🗑️ Reiniciar Base de Datos Demo", use_container_width=True, disabled=not confirmar_reset):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM ordenes_v4")
        c.execute("DELETE FROM boletos_v4")
        conn.commit()
        conn.close()
        init_db(total_numeros)
        st.rerun()

init_db(total_numeros)
cuentas_activas = obtener_cuentas_receptoras()

# ==============================================================================
# 1. CINTILLO AMARILLO DE AUTORÍA ARRIBA SOBRE TODO (EN 2 LÍNEAS)
# 2. ENCABEZADO CORPORATIVO CENTRADO (SIN LÍNEAS EN BLANCO QUE ROMPAN EL HTML)
# ==============================================================================
eslogan_limpio = eslogan_empresa.strip()
bloque_eslogan = f'<div class="empresa-eslogan">({eslogan_limpio})</div>' if eslogan_limpio else ''

html_cabecera = (
    '<div class="cintillo-autor">'
    '<div>🎟️ RifaAI Pro — Automatización Inteligente de Rifas</div>'
    '<div>Auditoría OCR + Control Antifraude • Producciones e Inversiones Sathya</div>'
    '</div>'
    '<div class="empresa-header">'
    f'<div class="empresa-titulo">{nombre_empresa}</div>'
    f'{bloque_eslogan}'
    f'<div class="empresa-rif-ciudad">RIF {rif_empresa} - {ubicacion_empresa}</div>'
    f'<div class="empresa-tlfs">Tlfs.: {tlf_empresa}</div>'
    '<div class="sorteo-banner">'
    f'🏆 <b>Sorteo de:</b> {premio_rifa}<br>'
    f'🎱 <b>Por Lotería de:</b> {loteria_ref} &nbsp;|&nbsp; <b>Triples:</b> {triples_ref}<br>'
    f'📅 <b>Fecha:</b> {fecha_sorteo} &nbsp;|&nbsp; ⏰ <b>Hora:</b> {hora_sorteo} &nbsp;|&nbsp; '
    f'🎟️ <b>Sorteo:</b> {total_numeros:,} Nros.'
    '</div>'
    '</div>'
)
st.markdown(html_cabecera, unsafe_allow_html=True)

# ==============================================================================
# INTERRUPTOR DE MODO VIGILANCIA EN VIVO + BOTÓN DE REPORTE EN VOZ LATINA
# ==============================================================================
if "voz_trigger_count" not in st.session_state:
    st.session_state["voz_trigger_count"] = 0

col_top_vig, col_top_voz = st.columns([1.6, 1.0], gap="medium")
with col_top_vig:
    modo_vigilancia = st.toggle(
        "📡 Modo Vigilancia en Vivo (Auto-actualizar cada 15s)",
        value=False,
        help="Actívalo para monitorear ventas y órdenes entrantes en tiempo real sin tocar la pantalla. Apágalo mientras escribes o editas datos."
    )
with col_top_voz:
    btn_escuchar_reporte = st.button(
        "🔊 Escuchar Reporte",
        type="primary",
        use_container_width=True,
        help="Genera y lee en voz alta en español latinoamericano el resumen actual de ventas, cola y recaudación."
    )

if btn_escuchar_reporte:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM boletos_v4 WHERE estado = 'PAGADO'")
    vendidos_voz = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM ordenes_v4 WHERE estado = 'EN_REVISION'")
    pendientes_voz = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v4 WHERE estado = 'APROBADO'")
    recaudado_usd_voz = c.fetchone()[0]
    conn.close()

    rec_bs_voz = recaudado_usd_voz * tasa_bcv
    texto_rep = construir_texto_reporte_voz(
        nombre_empresa,
        premio_rifa,
        vendidos_voz,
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
        f"<div class='reporte-voz-box'>🗣️ <b>Resumen del Reporte Ejecutivo:</b><br>{st.session_state['reporte_voz_texto']}</div>",
        unsafe_allow_html=True
    )

intervalo_refresco = "15s" if modo_vigilancia else None

def _renderizar_metricas_contenido():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM boletos_v4 WHERE estado = 'PAGADO'")
    vendidos = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM ordenes_v4 WHERE estado = 'EN_REVISION'")
    pendientes = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v4 WHERE estado = 'APROBADO'")
    recaudado_usd = c.fetchone()[0]
    conn.close()

    rec_bs = recaudado_usd * tasa_bcv
    rec_cop = recaudado_usd * tasa_cop
    ahorro_pct = round((1 - (1 / num_operadores)) * 100)

    hora_sync_ve = formatear_hora_12h(obtener_hora_venezuela().time(), incluir_segundos=True)
    estado_texto = "🟢 Vigilancia activa (refresco cada 15s)" if modo_vigilancia else "⏸️ Actualización manual"
    st.markdown(
        f"<div class='vigilancia-badge'>{estado_texto} &nbsp;|&nbsp; "
        f"🕒 Última actualización (Hora Venezuela): <b>{hora_sync_ve}</b></div>",
        unsafe_allow_html=True
    )

    # Cuadrícula 2x2 para visualización horizontal perfecta sin recortes
    fila1_col1, fila1_col2 = st.columns(2)
    with fila1_col1:
        st.metric(
            label=f"Boletos Vendidos (Rango {etiqueta_rango})",
            value=f"{vendidos:,} / {total_numeros:,}"
        )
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
    "📱 1. Simulador Cliente",
    "🚦 2. Panel Supervisor (1-Clic)",
    "🔍 3. Buscador Público",
    "📘 4. Manuales de Uso",
    "⚙️ 5. Cuentas y WhatsApp"
])

# ==============================================================================
# PESTAÑA 1: SIMULADOR DE CLIENTE WHATSAPP + EXTRACCIÓN OCR
# ==============================================================================
with tab1:
    if not licencia_activa:
        st.error("⛔ **LICENCIA VENCIDA:** El módulo de recepción de nuevas ventas está pausado por falta de renovación. Tus datos históricos en las pestañas 2 y 3 siguen intactos.")
    else:
        col_form, col_ia = st.columns([1, 1], gap="large")

        with col_form:
            st.subheader("Datos del Participante")
            nombre = st.text_input("Nombre y Apellido", placeholder="Ej: Carlos Pérez")
            cedula = st.text_input("Cédula de Identidad", placeholder="Ej: V-18.456.789")
            telefono = st.text_input("WhatsApp", placeholder="Ej: 0414-7015053")
            cantidad = st.number_input(
                f"Cantidad de boletos (1 = ${precio_1_ticket:.0f} | 2+ = ${precio_promo_2:.0f} c/u)",
                min_value=1,
                max_value=100,
                value=2
            )

            monto_total_usd = calcular_total_usd(cantidad, precio_1_ticket, precio_promo_2)
            monto_total_bs = monto_total_usd * tasa_bcv
            monto_total_cop = monto_total_usd * tasa_cop

            tarifa_aplicada = f"Tarifa Individual (${precio_1_ticket:.0f})" if cantidad == 1 else f"Tarifa Promo (${precio_promo_2:.0f} c/u)"
            st.info(
                f"💰 **Total a transferir ({tarifa_aplicada}):** **`${monto_total_usd:,.2f} USD`**\n\n"
                f"• Pago Móvil: **`{monto_total_bs:,.2f} Bs`**\n"
                f"• Nequi / Bancolombia: **`{monto_total_cop:,.0f} COP`**"
            )

            # Mostrar cuentas receptoras activas al participante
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

            capture_muestra_bytes = generar_capture_muestra(monto_total_bs, nombre_empresa, cuentas_activas)
            st.download_button(
                label="📥 Descargar Capture Pago Móvil de Muestra (Para probar subida)",
                data=capture_muestra_bytes,
                file_name=f"Capture_{nombre_empresa.replace(' ', '')}_{int(monto_total_bs)}Bs.png",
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
                elif not archivo_capture and not modo_simulado:
                    st.warning("⚠️ Sube una imagen del comprobante o activa la casilla de simulación.")
                else:
                    with st.spinner("🤖 Extrayendo datos bancarios, verificando cuenta receptora y duplicados..."):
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

                            codigo_orden = f"ORD-{random.randint(1000, 9999)}"
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("""
                                INSERT INTO ordenes_v4 (
                                    codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
                                    cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
                                    banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
                                    semaforo, motivo_alerta, estado, creado_en
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
                            """, (
                                codigo_orden, nombre, cedula, telefono,
                                cantidad, monto_total_usd, monto_total_bs, monto_total_cop,
                                banco_detectado, moneda_det, resultado_ia.get("monto_detectado", 0.0),
                                ref_detectada, resultado_ia.get("fecha_comprobante", ""), semaforo,
                                motivo, datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            ))
                            conn.commit()
                            conn.close()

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
    st.subheader(f"🚦 Cola de Conciliación Rápida — {nombre_empresa} (1 Supervisor vs {num_operadores} Operadores)")

    def _renderizar_cola_supervisor_contenido():
        hora_cola_ve = formatear_hora_12h(obtener_hora_venezuela().time(), incluir_segundos=True)
        if modo_vigilancia:
            st.markdown(
                f"<div class='vigilancia-badge'>📡 Cola sincronizada automáticamente cada 15s &nbsp;|&nbsp; "
                f"🕒 Última revisión (Hora Venezuela): <b>{hora_cola_ve}</b></div>",
                unsafe_allow_html=True
            )

        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM ordenes_v4 ORDER BY id DESC")
        ordenes = [dict(row) for row in c.fetchall()]
        conn.close()

        if not ordenes:
            st.info("Aún no hay órdenes registradas. Usa el botón **'📥 Cargar 4 Escenarios de Prueba'** en el menú lateral o sube un comprobante en la Pestaña 1.")
        else:
            for orden in ordenes:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([2.2, 2.2, 1.4])

                    icono = "🟢" if orden["semaforo"] == "VERDE" else ("🟡" if orden["semaforo"] == "AMARILLO" else "🔴")
                    with c1:
                        st.markdown(f"### {icono} {orden['codigo_orden']} — {orden['cliente_nombre']}")
                        st.markdown(
                            f"<div class='dato-orden'>"
                            f"Cédula: {orden['cliente_cedula']} &nbsp;|&nbsp; Tel: {orden['cliente_telefono']}<br>"
                            f"Solicita: {orden['cantidad_tickets']} boleto(s) &nbsp;|&nbsp; "
                            f"Valor: ${orden['monto_esperado_usd']:,.2f} USD ({orden['monto_esperado_ves']:,.2f} Bs)"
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
                                nums = asignar_boletos_atomico(orden["id"], orden["cantidad_tickets"])
                                if nums:
                                    nums_str = ",".join(nums)
                                    firma = hashlib.sha256(f"{orden['codigo_orden']}-{nums_str}-{nombre_empresa}".encode()).hexdigest()
                                    conn = sqlite3.connect(DB_PATH)
                                    c = conn.cursor()
                                    c.execute("""
                                        UPDATE ordenes_v4 
                                        SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ?
                                        WHERE id = ?
                                    """, (nums_str, firma, orden["id"]))
                                    conn.commit()
                                    conn.close()
                                    st.rerun()
                            if st.button("❌ Rechazar", key=f"rec_{orden['id']}", use_container_width=True):
                                conn = sqlite3.connect(DB_PATH)
                                c = conn.cursor()
                                c.execute("UPDATE ordenes_v4 SET estado = 'RECHAZADO' WHERE id = ?", (orden["id"],))
                                conn.commit()
                                conn.close()
                                st.rerun()
                        elif orden["estado"] == "APROBADO":
                            st.success(f"APROBADO\nNúmeros: {orden['numeros_asignados']}")
                            img_bytes = generar_imagen_ticket(
                                orden, nombre_empresa, premio_rifa, loteria_ref, triples_ref, fecha_sorteo, hora_sorteo
                            )
                            st.download_button(
                                label="⬇️ Descargar Ticket QR",
                                data=img_bytes,
                                file_name=f"Ticket_{nombre_empresa.replace(' ', '')}_{orden['codigo_orden']}.png",
                                mime="image/png",
                                key=f"dl_{orden['id']}",
                                use_container_width=True
                            )
                        else:
                            st.error("RECHAZADO")

                    if orden["estado"] == "APROBADO":
                        with st.expander("🎟️ Ver Ticket Digital Generado (Con Código QR)"):
                            st.image(
                                generar_imagen_ticket(
                                    orden, nombre_empresa, premio_rifa, loteria_ref, triples_ref, fecha_sorteo, hora_sorteo
                                ),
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
# PESTAÑA 3: PORTAL DE TRANSPARENCIA PARA COMPRADORES
# ==============================================================================
with tab3:
    st.subheader(f"🔍 Consulta Pública de Boletos — {nombre_empresa}")
    busqueda = st.text_input("Introduce tu número de Cédula o Teléfono para verificar tus números (Ej: V-19.234.567):")

    if busqueda:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("""
            SELECT * FROM ordenes_v4 
            WHERE (cliente_cedula LIKE ? OR cliente_telefono LIKE ?)
              AND estado = 'APROBADO'
        """, (f"%{busqueda.strip()}%", f"%{busqueda.strip()}%"))
        resultados = [dict(row) for row in c.fetchall()]
        conn.close()

        if resultados:
            for r in resultados:
                st.success(f"✅ **{r['cliente_nombre']}** ({r['codigo_orden']}) — Boletos confirmados: **{r['numeros_asignados']}**")
                st.image(
                    generar_imagen_ticket(
                        r, nombre_empresa, premio_rifa, loteria_ref, triples_ref, fecha_sorteo, hora_sorteo
                    ),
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
        ### 1. Visión General del Sistema para la Gerencia
        **RifaAI Pro** centraliza toda la operación comercial y financiera de **{nombre_empresa}**, permitiendo que **1 solo supervisor** gestione con total seguridad el volumen de trabajo que antes requería **{num_operadores} operadores manuales**.

        ---

        ### 2. Tablero de Métricas, Reporte en Voz y Modo Vigilancia en Vivo
        * **Indicadores en Tiempo Real:** En la cabecera superior dispones de una cuadrícula permanente con:
          1. **Boletos Vendidos:** Avance exacto sobre la emisión total configurada (`{total_numeros:,}` números).
          2. **Órdenes por Aprobar:** Cantidad de comprobantes en cola esperando verificación bancaria.
          3. **Recaudación Validada:** Dinero real aprobado en **USD**, con su equivalente automático en **Bolívares (Bs)** y **Pesos Colombianos (COP)**.
          4. **Ahorro Operativo Estimado:** Porcentaje de reducción de carga operativa frente a tu equipo anterior.
        * **🔊 Escuchar Reporte (Voz en Español Latinoamericano):**
          * Con un solo toque genera y lee en voz alta un resumen ejecutivo con la hora de Venezuela (`America/Caracas`), el avance de boletos vendidos, las órdenes en cola por aprobar y la recaudación validada en dólares y bolívares.
        * **📡 Modo Vigilancia en Vivo (Auto-actualizar cada 15s):**
          * Si te encuentras de viaje o fuera de la oficina, activa el interruptor ubicado encima de las métricas.
          * El sistema refrescará automáticamente cada **15 segundos** tanto los totales recaudados como la cola de órdenes de la **Pestaña 2**, mostrando la hora exacta de sincronización (hora de Venezuela, `America/Caracas`).
          * *Recomendación:* Mantén el interruptor apagado cuando vayas a editar parámetros en la barra lateral o en la Pestaña 5 para que no interfiera mientras escribes.

        ---

        ### 3. Blindaje Antifraude, Cuentas Receptoras y Control de Licencia
        * **Cuentas Receptoras Vinculadas a la IA (Pestaña 5):** El motor de inteligencia artificial (`gemini-3.5-flash-lite`) cruza cada comprobante recibido contra las cuentas oficiales registradas (Pago Móvil Bs, Nequi/Bancolombia COP y Zelle/Binance USD). Si un cliente transfiere a otra cuenta o intenta reciclar una referencia ya utilizada, el sistema lo bloquea automáticamente en **Semáforo Rojo**.
        * **Control de Licencia Comercial (Barra Lateral):** Permite activar o suspender la recepción de nuevas ventas manteniendo intacto todo el historial de compradores, auditorías y boletos emitidos.

        ---

        ### 4. Uso del Simulador Visual de WhatsApp en Demostraciones Comerciales
        En la **Pestaña 5 (Cuentas y WhatsApp)** dispones de una maqueta interactiva de WhatsApp lista para presentar el sistema a socios o clientes:
        * Permite recorrer paso a paso el flujo real de atención (**Consulta → Pregunta de medio de pago → Entrega filtrada de cuenta → Recepción de comprobante y emisión de Boleto QR**).
        * Cualquier cambio que hagas en el **Control de Horario** (En Horario, Fuera de Horario o Pausa Temporal) o en el **Método de Pago elegido** se refleja al instante dentro de la conversación simulada.

        ---
        *Desarrollado por **Producciones e Inversiones Sathya** — Prof. Jesús Pulido.*
        """)

    with subtab_sup:
        st.markdown(f"""
        ### 1. ¿Cómo funciona la operación diaria del Supervisor?
        El **Agente de Inteligencia Artificial** calcula tarifas (individual **1 × ${precio_1_ticket:.0f}** o promoción **2+ × ${precio_promo_2:.0f} c/u**), convierte a **Bs** o **COP**, audita la foto del comprobante y llena la ficha en la **Pestaña 2**.
        **Tu labor como Supervisor** es verificar en el teléfono bancario de la empresa que el dinero esté acreditado y pulsar **«✅ Aprobar y Emitir Ticket»**.

        ---

        ### 2. Guía Rápida del Semáforo de Seguridad
        * 🟢 **SEMÁFORO VERDE (Aprobación Rápida):** Comprobante legítimo, monto exacto, cuenta receptora oficial y referencia única. *Acción: Confirma el abono en tu banco y pulsa Aprobar.*
        * 🟡 **SEMÁFORO AMARILLO (Revisión Visual):** Ligera variación por redondeo cambiario o imagen con brillo. *Acción: Verifica el monto exacto acreditado en tu banco antes de aprobar.*
        * 🔴 **SEMÁFORO ROJO (Bloqueo Antifraude):** Referencia duplicada, destino incorrecto, monto insuficiente o capture inválido. El botón de aprobación queda bloqueado; *Acción: Pulsa **«❌ Rechazar»**.*

        ---

        ### 3. Control de Horario, Filtro por Método de Pago y Copia en 1 Clic (Pestaña 5)
        * **Selector de 4 Estados Operativos:**
          * `🕒 Automático (según reloj)`: Cambia solo entre turno activo y fuera de horario según el reloj oficial de Venezuela (`UTC-4`).
          * `🟢 Forzar: En Horario` / `🟠 Forzar: Fuera de Horario`: Permite adelantar o extender el turno manualmente en cualquier momento.
          * `⏸️ Pausa Temporal (Revisión / Espera)`: Activa mensajes de espera ordenada mientras realizas arqueo o auditoría interna.
        * **Filtro por Método de Pago (`💳 Método de pago elegido por el cliente`):**
          * Primero envía el **Mensaje Filtro previo** para que el comprador indique si pagará en **Bs**, **COP** o **USD**.
          * Luego selecciona ese medio en el desplegable para que la **Plantilla 2** entregue **únicamente** los datos de esa cuenta y su monto exacto, evitando confusiones.
        * **Copia en 1 Clic:** Pulsa el icono de copiar ubicado en la **esquina superior derecha** de cada recuadro y pégalo directo en WhatsApp.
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
    st.subheader("💬 2. Generador de Plantillas de WhatsApp (1-Clic con Control Inteligente de Horario)")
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

    url_portal = st.text_input(
        "🔗 Enlace web de tu Portal de Registro / Consulta (para incluirlo en los mensajes):",
        value="https://rifasiademo-le9zdhsy56anlxmtlpj26p.streamlit.app"
    )

    # Bloques individuales por cuenta y tarifa filtrada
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

    # Bloque común de datos del sorteo, tarifas y tasas del día
    bloque_info_sorteo = (
        f"🎟️ *SORTEO OFICIAL — {nombre_empresa.upper()}*\n"
        f"🏆 *Premio:* {premio_rifa}\n"
        f"🎱 *Lotería:* {loteria_ref} | {triples_ref}\n"
        f"📅 *Fecha:* {fecha_sorteo} — ⏰ *Hora:* {hora_sorteo}\n"
        f"🔢 *Emisión:* {total_numeros:,} números (Rango {etiqueta_rango})\n\n"
        f"💰 *PRECIOS Y TASAS VIGENTES DEL DÍA:*\n"
        f"• *1 Boleto:* ${precio_1_ticket:.0f} USD ({precio_1_ticket * tasa_bcv:,.2f} Bs | {precio_1_ticket * tasa_cop:,.0f} COP)\n"
        f"• *Promo 2 o más boletos:* ${precio_promo_2:.0f} USD c/u ({precio_promo_2 * tasa_bcv:,.2f} Bs c/u | {precio_promo_2 * tasa_cop:,.0f} COP c/u)\n"
        f"• *Tasas de referencia:* {tasa_bcv:,.2f} Bs/$ | {tasa_cop:,.0f} COP/$"
    )

    # Mensaje Filtro previo (antes de enviar cuentas)
    plantilla_filtro = (
        f"¡Excelente elección! 🎟️ Para enviarte los datos exactos de *{nombre_empresa}* y evitar confusiones, "
        f"¿por cuál medio de pago deseas cancelar tus boletos?\n\n"
        f"1️⃣ *Pago Móvil (Bs)* — 1 boleto: {precio_1_ticket * tasa_bcv:,.2f} Bs | Promo 2+: {precio_promo_2 * tasa_bcv:,.2f} Bs c/u\n"
        f"2️⃣ *Nequi / Bancolombia (COP)* — 1 boleto: {precio_1_ticket * tasa_cop:,.0f} COP | Promo 2+: {precio_promo_2 * tasa_cop:,.0f} COP c/u\n"
        f"3️⃣ *Zelle / Binance (USD)* — 1 boleto: ${precio_1_ticket:.0f} USD | Promo 2+: ${precio_promo_2:.0f} USD c/u\n\n"
        f"👉 Respóndenos con el número *1, 2 o 3* y te pasamos la cuenta correspondiente de inmediato."
    )

    # Adaptación dinámica de las 3 plantillas principales según estado efectivo
    if estado_efectivo == "EN_HORARIO":
        plantilla_1 = (
            f"¡Hola! 👋 Qué gusto saludarte. Aquí tienes toda la información de nuestro sorteo activo en *{nombre_empresa}*:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"🕒 *Horario de atención:* de {hora_inicio_str} a {hora_cierre_str}.\n"
            f"👉 *Indícanos cuántos boletos deseas* o registra tu compra directamente en nuestro portal oficial:\n"
            f"{url_portal}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Ya te envío los datos oficiales de *{nombre_empresa}* para realizar tu pago y asegurar tus boletos:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Recuerda enviarnos el capture legible del comprobante* junto con tu *Nombre, Cédula y cantidad de boletos* para validarlo de inmediato dentro de nuestro horario (de {hora_inicio_str} a {hora_cierre_str}).\n"
            f"🔗 Portal oficial: {url_portal}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Tu pago está siendo verificado por nuestro supervisor en este momento. "
            f"En breve recibirás tu *boleto oficial con código QR* para el sorteo de *{premio_rifa}* ({fecha_sorteo} — {hora_sorteo}).\n\n"
            f"🔍 También puedes consultar tus números confirmados en cualquier momento en nuestro *Buscador Público*:\n"
            f"{url_portal}\n\n"
            f"🍀 ¡Gracias por participar con *{nombre_empresa}*!"
        )

    elif estado_efectivo == "FUERA_HORARIO":
        plantilla_1 = (
            f"¡Hola! 👋 Recibimos tu mensaje fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Mientras tanto, te comparto toda la información oficial de nuestro sorteo activo, precios y tasas vigentes:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"👉 Puedes ir adelantando tu solicitud por aquí o en nuestro portal oficial y te atenderemos a primera hora al abrir:\n"
            f"{url_portal}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Recibimos tu mensaje fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Si deseas adelantar tu compra para *{premio_rifa}*, aquí tienes los datos oficiales del medio seleccionado:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Envíanos tu comprobante* junto con tu *Nombre, Cédula y cantidad de boletos*; nuestro supervisor lo validará a primera hora al abrir (a partir de las {hora_inicio_str}).\n"
            f"🔗 Portal oficial: {url_portal}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Hemos recibido tu comprobante fuera de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}). "
            f"Tu solicitud para el sorteo de *{premio_rifa}* quedó registrada en cola y nuestro supervisor confirmará tu pago y emitirá tu *boleto oficial con código QR* a primera hora al abrir.\n\n"
            f"🔍 Luego podrás verificar tus números en nuestro *Buscador Público*:\n"
            f"{url_portal}\n\n"
            f"🍀 ¡Gracias por tu confianza en *{nombre_empresa}*!"
        )

    else:  # PAUSA_TEMPORAL
        plantilla_1 = (
            f"¡Hola! 👋 En este momento nuestro equipo está realizando una *pausa temporal de revisión y auditoría de pagos*. "
            f"Tu mensaje quedó registrado y será atendido en estricto orden de llegada dentro de nuestro horario de atención (de {hora_inicio_str} a {hora_cierre_str}).\n\n"
            f"Mientras tanto, aquí tienes la información oficial de nuestro sorteo activo, precios y tasas vigentes:\n\n"
            f"{bloque_info_sorteo}\n\n"
            f"🔗 Portal oficial: {url_portal}"
        )

        plantilla_2 = (
            f"¡Hola! 👋 Actualmente estamos en una *pausa temporal de verificación*. "
            f"Si deseas adelantar tu pago para el sorteo de *{premio_rifa}*, aquí tienes los datos oficiales del medio seleccionado:\n\n"
            f"{texto_cuentas_wa}\n\n"
            f"{texto_tarifas_filtradas}\n\n"
            f"📸 *Envíanos tu comprobante* junto con tu *Nombre, Cédula y cantidad de boletos*; en cuanto retomemos la atención (horario de {hora_inicio_str} a {hora_cierre_str}), nuestro supervisor lo validará en orden de llegada.\n"
            f"🔗 Portal oficial: {url_portal}"
        )

        plantilla_3 = (
            f"¡Hola! 👋 Hemos recibido tu comprobante correctamente. "
            f"En este momento nuestro equipo realiza una *pausa temporal de revisión*, por lo que tu validación y emisión del *boleto oficial con código QR* para *{premio_rifa}* se procesará en estricto orden de llegada dentro del horario de atención (de {hora_inicio_str} a {hora_cierre_str}).\n\n"
            f"🔍 Podrás verificar tus números confirmados en nuestro *Buscador Público*:\n"
            f"{url_portal}\n\n"
            f"🍀 ¡Gracias por tu paciencia y por participar con *{nombre_empresa}*!"
        )

    st.markdown("#### 📌 Plantilla 1: Información y Precios (Atajo `/sorteo`)")
    st.code(plantilla_1, language=None)

    st.markdown("#### 📌 Mensaje Filtro Previo: Preguntar Método de Pago (Atajo `/medio`)")
    st.code(plantilla_filtro, language=None)

    st.markdown(f"#### 📌 Plantilla 2: Datos de Pago Filtrados — `{metodo_pago_elegido}` (Atajo `/cuentas`)")
    st.code(plantilla_2, language=None)

    st.markdown("#### 📌 Plantilla 3: Confirmación / Seguimiento de Comprobante (Atajo `/boleto`)")
    st.code(plantilla_3, language=None)

    # ==========================================================================
    # SECCIÓN 3 DE PESTAÑA 5: SIMULADOR VISUAL DE CONVERSACIÓN DE WHATSAPP
    # ==========================================================================
    st.divider()
    st.subheader("📱 3. Simulador Visual de Conversación de WhatsApp (Para Demostraciones Comerciales)")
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

    burbujas_html = ['<div class="wa-date-pill">HOY • DEMOSTRACIÓN EN VIVO</div>']

    # Paso 1 siempre visible como inicio del hilo
    burbujas_html.append(
        '<div class="wa-bubble-client">'
        '¡Hola buenas! 👋 Vi la publicación del sorteo. ¿Qué precio tienen los boletos y cuándo juega?'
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

    # Vista previa del Boleto Digital QR en Paso 3 cuando está EN_HORARIO
    if paso_demo_wa.startswith("Paso 3:"):
        if estado_efectivo == "EN_HORARIO":
            st.success("✅ **Vista previa del Boleto Digital con Código QR** que recibe el comprador tras la validación en 1 clic:")
            orden_ejemplo_qr = {
                "codigo_orden": "ORD-DEMO",
                "cliente_nombre": "Carlos Pérez",
                "cliente_cedula": "V-18.456.789",
                "cliente_telefono": "0414-7015053",
                "banco_origen": metodo_pago_elegido.split(" ", 1)[-1],
                "referencia": "894512",
                "numeros_asignados": f"{formatear_numero_ticket(147, total_numeros)},{formatear_numero_ticket(832, total_numeros)}",
                "hash_seguridad": hashlib.sha256(f"ORD-DEMO-{nombre_empresa}".encode()).hexdigest()
            }
            img_qr_demo = generar_imagen_ticket(
                orden_ejemplo_qr, nombre_empresa, premio_rifa, loteria_ref, triples_ref, fecha_sorteo, hora_sorteo
            )
            st.image(img_qr_demo, caption="Boleto Oficial con Código QR enviado al WhatsApp del cliente", width=660)
        else:
            st.info(
                f"⏳ En estado **{estado_efectivo.replace('_', ' ')}**, el sistema acusa recibo del comprobante y deja la solicitud en cola para emitir el **Boleto Digital QR** en cuanto el supervisor reactive la atención (a partir de las **{hora_inicio_str}**)."
            )