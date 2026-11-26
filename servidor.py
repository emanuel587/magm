# ============================================================
# servidor.py - MAGMA HLS PROXY MEJORADO
# PARTE 1/4
# ============================================================


import json
import base64
import secrets
import requests
import re
import getpass
import os


from pathlib import Path
from datetime import datetime


from Crypto.Cipher import AES
from Crypto.Util.Padding import pad


from flask import (
    Flask,
    Response,
    request,
    jsonify
)


# ============================================================
# CONFIGURACIÓN
# ============================================================


BASE_DIR = Path(__file__).resolve().parent


CONFIG_FILE = BASE_DIR / "magma_config.json"


HOST = "0.0.0.0"

PORT = 8080


TIMEOUT = 15


# False: reproduce incluso la playlist sustituta y solo muestra el aviso.
# True: bloquea la playlist sustituta con HTTP 409.
BLOQUEAR_PLAYLIST_REEMPLAZADA = False



M3U8_URL = (
    "http://tv.m3uts.xyz/stream/secure/"
    "Xm7kVDkZ/641.m3u8"
)



AES_KEY = b"magma_7847892341"



app = Flask(
    __name__
)



# ============================================================
# ESTADO GLOBAL
# ============================================================


ESTADO = {


    "m3u8":

        M3U8_URL,


    "ip":

        "",


    "x_hash":

        "",


    "peticiones":

        [],


    "inicio":

        datetime.now().isoformat()

}



# ============================================================
# CARGAR CONFIGURACIÓN
# ============================================================


def cargar_config():


    if not CONFIG_FILE.exists():

        raise FileNotFoundError(
            "Falta magma_config.json"
        )


    with open(

        CONFIG_FILE,

        "r",

        encoding="utf-8"

    ) as f:

        return json.load(f)




MAGMA = cargar_config()




# ============================================================
# IP PUBLICA
# ============================================================


def obtener_ip_publica():


    servicios = [

        "https://api64.ipify.org",

        "https://checkip.amazonaws.com"

    ]


    for servicio in servicios:


        try:


            r = requests.get(

                servicio,

                timeout=5

            )


            ip = r.text.strip()


            if ip:

                return ip



        except Exception:

            pass



    return "0.0.0.0"




# ============================================================
# JSON QUE USA MAGMA
# ============================================================


def construir_json_magma():


    datos = {


        "cn":

            MAGMA.get(
                "cn",
                MAGMA.get(
                    "certificate",
                    {}
                ).get(
                    "cn",
                    ""
                )
            ),



        "cd":

            MAGMA.get(
                "cd",
                MAGMA.get(
                    "certificate",
                    {}
                ).get(
                    "cd",
                    ""
                )
            ),



        "ed":

            MAGMA.get(
                "ed",
                MAGMA.get(
                    "certificate",
                    {}
                ).get(
                    "ed",
                    ""
                )
            ),



        "sn":

            MAGMA.get(
                "sn",
                MAGMA.get(
                    "certificate",
                    {}
                ).get(
                    "sn",
                    ""
                )
            ),



        "pk":

            MAGMA.get(
                "pk",
                MAGMA.get(
                    "certificate",
                    {}
                ).get(
                    "pk",
                    ""
                )
            ),



        "android_id":

            MAGMA.get(
                "android_id",
                ""
            ),



        "device_model":

            MAGMA.get(
                "device_model",
                ""
            ),



        "version":

            MAGMA.get(
                "version",
                "10"
            ),



        "x_did":

            MAGMA.get(
                "x_did",
                ""
            ),



        "ip":

            obtener_ip_publica()

    }



    return json.dumps(

        datos,

        separators=(

            ",",

            ":"

        ),

        ensure_ascii=False

    )




# ============================================================
# GENERAR HASH MAGMA
# ============================================================


def generar_x_hash():


    texto = construir_json_magma()



    datos = texto.encode(
        "utf-8"
    )



    iv = secrets.token_bytes(
        16
    )



    cipher = AES.new(

        AES_KEY,

        AES.MODE_CBC,

        iv

    )



    cifrado = cipher.encrypt(

        pad(

            datos,

            AES.block_size

        )

    )



    resultado = (

        iv

        +

        cifrado

    )



    token = base64.urlsafe_b64encode(

        resultado

    ).decode(
        "ascii"
    )



    token = token.rstrip(
        "="
    )



    return token




# ============================================================
# HASH DE SESIÓN
# ============================================================


