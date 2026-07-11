"""
music_theory.py
----------------
Motor de lógica musical en Python puro para la armonización de
melodías de Quena/Siku (música andina).

Convenciones:
- Las notas se nombran con solfeo latino: Do, Re, Mi, Fa, Sol, La, Si
  (con alteraciones '#' o 'b': Do#, Reb, etc.)
- Internamente todo se representa como número MIDI (entero), donde
  Do4 (central) = 60, siguiendo el estándar MIDI (C-1 = 0).
- Los cifrados de acorde usan notación anglosajona (C, Dm, G7, etc.),
  que es la convención habitual en cancioneros, incluso en contextos
  hispanohablantes.
"""

import re

# ---------------------------------------------------------------------------
# 1. ESTRUCTURAS DE DATOS BASE: notas <-> semitonos
# ---------------------------------------------------------------------------

# Clase de altura (pitch class, 0-11) para solfeo latino
NOTA_A_SEMITONO = {
    "Do": 0, "Do#": 1, "Reb": 1,
    "Re": 2, "Re#": 3, "Mib": 3,
    "Mi": 4,
    "Fa": 5, "Fa#": 6, "Solb": 6,
    "Sol": 7, "Sol#": 8, "Lab": 8,
    "La": 9, "La#": 10, "Sib": 10,
    "Si": 11,
}

