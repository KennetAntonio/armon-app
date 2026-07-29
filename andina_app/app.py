"""
app.py
------
Prototipo: Armonizador de música andina (Quena / Siku) por bloques/estrofas.

v2:
- Notación C-D-E-F-G-A-B con el sistema de 3 registros de la quena
  (1 grave, 2 medio, 3 agudo) en vez de octavas de teclado.
- Identidad visual propia (paleta "quebrada andina" + tipografía Fraunces/
  Space Grotesk/IBM Plex Mono) en vez del theme default de Streamlit.
- Reproductor con síntesis de flauta/charango/piano y secuenciador visual
  coloreado por registro.
"""

import streamlit as st
import streamlit.components.v1 as components

from music_theory import armonizar_fragmento, parsear_notas, midi_a_frecuencia
from armonizacion.components.audio_component import generar_reproductor_html

# from components.audio_component import generar_reproductor_html

st.set_page_config(page_title="Armonizador Andino · Quena & Siku", page_icon="🎼", layout="wide")

# ---------------------------------------------------------------------------
# IDENTIDAD VISUAL — paleta "quebrada andina al atardecer"
# ---------------------------------------------------------------------------
BG_NIGHT = "#1E1B2E"
BG_CARD = "#262340"
BORDE = "#3d3860"
TXT_CREAM = "#F3EFE6"
TXT_MUTED = "#B9B2C9"
ORO = "#E3A83B"        # registro 2 / acento principal
TURQUESA = "#3FB6AE"   # registro 1
CORAL = "#D1666B"      # registro 3

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Space+Grotesk:wght@400;500;700&family=IBM+Plex+Mono:wght@500&display=swap');

