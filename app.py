import streamlit as st
import sqlite3
import json
import random
import hashlib
import io
import os
import unicodedata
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

DB_PATH = "rifas_galindez_demo_v4.db"

# Estilos CSS personalizados para cabecera corporativa, cintillo y tarjetas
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
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# UTILIDADES DE FUENTES UNICODE Y CENTRADO EN IMÁGENES
# ==============================================================================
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

st.divider()

# ==============================================================================
# PESTAÑAS PRINCIPALES (5 PESTAÑAS)
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📱 1. Simulador Cliente",
    "🚦 2. Panel Supervisor (1-Clic)",
    "🔍 3. Buscador Público",
    "📘 4. Manual del Supervisor",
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
# PESTAÑA 2: PANEL DEL ÚNICO SUPERVISOR (APROBACIÓN EN 1 CLIC)
# ==============================================================================
with tab2:
    st.subheader(f"🚦 Cola de Conciliación Rápida — {nombre_empresa} (1 Supervisor vs {num_operadores} Operadores)")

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
# PESTAÑA 4: MANUAL DIDÁCTICO DEL SUPERVISOR
# ==============================================================================
with tab4:
    st.subheader(f"📘 Manual Operativo del Supervisor — {nombre_empresa}")
    st.markdown(f"""
    ### 1. ¿Cómo funciona la operación automatizada?
    En lugar de tener **{num_operadores} teléfonos** atendiendo chats y anotando números a mano desde los Estados de WhatsApp, el **Agente de Inteligencia Artificial** recibe los mensajes de los clientes las 24 horas:
    * Calcula automáticamente si aplica tarifa individual (**1 × ${precio_1_ticket:.0f}**) o promoción (**2 o más × ${precio_promo_2:.0f} c/u**).
    * Convierte el monto exacto a **Bolívares (Pago Móvil)** o **Pesos Colombianos (Nequi/Bancolombia)**.
    * Lee directamente en la foto del comprobante bancario los datos de pago, verifica que la transferencia se haya enviado a una de tus **Cuentas Receptoras Oficiales** (Pestaña 5) y llena sola la ficha del cliente en la **Pestaña 2**.

    **Tu única labor como Supervisor** es confirmar en el teléfono bancario de la empresa que el dinero cayó en la cuenta y pulsar **«✅ Aprobar y Emitir Ticket»**.

    ---

    ### 2. Guía Rápida del Semáforo de Seguridad
    * 🟢 **SEMÁFORO VERDE (Aprobación Rápida):**  
      La IA leyó la imagen del comprobante, verificó que el monto coincide con los boletos pedidos, la cuenta receptora es oficial, la fecha es de hoy y la referencia nunca ha sido utilizada. *Acción: Confirma en tu banco y pulsa Aprobar.*
    * 🟡 **SEMÁFORO AMARILLO (Revisión Visual):**  
      La imagen tiene algo de brillo o hay una pequeña diferencia por redondeo cambiario (en Bs o Pesos COP). *Acción: Verifica el monto exacto acreditado en tu banco antes de aprobar.*
    * 🔴 **SEMÁFORO ROJO (Bloqueo Antifraude):**  
      El sistema detectó que **ese número de referencia ya fue usado en otra orden**, que el dinero se transfirió a otra cuenta distinta a las oficiales, que el capture es falso o que la operación falló. El botón de aprobación queda bloqueado; *Acción: Pulsa **«❌ Rechazar»** para descartar la orden.*

    ---
    *Sistema desarrollado por **Producciones e Inversiones Sathya** — Prof. Jesús Pulido.*
    """)

