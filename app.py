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

DB_PATH = "rifas_demo_sathya.db"

# ==============================================================================
# CAPA DE BASE DE DATOS (SQLITE CON BLOQUEO DE DUPLICADOS)
# ==============================================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Tabla de órdenes y auditoría OCR
    c.execute("""
        CREATE TABLE IF NOT EXISTS ordenes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_orden TEXT UNIQUE,
            cliente_nombre TEXT,
            cliente_cedula TEXT,
            cliente_telefono TEXT,
            cantidad_tickets INTEGER,
            monto_esperado_ves REAL,
            banco_origen TEXT,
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
    
    # Tabla de inventario de boletos (0000 al 9999)
    c.execute("""
        CREATE TABLE IF NOT EXISTS boletos (
            numero TEXT PRIMARY KEY,
            estado TEXT DEFAULT 'DISPONIBLE',
            orden_id INTEGER
        )
    """)
    
    # Inicializar 10.000 números si la tabla está vacía
    c.execute("SELECT COUNT(*) FROM boletos")
    if c.fetchone()[0] == 0:
        numeros = [(f"{i:04d}", "DISPONIBLE", None) for i in range(10000)]
        c.executemany("INSERT INTO boletos (numero, estado, orden_id) VALUES (?, ?, ?)", numeros)
        
    conn.commit()
    conn.close()

def verificar_referencia_duplicada(banco: str, referencia: str) -> bool:
    if not referencia:
        return False
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id FROM ordenes 
        WHERE UPPER(TRIM(referencia)) = UPPER(TRIM(?)) 
          AND estado IN ('EN_REVISION', 'APROBADO')
    """, (referencia,))
    existe = c.fetchone() is not None
    conn.close()
    return existe

