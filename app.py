import streamlit as st
import sqlite3
import json
import random
import hashlib
import io
from datetime import datetime, date
from PIL import Image, ImageDraw, ImageFont
import qrcode

try:
    from google import genai
    from google.genai import types
    GENAI_DISPONIBLE = True
except ImportError:
    GENAI_DISPONIBLE = False

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA (OPTIMIZADA PARA TABLET 10" HORIZONTAL Y VERTICAL)
# ==============================================================================
st.set_page_config(
    page_title="Galíndez Motos | RifaAI Pro - Sathya",
    page_icon="🎟️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = "rifas_galindez_demo_v3.db"

# Estilos CSS personalizados para legibilidad en tablet y tarjetas de orden
st.markdown("""
<style>
    .empresa-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        color: #ffffff;
        padding: 18px 22px;
        border-radius: 12px;
        border-left: 6px solid #f59e0b;
        margin-bottom: 10px;
    }
    .empresa-titulo {
        font-size: 28px;
        font-weight: 800;
        margin: 0;
        line-height: 1.2;
        color: #ffffff;
    }
    .empresa-meta {
        font-size: 14.5px;
        color: #e2e8f0;
        margin-top: 6px;
    }
    .subtitulo-rifaai {
        background-color: #fef3c7;
        color: #78350f;
        border: 1px solid #f59e0b;
        padding: 8px 14px;
        border-radius: 8px;
        font-size: 15px;
        font-weight: 700;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        margin-bottom: 16px;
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
</style>
""", unsafe_allow_html=True)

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
# CAPA DE BASE DE DATOS (SQLITE CON BLOQUEO DE DUPLICADOS)
# ==============================================================================
def init_db(total_numeros: int = 1000):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_v3 (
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
        CREATE TABLE IF NOT EXISTS boletos_v3 (
            numero TEXT PRIMARY KEY,
            estado TEXT DEFAULT 'DISPONIBLE',
            orden_id INTEGER
        )
    """)

    c.execute("SELECT COUNT(*) FROM boletos_v3")
    actuales = c.fetchone()[0]
    if actuales != total_numeros:
        c.execute("DELETE FROM boletos_v3")
        numeros = [(formatear_numero_ticket(i, total_numeros), "DISPONIBLE", None) for i in range(total_numeros)]
        c.executemany("INSERT INTO boletos_v3 (numero, estado, orden_id) VALUES (?, ?, ?)", numeros)

    conn.commit()
    conn.close()

def verificar_referencia_duplicada(referencia: str) -> bool:
    if not referencia:
        return False
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id FROM ordenes_v3 
        WHERE UPPER(TRIM(referencia)) = UPPER(TRIM(?)) 
          AND estado IN ('EN_REVISION', 'APROBADO')
    """, (referencia,))
    existe = c.fetchone() is not None
    conn.close()
    return existe

def asignar_boletos_atomico(orden_id: int, cantidad: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT numero FROM boletos_v3 WHERE estado = 'DISPONIBLE'")
    disponibles = [row[0] for row in c.fetchall()]

    if len(disponibles) < cantidad:
        conn.close()
        return []

    seleccionados = sorted(random.sample(disponibles, cantidad))
    for num in seleccionados:
        c.execute(
            "UPDATE boletos_v3 SET estado = 'PAGADO', orden_id = ? WHERE numero = ?",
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

    # Caso 1: Ya APROBADO (2 tickets en $100 USD) con boleto QR generado
    m1_usd = calcular_total_usd(2, precio_1, precio_promo)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v3 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1001", "María Fernanda Gómez", "V-19.234.567", "0414-7123456",
        2, m1_usd, m1_usd * tasa_bcv, m1_usd * tasa_cop,
        "Banco de Venezuela (0102)", "VES", round(m1_usd * tasa_bcv, 2), "894512", hoy,
        "VERDE", "Comprobante nítido, monto exacto (Promo 2 x $100) y referencia única.", ahora
    ))
    conn.commit()
    c.execute("SELECT id FROM ordenes_v3 WHERE codigo_orden = 'ORD-1001'")
    row1 = c.fetchone()
    if row1:
        nums = asignar_boletos_atomico(row1[0], 2)
        if nums:
            nums_str = ",".join(nums)
            firma = hashlib.sha256(f"ORD-1001-{nums_str}-GALINDEZ".encode()).hexdigest()
            c.execute("UPDATE ordenes_v3 SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ? WHERE id = ?", (nums_str, firma, row1[0]))

    # Caso 2: Semáforo VERDE (1 ticket en $55 USD por Pago Móvil)
    m2_usd = calcular_total_usd(1, precio_1, precio_promo)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v3 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1002", "José Gregorio Zambrano", "V-15.876.543", "0424-7654321",
        1, m2_usd, m2_usd * tasa_bcv, m2_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), "452109", hoy,
        "VERDE", "Pago Móvil validado: monto exacto ($55 USD) y fecha de hoy.", ahora
    ))

    # Caso 3: Semáforo AMARILLO (3 tickets en $150 USD por Nequi Pesos COP con ligera variación)
    m3_usd = calcular_total_usd(3, precio_1, precio_promo)
    monto_cop_ligero = round((m3_usd * tasa_cop) - 1000, 0)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v3 (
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
        INSERT OR IGNORE INTO ordenes_v3 (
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
# GENERADOR DE CAPTURE DE PAGO MÓVIL DE MUESTRA (PARA PRUEBAS EN VIVO)
# ==============================================================================
def generar_capture_muestra(monto_bs: float, empresa: str) -> bytes:
    ancho, alto = 420, 680
    img = Image.new("RGB", (ancho, alto), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, ancho, 90], fill=(180, 20, 45))
    f_tit = ImageFont.load_default(size=20)
    f_sub = ImageFont.load_default(size=14)
    f_val = ImageFont.load_default(size=17)
    f_big = ImageFont.load_default(size=26)

    draw.text((25, 22), "COMPROBANTE PAGO MÓVIL", fill=(255, 255, 255), font=f_tit)
    draw.text((25, 52), "Banco de Venezuela • Operación Exitosa", fill=(255, 220, 220), font=f_sub)

    draw.rectangle([20, 110, ancho - 20, 620], fill=(255, 255, 255), outline=(210, 215, 225), width=2)
    draw.text((40, 135), "MONTO TRANSFERIDO:", fill=(100, 110, 125), font=f_sub)
    draw.text((40, 160), f"Bs. {monto_bs:,.2f}", fill=(22, 163, 74), font=f_big)

    ref_demo = f"{random.randint(100000, 999999)}"
    fecha_hoy = datetime.now().strftime("%d/%m/%Y %H:%M")

    campos = [
        ("Nro. de Referencia:", ref_demo),
        ("Fecha y Hora:", fecha_hoy),
        ("Banco Origen:", "0102 - Banco de Venezuela"),
        ("Banco Destino:", "0134 - Banesco"),
        ("Beneficiario:", empresa[:26]),
        ("Concepto:", "Tickets Rifa Diciembre"),
        ("Estado:", "APROBADO / LIQUIDADO")
    ]

    y = 225
    for etiqueta, valor in campos:
        draw.line([40, y - 10, ancho - 40, y - 10], fill=(235, 238, 242), width=1)
        draw.text((40, y), etiqueta, fill=(110, 120, 135), font=f_sub)
        draw.text((40, y + 20), valor, fill=(30, 41, 59), font=f_val)
        y += 55

    draw.text((45, 640), "Imagen de prueba OCR • RifaAI Pro", fill=(130, 140, 155), font=f_sub)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# MOTOR DE INTELIGENCIA ARTIFICIAL (GEMINI FLASH MULTIMODAL)
# ==============================================================================
def analizar_comprobante_ia(api_key: str, imagen: Image.Image, monto_bs: float, monto_cop: float, monto_usd: float) -> dict:
    prompt = f"""
    Eres un auditor financiero experto en comprobantes bancarios de Venezuela y Colombia (Pago Móvil, transferencias, Zelle, Binance, Nequi, Bancolombia).
    Analiza la imagen adjunta y compárala contra los montos esperados de esta orden (tolerancia +-2%):
    - Si pagó en Bolívares (VES): {monto_bs:.2f} Bs
    - Si pagó en Pesos Colombianos (COP): {monto_cop:,.0f} COP
    - Si pagó en Dólares (USD / Zelle / Binance): ${monto_usd:.2f} USD
    Fecha de referencia actual: {date.today().isoformat()}.

    Extrae los datos y clasifica el riesgo en un semáforo:
    - "VERDE": Es un comprobante bancario legítimo, nítido, el monto coincide con alguna de las monedas esperadas y tiene número de referencia visible.
    - "AMARILLO": Imagen algo borrosa o monto con ligera diferencia, requiere revisión visual del supervisor.
    - "ROJO": No es un comprobante de pago, la referencia está cortada/ilegible, muestra operación fallida o el monto es muy inferior.

    Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
    {{
        "es_comprobante_valido": true,
        "banco_origen": "Nombre del banco o billetera",
        "moneda_detectada": "VES",
        "monto_detectado": 0.00,
        "referencia_bancaria": "Ultimos 6 a 8 digitos",
        "fecha_comprobante": "YYYY-MM-DD",
        "semaforo": "VERDE",
        "motivo_alerta": "Explicacion breve del diagnostico en español"
    }}
    """
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[imagen, prompt],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1
        )
    )
    return json.loads(response.text)