def obtener_x_hash():


    if not ESTADO["x_hash"]:


        # Utiliza una sesión válida de la instalación del usuario. No intenta
        # fabricar una credencial que el servidor no haya emitido.
        ESTADO["x_hash"] = (
            os.environ.get("MAGMA_X_HASH", "").strip()
            or str(MAGMA.get("x_hash", "")).strip()
        )


        if not ESTADO["x_hash"]:


            ESTADO["x_hash"] = getpass.getpass(
                "Pega el X-Hash reciente de tu sesión (no se mostrará): "
            ).strip()


        if not ESTADO["x_hash"]:


            raise RuntimeError("No se proporcionó un X-Hash de sesión")


        ESTADO["ip"] = obtener_ip_publica()



    return ESTADO["x_hash"]




# ============================================================
# HEADERS MAGMA CORREGIDOS
# ============================================================


def headers_magma(extra=None):


    headers = {


        "User-Agent":

            "Magma Player/10",



        "X-App":

            "ps",



        "X-Version":

            "10/1.0.9",



        "X-Did":

            MAGMA.get(

                "x_did",

                MAGMA.get(

                    "android_id",

                    ""

                )

            ),



        "X-Hash":

            obtener_x_hash(),



        "Accept-Encoding":

            "identity",



        "Connection":

            "Keep-Alive"

    }



    if extra:


        headers.update(
            extra
        )



    return headers




# ============================================================
# FIN PARTE 1/4
# ============================================================
# ============================================================
# PARTE 2/4
# HLS ENGINE + PROXY
# ============================================================


from urllib.parse import (
    urljoin,
    quote,
    urlparse
)



# ============================================================
# REGISTRO DE PETICIONES
# ============================================================


def registrar(
    url,
    respuesta=None
):


    dato = {


        "fecha":

            datetime.now().isoformat(),


        "url":

            url,


        "status":

            None,


        "content_type":

            "",


        "range":

            "",


        "location":

            ""

    }



    if respuesta:


        dato["status"] = (

            respuesta.status_code

        )


        dato["content_type"] = (

            respuesta.headers.get(

                "Content-Type",

                ""

            )

        )


        dato["range"] = (

            respuesta.request.headers.get(

                "Range",

                ""

            )

        )


        dato["location"] = (

            respuesta.headers.get(

                "Location",

                ""

            )

        )



    ESTADO["peticiones"].append(
        dato
    )



    if len(
        ESTADO["peticiones"]
    ) > 200:


        ESTADO["peticiones"] = (

            ESTADO["peticiones"][-200:]

        )



# ============================================================
# DESCARGAR M3U8
# ============================================================


def obtener_m3u8():


    respuesta = requests.get(


        M3U8_URL,


        headers=headers_magma(),


        timeout=TIMEOUT,


        allow_redirects=True


    )



    registrar(

        M3U8_URL,

        respuesta

    )



    respuesta.raise_for_status()



    if "#EXTM3U" not in respuesta.text:


        raise Exception(

            "La respuesta no es HLS"

        )



    return (

        respuesta.text,

        respuesta.url

    )




# ============================================================
# ANALIZADOR M3U8
# ============================================================


def analizar_playlist(
    texto
):


    datos = {


        "lineas":

            0,


        "segmentos":

            0,


        "duracion":

            0,


        "keys":

            False


    }



    for linea in texto.splitlines():


        linea = linea.strip()



        if not linea:

            continue



        datos["lineas"] += 1



        if linea.startswith(

            "#EXTINF:"

        ):


            try:


                duracion = float(

                    linea.split(":")[1]

                    .split(",")[0]

                )


                datos["duracion"] += duracion



            except:


                pass




        if linea.startswith(

            "#EXT-X-KEY"

        ):


            datos["keys"] = True





        if (

            linea

            and

            not linea.startswith("#")

        ):


            datos["segmentos"] += 1




    return datos


# ============================================================
# DETECTAR RESPUESTAS SUSTITUTAS DEL PROVEEDOR
# ============================================================


def detectar_playlist_sustituta(texto):


    texto_minusculas = texto.lower()


    indicadores = (


        "/videos/magma_playstore/",


        "magma_playstore",


        "actualizacion_obligatoria",


        "actualización obligatoria"


    )


    return any(


        indicador in texto_minusculas


        for indicador in indicadores


    )