def asignar_boletos_atomico(orden_id: int, cantidad: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT numero FROM boletos WHERE estado = 'DISPONIBLE'")
    disponibles = [row[0] for row in c.fetchall()]
    
    if len(disponibles) < cantidad:
        conn.close()
        return []
        
    seleccionados = sorted(random.sample(disponibles, cantidad))
    for num in seleccionados:
        c.execute(
            "UPDATE boletos SET estado = 'PAGADO', orden_id = ? WHERE numero = ?",
            (orden_id, num)
        )
    conn.commit()
    conn.close()
    return seleccionados

# ==============================================================================
# MOTOR DE INTELIGENCIA ARTIFICIAL (GEMINI FLASH MULTIMODAL)
# ==============================================================================
def analizar_comprobante_ia(api_key: str, imagen: Image.Image, monto_esperado: float) -> dict:
    prompt = f"""
    Eres un auditor financiero experto en comprobantes bancarios de Venezuela (Pago Móvil, transferencias, Zelle, Binance).
    Analiza la imagen adjunta y compárala contra el monto esperado de esta orden: {monto_esperado:.2f} Bs. (Tolerancia de +-2%).
    Fecha de referencia actual: {date.today().isoformat()}.

    Extrae los datos y clasifica el riesgo en un semáforo:
    - "VERDE": Es un comprobante bancario legítimo, nítido, el monto coincide con {monto_esperado:.2f} Bs y tiene número de referencia visible.
    - "AMARILLO": Imagen algo borrosa o monto con ligera diferencia, requiere revisión visual del supervisor.
    - "ROJO": No es un comprobante de pago, la referencia está cortada/ilegible, muestra operación fallida o el monto es muy inferior.

    Responde ÚNICAMENTE con un JSON válido con esta estructura exacta:
    {{
        "es_comprobante_valido": true,
        "banco_origen": "Nombre del banco o billetera",
        "monto_detectado": 0.00,
        "referencia_bancaria": "Ultimos 6 a 8 digitos",
        "fecha_comprobante": "YYYY-MM-DD",
        "semaforo": "VERDE",
        "motivo_alerta": "Explicacion breve del diagnostico"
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
    
    # Marco dorado decorativo y cabecera
    draw.rectangle([12, 12, ancho - 12, alto - 12], outline=(234, 179, 8), width=4)
    draw.rectangle([12, 12, ancho - 12, 95], fill=(234, 179, 8))
    
    font_lg = ImageFont.load_default(size=26)
    font_md = ImageFont.load_default(size=18)
    font_sm = ImageFont.load_default(size=14)
    font_num = ImageFont.load_default(size=24)

    draw.text((30, 26), f"TICKET OFICIAL - {titulo_rifa.upper()}", fill=(18, 24, 38), font=font_lg)
    draw.text((30, 62), f"Juega por: {loteria} | Orden: {orden['codigo_orden']}", fill=(30, 41, 59), font=font_sm)

    # Datos del participante
    draw.text((30, 118), f"PARTICIPANTE: {orden['cliente_nombre'].upper()}", fill=(248, 250, 252), font=font_md)
    draw.text((30, 148), f"CÉDULA: {orden['cliente_cedula']}   |   TEL: {orden['cliente_telefono']}", fill=(203, 213, 225), font=font_sm)
    draw.text((30, 176), f"REF. PAGO VALIDADA: {orden['banco_origen']} #{orden['referencia']}", fill=(74, 222, 128), font=font_sm)

    # Caja de números asignados
    draw.rectangle([30, 212, 540, 355], fill=(30, 41, 59), outline=(148, 163, 184), width=2)
    draw.text((45, 222), "TUS NÚMEROS ASIGNADOS:", fill=(234, 179, 8), font=font_sm)
    
    nums = orden["numeros_asignados"].split(",")
    texto_nums = "   ".join([f"[{n}]" for n in nums])
    # Ajuste en dos líneas si son muchos números
    if len(texto_nums) > 36:
        mitad = len(nums) // 2
        linea1 = "  ".join([f"[{n}]" for n in nums[:mitad]])
        linea2 = "  ".join([f"[{n}]" for n in nums[mitad:]])
        draw.text((45, 255), linea1, fill=(255, 255, 255), font=font_num)
        draw.text((45, 295), linea2, fill=(255, 255, 255), font=font_num)
    else:
        draw.text((45, 270), texto_nums, fill=(255, 255, 255), font=font_num)

    # Pie con sello tecnológico
    draw.text((30, 375), f"Firma Criptográfica: {orden['hash_seguridad'][:24]}...", fill=(148, 163, 184), font=font_sm)
    draw.text((30, 398), "Tecnología RifaAI Pro • Producciones e Inversiones Sathya", fill=(148, 163, 184), font=font_sm)

    # Generar QR de verificación
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(f"VALIDO|{orden['codigo_orden']}|{orden['cliente_cedula']}|{orden['numeros_asignados']}|{orden['hash_seguridad'][:12]}")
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

# --- BARRA LATERAL: CONFIGURACIÓN Y CONTROL DE LICENCIA ---
with st.sidebar:
    st.markdown("## ⚙️ Panel del Sistema")
    api_key = st.text_input(
        "🔑 API Key de Google Gemini",
        type="password",
        help="Obtén tu clave gratuita en Google AI Studio (aistudio.google.com)"
    )
    
    st.divider()
    st.markdown("### 🏍️ Parámetros de la Rifa")
    titulo_rifa = st.text_input("Premio activo", value="Moto Bera SBR 0 Km")
    loteria_ref = st.text_input("Lotería oficial", value="Super Gana 10:00 PM")
    precio_usd = st.number_input("Precio por ticket ($ USD)", min_value=0.5, value=1.0, step=0.5)
    tasa_bcv = st.number_input("Tasa del día (Bs / $)", min_value=1.0, value=65.50, step=0.5)
    
    st.divider()
    st.markdown("### 🔐 Control de Licencia (Sathya)")
    licencia_activa = st.toggle("Licencia Comercial Activa (30 días)", value=True)
    if licencia_activa:
        st.success("Estado: ACTIVA • Ventas habilitadas")
    else:
        st.error("Estado: VENCIDA • Módulo de ventas congelado (Datos históricos intactos)")

    if st.button("🗑️ Reiniciar Base de Datos Demo", use_container_width=True):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM ordenes")
        c.execute("UPDATE boletos SET estado = 'DISPONIBLE', orden_id = NULL")
        conn.commit()
        conn.close()
        st.rerun()

# --- CABECERA Y MÉTRICAS EN VIVO ---
st.title("🎟️ RifaAI Pro — Automatización Inteligente de Rifas")
st.caption("Arquitectura de Validación OCR con IA + Control Antifraude • Producciones e Inversiones Sathya")

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute("SELECT COUNT(*) FROM boletos WHERE estado = 'PAGADO'")
vendidos = c.fetchone()[0]
c.execute("SELECT COUNT(*) FROM ordenes WHERE estado = 'EN_REVISION'")
pendientes = c.fetchone()[0]
c.execute("SELECT COALESCE(SUM(monto_esperado_ves), 0) FROM ordenes WHERE estado = 'APROBADO'")
recaudado_bs = c.fetchone()[0]
conn.close()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Boletos Vendidos", f"{vendidos:,} / 10,000")
m2.metric("Por Aprobar (Semáforo)", f"{pendientes}")
m3.metric("Recaudación Validada", f"{recaudado_bs:,.2f} Bs")
m4.metric("Ahorro Operativo Est.", "83% (1 vs 6 operadoras)")

st.divider()

# --- PESTAÑAS PRINCIPALES PARA LA DEMO EN TABLET ---
tab1, tab2, tab3 = st.tabs([
    "📱 1. Simulador Cliente (Subir Pago Móvil)",
    "🚦 2. Panel Supervisor (Aprobación 1-Clic)",
    "🔍 3. Buscador Público de Boletos"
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
            
            st.info(f"💰 **Total a transferir por Pago Móvil:** `{monto_total_bs:,.2f} Bs` (${monto_total_usd:.2f} USD)")
            
            archivo_capture = st.file_uploader(
                "📸 Sube la captura del Pago Móvil desde tu galería",
                type=["png", "jpg", "jpeg", "webp"]
            )
            
            modo_simulado = st.checkbox(
                "Usar datos simulados si no tengo API Key a la mano",
                value=(not bool(api_key))
            )

            btn_procesar = st.button("🚀 Enviar Comprobante al Agente IA", type="primary", use_container_width=True)

        with col_ia:
            st.subheader("Diagnóstico del Agente IA en Tiempo Real")
            if btn_procesar:
                if not nombre or not cedula or not telefono:
                    st.warning("⚠️ Por favor completa nombre, cédula y teléfono del comprador.")
                elif not archivo_capture and not modo_simulado:
                    st.warning("⚠️ Sube una imagen del Pago Móvil o activa la casilla de simulación.")
                else:
                    with st.spinner("🤖 Analizando comprobante con Gemini Vision y verificando duplicados..."):
                        try:
                            if archivo_capture:
                                img_pil = Image.open(archivo_capture)
                                st.image(img_pil, caption="Comprobante recibido", width=260)
                            
                            if api_key and GENAI_DISPONIBLE and archivo_capture and not modo_simulado:
                                resultado_ia = analizar_comprobante_ia(api_key, img_pil, monto_total_bs)
                            else:
                                # Respuesta simulada realista para demostraciones offline
                                resultado_ia = {
                                    "es_comprobante_valido": True,
                                    "banco_origen": "Banco de Venezuela (0102)",
                                    "monto_detectado": round(monto_total_bs, 2),
                                    "referencia_bancaria": str(random.randint(100000, 999999)),
                                    "fecha_comprobante": date.today().isoformat(),
                                    "semaforo": "VERDE",
                                    "motivo_alerta": "Monto exacto, fecha de hoy y referencia legible (Modo Demo)."
                                }

                            ref_detectada = str(resultado_ia.get("referencia_bancaria", ""))
                            banco_detectado = str(resultado_ia.get("banco_origen", "Desconocido"))
                            semaforo = resultado_ia.get("semaforo", "AMARILLO")
                            motivo = resultado_ia.get("motivo_alerta", "")

                            # ESCUDO ANTIFRAUDE: Verificar si la referencia ya existe
                            if verificar_referencia_duplicada(banco_detectado, ref_detectada):
                                semaforo = "ROJO"
                                motivo = f"🚨 ALERTA DE FRAUDE: La referencia #{ref_detectada} ya fue registrada anteriormente en el sistema."

                            codigo_orden = f"ORD-{random.randint(1000, 9999)}"
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("""
                                INSERT INTO ordenes (
                                    codigo_orden, cliente_nombre, cliente_cedula, cliente_telefono,
                                    cantidad_tickets, monto_esperado_ves, banco_origen,
                                    monto_detectado, referencia, fecha_comprobante,
                                    semaforo, motivo_alerta, estado, creado_en
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EN_REVISION', ?)
                            """, (
                                codigo_orden, nombre, cedula, telefono,
                                cantidad, monto_total_bs, banco_detectado,
                                resultado_ia.get("monto_detectado", 0.0), ref_detectada,
                                resultado_ia.get("fecha_comprobante", ""), semaforo,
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
    c.execute("SELECT * FROM ordenes ORDER BY id DESC")
    ordenes = [dict(row) for row in c.fetchall()]
    conn.close()

    if not ordenes:
        st.info("Aún no hay órdenes registradas. Sube un comprobante en la Pestaña 1 para probar.")
    else:
        for orden in ordenes:
            with st.container(border=True):
                c1, c2, c3 = st.columns([2, 2, 1.5])
                
                icono = "🟢" if orden["semaforo"] == "VERDE" else ("🟡" if orden["semaforo"] == "AMARILLO" else "🔴")
                with c1:
                    st.markdown(f"### {icono} {orden['codigo_orden']} — {orden['cliente_nombre']}")
                    st.write(f"**Cédula:** {orden['cliente_cedula']} | **Tel:** {orden['cliente_telefono']}")
                    st.write(f"**Solicita:** `{orden['cantidad_tickets']} boletos` | **Esperado:** `{orden['monto_esperado_ves']:,.2f} Bs`")

                with c2:
                    st.write(f"**Banco IA:** {orden['banco_origen']}")
                    st.write(f"**Monto IA:** `{orden['monto_detectado']:,.2f} Bs` | **Ref:** `#{orden['referencia']}`")
                    st.caption(f"Diagnóstico IA: {orden['motivo_alerta']}")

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
                                    UPDATE ordenes 
                                    SET estado = 'APROBADO', numeros_asignados = ?, hash_seguridad = ?
                                    WHERE id = ?
                                """, (nums_str, firma, orden["id"]))
                                conn.commit()
                                conn.close()
                                st.rerun()
                        if st.button("❌ Rechazar", key=f"rec_{orden['id']}", use_container_width=True):
                            conn = sqlite3.connect(DB_PATH)
                            c = conn.cursor()
                            c.execute("UPDATE ordenes SET estado = 'RECHAZADO' WHERE id = ?", (orden["id"],))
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

                # Mostrar vista previa del boleto recién generado
                if orden["estado"] == "APROBADO":
                    with st.expander("🎟️ Ver Ticket Digital Generado (Listo para enviar por WhatsApp)"):
                        st.image(generar_imagen_ticket(orden, titulo_rifa, loteria_ref), width=620)

# ==============================================================================
# PESTAÑA 3: PORTAL DE TRANSPARENCIA PARA COMPRADORES
# ==============================================================================
with tab3:
    st.subheader("🔍 Consulta Pública de Boletos (Transparencia para el Participante)")
    busqueda = st.text_input("Introduce tu número de Cédula o Teléfono para verificar tus números:")
    
    if busqueda:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("""
            SELECT * FROM ordenes 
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