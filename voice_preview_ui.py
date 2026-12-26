"""Independent voice preview. The original audio generators remain unchanged."""
import json
import streamlit as st
from campaign_ui import (
    EDGE_VOICES, PIPER_VOICES, PIPER_STYLES,
    generate_edge_preview, generate_piper_preview, encode_checked_mp3,
)

def render():
    st.subheader("Narrador")
    st.caption("Escucha y descarga una muestra. Este audio no se transmite a las llamadas SIM.")
    body=st.text_area("Texto de la muestra",max_chars=2000,help="Usa un texto ficticio o propio. No incluyas datos de terceros.")
    lang=st.selectbox("Idioma",["es-MX","es-AR","es-ES","en-US"])
    engine=st.radio("Motor de voz",["Microsoft natural (MP3)","Piper","Narración","Speechify","Voz del navegador"],horizontal=True)
    preview_body=body.replace("{nombre}","María")
    if "{nombre}" in body: st.caption("Nombre de ejemplo: María")
    voice_name=""
    style="Natural"
    strength=4.5
    rate=pitch=1.0
    expression="Natural"
    speechify_key=""
    if engine=="Microsoft natural (MP3)":
        st.caption("El texto se envía al servicio en línea de Microsoft a través de una integración no oficial.")
        voice_name=st.selectbox("Voz",list(EDGE_VOICES[lang]),key="preview_voice_edge")
        rate=st.slider("Velocidad",0.5,2.0,1.0)
        pitch=st.slider("Tono",0.5,2.0,1.0)
        expression=st.selectbox("Expresión",["Natural","Seria","Molesta"])
        st.caption("La expresión modifica velocidad y tono; no garantiza una emoción real.")
    elif engine=="Piper":
        voice_name=st.selectbox("Voz",list(PIPER_VOICES[lang]),key="preview_voice_piper")
        rate=st.slider("Velocidad",0.5,2.0,1.0)
        with st.expander("Ajustes de Piper"):
            style=st.selectbox("Estilo",list(PIPER_STYLES))
            strength=st.select_slider("Intensidad",options=[3.0,4.5,6.0],value=4.5,format_func=lambda x:{3.0:"Normal",4.5:"Alta",6.0:"Muy alta"}[x])
        st.caption("La primera generación puede tardar por la carga del modelo.")
    elif engine=="Narración":
        if lang.startswith("es"):
            voice_name=st.selectbox("Voz",["Dora","Alex","Santa"],key="preview_voice_narracion")
            rate=st.slider("Velocidad",0.5,2.0,1.0)
            st.caption("La primera generación puede tardar por la carga del modelo.")
        else:
            st.info("Narración solo está disponible en español.")
    elif engine=="Speechify":
        speechify_key=str(st.secrets.get("SPEECHIFY_API_KEY","")).strip()
        st.caption("El texto se envía al servicio de Speechify. No incluyas datos personales de terceros.")
        if not speechify_key:
            st.info("Speechify no está configurado en el servidor. Elige otro motor.")
        else:
            if st.button("Cargar voces de Speechify"):
                try:
                    import speechify_client
                    st.session_state["speechify_voices"]=speechify_client.list_voices(speechify_key)
                except Exception:
                    st.session_state.pop("speechify_voices",None)
                    st.error("No se pudo cargar el catálogo de voces.")
            voices=st.session_state.get("speechify_voices",[])
            if voices:
                choice=st.selectbox("Voz",list(range(len(voices))),format_func=lambda i:f'{voices[i]["name"]} · {voices[i]["locale"]}')
                voice_name=voices[choice]["id"]
            else: st.caption("Carga el catálogo de voces para continuar.")
    elif engine=="Voz del navegador":
        st.session_state.pop("redial_voice_preview",None)
        rate=st.slider("Velocidad",0.5,2.0,1.0)
        pitch=st.slider("Tono",0.5,2.0,1.0)
        browser_preview(preview_body,lang,rate,pitch)
        return

    signature=(preview_body,lang,rate,pitch,voice_name,strength,style,engine,expression)
    prior=st.session_state.get("redial_voice_preview")
    if prior and prior[0]!=signature:
        st.session_state.pop("redial_voice_preview",None)
    if not body.strip():
        st.session_state.pop("redial_voice_preview",None)
    disabled=not body.strip() or not voice_name or (engine=="Speechify" and not speechify_key)
    if st.button("Generar vista previa",disabled=disabled,type="primary",key="generate_voice"):
        st.session_state.pop("redial_voice_preview",None)
        try:
            with st.spinner("Generando audio…"):
                if engine=="Microsoft natural (MP3)":
                    rate_factor,pitch_factor={"Natural":(1.,1.),"Seria":(.90,.88),"Molesta":(1.08,.92)}[expression]
                    audio=generate_edge_preview(preview_body,lang,voice_name,max(.5,min(2.,rate*rate_factor)),max(.5,min(2.,pitch*pitch_factor)))
                elif engine=="Piper":
                    audio=generate_piper_preview(preview_body,lang,rate,voice_name,strength,style)
                elif engine=="Narración":
                    import narrator
                    audio=narrator.generate(preview_body,voice_name,rate)
                else:
                    import speechify_client
                    audio=speechify_client.synthesize(speechify_key,preview_body,voice_name,lang)
                mp3=encode_checked_mp3(audio)
            st.session_state["redial_voice_preview"]=(signature,mp3)
        except Exception:
            st.error("No se pudo generar la muestra. No hay audio nuevo disponible.")
    preview=st.session_state.get("redial_voice_preview")
    if preview and preview[0]==signature:
        st.audio(preview[1],format="audio/mpeg")
        st.download_button("Descargar muestra MP3",preview[1],file_name="RE_GREYHOUND_voz.mp3",mime="audio/mpeg",key="download_voice")
    else:
        st.caption("Escribe el texto y genera una muestra para escucharla.")

