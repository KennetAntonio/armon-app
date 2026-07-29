"""
music_theory.py
----------------
Motor de lógica musical en Python puro para la armonización de
melodías de Quena/Siku (música andina).

Notación adoptada (v2):
- Notas en cifrado anglosajón: C, D, E, F, G, A, B (con '#' o 'b').
- En vez de "octavas de piano" (C3, C4, C5...), se trabaja con los
  3 REGISTROS PRÁCTICOS de la quena:
      Registro 1 = grave   (ej. "E1")
      Registro 2 = medio   (ej. "E2")   <- registro por defecto si no se aclara
      Registro 3 = agudo   (ej. "E3")
  Internamente el registro 1 se ancla a la octava MIDI 4 (C4=Do central),
  el registro 2 a la octava 5 y el registro 3 a la octava 6. Es una
  convención simplificada para el prototipo, no la afinación real de una
  quena transpositora en Sol.
- Si una nota calculada (3ra/4ta abajo) cae fuera del rango 1-3, se
  transporta automáticamente una octava (arriba o abajo) para que quede
  ejecutable en el instrumento, sin alterar su clase de altura.
"""

import re

# ---------------------------------------------------------------------------
# 1. ESTRUCTURAS DE DATOS BASE: notas <-> semitonos
# ---------------------------------------------------------------------------

# Clase de altura (pitch class, 0-11). Se usa tanto para la melodía como
# para el cifrado de acordes: una sola tabla, notación unificada.
NOTA_A_SEMITONO = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}

SEMITONO_A_NOTA_SOSTENIDOS = ["C", "C#", "D", "D#", "E", "F",
                              "F#", "G", "G#", "A", "A#", "B"]
SEMITONO_A_NOTA_BEMOLES = ["C", "Db", "D", "Eb", "E", "F",
                           "Gb", "G", "Ab", "A", "Bb", "B"]

# Intervalos (semitonos desde la tónica) de cada escala/modo
INTERVALOS_ESCALA = {
    "mayor": [0, 2, 4, 5, 7, 9, 11],
    "menor": [0, 2, 3, 5, 7, 8, 10],  # menor natural
}

# Intervalos (semitonos desde la fundamental) de cada tipo de acorde
INTERVALOS_ACORDE = {
    "":     [0, 4, 7],
    "maj":  [0, 4, 7],
    "maj7": [0, 4, 7, 11],
    "m":    [0, 3, 7],
    "m7":   [0, 3, 7, 10],
    "7":    [0, 4, 7, 10],
    "dim":  [0, 3, 6],
    "aug":  [0, 4, 8],
}

INTERVALOS_DISONANTES = {1, 6, 11}  # 2da menor y tritono frente al acorde

# --- Sistema de registros de la quena --------------------------------------
REGISTRO_MIN = 1
REGISTRO_MAX = 3
OCTAVA_MIDI_BASE = 4  # registro 1 -> octava MIDI 4 (C4 = 60)


# ---------------------------------------------------------------------------
# 2. CONVERSIONES nota <-> midi <-> frecuencia
# ---------------------------------------------------------------------------

def nota_a_midi(nombre_nota: str, registro_defecto: int = 2) -> int:
    """
    Convierte 'E2', 'G#1', 'Bb3', o simplemente 'E' (usa registro_defecto)
    a un número MIDI entero, según el sistema de 3 registros de la quena.
    """
    texto = nombre_nota.strip()
    m = re.match(r"^([A-Ga-g][#b]?)([1-3]?)$", texto)
    if not m:
        raise ValueError(
            f"Nota inválida: '{nombre_nota}'. Usá notas C-D-E-F-G-A-B "
            f"(con # o b) seguidas del registro 1, 2 o 3 (ej. 'E2')."
        )
    nombre = m.group(1)[0].upper() + m.group(1)[1:]
    registro_str = m.group(2)
    if nombre not in NOTA_A_SEMITONO:
        raise ValueError(f"Nota no reconocida: '{nombre_nota}'")
    registro = int(registro_str) if registro_str else registro_defecto
    if not (REGISTRO_MIN <= registro <= REGISTRO_MAX):
        raise ValueError(
            f"Registro fuera de rango en '{nombre_nota}': la quena trabaja "
            f"solo con registros 1 (grave), 2 (medio) y 3 (agudo)."
        )
    octava_midi = OCTAVA_MIDI_BASE + (registro - 1)
    pc = NOTA_A_SEMITONO[nombre]
    return (octava_midi + 1) * 12 + pc


