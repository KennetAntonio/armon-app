"""
audio_component.py
-------------------
Genera el HTML/JS que se inserta en Streamlit vía st.components.v1.html().

Mejoras sobre la v1:
- Síntesis por ADICIÓN DE ARMÓNICOS (PeriodicWave) en vez de una onda
  simple: timbre "flauta/quena" (armónicos suaves + soplo de ataque) y
  timbre "piano" (armónicos brillantes + ataque percusivo), seleccionables.
- Envolvente ADSR real por nota (ataque/decay/sustain/release) en vez de
  encender/apagar el oscilador de golpe -> nada de "pitidos" secos.
- Reverberancia algorítmica simple (ConvolverNode con impulso generado)
  para dar ambiente de quebrada andina.
- Secuenciador visual: cada nota se muestra como una "ficha" coloreada
  según su REGISTRO (1 grave / 2 medio / 3 agudo) y se ilumina en el
  instante exacto en que suena.
"""

import json

# Paleta compartida con la interfaz de Streamlit (ver app.py)
COLOR_REGISTRO_1 = "#3FB6AE"  # turquesa - grave
COLOR_REGISTRO_2 = "#E3A83B"  # dorado   - medio
COLOR_REGISTRO_3 = "#D1666B"  # coral    - agudo


def generar_reproductor_html(nombres_voz1: list, frecuencias_voz1: list,
                              nombres_voz2: list, frecuencias_voz2: list,
                              duracion_nota: float = 0.55) -> str:
    """
    nombres_* : listas de strings tipo 'E2' (para el secuenciador visual).
    frecuencias_* : listas de floats en Hz, mismo largo que nombres_*.
    """
    v1_json = json.dumps(frecuencias_voz1)
    v2_json = json.dumps(frecuencias_voz2)
    n1_json = json.dumps(nombres_voz1)
    n2_json = json.dumps(nombres_voz2)

    html = f"""
<div id="consola" style="font-family:'Space Grotesk', sans-serif; padding:14px 16px;
     border-radius:14px; background:linear-gradient(160deg,#2A2640,#221F35);
     border:1px solid #3d3860; color:#F3EFE6;">

  <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin-bottom:12px;">
    <button id="btnPlay" style="padding:9px 18px; border-radius:8px; border:none;
            background:#E3A83B; color:#221F35; cursor:pointer; font-weight:700; font-size:14px;">
      ▶ Reproducir
    </button>
    <button id="btnMuteV1" class="btnVoz" style="padding:9px 16px; border-radius:8px;
            border:1.5px solid #3FB6AE; background:transparent; color:#3FB6AE; cursor:pointer; font-weight:600;">
      🎵 Voz 1 · Melodía
    </button>
    <button id="btnMuteV2" class="btnVoz" style="padding:9px 16px; border-radius:8px;
            border:1.5px solid #D1666B; background:transparent; color:#D1666B; cursor:pointer; font-weight:600;">
      🎶 Voz 2 · Armonía
    </button>

    <div style="margin-left:auto; display:flex; align-items:center; gap:8px;">
      <label style="font-size:12px; color:#B9B2C9;">Timbre</label>
      <select id="selTimbre" style="padding:6px 8px; border-radius:6px; border:1px solid #3d3860;
              background:#1E1B2E; color:#F3EFE6; font-size:13px;">
        <option value="andino">Quena + Charango (contraste)</option>
        <option value="piano">Piano (referencia)</option>
      </select>
    </div>
  </div>

  <div id="secuenciador" style="display:flex; flex-direction:column; gap:6px;">
    <div id="filaV1" style="display:flex; gap:4px; flex-wrap:wrap;"></div>
    <div id="filaV2" style="display:flex; gap:4px; flex-wrap:wrap;"></div>
  </div>

  <div id="estado" style="margin-top:10px; font-size:12px; color:#8b84a3;">detenido</div>
</div>

<script>
(function() {{
    const nombresV1 = {n1_json};
    const nombresV2 = {n2_json};
    const frecuenciasV1 = {v1_json};
    const frecuenciasV2 = {v2_json};
    const duracionNota = {duracion_nota};

    const COLOR_REG = {{1: "{COLOR_REGISTRO_1}", 2: "{COLOR_REGISTRO_2}", 3: "{COLOR_REGISTRO_3}"}};

    let audioCtx = null;
    let convolver = null;
    let masterGain = null;
    let gainV1 = null, gainV2 = null;
    let reverbGain = null;
    let vocesActivas = [];       // osciladores + ganancias en curso (para poder detener)
    let timersVisuales = [];
    let reproduciendo = false;
    let mutedV1 = false, mutedV2 = false;

    const btnPlay = document.getElementById("btnPlay");
    const btnMuteV1 = document.getElementById("btnMuteV1");
    const btnMuteV2 = document.getElementById("btnMuteV2");
    const selTimbre = document.getElementById("selTimbre");
    const estado = document.getElementById("estado");
    const filaV1 = document.getElementById("filaV1");
    const filaV2 = document.getElementById("filaV2");

    // --- pintar el secuenciador visual (fichas por nota) --------------------
    function pintarFicha(contenedor, nombre, prefijo) {{
        const registro = parseInt(nombre.slice(-1)) || 2;
        const color = COLOR_REG[registro] || "#B9B2C9";
        const ficha = document.createElement("div");
        ficha.id = prefijo + "_" + contenedor.children.length;
        ficha.textContent = nombre;
        ficha.style.cssText = `
            padding:4px 9px; border-radius:6px; font-size:12px; font-weight:600;
            font-family:'IBM Plex Mono', monospace; border:1.5px solid ${{color}};
            color:${{color}}; background:transparent; transition:all .12s ease;`;
        contenedor.appendChild(ficha);
        return ficha;
    }}

    function repintarSecuenciador() {{
        filaV1.innerHTML = ""; filaV2.innerHTML = "";
        nombresV1.forEach(n => pintarFicha(filaV1, n, "v1"));
        nombresV2.forEach(n => pintarFicha(filaV2, n, "v2"));
    }}
    repintarSecuenciador();

    function iluminar(prefijo, idx, color) {{
        const el = document.getElementById(prefijo + "_" + idx);
        if (!el) return;
        el.style.background = color;
        el.style.color = "#1E1B2E";
        el.style.transform = "translateY(-2px)";
        setTimeout(() => {{
            el.style.background = "transparent";
            el.style.color = color;
            el.style.transform = "translateY(0)";
        }}, duracionNota * 1000 * 0.9);
    }}

    // --- construcción del contexto de audio + cadena de reverb --------------
    function crearImpulsoReverb(ctx, duracionSeg, decaimiento) {{
        const rate = ctx.sampleRate;
        const largo = Math.floor(rate * duracionSeg);
        const buffer = ctx.createBuffer(2, largo, rate);
        for (let canal = 0; canal < 2; canal++) {{
            const datos = buffer.getChannelData(canal);
            for (let i = 0; i < largo; i++) {{
                datos[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / largo, decaimiento);
            }}
        }}
        return buffer;
    }}

    function crearContextoSiHaceFalta() {{
        if (audioCtx) return;
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();

        masterGain = audioCtx.createGain();
        masterGain.gain.value = 0.9;
        masterGain.connect(audioCtx.destination);

        convolver = audioCtx.createConvolver();
        convolver.buffer = crearImpulsoReverb(audioCtx, 2.2, 2.5);
        reverbGain = audioCtx.createGain();
        reverbGain.gain.value = 0.16;   // reverb sutil, ambiente de quebrada
        convolver.connect(reverbGain);
        reverbGain.connect(masterGain);

        gainV1 = audioCtx.createGain();
        gainV2 = audioCtx.createGain();
        gainV1.gain.value = mutedV1 ? 0 : 1;
        gainV2.gain.value = mutedV2 ? 0 : 1;
        gainV1.connect(masterGain);
        gainV2.connect(masterGain);
        gainV1.connect(convolver);
        gainV2.connect(convolver);
    }}

    // --- timbres: armónicos (PeriodicWave) + envolvente por nota -------------
    const TIMBRES = {{
        flauta: {{
            armonicos: [0, 1.0, 0.55, 0.28, 0.14, 0.07, 0.03],
            ataque: 0.05, decay: 0.10, sustain: 0.75, release: 0.12,
            soplo: true, vibrato: true,
        }},
        charango: {{
            armonicos: [0, 1.0, 0.7, 0.45, 0.28, 0.16, 0.09, 0.05],
            ataque: 0.008, decay: 0.20, sustain: 0.35, release: 0.18,
            soplo: false, vibrato: false,
        }},
        piano: {{
            armonicos: [0, 1.0, 0.62, 0.42, 0.28, 0.18, 0.12, 0.08, 0.05],
            ataque: 0.004, decay: 0.35, sustain: 0.25, release: 0.25,
            soplo: false, vibrato: false,
        }},
    }};

    function crearOnda(nombreTimbre) {{
        const t = TIMBRES[nombreTimbre];
        const real = new Float32Array(t.armonicos.length);
        const imag = new Float32Array(t.armonicos.length);
        t.armonicos.forEach((amp, i) => {{ imag[i] = amp; }});
        return {{ wave: audioCtx.createPeriodicWave(real, imag, {{disableNormalization: false}}), cfg: t }};
    }}

    function reproducirSoplo(destino, inicio, duracion) {{
        // breve ráfaga de ruido filtrado para simular el ataque de aire en la quena
        const largo = Math.floor(audioCtx.sampleRate * 0.05);
        const buffer = audioCtx.createBuffer(1, largo, audioCtx.sampleRate);
        const datos = buffer.getChannelData(0);
        for (let i = 0; i < largo; i++) {{
            datos[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / largo, 3);
        }}
        const fuente = audioCtx.createBufferSource();
        fuente.buffer = buffer;
        const filtro = audioCtx.createBiquadFilter();
        filtro.type = "bandpass";
        filtro.frequency.value = 1200;
        filtro.Q.value = 0.7;
        const gananciaSoplo = audioCtx.createGain();
        gananciaSoplo.gain.value = 0.05;
        fuente.connect(filtro);
        filtro.connect(gananciaSoplo);
        gananciaSoplo.connect(destino);
        fuente.start(inicio);
        vocesActivas.push(fuente);
    }}

    function tocarNota(freq, inicio, duracion, destinoGain, nombreTimbre) {{
        const {{ wave, cfg }} = crearOnda(nombreTimbre);
        const osc = audioCtx.createOscillator();
        osc.setPeriodicWave(wave);
        osc.frequency.value = freq;

        const envGain = audioCtx.createGain();
        const pico = 0.85;
        const nivelSustain = pico * cfg.sustain;
        const finAtaque = inicio + cfg.ataque;
        const finDecay = finAtaque + cfg.decay;
        const finNota = inicio + duracion;
        const finRelease = finNota + cfg.release;

        envGain.gain.setValueAtTime(0.0001, inicio);
        envGain.gain.exponentialRampToValueAtTime(pico, finAtaque);
        envGain.gain.exponentialRampToValueAtTime(Math.max(nivelSustain, 0.0001), finDecay);
        envGain.gain.setValueAtTime(Math.max(nivelSustain, 0.0001), finNota);
        envGain.gain.exponentialRampToValueAtTime(0.0001, finRelease);

        if (cfg.vibrato) {{
            const lfo = audioCtx.createOscillator();
            lfo.frequency.value = 5.5;
            const lfoGain = audioCtx.createGain();
            lfoGain.gain.value = freq * 0.006;  // vibrato sutil (~ +/- 0.6% de la frecuencia)
            lfo.connect(lfoGain);
            lfoGain.connect(osc.frequency);
            lfo.start(inicio);
            lfo.stop(finRelease);
            vocesActivas.push(lfo);
        }}

        osc.connect(envGain);
        envGain.connect(destinoGain);
        osc.start(inicio);
        osc.stop(finRelease + 0.05);
        vocesActivas.push(osc);

        if (cfg.soplo) {{
            reproducirSoplo(destinoGain, inicio, duracion);
        }}
    }}

    function detenerTodo() {{
        vocesActivas.forEach(n => {{ try {{ n.stop(); }} catch (e) {{}} }});
        vocesActivas = [];
        timersVisuales.forEach(t => clearTimeout(t));
        timersVisuales = [];
        reproduciendo = false;
        btnPlay.textContent = "▶ Reproducir";
        estado.textContent = "detenido";
    }}

    function programarVoz(frecuencias, nombres, gainNode, prefijoVisual, nombreTimbre) {{
        const ahora = audioCtx.currentTime + 0.06;
        frecuencias.forEach((freq, i) => {{
            const inicio = ahora + i * duracionNota;
            tocarNota(freq, inicio, duracionNota * 0.92, gainNode, nombreTimbre);
            const color = prefijoVisual === "v1" ? "{COLOR_REGISTRO_1}" : "{COLOR_REGISTRO_3}";
            const delayMs = Math.max(0, (inicio - audioCtx.currentTime)) * 1000;
            const registro = parseInt(nombres[i].slice(-1)) || 2;
            const colorFicha = COLOR_REG[registro];
            timersVisuales.push(setTimeout(() => iluminar(prefijoVisual, i, colorFicha), delayMs));
        }});
        return frecuencias.length * duracionNota;
    }}

    function reproducir() {{
        crearContextoSiHaceFalta();
        if (audioCtx.state === "suspended") audioCtx.resume();

        if (reproduciendo) {{ detenerTodo(); return; }}
        detenerTodo();
        reproduciendo = true;
        btnPlay.textContent = "⏸ Detener";
        estado.textContent = "reproduciendo...";

        const modo = selTimbre.value;
        const timbreV1 = modo === "piano" ? "piano" : "flauta";
        const timbreV2 = modo === "piano" ? "piano" : "charango";

        const dur1 = programarVoz(frecuenciasV1, nombresV1, gainV1, "v1", timbreV1);
        const dur2 = programarVoz(frecuenciasV2, nombresV2, gainV2, "v2", timbreV2);
        const total = Math.max(dur1, dur2);

        timersVisuales.push(setTimeout(() => {{
            if (reproduciendo) {{
                reproduciendo = false;
                btnPlay.textContent = "▶ Reproducir";
                estado.textContent = "finalizado";
            }}
        }}, (total + 0.4) * 1000));
    }}

    function toggleMuteV1() {{
        mutedV1 = !mutedV1;
        if (gainV1) gainV1.gain.value = mutedV1 ? 0 : 1;
        btnMuteV1.style.opacity = mutedV1 ? "0.4" : "1";
        btnMuteV1.style.background = mutedV1 ? "transparent" : "rgba(63,182,174,0.15)";
    }}
    function toggleMuteV2() {{
        mutedV2 = !mutedV2;
        if (gainV2) gainV2.gain.value = mutedV2 ? 0 : 1;
        btnMuteV2.style.opacity = mutedV2 ? "0.4" : "1";
        btnMuteV2.style.background = mutedV2 ? "transparent" : "rgba(209,102,107,0.15)";
    }}

    btnPlay.addEventListener("click", reproducir);
    btnMuteV1.addEventListener("click", toggleMuteV1);
    btnMuteV2.addEventListener("click", toggleMuteV2);
}})();
</script>
"""
    return html