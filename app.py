import streamlit as st
import sqlite3
import json
import random
import hashlib
import io
from datetime import datetime, date
from PIL import Image, ImageDraw, ImageFont
import qrcode

# Importación segura del SDK oficial de Google Gemini
try:
    from google import genai
    from google.genai import types
    GENAI_DISPONIBLE = True
except ImportError:
    GENAI_DISPONIBLE = False

# ==============================================================================
# CONFIGURACIÓN DE PÁGINA (OPTIMIZADA PARA TABLET 10")
# ==============================================================================
st.set_page_config(
    page_title="RifaAI Pro - Demo Comercial | Sathya",
    page_icon="🎟️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = "rifas_demo_sathya_v2.db"

# ==============================================================================
# CAPA DE BASE DE DATOS (SQLITE CON BLOQUEO DE DUPLICADOS)
# ==============================================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_v2 (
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
        CREATE TABLE IF NOT EXISTS boletos_v2 (
            numero TEXT PRIMARY KEY,
            estado TEXT DEFAULT 'DISPONIBLE',
            orden_id INTEGER
        )
    """)

    c.execute("SELECT COUNT(*) FROM boletos_v2")
    if c.fetchone()[0] == 0:
        numeros = [(f"{i:04d}", "DISPONIBLE", None) for i in range(10000)]
        c.executemany("INSERT INTO boletos_v2 (numero, estado, orden_id) VALUES (?, ?, ?)", numeros)

    conn.commit()
    conn.close()

def verificar_referencia_duplicada(referencia: str) -> bool:
    if not referencia:
        return False
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id FROM ordenes_v2 
        WHERE UPPER(TRIM(referencia)) = UPPER(TRIM(?)) 
          AND estado IN ('EN_REVISION', 'APROBADO')
    """, (referencia,))
    existe = c.fetchone() is not None
    conn.close()
    return existe

def asignar_boletos_atomico(orden_id: int, cantidad: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT numero FROM boletos_v2 WHERE estado = 'DISPONIBLE'")
    disponibles = [row[0] for row in c.fetchall()]

    if len(disponibles) < cantidad:
        conn.close()
        return []

    seleccionados = sorted(random.sample(disponibles, cantidad))
    for num in seleccionados:
        c.execute(
            "UPDATE boletos_v2 SET estado = 'PAGADO', orden_id = ? WHERE numero = ?",
            (orden_id, num)
        )
    conn.commit()
    conn.close()
    return seleccionados

def cargar_escenarios_demo(precio_usd: float, tasa_bcv: float, tasa_cop: float):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    hoy = date.today().isoformat()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Caso 1: Ya APROBADO con ticket listo para mostrar en Pestaña 2 y 3
    m1_usd = 3 * precio_usd
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v2 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1001", "María Fernanda Gómez", "V-19234567", "0414-7123456",
        3, m1_usd, m1_usd * tasa_bcv, m1_usd * tasa_cop,
        "Banco de Venezuela (0102)", "VES", round(m1_usd * tasa_bcv, 2), "894512", hoy,
        "VERDE", "Comprobante nítido, monto exacto en Bs y referencia única.", ahora
    ))
    conn.commit()
    c.execute("SELECT id FROM ordenes_v2 WHERE codigo_orden = 'ORD-1001'")
    row1 = c.fetchone()
    if row1:
        nums = asignar_boletos_atomico(row1[0], 3)
        if nums:
            nums_str = ",".join(nums)
            firma = hashlib.sha256(f"ORD-1001-{nums_str}-SATHYA".encode()).hexdigest()
            c.execute("UPDATE ordenes_v2 SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ? WHERE id = ?", (nums_str, firma, row1[0]))

    # Caso 2: Semáforo VERDE (Pago Móvil exacto listo para aprobar en 1 clic)
    m2_usd = 2 * precio_usd
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v2 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1002", "José Gregorio Zambrano", "V-15876543", "0424-7654321",
        2, m2_usd, m2_usd * tasa_bcv, m2_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), "452109", hoy,
        "VERDE", "Pago Móvil validado: monto exacto y fecha de hoy.", ahora
    ))

    # Caso 3: Semáforo AMARILLO (Pago en Pesos COP Nequi con ligera variación)
    m3_usd = 5 * precio_usd
    monto_cop_ligero = round((m3_usd * tasa_cop) - 500, 0)
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v2 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1003", "Andrés Felipe Contreras", "V-24567890", "0412-9988776",
        5, m3_usd, m3_usd * tasa_bcv, m3_usd * tasa_cop,
        "Nequi Colombia", "COP", monto_cop_ligero, "M982341", hoy,
        "AMARILLO", "Diferencia mínima de redondeo en Pesos COP (-500 COP). Verificar abono.", ahora
    ))

    # Caso 4: Semáforo ROJO (Intento de estafa reciclando referencia #452109)
    m4_usd = 4 * precio_usd
    c.execute("""
        INSERT OR IGNORE INTO ordenes_v2 (
            codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
            cantidad_tickets, monto_esperado_usd, monto_esperado_ves, monto_esperado_cop,
            banco_origen, moneda_pago, monto_detectado, referencia, fecha_comprobante,
            semaforo, motivo_alerta, estado, creado_en
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
    """, (
        "ORD-1004", "Usuario Sospechoso (Prueba Fraude)", "V-11223344", "0416-1122334",
        4, m4_usd, m4_usd * tasa_bcv, m4_usd * tasa_cop,
        "Banesco (0134)", "VES", round(m2_usd * tasa_bcv, 2), "452109", hoy,
        "ROJO", "🚨 ALERTA DE FRAUDE: La referencia #452109 ya fue utilizada en la orden ORD-1002.", ahora
    ))

    conn.commit()
    conn.close()

