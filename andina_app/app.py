"""
app.py
------
Prototipo: Armonizador de música andina (Quena / Siku) por bloques/estrofas.

- Python (music_theory.py) calcula la 2da voz según:
    1) 3ra diatónica descendente (regla general)
    2) 4ta justa descendente (regla del cierre, última nota del fragmento)
    3) filtro opcional de disonancia frente a un cifrado de acorde
- Streamlit arma la interfaz por bloques y permite editar manualmente
  la voz calculada.
- Un componente HTML/JS (Web Audio API) reproduce ambas voces con
  botones de Play/Pause y Mute independiente por voz.
"""

import streamlit as st
import streamlit.components.v1 as components
import os
import sys
# Agrega la carpeta actual al buscador de módulos de Python
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from music_theory import armonizar_fragmento, parsear_notas, midi_a_frecuencia


from armonizacion.components.audio_component import generar_reproductor_html

st.set_page_config(page_title="Armonizador Andino · Quena & Siku", page_icon="🎼", layout="wide")

TONALIDADES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
MODOS = ["mayor", "menor"]

# ---------------------------------------------------------------------------
# ESTADO DE SESIÓN: lista de bloques/estrofas
# ---------------------------------------------------------------------------
if "bloques" not in st.session_state:
    st.session_state.bloques = [
        {"id": 0, "notas": "Mi Sol La Si La Sol Mi", "tonalidad": "Do",
         "modo": "mayor", "acorde": ""}
    ]
if "siguiente_id" not in st.session_state:
    st.session_state.siguiente_id = 1


def agregar_bloque():
    st.session_state.bloques.append({
        "id": st.session_state.siguiente_id,
        "notas": "", "tonalidad": "Do", "modo": "mayor", "acorde": "",
    })
    st.session_state.siguiente_id += 1


def eliminar_bloque(bloque_id):
    st.session_state.bloques = [b for b in st.session_state.bloques if b["id"] != bloque_id]


# ---------------------------------------------------------------------------
# ENCABEZADO
# ---------------------------------------------------------------------------
st.title("🎼 Armonizador de Música Andina — Quena & Siku")
st.caption(
    "Prototipo: cada bloque representa una estrofa/fragmento. Python calcula la "
    "2ª voz (3ª diatónica descendente, con 4ª justa en el cierre); el reproductor "
    "HTML/JS permite mutear cada voz en tiempo real para detectar disonancias de oído."
)

col_a, col_b = st.columns([1, 5])
with col_a:
    st.button("➕ Agregar bloque", on_click=agregar_bloque, use_container_width=True)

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
                placeholder="Ej: Mi Sol La Si La Sol Mi",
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
                    # valor inicial editable de la voz 2 (nombres separados por espacio)
                    st.session_state[f"voz2_texto_{bid}"] = " ".join(resultado["voz2_nombres"])
                except ValueError as e:
                    st.error(f"Error al procesar las notas: {e}")

        resultado = st.session_state.get(f"resultado_{bid}")
        if resultado and resultado["voz1_midi"]:
            st.markdown("**Voz 1 (melodía):** " + " · ".join(resultado["voz1_nombres"]))

            if resultado["ajustes_realizados"]:
                posiciones = ", ".join(str(i + 1) for i in resultado["ajustes_realizados"])
                st.info(f"⚠️ Se ajustaron notas disonantes frente al acorde en la(s) posición(es): {posiciones}")

            st.markdown("**Voz 2 (armonía calculada) — editable manualmente:**")
            voz2_texto = st.text_input(
                "Ajustá acá cualquier nota si suena disonante",
                value=st.session_state.get(f"voz2_texto_{bid}", " ".join(resultado["voz2_nombres"])),
                key=f"voz2_input_{bid}",
                label_visibility="collapsed",
            )
            st.session_state[f"voz2_texto_{bid}"] = voz2_texto

            # --- construir frecuencias finales para el reproductor ---
            try:
                voz1_midi = resultado["voz1_midi"]
                voz2_midi_editado = parsear_notas(voz2_texto)

                # si el usuario editó y cambió la cantidad de notas, igualamos
                # longitudes tomando el mínimo para no romper el reproductor
                n = min(len(voz1_midi), len(voz2_midi_editado))
                freqs_v1 = [midi_a_frecuencia(m) for m in voz1_midi[:n]]
                freqs_v2 = [midi_a_frecuencia(m) for m in voz2_midi_editado[:n]]

                st.markdown("**🎧 Consola de audio interactiva**")
                html_reproductor = generar_reproductor_html(freqs_v1, freqs_v2, duracion_nota=0.55)
                components.html(html_reproductor, height=110)
            except ValueError as e:
                st.error(f"La voz 2 editada contiene una nota inválida: {e}")

st.divider()
st.caption(
    "Prototipo interno — el sintetizador usa osciladores básicos (Web Audio API) "
    "solo para referencia auditiva de las voces, no reemplaza el timbre real de quena/siku."
)