def ocultar_secreto(valor):


    if not valor:


        return ""


    if len(valor) <= 12:


        return "***"


    return valor[:6] + "..." + valor[-4:]




def url_proxy(url):


    return "/proxy?url=" + quote(url, safe="")




def reescribir_uri_etiqueta(linea, base_url):


    # Las claves, mapas y medios HLS llevan URI dentro de una etiqueta.
    # Si no se reescriben, el navegador intenta resolverlas contra localhost.
    patron = re.compile(r'URI="([^"]+)"')


    def reemplazo(coincidencia):


        absoluta = urljoin(base_url, coincidencia.group(1))


        return 'URI="' + url_proxy(absoluta) + '"'


    return patron.sub(reemplazo, linea)




# ============================================================
# REESCRIBIR PLAYLIST
# ============================================================


def reescribir_playlist(

    contenido,

    base_url

):


    salida = []



    for linea in contenido.splitlines():


        linea = linea.strip()



        if not linea:


            salida.append("")


            continue




        if linea.startswith("#"):


            salida.append(

                reescribir_uri_etiqueta(

                    linea,

                    base_url

                )

            )


            continue





        url = urljoin(

            base_url,

            linea

        )



        proxy = url_proxy(url)



        salida.append(

            proxy

        )



    return (

        "\n".join(

            salida

        )

        +

        "\n"

    )




# ============================================================
# RUTA PLAYLIST LOCAL
# ============================================================


@app.route(
    "/playlist.m3u8"
)


def playlist_local():


    try:



        contenido, final = obtener_m3u8()


        if detectar_playlist_sustituta(contenido):


            ESTADO["playlist_reemplazada"] = True


            if BLOQUEAR_PLAYLIST_REEMPLAZADA:


                return Response(


                    "#EXTM3U\n#EXT-X-ENDLIST\n",


                    status=409,


                    mimetype="application/vnd.apple.mpegurl",


                    headers={


                        "X-Magma-Status": "playlist-reemplazada",


                        "Access-Control-Allow-Origin": "*"


                    }


                )


        else:


            ESTADO["playlist_reemplazada"] = False



        info = analizar_playlist(

            contenido

        )



        print()


        print("=" * 60)


        print(

            "M3U8 CARGADO"

        )


        print(

            "URL:",

            final

        )


        print(

            "SEGMENTOS:",

            info["segmentos"]

        )


        print(

            "DURACION:",

            info["duracion"]

        )


        print("=" * 60)



        salida = reescribir_playlist(

            contenido,

            final

        )



        return Response(


            salida,


            status=200,


            mimetype=(

                "application/vnd.apple.mpegurl"

            ),


            headers={


                "Cache-Control":

                    "no-cache,no-store",


                "Access-Control-Allow-Origin":

                    "*"


            }


        )



    except Exception as e:


        return Response(


            "#EXTM3U\n",


            status=500,


            headers={


                "X-Error":

                    str(e)


            }


        )





# ============================================================
# DESCARGA SEGMENTO CON RANGE
# ============================================================


def descargar_segmento(url):


    headers = {}



    rango = request.headers.get(

        "Range",

        ""

    )



    if rango:


        headers["Range"] = rango




    respuesta = requests.get(



        url,



        headers=headers_magma(

            headers

        ),



        timeout=TIMEOUT,



        stream=True,



        allow_redirects=True



    )



    registrar(

        url,

        respuesta

    )



    return respuesta




# ============================================================
# PROXY HLS
# ============================================================


@app.route(
    "/proxy"
)


