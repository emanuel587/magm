from pathlib import Path
import re

from flask import Flask, jsonify, send_from_directory


# ============================================================
# CONFIGURACIÓN
# ============================================================

BASE = Path(__file__).resolve().parent

# Archivo REAL de tu lista
LISTA = BASE / "listas1 copy.html"

HOST = "0.0.0.0"
PORT = 5000


app = Flask(__name__)


# ============================================================
# UTILIDADES
# ============================================================

def limpiar_nombre(nombre):
    nombre = re.sub(r"<[^>]+>", "", nombre)
    nombre = re.sub(r"\s+", " ", nombre)
    return nombre.strip()


def detectar_tipo(url):
    url_lower = url.lower().split("?", 1)[0]

    if url_lower.endswith(".m3u8"):
        return "hls"

    if url_lower.endswith(".m3u"):
        return "m3u"

    if url_lower.endswith(".mp4"):
        return "mp4"

    if url_lower.endswith(".webm"):
        return "webm"

    if url_lower.endswith(".mov"):
        return "mov"

    return "desconocido"


# ============================================================
# LEER LISTA
# ============================================================

def cargar_canales():

    if not LISTA.exists():
        print()
        print("[ERROR] No existe el archivo:")
        print(LISTA)
        print()
        return []

    try:
        texto = LISTA.read_text(
            encoding="utf-8",
            errors="replace"
        )
    except Exception as e:
        print()
        print("[ERROR LEYENDO LISTA]")
        print(e)
        return []

    # Busca TODOS los enlaces:
    #
    # <a href="URL">Nombre</a>
    #
    # y acepta:
    # .m3u
    # .m3u8
    # .mp4
    # .webm
    # .mov

    patron = re.compile(
        r'<a\b[^>]*href=["\']'
        r'([^"\']+)'
        r'["\'][^>]*>'
        r'(.*?)'
        r'</a>',
        re.IGNORECASE | re.DOTALL
    )

    canales = []
    vistos = set()

    for url, nombre in patron.findall(texto):

        url = url.strip()

        if not url:
            continue

        tipo = detectar_tipo(url)

        # Solo aceptamos formatos reproducibles
        if tipo == "desconocido":
            continue

        nombre = limpiar_nombre(nombre)

        if not nombre:
            nombre = url

        clave = (
            nombre.lower(),
            url.lower()
        )

        if clave in vistos:
            continue

        vistos.add(clave)

        canales.append({
            "id": len(canales) + 1,
            "name": nombre,
            "url": url,
            "type": tipo
        })

    return canales


# ============================================================
# API
# ============================================================

@app.route("/api/canales")
def api_canales():

    canales = cargar_canales()

    print(
        f"[API] Canales encontrados: {len(canales)}"
    )

    return jsonify({
        "total": len(canales),
        "channels": canales
    })


# ============================================================
# REPRODUCTOR
# ============================================================

@app.route("/")
def index():

    return send_from_directory(
        BASE,
        "reproductor.html"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 70)
    print("REPRODUCTOR MULTIMEDIA")
    print("=" * 70)

    print()
    print("Archivo de lista:")
    print(LISTA)

    canales = cargar_canales()

    print()
    print("Canales encontrados:")
    print(len(canales))

    if canales:

        print()
        print("Primeros canales:")

        for c in canales[:10]:

            print(
                f"{c['id']}. "
                f"{c['name']} "
                f"[{c['type']}]"
            )

        if len(canales) > 10:
            print(
                f"... y {len(canales) - 10} más"
            )

    else:

        print()
        print("[ADVERTENCIA]")
        print(
            "No se encontraron enlaces reproducibles."
        )

    print()
    print("Servidor:")
    print(
        f"http://{HOST}:{PORT}"
    )

    print()
    print("API:")
    print(
        f"http://{HOST}:{PORT}/api/canales"
    )

    print()
    print("Presiona CTRL+C para detener.")

    print("=" * 70)
    print()

    app.run(
        host=HOST,
        port=PORT,
        debug=False
    )


if __name__ == "__main__":
    main()