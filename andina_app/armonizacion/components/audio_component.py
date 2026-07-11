"""
audio_component.py
-------------------
Genera el fragmento HTML/JavaScript que se inserta en Streamlit vía
st.components.v1.html(...) para reproducir, en tiempo real, la 1ra voz
(melodía) y la 2da voz (armonía calculada) con controles de Play/Pause
y Mute/Solo independientes por voz, usando la Web Audio API con un
sintetizador básico (osciladores).

Cada llamada a components.html() se renderiza en su propio <iframe>
aislado, así que no hay colisión de IDs entre distintos bloques/estrofas.
"""

import json


def generar_reproductor_html(frecuencias_voz1: list, frecuencias_voz2: list,
                              duracion_nota: float = 0.55, timbre: str = "triangle") -> str:
    """
    frecuencias_voz1 / frecuencias_voz2: listas de floats (Hz), del mismo
    largo (la voz2 ya viene alineada nota-a-nota con la voz1).
    duracion_nota: duración en segundos de cada nota (todas iguales, prototipo).
    timbre: forma de onda del oscilador ('sine', 'triangle', 'square', 'sawtooth').
    """
    voz1_json = json.dumps(frecuencias_voz1)
    voz2_json = json.dumps(frecuencias_voz2)

    html = f"""
<div style="font-family: sans-serif; padding: 10px; border: 1px solid #d8cbb8;
            border-radius: 10px; background: #faf6ee;">
  <div style="display:flex; gap:10px; align-items:center; flex-wrap: wrap;">
    <button id="btnPlay" style="padding:8px 16px; border-radius:6px; border:none;
            background:#8a5a2b; color:white; cursor:pointer; font-weight:600;">
      ▶ Play
    </button>
    <button id="btnMuteV1" style="padding:8px 16px; border-radius:6px; border:1px solid #8a5a2b;
            background:#ffffff; color:#8a5a2b; cursor:pointer;">
      🔊 Voz 1 (Melodía)
    </button>
    <button id="btnMuteV2" style="padding:8px 16px; border-radius:6px; border:1px solid #8a5a2b;
            background:#ffffff; color:#8a5a2b; cursor:pointer;">
      🔊 Voz 2 (Armonía)
    </button>
    <span id="estado" style="margin-left:auto; font-size:13px; color:#665;"> detenido </span>
  </div>
</div>

<script>
(function() {{
    const frecuenciasV1 = {voz1_json};
    const frecuenciasV2 = {voz2_json};
    const duracionNota = {duracion_nota};
    const timbre = "{timbre}";

    let audioCtx = null;
    let osciladoresActivos = [];
    let gainV1 = null;
    let gainV2 = null;
    let reproduciendo = false;
    let mutedV1 = false;
    let mutedV2 = false;

    const btnPlay = document.getElementById("btnPlay");
    const btnMuteV1 = document.getElementById("btnMuteV1");
    const btnMuteV2 = document.getElementById("btnMuteV2");
    const estado = document.getElementById("estado");

    function crearContextoSiHaceFalta() {{
        if (!audioCtx) {{
            audioCtx = new (window.AudioContext || window.webkitAudioContext)();
            gainV1 = audioCtx.createGain();
            gainV2 = audioCtx.createGain();
            gainV1.gain.value = mutedV1 ? 0 : 1;
            gainV2.gain.value = mutedV2 ? 0 : 1;
            gainV1.connect(audioCtx.destination);
            gainV2.connect(audioCtx.destination);
        }}
    }}

    function detenerTodo() {{
        osciladoresActivos.forEach(o => {{
            try {{ o.stop(); }} catch (e) {{}}
        }});
        osciladoresActivos = [];
        reproduciendo = false;
        btnPlay.textContent = "▶ Play";
        estado.textContent = " detenido ";
    }}

    function programarVoz(frecuencias, gainNode) {{
        const ahora = audioCtx.currentTime + 0.05;
        frecuencias.forEach((freq, i) => {{
            const osc = audioCtx.createOscillator();
            osc.type = timbre;
            osc.frequency.value = freq;
            const inicio = ahora + i * duracionNota;
            const fin = inicio + duracionNota * 0.92; // pequeño gap entre notas
            osc.connect(gainNode);
            osc.start(inicio);
            osc.stop(fin);
            osciladoresActivos.push(osc);
        }});
        const duracionTotal = frecuencias.length * duracionNota;
        return duracionTotal;
    }}

    function reproducir() {{
        crearContextoSiHaceFalta();
        if (reproduciendo) {{
            detenerTodo();
            return;
        }}
        detenerTodo();
        reproduciendo = true;
        btnPlay.textContent = "⏸ Pause";
        estado.textContent = " reproduciendo... ";

        const dur1 = programarVoz(frecuenciasV1, gainV1);
        const dur2 = programarVoz(frecuenciasV2, gainV2);
        const total = Math.max(dur1, dur2);

        setTimeout(() => {{
            if (reproduciendo) {{
                reproduciendo = false;
                btnPlay.textContent = "▶ Play";
                estado.textContent = " finalizado ";
            }}
        }}, (total + 0.3) * 1000);
    }}

    function toggleMuteV1() {{
        mutedV1 = !mutedV1;
        if (gainV1) gainV1.gain.value = mutedV1 ? 0 : 1;
        btnMuteV1.textContent = (mutedV1 ? "🔇" : "🔊") + " Voz 1 (Melodía)";
        btnMuteV1.style.opacity = mutedV1 ? "0.55" : "1";
    }}

    function toggleMuteV2() {{
        mutedV2 = !mutedV2;
        if (gainV2) gainV2.gain.value = mutedV2 ? 0 : 1;
        btnMuteV2.textContent = (mutedV2 ? "🔇" : "🔊") + " Voz 2 (Armonía)";
        btnMuteV2.style.opacity = mutedV2 ? "0.55" : "1";
    }}

    btnPlay.addEventListener("click", reproducir);
    btnMuteV1.addEventListener("click", toggleMuteV1);
    btnMuteV2.addEventListener("click", toggleMuteV2);
}})();
</script>
"""
    return html