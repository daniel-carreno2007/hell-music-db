"""
Genera los clips de audio de demostracion de Hell Music.

Crea cinco archivos WAV distintos de aproximadamente 15 segundos:
  * 11025 Hz, 16 bits, mono.
  * Secuencias de notas con ondas sinusoidales.
  * Envolvente corta por nota para evitar clics en los cambios.

No se usa audio externo ni material con derechos de autor.
"""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

FRECUENCIA_MUESTREO = 11025
DURACION_SEGUNDOS = 15
AMPLITUD = 0.32
SEGUNDOS_FADE = 0.04

# Cada secuencia usa notas MIDI; se convierten a frecuencia con frecuencia_nota().
SECUENCIAS = [
    [60, 64, 67, 72, 67, 64, 60, 67, 72, 76, 72, 67],
    [57, 60, 64, 69, 64, 60, 57, 64, 69, 72, 69, 64],
    [62, 65, 69, 74, 69, 65, 62, 74, 65, 69, 74, 77],
    [55, 58, 60, 63, 65, 63, 60, 58, 55, 60, 63, 65],
    [67, 71, 74, 79, 74, 71, 67, 74, 79, 83, 79, 74],
]

# Segunda armonica suave para que cada clip tenga un timbre ligeramente distinto.
ARMONICOS = [0.10, 0.16, 0.22, 0.28, 0.18]


def frecuencia_nota(nota_midi: int) -> float:
    """Convierte una nota MIDI a frecuencia en Hz (La4 = 440 Hz)."""
    return 440.0 * (2.0 ** ((nota_midi - 69) / 12.0))


def generar_muestras(secuencia: list[int], armonico: float) -> bytes:
    """Construye las muestras PCM de 16 bits para una secuencia de notas."""
    total_muestras = int(FRECUENCIA_MUESTREO * DURACION_SEGUNDOS)
    muestras_por_nota = total_muestras // len(secuencia)
    muestras_fade = max(1, int(FRECUENCIA_MUESTREO * SEGUNDOS_FADE))

    datos = bytearray()
    for indice in range(total_muestras):
        indice_nota = min(indice // muestras_por_nota, len(secuencia) - 1)
        posicion = indice - indice_nota * muestras_por_nota
        tiempo = posicion / FRECUENCIA_MUESTREO
        frecuencia = frecuencia_nota(secuencia[indice_nota])

        # Envolvente lineal de entrada y salida en cada nota.
        entrada = min(1.0, posicion / muestras_fade)
        salida = min(1.0, (muestras_por_nota - posicion) / muestras_fade)
        envolvente = max(0.0, min(entrada, salida))

        fundamental = math.sin(2.0 * math.pi * frecuencia * tiempo)
        armonica = math.sin(2.0 * math.pi * frecuencia * 2.0 * tiempo)
        valor = AMPLITUD * envolvente * (fundamental + armonico * armonica)

        muestra = int(max(-1.0, min(1.0, valor)) * 32767)
        datos.extend(struct.pack("<h", muestra))

    return bytes(datos)


def generar_archivo(ruta: Path, secuencia: list[int], armonico: float) -> None:
    """Escribe un archivo WAV mono de 16 bits."""
    muestras = generar_muestras(secuencia, armonico)
    with wave.open(str(ruta), "wb") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(FRECUENCIA_MUESTREO)
        archivo.writeframes(muestras)


def main() -> int:
    directorio = Path(__file__).resolve().parents[1] / "static" / "audio"
    directorio.mkdir(parents=True, exist_ok=True)

    generados = []
    for numero, (secuencia, armonico) in enumerate(
        zip(SECUENCIAS, ARMONICOS), start=1
    ):
        ruta = directorio / f"demo_{numero}.wav"
        generar_archivo(ruta, secuencia, armonico)
        generados.append(ruta)

    print("Archivos de audio de demostracion generados:")
    for ruta in generados:
        print(f"  {ruta}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