def proxy_hls():


    url = request.args.get(

        "url",

        ""

    )



    if not url.startswith(

        (

            "http://",

            "https://"

        )

    ):


        return Response(

            "URL invalida",

            status=400

        )




    try:


        r = descargar_segmento(

            url

        )


        tipo = r.headers.get("Content-Type", "").lower()


        es_m3u8 = (


            "mpegurl" in tipo


            or urlparse(r.url).path.lower().endswith(".m3u8")


        )


        if es_m3u8:


            contenido = r.text


            if detectar_playlist_sustituta(contenido):


                ESTADO["playlist_reemplazada"] = True


                if BLOQUEAR_PLAYLIST_REEMPLAZADA:


                    return Response(


                        "#EXTM3U\n#EXT-X-ENDLIST\n",


                        status=409,


                        mimetype="application/vnd.apple.mpegurl",


                        headers={


                            "X-Magma-Status": "playlist-reemplazada",


                            "Access-Control-Allow-Origin": "*"


                        }


                    )


            return Response(


                reescribir_playlist(contenido, r.url),


                status=r.status_code,


                mimetype="application/vnd.apple.mpegurl",


                headers={


                    "Cache-Control": "no-cache,no-store",


                    "Access-Control-Allow-Origin": "*"


                }


            )



        headers = {



            "Cache-Control":

                "no-cache",



            "Access-Control-Allow-Origin":

                "*"


        }




        if "Content-Range" in r.headers:


            headers["Content-Range"] = (

                r.headers["Content-Range"]

            )



        if "Accept-Ranges" in r.headers:


            headers["Accept-Ranges"] = (

                r.headers["Accept-Ranges"]

            )




        return Response(



            r.iter_content(

                chunk_size=65536

            ),



            status=r.status_code,



            content_type=(

                r.headers.get(

                    "Content-Type",

                    "video/mp2t"

                )

            ),



            headers=headers



        )




    except Exception as e:



        return Response(

            str(e),

            status=502

        )



# ============================================================
# FIN PARTE 2/4
# ============================================================
# ============================================================
# PARTE 3/4
# PLAYER + API + DIAGNOSTICO
# ============================================================



# ============================================================
# PAGINA PRINCIPAL
# ============================================================


@app.route("/")
def index():


    html = """

<!DOCTYPE html>

<html>


<head>


<meta charset="utf-8">


<title>
Magma HLS Server
</title>



<style>


body {

    background:#101010;

    color:white;

    font-family:Arial;

    text-align:center;

}



video {

    width:90%;

    max-width:900px;

    background:black;

    border-radius:10px;

}



.box {

    background:#202020;

    margin:20px;

    padding:20px;

    border-radius:12px;

}



pre {

    text-align:left;

    overflow:auto;

}



</style>


</head>



<body>



<h1>
MAGMA HLS LOCAL SERVER
</h1>



<div class="box">


<video

id="video"

controls

autoplay

playsinline>


</video>


</div>



<div class="box">


<h3>
Estado servidor
</h3>


<pre id="estado">

Cargando...

</pre>



</div>





<script src="https://cdn.jsdelivr.net/npm/hls.js@latest"></script>



<script>



const video =
document.getElementById(
"video"
);



const fuente =
"/playlist.m3u8";




if(
Hls.isSupported()
)

{


const hls =
new Hls({


    enableWorker:true,


    lowLatencyMode:false,


    backBufferLength:90


});




hls.loadSource(
fuente
);



hls.attachMedia(
video
);




hls.on(
Hls.Events.ERROR,
function(event,data){


console.log(
"ERROR HLS",
data
);


}

);



}



else if(

video.canPlayType(
"application/vnd.apple.mpegurl"
)

)

{


video.src =
fuente;


}




async function actualizar(){


try{


let r =
await fetch(
"/api/info"
);



let j =
await r.json();




document.getElementById(
"estado"
).textContent =

JSON.stringify(
j,
null,
2
);



}

catch(e){


console.log(e);


}


}





setInterval(

actualizar,

3000

);



actualizar();



</script>



</body>


</html>


"""


    return Response(

        html,

        mimetype="text/html"

    )





# ============================================================
# API INFORMACION
# ============================================================


@app.route(
"/api/info"
)

def api_info():


    return jsonify({


        "ok":

            True,



        "servidor":

            "MAGMA HLS LOCAL",



        "stream":

            M3U8_URL,



        "ip":

            ESTADO["ip"],



        "x_hash_cargado":

            bool(
                ESTADO["x_hash"]
            ),



        "validacion_servidor":

            "no_verificada",



        "playlist_reemplazada":

            ESTADO.get(

                "playlist_reemplazada",

                False

            ),



        "hash_resumen":

            ocultar_secreto(

                ESTADO["x_hash"]

            ),



        "peticiones":

            len(
                ESTADO["peticiones"]
            ),



        "inicio":

            ESTADO["inicio"]


    })





# ============================================================
# API HISTORIAL PETICIONES
# ============================================================


@app.route(
"/api/peticiones"
)

def api_peticiones():


    return jsonify({


        "ok":

            True,


        "total":

            len(
                ESTADO["peticiones"]
            ),



        "datos":

            ESTADO["peticiones"]


    })





# ============================================================
# API DIAGNOSTICO HLS
# ============================================================


@app.route(
"/api/diagnostico"
)