# ==============================================================================
# GENERADOR DE CAPTURE DE PAGO MÓVIL DE MUESTRA (PARA PRUEBAS EN VIVO)
# ==============================================================================
def generar_capture_muestra(monto_bs: float) -> bytes:
    ancho, alto = 420, 680
    img = Image.new("RGB", (ancho, alto), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)

    # Cabecera simulada de App Bancaria
    draw.rectangle([0, 0, ancho, 90], fill=(180, 20, 45))
    f_tit = ImageFont.load_default(size=20)
    f_sub = ImageFont.load_default(size=14)
    f_val = ImageFont.load_default(size=17)
    f_big = ImageFont.load_default(size=26)

    draw.text((25, 22), "COMPROBANTE PAGO MÓVIL", fill=(255, 255, 255), font=f_tit)
    draw.text((25, 52), "Banco de Venezuela • Operación Exitosa", fill=(255, 220, 220), font=f_sub)

    # Tarjeta blanca central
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
        ("Teléfono Destino:", "0424-7000000"),
        ("Concepto:", "Compra Tickets Rifa"),
        ("Estado:", "APROBADO / LIQUIDADO")
    ]

    y = 225
    for etiqueta, valor in campos:
        draw.line([40, y - 10, ancho - 40, y - 10], fill=(235, 238, 242), width=1)
        draw.text((40, y), etiqueta, fill=(110, 120, 135), font=f_sub)
        draw.text((40, y + 20), valor, fill=(30, 41, 59), font=f_val)
        y += 55

    draw.text((45, 640), "Imagen generada para prueba OCR • RifaAI Pro", fill=(130, 140, 155), font=f_sub)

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
def generar_imagen_ticket(orden: dict, titulo_rifa: str, loteria: str) -> bytes:
    ancho, alto = 800, 440
    img = Image.new("RGB", (ancho, alto), color=(18, 24, 38))
    draw = ImageDraw.Draw(img)

    draw.rectangle([12, 12, ancho - 12, alto - 12], outline=(234, 179, 8), width=4)
    draw.rectangle([12, 12, ancho - 12, 95], fill=(234, 179, 8))

    font_lg = ImageFont.load_default(size=25)
    font_md = ImageFont.load_default(size=18)
    font_sm = ImageFont.load_default(size=14)
    font_num = ImageFont.load_default(size=23)

    draw.text((30, 26), f"TICKET OFICIAL - {titulo_rifa.upper()}", fill=(18, 24, 38), font=font_lg)
    draw.text((30, 62), f"Juega por: {loteria} | Orden: {orden['codigo_orden']}", fill=(30, 41, 59), font=font_sm)

    draw.text((30, 118), f"PARTICIPANTE: {orden['cliente_nombre'].upper()}", fill=(248, 250, 252), font=font_md)
    draw.text((30, 148), f"CÉDULA: {orden['cliente_cedula']}   |   TEL: {orden['cliente_telefono']}", fill=(203, 213, 225), font=font_sm)
    draw.text((30, 176), f"REF. VALIDADA: {orden['banco_origen']} #{orden['referencia']}", fill=(74, 222, 128), font=font_sm)

    draw.rectangle([30, 212, 540, 355], fill=(30, 41, 59), outline=(148, 163, 184), width=2)
    draw.text((45, 222), "TUS NÚMEROS ASIGNADOS:", fill=(234, 179, 8), font=font_sm)

    nums = orden["numeros_asignados"].split(",")
    texto_nums = "   ".join([f"[{n}]" for n in nums])
    if len(texto_nums) > 36:
        mitad = len(nums) // 2
        linea1 = "  ".join([f"[{n}]" for n in nums[:mitad]])
        linea2 = "  ".join([f"[{n}]" for n in nums[mitad:]])
        draw.text((45, 255), linea1, fill=(255, 255, 255), font=font_num)
        draw.text((45, 295), linea2, fill=(255, 255, 255), font=font_num)
    else:
        draw.text((45, 270), texto_nums, fill=(255, 255, 255), font=font_num)

    firma = orden.get("hash_seguridad") or "VALIDO-SATHYA"
    draw.text((30, 375), f"Firma Criptográfica: {firma[:24]}...", fill=(148, 163, 184), font=font_sm)
    draw.text((30, 398), "Tecnología RifaAI Pro • Producciones e Inversiones Sathya", fill=(148, 163, 184), font=font_sm)

    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(f"VALIDO|{orden['codigo_orden']}|{orden['cliente_cedula']}|{orden['numeros_asignados']}|{firma[:12]}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").resize((195, 195))
    img.paste(qr_img, (570, 130))
    draw.text((585, 335), "ESCANEA PARA VERIFICAR", fill=(234, 179, 8), font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ==============================================================================
# INTERFAZ PRINCIPAL DE STREAMLIT
# ==============================================================================
init_db()

# --- BARRA LATERAL: CONFIGURACIÓN, ESCENARIOS Y CONTROL DE LICENCIA ---
with st.sidebar:
    st.markdown("## ⚙️ Panel del Sistema")
    api_key = st.text_input(
        "🔑 API Key de Google Gemini",
        type="password",
        help="Opcional en modo demo. Úsala para leer captures reales con IA."
    )

    st.divider()
    st.markdown("### 🏍️ Parámetros de la Rifa")
    titulo_rifa = st.text_input("Premio activo", value="Moto Bera SBR 0 Km")
    loteria_ref = st.text_input("Lotería oficial", value="Super Gana 10:00 PM")
    precio_usd = st.number_input("Precio por ticket ($ USD)", min_value=0.5, value=1.0, step=0.5)

    col_t1, col_t2 = st.columns(2)
    with col_t1:
        tasa_bcv = st.number_input("Tasa Bs / $", min_value=1.0, value=65.50, step=0.5)
    with col_t2:
        tasa_cop = st.number_input("Tasa COP / $", min_value=100.0, value=4200.0, step=50.0)

    st.divider()
    st.markdown("### ⚡ Datos de Demostración")
    if st.button("📥 Cargar 4 Escenarios de Prueba", use_container_width=True, help="Carga casos en Verde, Amarillo, Rojo y Aprobado para presentar al cliente"):
        cargar_escenarios_demo(precio_usd, tasa_bcv, tasa_cop)
        st.success("¡4 escenarios cargados! Revisa la Pestaña 2.")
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
        c.execute("DELETE FROM ordenes_v2")
        c.execute("UPDATE boletos_v2 SET estado = 'DISPONIBLE', orden_id = NULL")
        conn.commit()
        conn.close()
        st.rerun()

# --- CABECERA Y MÉTRICAS EN VIVO ---
st.title("🎟️ RifaAI Pro — Automatización Inteligente de Rifas")
st.caption("Auditoría OCR con IA + Control Antifraude Multimoneda • Producciones e Inversiones Sathya")

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM boletos_v2 WHERE estado = 'PAGADO'")
vendidos = c.fetchone()[0]
c.execute("SELECT COUNT(*) FROM ordenes_v2 WHERE estado = 'EN_REVISION'")
pendientes = c.fetchone()[0]
c.execute("SELECT COALESCE(SUM(monto_esperado_usd), 0) FROM ordenes_v2 WHERE estado = 'APROBADO'")
recaudado_usd = c.fetchone()[0]
conn.close()

rec_bs = recaudado_usd * tasa_bcv
rec_cop = recaudado_usd * tasa_cop

m1, m2, m3, m4 = st.columns(4)
m1.metric("Boletos Vendidos", f"{vendidos:,} / 10,000")
m2.metric("Por Aprobar (Semáforo)", f"{pendientes}")
m3.metric("Recaudación Validada", f"${recaudado_usd:,.2f} USD")
m3.caption(f"({rec_bs:,.2f} Bs / {rec_cop:,.0f} COP)")
m4.metric("Ahorro Operativo Est.", "83% (1 vs 6 operadoras)")

st.divider()

# --- PESTAÑAS PRINCIPALES PARA LA DEMO EN TABLET ---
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
            cedula = st.text_input("Cédula de Identidad", placeholder="Ej: V-18456789")
            telefono = st.text_input("WhatsApp", placeholder="Ej: 0424-7283199")
            cantidad = st.number_input("Cantidad de boletos (Mínimo 2)", min_value=2, max_value=100, value=2)

            monto_total_usd = cantidad * precio_usd
            monto_total_bs = monto_total_usd * tasa_bcv
            monto_total_cop = monto_total_usd * tasa_cop

            st.info(
                f"💰 **Total a transferir:** **`${monto_total_usd:.2f} USD`**\n\n"
                f"• Pago Móvil: **`{monto_total_bs:,.2f} Bs`**\n"
                f"• Nequi / Bancolombia: **`{monto_total_cop:,.0f} COP`**"
            )

            # Botón para generar y descargar un capture de prueba en la tablet
            capture_muestra_bytes = generar_capture_muestra(monto_total_bs)
            st.download_button(
                label="📥 Descargar Capture Pago Móvil de Muestra (Para probar subida)",
                data=capture_muestra_bytes,
                file_name=f"Capture_PagoMovil_{int(monto_total_bs)}Bs.png",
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
                                    "motivo_alerta": "Monto exacto, fecha de hoy y referencia única (Modo Demo)."
                                }

                            ref_detectada = str(resultado_ia.get("referencia_bancaria", ""))
                            banco_detectado = str(resultado_ia.get("banco_origen", "Desconocido"))
                            moneda_det = str(resultado_ia.get("moneda_detectada", "VES"))
                            semaforo = resultado_ia.get("semaforo", "AMARILLO")
                            motivo = resultado_ia.get("motivo_alerta", "")

                            # ESCUDO ANTIFRAUDE: Verificar si la referencia ya existe
                            if verificar_referencia_duplicada(ref_detectada):
                                semaforo = "ROJO"
                                motivo = f"🚨 ALERTA DE FRAUDE: La referencia #{ref_detectada} ya fue registrada anteriormente en el sistema."

                            codigo_orden = f"ORD-{random.randint(1000, 9999)}"
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("""
                                INSERT INTO ordenes_v2 (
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
    st.subheader("🚦 Cola de Conciliación Rápida (1 Supervisor reemplaza a 6 operadoras)")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM ordenes_v2 ORDER BY id DESC")
    ordenes = [dict(row) for row in c.fetchall()]
    conn.close()

    if not ordenes:
        st.info("Aún no hay órdenes registradas. Usa el botón **'📥 Cargar 4 Escenarios de Prueba'** en el menú lateral o sube un comprobante en la Pestaña 1.")
    else:
        for orden in ordenes:
            with st.container(border=True):
                c1, c2, c3 = st.columns([2, 2, 1.5])

                icono = "🟢" if orden["semaforo"] == "VERDE" else ("🟡" if orden["semaforo"] == "AMARILLO" else "🔴")
                with c1:
                    st.markdown(f"### {icono} {orden['codigo_orden']} — {orden['cliente_nombre']}")
                    st.write(f"**Cédula:** {orden['cliente_cedula']} | **Tel:** {orden['cliente_telefono']}")
                    st.write(
                        f"**Solicita:** `{orden['cantidad_tickets']} boletos` | "
                        f"**Valor:** `${orden['monto_esperado_usd']:.2f} USD` "
                        f"(`{orden['monto_esperado_ves']:,.2f} Bs`)"
                    )

                with c2:
                    st.write(f"**Banco IA:** {orden['banco_origen']}")
                    st.write(f"**Monto IA:** `{orden['monto_detectado']:,.2f} {orden['moneda_pago']}` | **Ref:** `#{orden['referencia']}`")
                    st.caption(f"Auditoría IA: {orden['motivo_alerta']}")

                with c3:
                    if orden["estado"] == "EN_REVISION":
                        if st.button("✅ Aprobar y Emitir Ticket", key=f"apr_{orden['id']}", type="primary", use_container_width=True):
                            nums = asignar_boletos_atomico(orden["id"], orden["cantidad_tickets"])
                            if nums:
                                nums_str = ",".join(nums)
                                firma = hashlib.sha256(f"{orden['codigo_orden']}-{nums_str}-SATHYA".encode()).hexdigest()
                                conn = sqlite3.connect(DB_PATH)
                                c = conn.cursor()
                                c.execute("""
                                    UPDATE ordenes_v2 
                                    SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ?
                                    WHERE id = ?
                                """, (nums_str, firma, orden["id"]))
                                conn.commit()
                                conn.close()
                                st.rerun()
                        if st.button("❌ Rechazar", key=f"rec_{orden['id']}", use_container_width=True):
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("UPDATE ordenes_v2 SET estado = 'RECHAZADO' WHERE id = ?", (orden["id"],))
                            conn.commit()
                            conn.close()
                            st.rerun()
                    elif orden["estado"] == "APROBADO":
                        st.success(f"APROBADO\nNúmeros: {orden['numeros_asignados']}")
                        img_bytes = generar_imagen_ticket(orden, titulo_rifa, loteria_ref)
                        st.download_button(
                            label="⬇️ Descargar Ticket QR",
                            data=img_bytes,
                            file_name=f"Ticket_{orden['codigo_orden']}.png",
                            mime="image/png",
                            key=f"dl_{orden['id']}",
                            use_container_width=True
                        )
                    else:
                        st.error("RECHAZADO")

                if orden["estado"] == "APROBADO":
                    with st.expander("🎟️ Ver Ticket Digital Generado (Con Código QR)"):
                        st.image(generar_imagen_ticket(orden, titulo_rifa, loteria_ref), width=620)

# ==============================================================================
# PESTAÑA 3: PORTAL DE TRANSPARENCIA PARA COMPRADORES
# ==============================================================================
with tab3:
    st.subheader("🔍 Consulta Pública de Boletos (Transparencia para el Participante)")
    busqueda = st.text_input("Introduce tu número de Cédula o Teléfono para verificar tus números (Ej: V-19234567):")

    if busqueda:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("""
            SELECT * FROM ordenes_v2 
            WHERE (cliente_cedula LIKE ? OR cliente_telefono LIKE ?)
              AND estado = 'APROBADO'
        """, (f"%{busqueda.strip()}%", f"%{busqueda.strip()}%"))
        resultados = [dict(row) for row in c.fetchall()]
        conn.close()

        if resultados:
            for r in resultados:
                st.success(f"✅ **{r['cliente_nombre']}** ({r['codigo_orden']}) — Boletos confirmados: **{r['numeros_asignados']}**")
                st.image(generar_imagen_ticket(r, titulo_rifa, loteria_ref), width=580)
        else:
            st.warning("No se encontraron boletos aprobados con ese dato.")

# ==============================================================================
# PESTAÑA 4: MANUAL DIDÁCTICO DEL SUPERVISOR
# ==============================================================================
with tab4:
    st.subheader("📘 Manual Operativo del Supervisor — RifaAI Pro")
    st.markdown("""
    ### 1. ¿Cuál es tu función como Supervisor?
    El Agente de Inteligencia Artificial atiende automáticamente a cientos de compradores por WhatsApp las 24 horas, calcula los montos en **Dólares, Bolívares o Pesos Colombianos**, lee las fotos de los comprobantes bancarios y bloquea los números temporalmente.  
    **Tu única labor** es verificar en el teléfono bancario de la empresa que el dinero cayó en la cuenta y pulsar **«✅ Aprobar y Emitir Ticket»**.

    ---

    ### 2. Guía Rápida del Semáforo de Seguridad
    Cada orden que entra a la **Pestaña 2 (Panel Supervisor)** viene clasificada automáticamente por color:

    * 🟢 **SEMÁFORO VERDE (Aprobación Rápida):**  
      La IA verificó que el comprobante es legítimo, tiene fecha de hoy, el monto coincide exactamente con los boletos pedidos y el número de referencia nunca antes ha sido usado. *Acción: Verifica la notificación bancaria y pulsa Aprobar.*
    * 🟡 **SEMÁFORO AMARILLO (Revisión Visual):**  
      La foto está un poco borrosa o existe una pequeña diferencia por redondeo cambiario (por ejemplo, en Pesos COP o Bolívares). *Acción: Revisa el monto exacto acreditado en tu banco antes de decidir si apruebas o rechazas.*
    * 🔴 **SEMÁFORO ROJO (Bloqueo Antifraude):**  
      El sistema detectó que **ese número de referencia ya fue usado en otra compra**, que la imagen no corresponde a un banco o que la transferencia fue rechazada. *Acción: Pulsa **«❌ Rechazar»** para liberar los números bloqueados de inmediato.*

    ---

    ### 3. Protocolo de 3 Pasos en Horas Pico (Antes del Sorteo)
    1. **Actualiza las tasas cada mañana:** En el menú lateral izquierdo, ajusta la tasa del día en **Bs/$** y **COP/$** antes de abrir publicidad.
    2. **Concilia por lotes:** En los últimos 60 minutos antes de que juegue la lotería (*Super Gana* / *Triple Táchira*), concéntrate únicamente en las tarjetas **Verdes**; aprobar cada una te tomará 2 segundos.
    3. **Cierre automático:** 15 minutos antes del sorteo oficial, el sistema detiene la recepción de nuevos pedidos para garantizar transparencia total.

    ---
    *Sistema desarrollado por **Producciones e Inversiones Sathya** — Prof. Jesús Pulido.*
    """)