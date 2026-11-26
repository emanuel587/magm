#!/usr/bin/env python3
"""
Magma Player - Stream Downloader con selector de archivos
"""

import json
import hashlib
import base64
import os
import time
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

# ==================== CONFIGURACIÓN ====================
AES_KEY = b"magma_7847892341"
BASE_URL = "https://ts4.tvcluboficial.com"

TUS_DATOS = {
    "cn": "CN=Android,OU=Android,O=Google Inc.,L=Mountain View,ST=California,C=US",
    "cd": "1712805",
    "ed": "2659489",
    "sn": "58220202933710913257896947009535545559970422318",
    "pk": "6658eded5475273cbc4b09b251b60f3541aeb03ab48982120b53c9a7af0521d2",
    "android_id": "14ed47df87c1ca23",
    "device_model": "motorola_moto g56 5G",
    "version": "10",
    "app_size": "3235",
    "ud": True,
    "uv": True,
    "s": "52d173b894db53769efd8d8fa18cd45e23946638c777481666d93398ad9cbd5a",
    "ip": "173.0.112.82",
    "x_did": "14ed47df87c1ca23"
}

class MagmaStreamClient:
    def __init__(self):
        self.key = AES_KEY
        self.data = TUS_DATOS
        self.session = requests.Session()
        
    def generate_json(self, timestamp: int) -> str:
        json_data = {
            "app": {
                "name": "Magma Player",
                "version": self.data["version"],
                "package": "com.magmaplayer",
                "size": int(self.data["app_size"])
            },
            "device": {
                "android_id": self.data["android_id"],
                "model": self.data["device_model"],
                "brand": "motorola",
                "sdk": "34"
            },
            "certificate": {
                "sha256": self.data["pk"],
                "sha1": hashlib.sha1(self.data["pk"].encode()).hexdigest(),
                "subject": self.data["cn"],
                "issuer": self.data["cn"],
                "serial": self.data["sn"],
                "cd": self.data["cd"],
                "ed": self.data["ed"]
            },
            "network": {
                "ip": self.data["ip"],
                "vpn": self.data["uv"],
                "dns": self.data["ud"]
            },
            "timestamp": timestamp,
            "hash": self.data["s"],
            "x_did": self.data["x_did"]
        }
        return json.dumps(json_data, separators=(',', ':'))
    
    def encrypt_and_encode(self, json_string: str) -> str:
        json_bytes = json_string.encode('utf-8')
        iv = os.urandom(16)
        cipher = AES.new(self.key, AES.MODE_CBC, iv)
        padded_data = pad(json_bytes, AES.block_size)
        ciphertext = cipher.encrypt(padded_data)
        combined = iv + ciphertext
        return base64.urlsafe_b64encode(combined).decode('utf-8').rstrip('=')
    
    def generate_hash(self) -> dict:
        timestamp = int(time.time())
        json_string = self.generate_json(timestamp)
        hash_result = self.encrypt_and_encode(json_string)
        
        return {
            "hash": hash_result,
            "timestamp": timestamp,
            "json": json_string,
            "android_id": self.data["android_id"]
        }
    
    def get_stream(self, path: str) -> dict:
        """Obtiene un segmento .ts"""
        if not path.startswith('/'):
            path = '/' + path
        
        hash_data = self.generate_hash()
        
        headers = {
            "User-Agent": "Magma Player/10",
            "X-App": "ps",
            "X-Version": f"{self.data['version']}/1.0.9",
            "X-Hash": hash_data["hash"],
            "X-Did": self.data["android_id"],
            "Accept-Encoding": "identity",
            "Host": "ts4.tvcluboficial.com",
            "Connection": "Keep-Alive"
        }
        
        url = f"{BASE_URL}{path}"
        
        print(f"\n📤 Solicitando: {path}")
        print(f"   Hash: {hash_data['hash'][:30]}...")
        
        try:
            response = self.session.get(url, headers=headers, timeout=30)
            
            print(f"📥 Código: {response.status_code}")
            
            if response.status_code == 200:
                filename = path.split('/')[-1]
                with open(filename, 'wb') as f:
                    f.write(response.content)
                
                return {
                    "success": True,
                    "data": response.content,
                    "filename": filename,
                    "size": len(response.content),
                    "hash_data": hash_data
                }
            else:
                return {
                    "success": False,
                    "status_code": response.status_code,
                    "error": response.text[:200] if response.text else "Sin contenido"
                }
                
        except Exception as e:
            return {"success": False, "error": str(e)}

def main():
    print("=" * 70)
    print("📺 Magma Player - Stream Downloader")
    print("=" * 70)
    print(f"📱 Dispositivo: {TUS_DATOS['device_model']}")
    print(f"🆔 Android ID: {TUS_DATOS['android_id']}")
    print("=" * 70)
    
    client = MagmaStreamClient()
    
    # Generar hash de prueba
    hash_data = client.generate_hash()
    print(f"\n✅ Hash generado (válido por 4 minutos):")
    print(f"   {hash_data['hash'][:50]}...")
    
    with open("hash_magma.txt", "w") as f:
        f.write(hash_data['hash'])
    print("\n📁 Hash guardado en hash_magma.txt")
    
    print("\n" + "=" * 70)
    print("📝 EJEMPLOS DE RUTAS:")
    print("=" * 70)
    print("   /ts/Malcolm_HD/_1503823.ts")
    print("   /ts/La_Odisea/segmento.ts")
    print("   /ts/Moana/archivo.ts")
    print("")
    print("📌 IMPORTANTE: Usa la ruta COMPLETA, no solo el número")
    print("=" * 70)
    
    while True:
        try:
            print("\n🔧 OPCIONES:")
            print("1. Descargar un segmento .ts")
            print("2. Salir")
            
            opcion = input("\nSelecciona una opción (1-2): ").strip()
            
            if opcion == "1":
                path = input("\n📂 Ruta completa (ej: /ts/Malcolm_HD/_1503823.ts): ").strip()
                if path:
                    result = client.get_stream(path)
                    if result["success"]:
                        print(f"\n✅ Segmento descargado:")
                        print(f"   Archivo: {result['filename']}")
                        print(f"   Tamaño: {result['size']} bytes")
                    else:
                        print(f"\n❌ Error: {result.get('error', 'Desconocido')}")
                        if "status_code" in result:
                            print(f"   Código: {result['status_code']}")
            
            elif opcion == "2":
                print("\n👋 Saliendo...")
                break
            
            else:
                print("❌ Opción inválida")
                
        except KeyboardInterrupt:
            print("\n\n👋 Saliendo...")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    main()1