# ==============================================================================
# GENERADOR DE BOLETO DIGITAL PNG CON CÓDIGO QR
# ==============================================================================
def generar_imagen_ticket(orden: dict, empresa: str, premio_rifa: str, loteria: str) -> bytes:
    ancho, alto = 820, 450
    img = Image.new("RGB", (ancho, alto), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    draw.rectangle([12, 12, ancho - 12, alto - 12], outline=(245, 158, 11), width=4)
    draw.rectangle([12, 12, ancho - 12, 100], fill=(245, 158, 11))

    font_lg = ImageFont.load_default(size=24)
    font_md = ImageFont.load_default(size=18)
    font_sm = ImageFont.load_default(size=14)
    font_num = ImageFont.load_default(size=25)

    draw.text((28, 22), f"{empresa.upper()} — BOLETO OFICIAL", fill=(15, 23, 42), font=font_lg)
    draw.text((28, 56), f"Premio: {premio_rifa} | Juega: {loteria}", fill=(30, 41, 59), font=font_sm)

    draw.text((28, 120), f"PARTICIPANTE: {orden['cliente_nombre'].upper()}", fill=(248, 250, 252), font=font_md)
    draw.text((28, 150), f"CÉDULA: {orden['cliente_cedula']}   |   TEL: {orden['cliente_telefono']}   |   ORDEN: {orden['codigo_orden']}", fill=(203, 213, 225), font=font_sm)
    draw.text((28, 178), f"PAGO VALIDADO: {orden['banco_origen']} (Ref: #{orden['referencia']})", fill=(74, 222, 128), font=font_sm)

    draw.rectangle([28, 215, 550, 360], fill=(30, 41, 59), outline=(148, 163, 184), width=2)
    draw.text((44, 225), "TUS NÚMEROS DE LA SUERTE:", fill=(245, 158, 11), font=font_sm)

    nums = orden["numeros_asignados"].split(",")
    texto_nums = "   ".join([f"[{n}]" for n in nums])
    if len(texto_nums) > 36:
        mitad = len(nums) // 2
        linea1 = "  ".join([f"[{n}]" for n in nums[:mitad]])
        linea2 = "  ".join([f"[{n}]" for n in nums[mitad:]])
        draw.text((44, 258), linea1, fill=(255, 255, 255), font=font_num)
        draw.text((44, 298), linea2, fill=(255, 255, 255), font=font_num)
    else:
        draw.text((44, 272), texto_nums, fill=(255, 255, 255), font=font_num)

    firma = orden.get("hash_seguridad") or "VALIDO-SATHYA"
    draw.text((28, 380), f"Sello Digital: {firma[:26]}...", fill=(148, 163, 184), font=font_sm)
    draw.text((28, 404), "Sistema RifaAI Pro • Tecnología Producciones e Inversiones Sathya", fill=(148, 163, 184), font=font_sm)

    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(f"VALIDO|{empresa}|{orden['codigo_orden']}|{orden['cliente_cedula']}|{orden['numeros_asignados']}|{firma[:12]}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").resize((195, 195))
    img.paste(qr_img, (580, 130))
    draw.text((595, 335), "ESCANEA PARA VERIFICAR", fill=(245, 158, 11), font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# BARRA LATERAL: DATOS DE LA EMPRESA, PARÁMETROS DE RIFA Y LICENCIA
# ==============================================================================
with st.sidebar:
    st.markdown("## 🏢 Datos de la Empresa")
    nombre_empresa = st.text_input("Nombre Comercial", value="Galíndez Motos")
    eslogan_empresa = st.text_input("Eslogan", value="Alegrando Corazones ❤️")
    ubicacion_empresa = st.text_input("Ubicación", value="Santa Bárbara de Barinas")
    rif_empresa = st.text_input("RIF", value="J-00000000-0")
    tlf_empresa = st.text_input("Teléfonos de Atención", value="+58 414-7015053")

    st.divider()
    st.markdown("## 🚙 Parámetros del Sorteo")
    premio_rifa = st.text_input("Premios Principales", value="Toyota Autana 2006 Full Sonido + Moto Suzuki 2026 + $1,000")
    loteria_ref = st.text_input("Lotería / Jugada", value="Triple A / Triple C • 10:10 PM")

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

    st.divider()
    st.markdown("## ⚙️ Conexión IA y Demo")
    api_key = st.text_input(
        "🔑 API Key Google Gemini",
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
        c.execute("DELETE FROM ordenes_v3")
        c.execute("DELETE FROM boletos_v3")
        conn.commit()
        conn.close()
        init_db(total_numeros)
        st.rerun()

init_db(total_numeros)

# ==============================================================================
# CABECERA CORPORATIVA + SUBTÍTULO EN UNA SOLA LÍNEA + MÉTRICAS 2x2
# ==============================================================================
st.markdown(f"""
<div class="empresa-header">
    <div class="empresa-titulo">{nombre_empresa} — {eslogan_empresa}</div>
    <div class="empresa-meta">
        📍 <b>Ubicación:</b> {ubicacion_empresa} &nbsp;|&nbsp; 
        🪪 <b>RIF:</b> {rif_empresa} &nbsp;|&nbsp; 
        📞 <b>Tlfs.:</b> {tlf_empresa} &nbsp;|&nbsp;
        🎟️ <b>Serie Activa:</b> {total_numeros:,} Nros ({etiqueta_rango})
    </div>
</div>
<div class="subtitulo-rifaai">
    🎟️ RifaAI Pro — Automatización Inteligente de Rifas • Auditoría OCR + Control Antifraude (Sathya)
</div>
""", unsafe_allow_html=True)

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM boletos_v3 WHERE estado = 'PAGADO'")
vendidos = c.fetchone()[0]
c.execute("SELECT COUNT(*) FROM ordenes_v3 WHERE estado = 'EN_REVISION'")
pendientes = c.fetchone()[0]
c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v3 WHERE estado = 'APROBADO'")
recaudado_usd = c.fetchone()[0]
conn.close()

rec_bs = recaudado_usd * tasa_bcv
rec_cop = recaudado_usd * tasa_cop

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
    st.markdown(f"<span style='color:#374151; font-size:14.5px;'>({rec_bs:,.2f} Bs / {rec_cop:,.0f} COP)</span>", unsafe_allow_html=True)
with fila2_col2:
    st.metric(
        label="Ahorro Operativo Estimado",
        value="80% (1 vs 5 Operadores)"
    )

st.divider()

# ==============================================================================
# PESTAÑAS PRINCIPALES
# ==============================================================================
tab1, tab2, tab3, tab4 = st.tabs([
    "📱 1. Simulador Cliente",
    "🚦 2. Panel Supervisor (1-Clic)",
    "🔍 3. Buscador Público",
    "📘 4. Manual del Supervisor"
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

            tarifa_aplicada = "Tarifa Individual ($55)" if cantidad == 1 else f"Tarifa Promo (${precio_promo_2:.0f} c/u)"
            st.info(
                f"💰 **Total a transferir ({tarifa_aplicada}):** **`${monto_total_usd:,.2f} USD`**\n\n"
                f"• Pago Móvil: **`{monto_total_bs:,.2f} Bs`**\n"
                f"• Nequi / Bancolombia: **`{monto_total_cop:,.0f} COP`**"
            )

            capture_muestra_bytes = generar_capture_muestra(monto_total_bs, nombre_empresa)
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
                    with st.spinner("🤖 Extrayendo datos bancarios y verificando duplicados..."):
                        try:
                            if archivo_capture:
                                img_pil = Image.open(archivo_capture)
                                st.image(img_pil, caption="Comprobante recibido", width=240)

                            if api_key and GENAI_DISPONIBLE and archivo_capture and not modo_simulado:
                                resultado_ia = analizar_comprobante_ia(
                                    api_key, img_pil, monto_total_bs, monto_total_cop, monto_total_usd
                                )
                            else:
                                resultado_ia = {
                                    "es_comprobante_valido": True,
                                    "banco_origen": "Banco de Venezuela (0102)",
                                    "moneda_detectada": "VES",
                                    "monto_detectado": round(monto_total_bs, 2),
                                    "referencia_bancaria": str(random.randint(100000, 999999)),
                                    "fecha_comprobante": date.today().isoformat(),
                                    "semaforo": "VERDE",
                                    "motivo_alerta": f"Monto exacto (${monto_total_usd:.0f} USD), fecha de hoy y referencia única."
                                }

                            ref_detectada = str(resultado_ia.get("referencia_bancaria", ""))
                            banco_detectado = str(resultado_ia.get("banco_origen", "Desconocido"))
                            moneda_det = str(resultado_ia.get("moneda_detectada", "VES"))
                            semaforo = resultado_ia.get("semaforo", "AMARILLO")
                            motivo = resultado_ia.get("motivo_alerta", "")

                            if verificar_referencia_duplicada(ref_detectada):
                                semaforo = "ROJO"
                                motivo = f"ALERTA DE FRAUDE: La referencia #{ref_detectada} ya fue registrada anteriormente en el sistema."

                            codigo_orden = f"ORD-{random.randint(1000, 9999)}"
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("""
                                INSERT INTO ordenes_v3 (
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
                            st.info("👉 Pasa ahora a la **Pestaña 2 (Panel Supervisor)** para aprobar el pago en 1 clic.")

                        except Exception as e:
                            st.error(f"Error al procesar con la IA: {e}")

# ==============================================================================
# PESTAÑA 2: PANEL DEL ÚNICO SUPERVISOR (APROBACIÓN EN 1 CLIC)
# ==============================================================================
with tab2:
    st.subheader(f"🚦 Cola de Conciliación Rápida — {nombre_empresa} (1 Supervisor vs 5 Operadores)")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM ordenes_v3 ORDER BY id DESC")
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
                        f"Banco leído: {orden['banco_origen']}<br>"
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
                        if st.button("✅ Aprobar y Emitir Ticket", key=f"apr_{orden['id']}", type="primary", use_container_width=True):
                            nums = asignar_boletos_atomico(orden["id"], orden["cantidad_tickets"])
                            if nums:
                                nums_str = ",".join(nums)
                                firma = hashlib.sha256(f"{orden['codigo_orden']}-{nums_str}-{nombre_empresa}".encode()).hexdigest()
                                conn = sqlite3.connect(DB_PATH)
                                c = conn.cursor()
                                c.execute("""
                                    UPDATE ordenes_v3 
                                    SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ?
                                    WHERE id = ?
                                """, (nums_str, firma, orden["id"]))
                                conn.commit()
                                conn.close()
                                st.rerun()
                        if st.button("❌ Rechazar", key=f"rec_{orden['id']}", use_container_width=True):
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("UPDATE ordenes_v3 SET estado = 'RECHAZADO' WHERE id = ?", (orden["id"],))
                            conn.commit()
                            conn.close()
                            st.rerun()
                    elif orden["estado"] == "APROBADO":
                        st.success(f"APROBADO\nNúmeros: {orden['numeros_asignados']}")
                        img_bytes = generar_imagen_ticket(orden, nombre_empresa, premio_rifa, loteria_ref)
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
                        st.image(generar_imagen_ticket(orden, nombre_empresa, premio_rifa, loteria_ref), width=640)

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
            SELECT * FROM ordenes_v3 
            WHERE (cliente_cedula LIKE ? OR cliente_telefono LIKE ?)
              AND estado = 'APROBADO'
        """, (f"%{busqueda.strip()}%", f"%{busqueda.strip()}%"))
        resultados = [dict(row) for row in c.fetchall()]
        conn.close()

        if resultados:
            for r in resultados:
                st.success(f"✅ **{r['cliente_nombre']}** ({r['codigo_orden']}) — Boletos confirmados: **{r['numeros_asignados']}**")
                st.image(generar_imagen_ticket(r, nombre_empresa, premio_rifa, loteria_ref), width=600)
        else:
            st.warning("No se encontraron boletos aprobados con ese dato.")

# ==============================================================================
# PESTAÑA 4: MANUAL DIDÁCTICO DEL SUPERVISOR
# ==============================================================================
with tab4:
    st.subheader(f"📘 Manual Operativo del Supervisor — {nombre_empresa}")
    st.markdown("""
    ### 1. ¿Cómo funciona la operación automatizada?
    En lugar de tener 5 teléfonos atendiendo chats y anotando números a mano desde los Estados de WhatsApp, el **Agente de Inteligencia Artificial** recibe los mensajes de los clientes las 24 horas:
    * Calcula automáticamente si aplica tarifa individual (**1 × $55**) o promoción (**2 o más × $50 c/u**).
    * Convierte el monto exacto a **Bolívares (Pago Móvil)** o **Pesos Colombianos (Nequi/Bancolombia)**.
    * Lee la foto del comprobante bancario y llena sola la ficha del cliente en la **Pestaña 2**.

    **Tu única labor como Supervisor** es confirmar en el teléfono bancario de la empresa que el dinero cayó en la cuenta y pulsar **«✅ Aprobar y Emitir Ticket»**.

    ---

    ### 2. Guía Rápida del Semáforo de Seguridad
    * 🟢 **SEMÁFORO VERDE (Aprobación Rápida):**  
      La IA leyó el comprobante, verificó que el monto coincide con los boletos pedidos, la fecha es de hoy y la referencia nunca ha sido utilizada. *Acción: Confirma en tu banco y pulsa Aprobar.*
    * 🟡 **SEMÁFORO AMARILLO (Revisión Visual):**  
      La imagen tiene algo de brillo o hay una pequeña diferencia por redondeo cambiario (en Bs o Pesos COP). *Acción: Verifica el monto exacto acreditado en tu banco antes de aprobar.*
    * 🔴 **SEMÁFORO ROJO (Bloqueo Antifraude):**  
      El sistema detectó que **ese número de referencia ya fue usado en otra orden**, que el capture es falso o que la operación falló. *Acción: Pulsa **«❌ Rechazar»** para liberar esos números de inmediato.*

    ---
    *Sistema desarrollado por **Producciones e Inversiones Sathya** — Prof. Jesús Pulido.*
    """)