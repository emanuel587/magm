import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urljoin

import requests


# ============================================================
# CONFIGURACIÓN
# ============================================================

CARPETA = Path("capturas")

TIMEOUT = 15

INTERVALO_M3U8 = 4

# Si VLC está instalado y "vlc" está en PATH, se detectará solo.
# Si no, intenta estas rutas habituales de Windows.
RUTAS_VLC = [
    Path(r"C:\Program Files\VideoLAN\VLC\vlc.exe"),
    Path(r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe"),
]


# ============================================================
# UTILIDADES
# ============================================================

def leer(path):
    return path.read_text(
        encoding="utf-8",
        errors="replace"
    )


def header(texto, nombre):
    m = re.search(
        rf"^\s*{re.escape(nombre)}\s*:\s*(.*?)\s*$",
        texto,
        re.IGNORECASE | re.MULTILINE
    )

    return m.group(1).strip() if m else ""


def ocultar(valor):
    if not valor:
        return "(ausente)"

    if len(valor) <= 12:
        return "*" * len(valor)

    return valor[:6] + "..." + valor[-4:]


def extraer_hash(texto):
    m = re.search(
        r"X-Hash\s*:\s*(.*?)(?="
        r"\r?\n[A-Za-z0-9-]+\s*:"
        r"|\r?\n\r?\n"
        r"|\Z"
        r")",
        texto,
        re.IGNORECASE | re.DOTALL
    )

    if not m:
        return ""

    return re.sub(
        r"\s+",
        "",
        m.group(1)
    )


def extraer_peticion(texto):
    m = re.search(
        r"\bGET\s+(\S+)\s+HTTP/\d(?:\.\d)?",
        texto,
        re.IGNORECASE
    )

    return m.group(1) if m else ""


def extraer_http(texto):
    m = re.search(
        r"HTTP/\d(?:\.\d)?\s+(\d{3})\s+([^\r\n]+)",
        texto,
        re.IGNORECASE
    )

    if not m:
        return "", ""

    return (
        m.group(1),
        m.group(2).strip()
    )


def construir_url(path, host):
    if not path:
        return ""

    if path.startswith("http://"):
        return path

    if path.startswith("https://"):
        return path

    if not host:
        return ""

    return f"http://{host}{path}"


# ============================================================
# ANALIZAR CAPTURA
# ============================================================

def analizar(path):
    texto = leer(path)

    ruta = extraer_peticion(texto)

    host = header(
        texto,
        "Host"
    )

    url = construir_url(
        ruta,
        host
    )

    return {
        "archivo": path,
        "texto": texto,

        "ruta": ruta,
        "host": host,
        "url": url,

        "x_app": header(
            texto,
            "X-App"
        ),

        "x_version": header(
            texto,
            "X-Version"
        ),

        "x_did": header(
            texto,
            "X-Did"
        ),

        "user_agent": header(
            texto,
            "User-Agent"
        ),

        "accept_encoding": header(
            texto,
            "Accept-Encoding"
        ),

        "x_hash": extraer_hash(
            texto
        ),

        "http": extraer_http(
            texto
        ),
    }


# ============================================================
# HEADERS
# ============================================================

def construir_headers(captura):
    headers = {}

    campos = [
        ("X-App", "x_app"),
        ("X-Version", "x_version"),
        ("X-Did", "x_did"),
        ("User-Agent", "user_agent"),
        ("Accept-Encoding", "accept_encoding"),
        ("X-Hash", "x_hash"),
    ]

    for nombre, clave in campos:
        valor = captura.get(
            clave,
            ""
        )

        if valor:
            headers[nombre] = valor

    headers["Connection"] = "keep-alive"

    return headers


def mostrar_headers(headers):
    for nombre, valor in headers.items():

        if nombre.lower() in (
            "x-hash",
            "x-did"
        ):
            print(
                f"  {nombre}: "
                f"{ocultar(valor)}"
            )
        else:
            print(
                f"  {nombre}: "
                f"{valor}"
            )


# ============================================================
# BUSCAR M3U8
# ============================================================

def buscar_m3u8(capturas):
    candidatos = []

    for captura in capturas:
        url = captura.get(
            "url",
            ""
        ).lower()

        if ".m3u8" in url:
            candidatos.append(captura)

    if not candidatos:
        return None

    candidatos.sort(
        key=lambda c: (
            bool(c.get("x_app")),
            bool(c.get("x_version")),
            bool(c.get("x_did")),
            bool(c.get("user_agent")),
            bool(c.get("x_hash"))
        ),
        reverse=True
    )

    return candidatos[0]


# ============================================================
# OBTENER M3U8
# ============================================================

def obtener_m3u8(captura):
    print()
    print("=" * 78)
    print("1. OBTENIENDO M3U8")
    print("=" * 78)

    print()
    print("URL:")
    print(captura["url"])

    headers = construir_headers(
        captura
    )

    print()
    print("Headers:")
    mostrar_headers(
        headers
    )

    try:
        respuesta = requests.get(
            captura["url"],
            headers=headers,
            timeout=TIMEOUT
        )

    except requests.RequestException as e:
        print()
        print("[ERROR]")
        print(e)
        return None

    print()
    print(
        "HTTP:",
        respuesta.status_code
    )

    print(
        "Content-Type:",
        respuesta.headers.get(
            "Content-Type",
            ""
        )
    )

    print(
        "Bytes:",
        len(respuesta.content)
    )

    if respuesta.status_code != 200:
        print()
        print(
            "El M3U8 no fue aceptado."
        )
        return None

    if "#EXTM3U" not in respuesta.text:
        print()
        print(
            "La respuesta no contiene "
            "#EXTM3U."
        )
        return None

    print()
    print(
        "M3U8 recibido correctamente."
    )

    return respuesta.text


# ============================================================
# INFORMACIÓN DEL PLAYLIST
# ============================================================

def analizar_playlist(playlist):
    informacion = {
        "version": "",
        "target_duration": "",
        "media_sequence": "",
        "endlist": False,
    }

    for linea in playlist.splitlines():

        linea = linea.strip()

        if linea.startswith(
            "#EXT-X-VERSION:"
        ):
            informacion["version"] = (
                linea.split(
                    ":",
                    1
                )[1]
            )

        elif linea.startswith(
            "#EXT-X-TARGETDURATION:"
        ):
            informacion["target_duration"] = (
                linea.split(
                    ":",
                    1
                )[1]
            )

        elif linea.startswith(
            "#EXT-X-MEDIA-SEQUENCE:"
        ):
            informacion["media_sequence"] = (
                linea.split(
                    ":",
                    1
                )[1]
            )

        elif linea == "#EXT-X-ENDLIST":
            informacion["endlist"] = True

    return informacion


# ============================================================
# EXTRAER SEGMENTOS
# ============================================================

def extraer_segmentos(
    playlist,
    m3u8_url
):
    resultado = []

    for linea in playlist.splitlines():

        linea = linea.strip()

        if not linea:
            continue

        if linea.startswith("#"):
            continue

        url = urljoin(
            m3u8_url,
            linea
        )

        if ".ts" in url.lower():

            if url not in resultado:
                resultado.append(
                    url
                )

    return resultado


# ============================================================
# MOSTRAR PLAYLIST
# ============================================================

def mostrar_playlist(
    playlist,
    m3u8_url
):
    info = analizar_playlist(
        playlist
    )

    segmentos = extraer_segmentos(
        playlist,
        m3u8_url
    )

    print()
    print("=" * 78)
    print("INFORMACIÓN DEL M3U8")
    print("=" * 78)

    print(
        "Versión:",
        info["version"] or "?"
    )

    print(
        "Target duration:",
        info["target_duration"] or "?"
    )

    print(
        "Media sequence:",
        info["media_sequence"] or "?"
    )

    print(
        "Segmentos:",
        len(segmentos)
    )

    print(
        "Finalizado:",
        "SÍ"
        if info["endlist"]
        else "NO"
    )

    print()

    for i, segmento in enumerate(
        segmentos[:10],
        1
    ):
        print(
            f"[{i}] {segmento}"
        )

    return segmentos


# ============================================================
# LOCALIZAR VLC
# ============================================================

def localizar_vlc():
    """
    Busca VLC:
      1. PATH de Windows
      2. rutas habituales
    """

    encontrado = shutil.which("vlc")

    if encontrado:
        return Path(encontrado)

    for ruta in RUTAS_VLC:

        if ruta.exists():
            return ruta

    return None


# ============================================================
# ABRIR VLC
# ============================================================

def abrir_vlc(
    captura,
    m3u8_url
):
    print()
    print("=" * 78)
    print("REPRODUCTOR VLC")
    print("=" * 78)

    vlc = localizar_vlc()

    if not vlc:

        print()
        print(
            "No encontré VLC."
        )

        print()
        print(
            "Instala VLC y vuelve a ejecutar "
            "el programa."
        )

        print()
        print(
            "También puedes indicar manualmente "
            "la ruta de vlc.exe en RUTAS_VLC."
        )

        return False

    print()
    print(
        "VLC encontrado:"
    )

    print(
        vlc
    )

    print()
    print(
        "M3U8:"
    )

    print(
        m3u8_url
    )

    headers = construir_headers(
        captura
    )

    print()
    print(
        "Headers disponibles:"
    )

    mostrar_headers(
        headers
    )

    # --------------------------------------------------------
    # IMPORTANTE
    # --------------------------------------------------------
    #
    # VLC recibe la URL M3U8 como fuente.
    #
    # No se intenta construir manualmente
    # la lista de segmentos.
    #
    # VLC se encarga del seguimiento del
    # playlist HLS.
    #
    # --------------------------------------------------------

    argumentos = [
        str(vlc),

        m3u8_url,

        "--network-caching=1000",

        "--http-reconnect",

        "--play-and-exit",
    ]

    # --------------------------------------------------------
    # Pasar headers HTTP disponibles
    # --------------------------------------------------------
    #
    # Solo se pasan headers capturados.
    #
    # No se calcula ni modifica X-Hash.
    #
    # --------------------------------------------------------

    for nombre, valor in headers.items():

        if not valor:
            continue

        # VLC permite headers HTTP mediante
        # --http-referrer / --http-user-agent,
        # pero headers arbitrarios dependen
        # de la versión de VLC.
        #
        # User-Agent sí tiene soporte directo.

        if nombre.lower() == "user-agent":

            argumentos.extend([
                "--http-user-agent",
                valor
            ])

    print()
    print(
        "Abriendo VLC..."
    )

    print()

    try:

        proceso = subprocess.Popen(
            argumentos
        )

    except OSError as e:

        print()
        print(
            "[ERROR] No se pudo iniciar VLC:"
        )

        print(e)

        return False

    print(
        "VLC iniciado."
    )

    print()
    print(
        "PID:",
        proceso.pid
    )

    print()
    print(
        "VLC seguirá el M3U8 automáticamente."
    )

    print(
        "Los segmentos nuevos no necesitan "
        "cambiarse manualmente."
    )

    return True


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 78)
    print("REPRODUCTOR HLS + VLC")
    print("=" * 78)

    # --------------------------------------------------------
    # CARPETA
    # --------------------------------------------------------

    if not CARPETA.exists():

        print()
        print(
            f"No existe la carpeta: "
            f"{CARPETA}"
        )

        return

    # --------------------------------------------------------
    # ARCHIVOS
    # --------------------------------------------------------

    archivos = sorted(
        CARPETA.glob("*.txt")
    )

    print()
    print(
        "Archivos encontrados:",
        len(archivos)
    )

    if not archivos:

        print()
        print(
            "No hay archivos .txt "
            "en la carpeta capturas."
        )

        return

    # --------------------------------------------------------
    # ANALIZAR CAPTURAS
    # --------------------------------------------------------

    capturas = []

    for archivo in archivos:

        print(
            "Analizando:",
            archivo.name
        )

        try:

            captura = analizar(
                archivo
            )

            if captura["url"]:

                capturas.append(
                    captura
                )

        except Exception as e:

            print(
                "[ERROR]",
                archivo.name,
                e
            )

    if not capturas:

        print()
        print(
            "No se encontraron "
            "peticiones HTTP."
        )

        return

    # --------------------------------------------------------
    # MOSTRAR CAPTURAS
    # --------------------------------------------------------

    print()
    print("=" * 78)
    print("CAPTURAS ENCONTRADAS")
    print("=" * 78)

    for i, captura in enumerate(
        capturas,
        1
    ):

        url = captura[
            "url"
        ].lower()

        if ".m3u8" in url:
            tipo = "M3U8"

        elif ".ts" in url:
            tipo = "TS"

        else:
            tipo = "HTTP"

        print()
        print(
            f"[{i}] {tipo}"
        )

        print(
            "Archivo:",
            captura["archivo"].name
        )

        print(
            "URL:",
            captura["url"]
        )

        print(
            "X-App:",
            "OK"
            if captura["x_app"]
            else "FALTA"
        )

        print(
            "X-Version:",
            "OK"
            if captura["x_version"]
            else "FALTA"
        )

        print(
            "X-Did:",
            "OK"
            if captura["x_did"]
            else "FALTA"
        )

        print(
            "User-Agent:",
            "OK"
            if captura["user_agent"]
            else "FALTA"
        )

        print(
            "X-Hash:",
            "OK"
            if captura["x_hash"]
            else "FALTA"
        )

    # --------------------------------------------------------
    # BUSCAR M3U8
    # --------------------------------------------------------

    m3u8 = buscar_m3u8(
        capturas
    )

    if not m3u8:

        print()
        print("=" * 78)
        print("NO HAY M3U8")
        print("=" * 78)

        print()
        print(
            "Necesitas una captura que "
            "contenga la petición .m3u8."
        )

        return

    # --------------------------------------------------------
    # OBTENER M3U8
    # --------------------------------------------------------

    playlist = obtener_m3u8(
        m3u8
    )

    if not playlist:
        return

    # --------------------------------------------------------
    # ANALIZAR PLAYLIST
    # --------------------------------------------------------

    mostrar_playlist(
        playlist,
        m3u8["url"]
    )

    # --------------------------------------------------------
    # PREGUNTAR POR VLC
    # --------------------------------------------------------

    print()
    print("=" * 78)
    print("REPRODUCCIÓN")
    print("=" * 78)

    print()
    print(
        "Se encontró un M3U8 válido."
    )

    print()
    print(
        "[1] Abrir en VLC"
    )

    print(
        "[2] Salir"
    )

    try:

        opcion = input(
            "\nSelecciona una opción: "
        ).strip()

    except KeyboardInterrupt:

        print()
        return

    if opcion != "1":

        print()
        print(
            "Programa terminado."
        )

        return

    # --------------------------------------------------------
    # VLC
    # --------------------------------------------------------

    abrir_vlc(
        m3u8,
        m3u8["url"]
    )


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":
    main()