.stApp {{
    background: radial-gradient(ellipse at top left, #262045 0%, {BG_NIGHT} 55%);
    color: {TXT_CREAM};
}}
h1, h2, h3 {{
    font-family: 'Fraunces', serif !important;
    color: {TXT_CREAM} !important;
    letter-spacing: 0.2px;
}}
p, span, label, div {{
    font-family: 'Space Grotesk', sans-serif;
}}
[data-testid="stExpander"] {{
    background: {BG_CARD};
    border: 1px solid {BORDE};
    border-radius: 14px;
}}
[data-testid="stExpander"] summary {{
    font-family: 'Fraunces', serif;
    font-size: 17px;
}}
.stTextInput input, .stSelectbox div[data-baseweb="select"] > div {{
    background-color: {BG_NIGHT} !important;
    color: {TXT_CREAM} !important;
    border: 1px solid {BORDE} !important;
    border-radius: 8px !important;
}}
.stButton button {{
    border-radius: 8px !important;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
}}
.stButton button[kind="primary"], div[data-testid="baseButton-secondary"] {{
    border: 1px solid {ORO};
}}
.nota-mono {{ font-family: 'IBM Plex Mono', monospace; }}
.siku-divider {{
    display:flex; align-items:flex-end; gap:5px; height:34px; margin: 4px 0 18px 0;
}}
.siku-bar {{ width:7px; border-radius:3px 3px 0 0; background:linear-gradient(180deg,{ORO},{CORAL}); }}
.registro-chip {{
    display:inline-flex; align-items:center; gap:6px; padding:4px 12px; border-radius:20px;
    font-size:12.5px; font-weight:600; margin-right:8px; font-family:'Space Grotesk',sans-serif;
}}
</style>
""", unsafe_allow_html=True)

TONALIDADES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MODOS = ["mayor", "menor"]

# ---------------------------------------------------------------------------
# ESTADO DE SESIÓN
# ---------------------------------------------------------------------------
if "bloques" not in st.session_state:
    st.session_state.bloques = [
        {"id": 0, "notas": "E2 G2 A2 B2 A2 G2 E2", "tonalidad": "C",
         "modo": "mayor", "acorde": ""}
    ]
if "siguiente_id" not in st.session_state:
    st.session_state.siguiente_id = 1


def agregar_bloque():
    st.session_state.bloques.append({
        "id": st.session_state.siguiente_id,
        "notas": "", "tonalidad": "C", "modo": "mayor", "acorde": "",
    })
    st.session_state.siguiente_id += 1


def eliminar_bloque(bloque_id):
    st.session_state.bloques = [b for b in st.session_state.bloques if b["id"] != bloque_id]


# ---------------------------------------------------------------------------
# ENCABEZADO
# ---------------------------------------------------------------------------
st.title("🎼 Armonizador de Música Andina")
st.markdown('<div class="siku-divider">' + "".join(
    f'<div class="siku-bar" style="height:{h}px;"></div>'
    for h in [12, 20, 28, 34, 28, 20, 12, 20, 28, 34, 28, 20, 12]
) + '</div>', unsafe_allow_html=True)

st.caption(
    "Cada bloque es una estrofa/fragmento independiente. Python calcula la 2ª voz "
    "(3ª diatónica descendente, con 4ª justa en el cierre); el reproductor deja "
    "mutear cada voz en tiempo real para detectar disonancias de oído."
)

with st.container():
    st.markdown(
        f'<span class="registro-chip" style="background:{TURQUESA}22; color:{TURQUESA};">● Registro 1 · grave</span>'
        f'<span class="registro-chip" style="background:{ORO}22; color:{ORO};">● Registro 2 · medio</span>'
        f'<span class="registro-chip" style="background:{CORAL}22; color:{CORAL};">● Registro 3 · agudo</span>'
        f'<span style="color:{TXT_MUTED}; font-size:13px;"> — la quena trabaja en estos 3 registros: '
        f'escribí las notas como <span class="nota-mono">E1</span>, '
        f'<span class="nota-mono">E2</span> o <span class="nota-mono">E3</span>. '
        f'Si no ponés número, se asume registro 2 (medio).</span>',
        unsafe_allow_html=True,
    )

st.write("")
st.button("➕ Agregar bloque", on_click=agregar_bloque)
st.divider()

# ---------------------------------------------------------------------------
# RENDER DE CADA BLOQUE
# ---------------------------------------------------------------------------
for idx, bloque in enumerate(st.session_state.bloques):
    bid = bloque["id"]
    with st.expander(f"🧩 Bloque {idx + 1}", expanded=True):

        c1, c2, c3, c4 = st.columns([3, 1.2, 1, 1.6])
        with c1:
            bloque["notas"] = st.text_input(
                "Notas de la melodía (1ra voz)",
                value=bloque["notas"], key=f"notas_{bid}",
                placeholder="Ej: E2 G2 A2 B2 A2 G2 E2",
            )
        with c2:
            bloque["tonalidad"] = st.selectbox(
                "Tonalidad", TONALIDADES,
                index=TONALIDADES.index(bloque["tonalidad"]), key=f"tono_{bid}",
            )
        with c3:
            bloque["modo"] = st.selectbox(
                "Modo", MODOS, index=MODOS.index(bloque["modo"]), key=f"modo_{bid}",
            )
        with c4:
            bloque["acorde"] = st.text_input(
                "Cifrado (opcional)", value=bloque["acorde"], key=f"acorde_{bid}",
                placeholder="Ej: Am7, G, C",
            )

        col_calc, col_del = st.columns([1, 1])
        with col_calc:
            calcular = st.button("🎹 Calcular armonización", key=f"calc_{bid}")
        with col_del:
            st.button("🗑️ Eliminar bloque", key=f"del_{bid}",
                      on_click=eliminar_bloque, args=(bid,))

        if calcular:
            if not bloque["notas"].strip():
                st.warning("Ingresá al menos una nota en la melodía.")
            else:
                try:
                    resultado = armonizar_fragmento(
                        bloque["notas"], bloque["tonalidad"], bloque["modo"], bloque["acorde"]
                    )
                    st.session_state[f"resultado_{bid}"] = resultado
                    st.session_state[f"voz2_texto_{bid}"] = " ".join(resultado["voz2_nombres"])
                except ValueError as e:
                    st.error(f"Error al procesar las notas: {e}")

        resultado = st.session_state.get(f"resultado_{bid}")
        if resultado and resultado["voz1_midi"]:
            st.markdown(
                f'<span class="nota-mono">Voz 1 (melodía): '
                + " · ".join(resultado["voz1_nombres"]) + "</span>",
                unsafe_allow_html=True,
            )

            avisos = []
            if resultado["ajustes_realizados"]:
                pos = ", ".join(str(i + 1) for i in resultado["ajustes_realizados"])
                avisos.append(f"se ajustaron notas disonantes frente al acorde en la(s) posición(es) {pos}")
            if resultado["transportes"]:
                pos = ", ".join(str(i + 1) for i in resultado["transportes"])
                avisos.append(f"se transportó una octava para mantenerla en registro 1-3 en la(s) posición(es) {pos}")
            if avisos:
                st.info("⚠️ " + "; ".join(avisos) + ".")

            st.markdown("**Voz 2 (armonía calculada) — editable manualmente:**")
            voz2_texto = st.text_input(
                "Ajustá acá cualquier nota si suena disonante",
                value=st.session_state.get(f"voz2_texto_{bid}", " ".join(resultado["voz2_nombres"])),
                key=f"voz2_input_{bid}",
                label_visibility="collapsed",
            )
            st.session_state[f"voz2_texto_{bid}"] = voz2_texto

            try:
                voz1_midi = resultado["voz1_midi"]
                voz2_midi_editado = parsear_notas(voz2_texto)

                n = min(len(voz1_midi), len(voz2_midi_editado))
                from music_theory import midi_a_nota
                nombres_v1 = [midi_a_nota(m) for m in voz1_midi[:n]]
                nombres_v2 = [midi_a_nota(m) for m in voz2_midi_editado[:n]]
                freqs_v1 = [midi_a_frecuencia(m) for m in voz1_midi[:n]]
                freqs_v2 = [midi_a_frecuencia(m) for m in voz2_midi_editado[:n]]

                st.markdown("**🎧 Consola de audio interactiva**")
                html_reproductor = generar_reproductor_html(
                    nombres_v1, freqs_v1, nombres_v2, freqs_v2, duracion_nota=0.55
                )
                components.html(html_reproductor, height=230)
            except ValueError as e:
                st.error(f"La voz 2 editada contiene una nota inválida: {e}")

st.divider()
st.caption(
    "Prototipo interno — la síntesis (Web Audio API) es una aproximación referencial "
    "de timbre, no reemplaza la grabación real de quena/siku/charango."
)