# ==============================================================================
# PESTAÑA 5: CONFIGURACIÓN DE CUENTAS RECEPTORAS Y PLANTILLAS WHATSAPP (1-CLIC)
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
    st.subheader("💬 2. Generador de Respuestas Automáticas para WhatsApp (Copiar en 1-Clic)")
    st.markdown("Estos mensajes se actualizan solos con los datos del sorteo activo y sus cuentas receptoras. **Toca el icono de copiar** en la esquina superior derecha de cada recuadro y pégalo en **WhatsApp Business → Respuestas rápidas**.")

    url_portal = st.text_input(
        "🔗 Enlace web de tu Portal de Registro / Consulta (para incluirlo en los mensajes):",
        value="https://rifasiademo-le9zdhsy56anlxmtlpj26p.streamlit.app"
    )

    # Construir bloque de cuentas activas para WhatsApp
    bloque_cuentas_wa = []
    if cuentas_activas.get("pm_activo"):
        bloque_cuentas_wa.append(
            f"🇻🇪 *PAGO MÓVIL (Bolívares)*\n"
            f"• Banco: {cuentas_activas.get('pm_banco')}\n"
            f"• Teléfono: {cuentas_activas.get('pm_telefono')}\n"
            f"• RIF/CI: {cuentas_activas.get('pm_rif')}\n"
            f"• Titular: {cuentas_activas.get('pm_titular')}"
        )
    if cuentas_activas.get("cop_activo"):
        bloque_cuentas_wa.append(
            f"🇨🇴 *PESOS COLOMBIANOS (COP)*\n"
            f"• Medio: {cuentas_activas.get('cop_metodo')}\n"
            f"• Cuenta: {cuentas_activas.get('cop_cuenta')}\n"
            f"• Titular: {cuentas_activas.get('cop_titular')}"
        )
    if cuentas_activas.get("usd_activo"):
        bloque_cuentas_wa.append(
            f"💵 *DÓLARES (USD)*\n"
            f"• Medio: {cuentas_activas.get('usd_metodo')}\n"
            f"• Cuenta: {cuentas_activas.get('usd_cuenta')}\n"
            f"• Titular: {cuentas_activas.get('usd_titular')}"
        )
    texto_cuentas_wa = "\n\n".join(bloque_cuentas_wa) if bloque_cuentas_wa else "⚠️ Configura al menos una cuenta receptora arriba."

    # Plantilla 1: Bienvenida e Información del Sorteo
    plantilla_bienvenida = (
        f"¡Hola! 👋 Bienvenido a *{nombre_empresa}* ({eslogan_empresa})\n\n"
        f"🎟️ *SORTEO OFICIAL:* {premio_rifa}\n"
        f"🎱 *Lotería:* {loteria_ref} | {triples_ref}\n"
        f"📅 *Fecha:* {fecha_sorteo} — ⏰ *Hora:* {hora_sorteo}\n"
        f"🔢 *Emisión:* {total_numeros:,} números (Rango {etiqueta_rango})\n\n"
        f"💰 *VALOR DE LOS BOLETOS:*\n"
        f"• 1 Boleto: *${precio_1_ticket:.0f} USD* ({precio_1_ticket * tasa_bcv:,.2f} Bs | {precio_1_ticket * tasa_cop:,.0f} COP)\n"
        f"• Promo 2 o más boletos: *${precio_promo_2:.0f} USD c/u* ({precio_promo_2 * tasa_bcv:,.2f} Bs c/u | {precio_promo_2 * tasa_cop:,.0f} COP c/u)\n\n"
        f"👉 *Indícanos cuántos boletos deseas* o registra tu pago directamente en nuestro portal oficial:\n"
        f"{url_portal}"
    )

    # Plantilla 2: Cuentas Receptoras y Pasos de Pago
    plantilla_cuentas = (
        f"🏦 *CUENTAS OFICIALES AUTORIZADAS — {nombre_empresa.upper()}*\n\n"
        f"{texto_cuentas_wa}\n\n"
        f"📸 *PASOS PARA VALIDAR TU COMPRA:*\n"
        f"1️⃣ Realiza tu transferencia exacta a cualquiera de nuestras cuentas oficiales.\n"
        f"2️⃣ Envíanos por aquí (o sube en el portal) el *capture legible del comprobante* junto con:\n"
        f"   • Nombre y Apellido\n"
        f"   • Cédula de Identidad\n"
        f"   • Cantidad de boletos\n\n"
        f"⚡ Nuestro sistema auditará tu pago al instante y te enviará tu *Ticket Digital con Código QR*."
    )

    # Plantilla 3: Entrega de Boleto Digital Aprobado
    plantilla_entrega = (
        f"✅ *¡PAGO VALIDADO CON ÉXITO! — {nombre_empresa.upper()}*\n\n"
        f"Estimado(a) participante, tu compra para el sorteo de *{premio_rifa}* ha sido aprobada.\n\n"
        f"🎟️ Adjunto te enviamos tu *Boleto Oficial con Código QR* y sello digital de seguridad.\n"
        f"🔍 También puedes verificar tus números en cualquier momento en nuestro *Buscador Público*:\n"
        f"{url_portal}\n\n"
        f"🍀 ¡Muchísima suerte el *{fecha_sorteo}* a las *{hora_sorteo}*!"
    )

    st.markdown("#### 📌 Plantilla 1: Mensaje de Bienvenida e Información del Sorteo (Atajo `/sorteo`)")
    st.code(plantilla_bienvenida, language=None)

    st.markdown("#### 📌 Plantilla 2: Cuentas Receptoras e Instrucciones de Pago (Atajo `/cuentas`)")
    st.code(plantilla_cuentas, language=None)

    st.markdown("#### 📌 Plantilla 3: Confirmación y Entrega de Ticket Oficial (Atajo `/boleto`)")
    st.code(plantilla_entrega, language=None)