def midi_a_nota(midi: int, usar_sostenidos: bool = True) -> str:
    """
    Convierte un número MIDI a notación de registro de quena, ej. 64 -> 'E2'.
    Si la nota cae fuera de los registros 1-3, igual se informa el registro
    resultante (útil para detectar notas fuera de rango antes de ajustarlas).
    """
    pc = midi % 12
    octava_midi = midi // 12 - 1
    registro = octava_midi - OCTAVA_MIDI_BASE + 1
    tabla = SEMITONO_A_NOTA_SOSTENIDOS if usar_sostenidos else SEMITONO_A_NOTA_BEMOLES
    return f"{tabla[pc]}{registro}"


def midi_a_frecuencia(midi: int) -> float:
    """Convierte MIDI a frecuencia en Hz (A4 = 69 = 440 Hz)."""
    return 440.0 * (2 ** ((midi - 69) / 12))


def ajustar_al_rango_quena(midi: int) -> int:
    """
    Si la nota calculada quedó por debajo del registro 1 o por encima del
    registro 3, la transporta ±12 semitonos (una octava) las veces que
    hagan falta para que sea ejecutable en el instrumento, conservando
    su clase de altura (pitch class).
    """
    minimo = (OCTAVA_MIDI_BASE + 1) * 12
    maximo = (OCTAVA_MIDI_BASE + (REGISTRO_MAX - 1) + 2) * 12 - 1
    while midi < minimo:
        midi += 12
    while midi > maximo:
        midi -= 12
    return midi


def parsear_notas(texto: str, registro_defecto: int = 2) -> list:
    """
    Convierte 'E2 G2 A2 B2' (o separadas por comas) en una lista de MIDI.
    """
    tokens = [t for t in re.split(r"[,\s]+", texto.strip()) if t]
    return [nota_a_midi(t, registro_defecto) for t in tokens]


# ---------------------------------------------------------------------------
# 3. ESCALAS DIATÓNICAS
# ---------------------------------------------------------------------------

def generar_escala_diatonica(tonica: str, modo: str = "mayor",
                              octava_min: int = 1, octava_max: int = 8) -> list:
    """
    Lista ordenada de notas MIDI de la escala diatónica de 'tonica' en el
    'modo' dado, cubriendo un rango amplio de octavas MIDI para poder
    calcular intervalos hacia abajo sin quedarse corto (luego se recorta
    al rango real de la quena con ajustar_al_rango_quena).
    """
    if tonica not in NOTA_A_SEMITONO:
        raise ValueError(f"Tonalidad no reconocida: '{tonica}'")
    tonica_pc = NOTA_A_SEMITONO[tonica]
    intervalos = INTERVALOS_ESCALA[modo]
    escala = []
    for octava in range(octava_min, octava_max + 1):
        for intervalo in intervalos:
            pc = (tonica_pc + intervalo) % 12
            midi = (octava + 1) * 12 + pc
            escala.append(midi)
    return sorted(escala)


def _indice_mas_cercano(escala_midi: list, nota_midi: int) -> int:
    return min(range(len(escala_midi)), key=lambda i: abs(escala_midi[i] - nota_midi))


# ---------------------------------------------------------------------------
# 4. REGLAS DE ARMONIZACIÓN
# ---------------------------------------------------------------------------

def tercera_diatonica_abajo(nota_midi: int, escala_midi: list) -> int:
    """Regla 1: 2da voz = 3ra diatónica por debajo (2 grados en la escala)."""
    idx = _indice_mas_cercano(escala_midi, nota_midi)
    idx_destino = max(idx - 2, 0)
    return escala_midi[idx_destino]