# Listas para reconvertir semitono -> nombre (con sostenidos o bemoles)
SEMITONO_A_NOTA_SOSTENIDOS = ["Do", "Do#", "Re", "Re#", "Mi", "Fa",
                              "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
SEMITONO_A_NOTA_BEMOLES = ["Do", "Reb", "Re", "Mib", "Mi", "Fa",
                           "Solb", "Sol", "Lab", "La", "Sib", "Si"]

# Clase de altura para cifrado armónico anglosajón (acordes)
LETRA_A_SEMITONO = {
    "C": 0, "C#": 1, "Db": 1,
    "D": 2, "D#": 3, "Eb": 3,
    "E": 4,
    "F": 5, "F#": 6, "Gb": 6,
    "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10,
    "B": 11,
}

# Intervalos (en semitonos desde la tónica) que arman cada escala/modo
INTERVALOS_ESCALA = {
    "mayor": [0, 2, 4, 5, 7, 9, 11],
    "menor": [0, 2, 3, 5, 7, 8, 10],   # menor natural
}

# Intervalos (semitonos desde la fundamental) para cada tipo de acorde
INTERVALOS_ACORDE = {
    "":     [0, 4, 7],      # mayor implícito (ej. "C")
    "maj":  [0, 4, 7],
    "maj7": [0, 4, 7, 11],
    "m":    [0, 3, 7],
    "m7":   [0, 3, 7, 10],
    "7":    [0, 4, 7, 10],
    "dim":  [0, 3, 6],
    "aug":  [0, 4, 8],
}

# Intervalos circulares (mod 12) considerados disonancia extrema
# frente a cualquier nota del acorde: segunda menor y tritono.
INTERVALOS_DISONANTES = {1, 6, 11}


# ---------------------------------------------------------------------------
# 2. CONVERSIONES nota <-> midi <-> frecuencia
# ---------------------------------------------------------------------------

def nota_a_midi(nombre_nota: str, octava_defecto: int = 4) -> int:
    """
    Convierte 'Mi', 'Mi4', 'Sol#3', etc. a un número MIDI entero.
    Si no se especifica octava, usa octava_defecto (4 = octava central).
    """
    m = re.match(r"^([A-Za-z#b]+)(\d*)$", nombre_nota.strip())
    if not m:
        raise ValueError(f"Nota inválida: '{nombre_nota}'")
    nombre, octava_str = m.group(1).capitalize(), m.group(2)
    if nombre not in NOTA_A_SEMITONO:
        raise ValueError(f"Nota no reconocida: '{nombre_nota}'")
    octava = int(octava_str) if octava_str else octava_defecto
    pc = NOTA_A_SEMITONO[nombre]
    return (octava + 1) * 12 + pc


def midi_a_nota(midi: int, usar_sostenidos: bool = True) -> str:
    """Convierte un número MIDI a nombre de nota + octava, ej. 64 -> 'Mi4'."""
    pc = midi % 12
    octava = midi // 12 - 1
    tabla = SEMITONO_A_NOTA_SOSTENIDOS if usar_sostenidos else SEMITONO_A_NOTA_BEMOLES
    return f"{tabla[pc]}{octava}"


def midi_a_frecuencia(midi: int) -> float:
    """Convierte MIDI a frecuencia en Hz (A4 = 69 = 440 Hz)."""
    return 440.0 * (2 ** ((midi - 69) / 12))


def parsear_notas(texto: str, octava_defecto: int = 4) -> list:
    """
    Convierte una cadena tipo 'Mi Sol La Si' o 'Mi4, Sol4 La4' en una
    lista de números MIDI. Acepta espacios y/o comas como separadores.
    """
    tokens = [t for t in re.split(r"[,\s]+", texto.strip()) if t]
    return [nota_a_midi(t, octava_defecto) for t in tokens]


# ---------------------------------------------------------------------------
# 3. ESCALAS DIATÓNICAS
# ---------------------------------------------------------------------------

def generar_escala_diatonica(tonica: str, modo: str = "mayor",
                              octava_min: int = 1, octava_max: int = 7) -> list:
    """
    Genera la lista ordenada (ascendente) de notas MIDI que pertenecen
    a la escala diatónica de 'tonica' en el 'modo' dado, cubriendo
    varias octavas para poder desplazarse hacia abajo sin salirse de rango.
    """
    if tonica not in NOTA_A_SEMITONO:
        raise ValueError(f"Tonalidad no reconocida: '{tonica}'")
    tonica_pc = NOTA_A_SEMITONO[tonica]
    intervalos = INTERVALOS_ESCALA[modo]
    escala = []
    for octava in range(octava_min, octava_max + 1):
        for intervalo in intervalos:
            pc = (tonica_pc + intervalo) % 12
            # ajustar a la octava correcta considerando que pc pudo "envolver"
            midi = (octava + 1) * 12 + pc
            escala.append(midi)
    return sorted(escala)


def _indice_mas_cercano(escala_midi: list, nota_midi: int) -> int:
    """Índice del elemento de escala_midi más cercano a nota_midi."""
    return min(range(len(escala_midi)), key=lambda i: abs(escala_midi[i] - nota_midi))


# ---------------------------------------------------------------------------
# 4. REGLAS DE ARMONIZACIÓN
# ---------------------------------------------------------------------------

def tercera_diatonica_abajo(nota_midi: int, escala_midi: list) -> int:
    """
    Regla 1: calcula la 2da voz como una 3ra diatónica por debajo
    de la nota de la melodía, usando la escala de la tonalidad.
    (2 grados hacia abajo dentro de la escala diatónica).
    """
    idx = _indice_mas_cercano(escala_midi, nota_midi)
    idx_destino = max(idx - 2, 0)
    return escala_midi[idx_destino]


def cuarta_justa_abajo(nota_midi: int) -> int:
    """
    Regla 2 (Regla del Cierre): la última nota del fragmento se
    armoniza con una 4ta JUSTA (interválicamente exacta: 5 semitonos)
    por debajo, en vez de una 3ra.
    """
    return nota_midi - 5


# ---------------------------------------------------------------------------
# 5. ACORDES Y FILTRO DE DISONANCIA
# ---------------------------------------------------------------------------

def parsear_acorde(cifrado: str):
    """
    Convierte un cifrado tipo 'Am7', 'G', 'C#dim' en
    (pitch_class_fundamental, lista_de_pitch_classes_del_acorde).
    Devuelve None si el cifrado está vacío o no es reconocible.
    """
    if not cifrado or not cifrado.strip():
        return None
    m = re.match(r"^([A-G][#b]?)(maj7|m7|dim|aug|maj|m|7)?$", cifrado.strip())
    if not m:
        return None
    raiz, calidad = m.group(1), (m.group(2) or "")
    if raiz not in LETRA_A_SEMITONO:
        return None
    raiz_pc = LETRA_A_SEMITONO[raiz]
    intervalos = INTERVALOS_ACORDE.get(calidad, INTERVALOS_ACORDE[""])
    tonos_pc = {(raiz_pc + i) % 12 for i in intervalos}
    return raiz_pc, tonos_pc


def es_disonancia_extrema(nota_midi: int, tonos_pc: set) -> bool:
    """
    Regla 3: determina si nota_midi choca (2da menor o tritono) con
    ALGUNA nota del acorde. Si la nota ya pertenece al acorde, es consonante.
    """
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
    diferencia = ((mejor - nota_midi % 12 + 6) % 12) - 6  # distancia con signo, rango [-6,5]
    return nota_midi + diferencia


# ---------------------------------------------------------------------------
# 6. FUNCIÓN PRINCIPAL: armonizar un fragmento/bloque completo
# ---------------------------------------------------------------------------

def armonizar_fragmento(texto_notas: str, tonalidad: str, modo: str = "mayor",
                         cifrado_acorde: str = "") -> dict:
    """
    Procesa un fragmento de melodía y devuelve:
      {
        'voz1_midi': [...], 'voz1_nombres': [...],
        'voz2_midi': [...], 'voz2_nombres': [...],
        'ajustes_realizados': [índices de nota donde se corrigió disonancia]
      }
    """
    voz1_midi = parsear_notas(texto_notas)
    if not voz1_midi:
        return {"voz1_midi": [], "voz1_nombres": [], "voz2_midi": [],
                "voz2_nombres": [], "ajustes_realizados": []}

    escala = generar_escala_diatonica(tonalidad, modo)
    acorde = parsear_acorde(cifrado_acorde)

    voz2_midi = []
    ajustes = []
    ultima_idx = len(voz1_midi) - 1

    for i, nota in enumerate(voz1_midi):
        if i == ultima_idx:
            armonizada = cuarta_justa_abajo(nota)          # Regla del Cierre
        else:
            armonizada = tercera_diatonica_abajo(nota, escala)  # Regla 3ra descendente

        if acorde is not None:
            _, tonos_pc = acorde
            if es_disonancia_extrema(armonizada, tonos_pc):
                armonizada = ajustar_a_consonancia(armonizada, tonos_pc)
                ajustes.append(i)

        voz2_midi.append(armonizada)

    return {
        "voz1_midi": voz1_midi,
        "voz1_nombres": [midi_a_nota(n) for n in voz1_midi],
        "voz2_midi": voz2_midi,
        "voz2_nombres": [midi_a_nota(n) for n in voz2_midi],
        "ajustes_realizados": ajustes,
    }