def browser_preview(text,lang,rate,pitch):
    st.caption("Solo escucha local; la voz disponible depende del navegador.")
    import streamlit.components.v1 as components
    browser_settings=json.dumps(dict(text=text,lang=lang,rate=rate,pitch=pitch),ensure_ascii=True).replace("<","\\u003c")

    components.html("""
    <div style="font:14px sans-serif;color:#eee;background:#19191b;padding:12px;border-radius:8px">
      <label for="browser-voices">Voces disponibles en este navegador</label><br>
      <select id="browser-voices" style="max-width:100%;padding:8px;margin:6px 0"></select>
      <button id="speak" style="padding:8px">Escuchar voz del navegador</button>
      <button id="stop" style="padding:8px">Detener</button>
      <div id="voice-status" role="status"></div>
    </div>
    <script>
    const settings = SETTINGS;
    const select = document.getElementById('browser-voices');
    const status = document.getElementById('voice-status');
    function refreshVoices() {
      const prior=select.value; select.replaceChildren();
      const all=window.speechSynthesis ? speechSynthesis.getVoices() : [];
      const matches=all.filter(v => v.lang.toLowerCase().startsWith(settings.lang.slice(0,2).toLowerCase())).sort((a,b) => Number(b.lang.toLowerCase()==='es-mx')-Number(a.lang.toLowerCase()==='es-mx') || a.name.localeCompare(b.name));
      for (const voice of matches) { const o=document.createElement('option'); o.value=voice.voiceURI; o.textContent=(voice.lang.toLowerCase()==='es-mx'?'🇲🇽 México · ':'')+voice.name+' ('+voice.lang+')'; select.appendChild(o); }
      if ([...select.options].some(o=>o.value===prior)) select.value=prior;
      status.textContent=matches.length ? matches.length+' voces disponibles · las mexicanas aparecen primero.' : 'No hay voces disponibles para este idioma en el navegador.';
    }
    if (window.speechSynthesis) { speechSynthesis.onvoiceschanged=refreshVoices; refreshVoices(); }
    else status.textContent='Este navegador no ofrece síntesis de voz.';
    document.getElementById('speak').onclick=()=>{
      if (!settings.text.trim()) { status.textContent='Escribe un mensaje antes de escucharlo.'; return; }
      const chosen=speechSynthesis.getVoices().find(v=>v.voiceURI===select.value);
      if (!chosen) { status.textContent='No hay una voz disponible.'; return; }
      speechSynthesis.cancel();
      const u=new SpeechSynthesisUtterance(settings.text); u.voice=chosen; u.lang=chosen.lang;
      u.rate=settings.rate; u.pitch=settings.pitch;
      u.onstart=()=>status.textContent='Reproduciendo…';
      u.onend=()=>status.textContent='Reproducción terminada.';
      u.onerror=()=>status.textContent='No se pudo reproducir la voz en este navegador.';
      speechSynthesis.speak(u);
    };
    document.getElementById('stop').onclick=()=>{ if(window.speechSynthesis) speechSynthesis.cancel(); };
    </script>
    """.replace("SETTINGS",browser_settings),height=135)