def cuarta_justa_abajo(nota_midi: int) -> int:
    """Regla 2 (Cierre): última nota del fragmento -> 4ta justa (5 semitonos) abajo."""
    return nota_midi - 5


# ---------------------------------------------------------------------------
# 5. ACORDES Y FILTRO DE DISONANCIA
# ---------------------------------------------------------------------------

def parsear_acorde(cifrado: str):
    """'Am7', 'G', 'C#dim' -> (raiz_pc, {pitch_classes_del_acorde}). None si vacío/no válido."""
    if not cifrado or not cifrado.strip():
        return None
    m = re.match(r"^([A-G][#b]?)(maj7|m7|dim|aug|maj|m|7)?$", cifrado.strip())
    if not m:
        return None
    raiz, calidad = m.group(1), (m.group(2) or "")
    if raiz not in NOTA_A_SEMITONO:
        return None
    raiz_pc = NOTA_A_SEMITONO[raiz]
    intervalos = INTERVALOS_ACORDE.get(calidad, INTERVALOS_ACORDE[""])
    tonos_pc = {(raiz_pc + i) % 12 for i in intervalos}
    return raiz_pc, tonos_pc


def es_disonancia_extrema(nota_midi: int, tonos_pc: set) -> bool:
    """Regla 3: 2da menor o tritono contra alguna nota del acorde = disonancia extrema."""
    pc = nota_midi % 12
    if pc in tonos_pc:
        return False
    for tono in tonos_pc:
        intervalo = min((pc - tono) % 12, (tono - pc) % 12)
        if intervalo in INTERVALOS_DISONANTES:
            return True
    return False


def ajustar_a_consonancia(nota_midi: int, tonos_pc: set) -> int:
    """Desplaza nota_midi a la nota del acorde más cercana en semitonos."""
    mejor = min(tonos_pc, key=lambda t: min((nota_midi % 12 - t) % 12,
                                             (t - nota_midi % 12) % 12))
    diferencia = ((mejor - nota_midi % 12 + 6) % 12) - 6
    return nota_midi + diferencia


# ---------------------------------------------------------------------------
# 6. FUNCIÓN PRINCIPAL: armonizar un fragmento/bloque completo
# ---------------------------------------------------------------------------

def armonizar_fragmento(texto_notas: str, tonalidad: str, modo: str = "mayor",
                         cifrado_acorde: str = "", registro_defecto: int = 2) -> dict:
    """
    Procesa un fragmento de melodía y devuelve voz1/voz2 (MIDI y nombres
    en notación de registro de quena) más las posiciones donde se corrigió
    disonancia y las posiciones que debieron transportarse de registro.
    """
    voz1_midi = parsear_notas(texto_notas, registro_defecto)
    if not voz1_midi:
        return {"voz1_midi": [], "voz1_nombres": [], "voz2_midi": [],
                "voz2_nombres": [], "ajustes_realizados": [], "transportes": []}

    escala = generar_escala_diatonica(tonalidad, modo)
    acorde = parsear_acorde(cifrado_acorde)

    voz2_midi = []
    ajustes = []
    transportes = []
    ultima_idx = len(voz1_midi) - 1

    for i, nota in enumerate(voz1_midi):
        if i == ultima_idx:
            armonizada = cuarta_justa_abajo(nota)
        else:
            armonizada = tercera_diatonica_abajo(nota, escala)

        if acorde is not None:
            _, tonos_pc = acorde
            if es_disonancia_extrema(armonizada, tonos_pc):
                armonizada = ajustar_a_consonancia(armonizada, tonos_pc)
                ajustes.append(i)

        antes_de_ajustar = armonizada
        armonizada = ajustar_al_rango_quena(armonizada)
        if armonizada != antes_de_ajustar:
            transportes.append(i)

        voz2_midi.append(armonizada)

    return {
        "voz1_midi": voz1_midi,
        "voz1_nombres": [midi_a_nota(n) for n in voz1_midi],
        "voz2_midi": voz2_midi,
        "voz2_nombres": [midi_a_nota(n) for n in voz2_midi],
        "ajustes_realizados": ajustes,
        "transportes": transportes,
    }