def api_diagnostico():


    resultado = {


        "ok":

            False,



        "url":

            "",



        "playlist":

            {},



        "headers":

            {},



        "error":

            ""

    }



    try:


        texto,url_final = obtener_m3u8()



        resultado["ok"] = True



        resultado["url"] = url_final



        resultado["playlist"] = (

            analizar_playlist(
                texto
            )

        )



        cabeceras = headers_magma()


        for nombre in ("X-Hash", "X-Hash2", "X-Did"):


            if nombre in cabeceras:


                cabeceras[nombre] = ocultar_secreto(


                    cabeceras[nombre]


                )


        resultado["headers"] = cabeceras


        resultado["playlist_reemplazada"] = (


            detectar_playlist_sustituta(texto)


        )



    except Exception as e:


        resultado["error"] = str(e)



    return jsonify(

        resultado

    )





# ============================================================
# API HASH ACTUAL
# ============================================================


@app.route(
"/api/hash"
)

def api_hash():


    return jsonify({



        "ok": False,



        "mensaje": (


            "Este endpoint fue deshabilitado para no exponer "


            "el hash, Android ID ni la IP en la red local."


        )


    })





# ============================================================
# RESET SESION
# ============================================================


@app.route(
"/api/reset"
)

def api_reset():


    ESTADO["peticiones"] = []


    return jsonify({


        "ok":

            True,


        "mensaje":

            "Historial de peticiones reiniciado; la credencial no se expuso ni se borró"


    })





# ============================================================
# FIN PARTE 3/4
# ============================================================
# ============================================================
# PARTE 4/4
# INICIO DEL SERVIDOR
# ============================================================



# ============================================================
# VALIDAR CONFIG
# ============================================================


def validar_configuracion():


    errores = []



    if not CONFIG_FILE.exists():


        errores.append(

            "No existe magma_config.json"

        )



    if not M3U8_URL:


        errores.append(

            "M3U8_URL vacío"

        )



    return errores






# ============================================================
# MOSTRAR INFORMACION
# ============================================================


def imprimir_inicio():



    print()


    print("=" * 70)


    print(
        " MAGMA HLS SERVER MEJORADO "
    )


    print("=" * 70)


    print()



    print(
        "M3U8 ORIGINAL:"
    )


    print(
        M3U8_URL
    )



    print()



    print(
        "CONFIG:"
    )


    print(
        CONFIG_FILE
    )



    print()



    print(
        "ANDROID ID:"
    )


    print(

        MAGMA.get(

            "android_id",

            ""

        )

    )



    print()



    print(
        "MODELO:"
    )


    print(

        MAGMA.get(

            "device_model",

            ""

        )

    )



    print()



    print(
        "VERSION:"
    )


    print(

        MAGMA.get(

            "version",

            ""

        )

    )



    print()



    print(
        "X-DID:"
    )


    print(

        MAGMA.get(

            "x_did",

            ""

        )

    )



    print()



    print(
        "IP PUBLICA:"
    )


    print(

        obtener_ip_publica()

    )



    print()



    print(
        "X-HASH SESION:"
    )


    print(

        ocultar_secreto(obtener_x_hash())

    )



    print()



    print(
        "SERVIDOR:"
    )


    print(

        f"http://{HOST}:{PORT}"

    )



    print()



    print(
        "PLAYLIST:"
    )


    print(

        f"http://{HOST}:{PORT}/playlist.m3u8"

    )



    print()



    print(
        "PLAYER:"
    )


    print(

        f"http://{HOST}:{PORT}/"

    )



    print()



    print("=" * 70)


    print(
        "CTRL+C PARA DETENER"
    )


    print("=" * 70)


    print()





# ============================================================
# PREPARAR SERVIDOR
# ============================================================


def iniciar():



    errores = validar_configuracion()



    if errores:



        print()


        print(
            "ERRORES:"
        )



        for error in errores:


            print(

                "-",

                error

            )



        print()



        raise SystemExit(1)





    imprimir_inicio()





# ============================================================
# MAIN
# ============================================================


if __name__ == "__main__":



    try:



        iniciar()



        app.run(



            host=HOST,



            port=PORT,



            threaded=True,



            debug=False



        )




    except KeyboardInterrupt:



        print()



        print(
            "Servidor detenido."
        )




    except Exception as e:



        print()



        print(
            "ERROR FATAL:"
        )



        print(
            str(e)
        )



# ============================================================
# FIN SERVIDOR.PY
# ============================================================
