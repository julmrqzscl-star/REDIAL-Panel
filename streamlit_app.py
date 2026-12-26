from __future__ import annotations

import streamlit as st

from core import import_csv_text
from store import import_records, list_contacts, metrics, upsert

st.set_page_config(page_title="RE GREYHOUND · Panel", page_icon="📡", layout="wide",initial_sidebar_state="auto")
import hmac
import hashlib

import re
import secrets
import sqlite3
import time
from contextlib import closing
from store import DATA_DIR, select_account

def require_access():
    password = str(st.secrets.get("REDIAL_PANEL_PASSWORD", ""))
    master=str(st.secrets.get("REDIAL_MASTER_USER","")).strip().lower()
    verifier=str(st.secrets.get("REDIAL_MASTER_VERIFIER",""))
    stamp=hashlib.sha256(verifier.encode()).hexdigest()
    if master and verifier and hmac.compare_digest(st.session_state.get("master_stamp",""),stamp):
        select_account(None)
        return
    user = st.session_state.get("operator")
    if user:
        select_account(user)
        return
    digest = hashlib.sha256(password.encode()).hexdigest()
    if password and st.session_state.get("session_key") == digest:
        select_account(None)
        return
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(DATA_DIR/"accounts.sqlite3",timeout=10)) as auth:
        auth.execute("CREATE TABLE IF NOT EXISTS accounts(user TEXT PRIMARY KEY,salt BLOB NOT NULL,verifier BLOB NOT NULL, failures INTEGER DEFAULT 0, until INTEGER DEFAULT 0)")
        if master and re.fullmatch(r"[0-9a-f]{32}:[0-9a-f]{64}",verifier):
            salt_hex,hash_hex=verifier.split(":")
            auth.execute("INSERT INTO accounts(user,salt,verifier) VALUES(?,?,?) ON CONFLICT(user) DO UPDATE SET salt=excluded.salt,verifier=excluded.verifier WHERE accounts.verifier!=excluded.verifier",(master,bytes.fromhex(salt_hex),bytes.fromhex(hash_hex)))
            auth.commit()
        with st.form("account_login"):
            name = st.text_input("Usuario").strip().lower()
            pin = st.text_input("PIN",type="password",max_chars=12)
            login = st.form_submit_button("Conectar",type="primary")
        if login:
            auth.execute("BEGIN IMMEDIATE")
            row=auth.execute("SELECT salt,verifier,failures,until FROM accounts WHERE user=?",(name,)).fetchone()
            now=int(time.time())
            if row and row[3]<=now:
                check=hashlib.pbkdf2_hmac("sha256",pin.encode(),row[0],600000)
                if hmac.compare_digest(check,row[1]):
                    auth.execute("UPDATE accounts SET failures=0,until=0 WHERE user=?",(name,))
                    auth.commit()
                    if master and name==master:
                        st.session_state.master_stamp=stamp
                    else:
                        st.session_state.operator=name
                    st.rerun()
                attempts=(0 if row[3] else row[2])+1
                auth.execute("UPDATE accounts SET failures=?,until=? WHERE user=?",(attempts,now+900 if attempts>=5 else 0,name))
            auth.commit()
            st.error("Acceso no disponible. Revisa tus datos o vuelve a intentar más tarde.")
        if not pairing:
            with st.expander("Crear usuario"):
                with st.form("new_account",clear_on_submit=True):
                    new=st.text_input("Nuevo usuario").strip().lower()
                    secret=st.text_input("Nuevo PIN (6 a 12 dígitos)",type="password",max_chars=12)
                    admin=st.text_input("Contraseña actual del panel",type="password")
                    create=st.form_submit_button("Crear y conectar")
                if create:
                    if not password or not hmac.compare_digest(admin.encode(),password.encode()):
                        st.error("Comprueba la contraseña actual del panel.")
                    elif not re.fullmatch(r"[a-z0-9_.-]{3,40}",new) or not re.fullmatch(r"[0-9]{6,12}",secret):
                        st.error("Usa un usuario de 3 a 40 caracteres y un PIN de 6 a 12 dígitos.")
                    else:
                        salt=secrets.token_bytes(16)
                        verifier=hashlib.pbkdf2_hmac("sha256",secret.encode(),salt,600000)
                        try:
                            auth.execute("INSERT INTO accounts(user,salt,verifier) VALUES(?,?,?)",(new,salt,verifier))
                            auth.commit()
                        except sqlite3.IntegrityError:
                            st.error("Ese usuario ya existe.")
                        else:
                            st.session_state.operator=new
                            st.rerun()
        with st.expander("Acceso al espacio anterior"):
            with st.form("legacy"):
                entered=st.text_input("Contraseña del panel",type="password")
                submit=st.form_submit_button("Entrar al espacio anterior")
            if submit and password and hmac.compare_digest(entered.encode(),password.encode()):
                st.session_state.session_key=digest
                st.rerun()
            if submit:
                st.error("Contraseña incorrecta.")
    st.stop()

import base64
from pathlib import Path

@st.cache_data
def cover():
    return base64.b64encode(Path(__file__).with_name("seda.jpg").read_bytes()).decode()

individual_pairing = st.query_params.get("vista") == "enlace"
legacy_pairing = st.query_params.get("vista") == "vincular"
pairing = individual_pairing or legacy_pairing
st.markdown("""
<style>
.stApp,[data-testid="stMain"],[data-testid="stSidebar"]{background:#090909;color:#f5f3ed}
[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{border-right:1px solid #393939}
.brand{font:900 clamp(32px,3vw,52px)/1 Arial,sans-serif;letter-spacing:-.05em;color:#fff}
.brand span{display:block;font:600 10px/2 Arial,sans-serif;letter-spacing:.48em;padding-left:4px}
.cover{height:clamp(90px,14vh,160px);background-size:cover;background-position:50% 52%;border-radius:9px 9px 0 0}
.block-container{max-width:1160px;padding:3rem clamp(18px,3vw,48px) 2rem}
[data-testid="stMain"] h3{font:750 clamp(34px,5vw,66px)/1 Arial,sans-serif;letter-spacing:-.055em;color:#fff}
[data-testid="stMain"] :is([data-testid="stWidgetLabel"],[data-testid="stCaptionContainer"],[data-testid="stMetricValue"]),[data-testid="stSidebar"] label{color:#edeae2}
[data-testid="stSidebar"] button{justify-content:flex-start;border:0;background:transparent;color:#eceae6;padding:.7rem 1rem}
[data-testid="stSidebar"] button[kind="primary"],[data-testid="stSidebar"] button:hover{background:#262626;color:#fff}
[data-testid="stMain"] :is(.stButton,.stFormSubmitButton) button{background:#efeae0;color:#111;border:1px solid #d6d1c8;font-weight:650}
[data-testid="stMain"] :is(.stButton,.stFormSubmitButton) button p{color:#111}
@media(max-width:700px){.cover{height:100px}.block-container{padding-top:3.5rem}}
[data-testid="stMain"] [data-testid="stExpander"]{background:#151518;border:1px solid #444148;border-radius:14px} [data-testid="stRadio"] label p,[data-testid="stExpander"] summary p{color:#f7f3ec!important}
.cover{display:flex;flex-direction:column;justify-content:flex-end;padding:22px 30px;box-sizing:border-box;background-color:#111;background-blend-mode:lighten;border:1px solid #434345;border-radius:18px;color:#fff;text-shadow:0 2px 10px #000}
.cover strong{font:800 clamp(30px,5vw,64px)/1 Arial;letter-spacing:-.065em}.cover span{font:600 10px/2 sans-serif;letter-spacing:.42em}
[data-testid="stMetric"]{background:#202124;border-color:#47484c;border-radius:16px}
[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums;font-weight:650}
[data-testid="stMain"] h3{font-size:clamp(22px,3vw,34px)}

/* Keep editable fields and selectors legible across browser themes. */
[data-testid="stMain"] :is([data-testid="stTextInput"],[data-testid="stTextArea"],[data-testid="stNumberInput"]) :is(input,textarea) {
  color:#f8f8f8 !important; background-color:#25262b !important; caret-color:#fff !important;
  -webkit-text-fill-color:#f8f8f8 !important; opacity:1;
}
[data-testid="stMain"] :is([data-testid="stTextInput"],[data-testid="stTextArea"],[data-testid="stNumberInput"]) :is(input,textarea)::placeholder {
  color:#c3c5ca !important; -webkit-text-fill-color:#c3c5ca !important; opacity:1;
}
[data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) [data-baseweb="select"] > div {
  color:#f8f8f8 !important; background-color:#25262b !important;
}
[data-testid="stMain"] :is([data-testid="stSelectbox"],[data-testid="stMultiSelect"]) [data-baseweb="select"] :is(input,span,div) {
  color:#f8f8f8 !important; -webkit-text-fill-color:#f8f8f8 !important;
}
[data-baseweb="popover"] [role="listbox"], [data-baseweb="popover"] [role="option"] {
  background-color:#25262b !important; color:#f8f8f8 !important;
}
[data-baseweb="popover"] [role="option"]:hover, [data-baseweb="popover"] [role="option"][aria-selected="true"] {
  background-color:#45474e !important;
}

</style>""",unsafe_allow_html=True)
@st.cache_data
def display_fonts():
    def encoded(name):
        return base64.b64encode(Path(__file__).with_name(name).read_bytes()).decode()
    return "".join("@font-face{font-family:"+family+";font-display:swap;src:url(data:font/otf;base64,"+encoded(file)+") format('opentype')}" for family,file in [("Creato","CreatoDisplay-Regular.otf"),("Stretch","StretchPro.otf")])
st.markdown("<style>"+display_fonts()+"""
.stApp, .stApp :is(p,label,input,textarea,button,h1,h2,h3),.brand span{font-family:Creato,sans-serif!important}
.cover strong,.brand{font-family:Stretch,sans-serif!important;font-weight:400;letter-spacing:.015em}
[data-testid="stMetric"]{background:linear-gradient(125deg,rgba(57,57,60,.90),rgba(21,21,23,.97)),url(data:image/jpeg;base64,ART);background-position:center;background-size:cover;padding:clamp(12px,2vw,24px);min-width:0}
[data-testid="stMetricValue"]{font-size:clamp(28px,3vw,36px)}
[data-testid="stMetricLabel"] p{font-size:clamp(14px,1.2vw,16px)}
[data-testid="stDataFrame"]{background:#161618}
.cover{overflow:hidden}.cover strong{font-size:clamp(26px,5vw,58px)}
</style>""".replace("ART",cover()),unsafe_allow_html=True)

st.markdown("""
<style>
.wordmark{position:relative;display:inline-block;isolation:isolate;white-space:nowrap;letter-spacing:0!important;font-family:Stretch,sans-serif!important;font-weight:400!important}
.wordmark::before,.wordmark::after{content:attr(data-mark);position:absolute;left:0;pointer-events:none;text-shadow:none}
.wordmark::before{top:-.40em;opacity:.30;color:#c9cbcf;z-index:-2}
.wordmark::after{top:-.20em;opacity:.57;color:#c9cbcf;z-index:-1}
.cover .wordmark{font-size:clamp(15px,5vw,48px)!important;line-height:1}
.brand .wordmark{font-size:clamp(10px,4vw,15px);line-height:1;padding-top:9px}
.brand span{letter-spacing:.32em;padding-top:5px}
@media(max-width:700px){.cover{padding:22px 18px}.cover .wordmark{font-size:clamp(13px,5vw,28px)!important}}
</style>""",unsafe_allow_html=True)
brand = '<div class="brand"><strong class="wordmark" data-mark="RE GREYHOUND">RE GREYHOUND</strong><span>INTELLIGENCE</span></div>'
st.markdown(f'<div class="cover" role="img" aria-label="Seda negra y fragmentos de plata" style="background-image:url(data:image/jpeg;base64,{cover()})"><strong class="wordmark" data-mark="RE GREYHOUND">RE GREYHOUND</strong><span>INTELLIGENCE</span></div>',unsafe_allow_html=True)
require_access()

import individual_ui
import individual_link
from store import connect

def sign_out():
    # A signed-out session must not keep an individual offer active.
    with individual_ui.db_account() as db:
        individual_link.setup(db)
        for name in ("individual_tx", "individual_rx"):
            key=st.session_state.get(name)
            if key:
                individual_link.disconnect(db,key)
    st.session_state.clear()
    st.rerun()

if pairing:
    if legacy_pairing:
        st.warning("Este acceso pertenece al receptor anterior. Actualiza a RE GREYHOUND Enlace 1.5.")
        st.markdown("[Abrir receptor individual](?vista=enlace)")
    else:
        individual_ui.receiver()
    if st.button("Cerrar sesión",key="mobile_logout"):
        sign_out()
    st.stop()

pages = ["Web Pad","Narrador","Contactos","Android"]
menu = st.session_state.get("section","Web Pad")
if menu not in pages: menu="Web Pad"
with st.sidebar:
    st.markdown(brand,unsafe_allow_html=True)
    st.caption("Panel 1.6 · APK 1.5")
    for page,icon in zip(pages,["desktop_windows","graphic_eq","contacts","smartphone"]):
        if st.button(page,icon=f":material/{icon}:",use_container_width=True,type="primary" if page==menu else "secondary"):
            st.session_state.section = page
            st.rerun()
    with st.expander("Cuenta"):
        st.caption(str(st.secrets.get("REDIAL_MASTER_USER",""))+" · Maestro" if st.session_state.get("master_stamp") else st.session_state.get("operator","Espacio anterior"))
        if st.button("Cerrar sesión"): sign_out()

if menu=="Web Pad":
    individual_ui.panel()
    with st.expander("Cómo funciona"):
        st.write("Abre RE GREYHOUND 1.5 en Android, toca Enlace e inicia sesión en el mismo espacio de RE GREYHOUND. Introduce el código aquí. Solo se prepara un número autorizado; el teléfono decide si abre el marcador y tú confirmas la llamada.")
        st.caption("La recepción del número no confirma una llamada ni la transmisión de un audio.")

elif menu=="Narrador":
    import voice_preview_ui
    voice_preview_ui.render()

elif menu=="Contactos":
    st.subheader("Contactos")
    m=metrics()
    for col,label,key in zip(st.columns(3),["Contactos registrados","Formato válido","Tipo no verificado"],["total","valid","unknown"]):
        col.metric(label,m.get(key,0))
    st.caption("El formato no demuestra titularidad, disponibilidad ni actividad de la línea.")
    with st.expander("Detalle de registros"):
        for col,label,key in zip(st.columns(2),["Móviles documentados","Fijos documentados"],["mobile","fixed"]):
            col.metric(label,m.get(key,0))
    with st.expander("Importar CSV",expanded=False):
        st.caption("Se conserva el mínimo necesario. Teléfonos duplicados se actualizan por número normalizado.")
        upload = st.file_uploader("Selecciona CSV", type=["csv"], key="csv")
        if upload:
            try:
                parsed = import_csv_text(upload.getvalue().decode("utf-8-sig"))
                st.write(f"Registros listos: **{len(parsed)}**")
                st.dataframe(parsed[:12], use_container_width=True, hide_index=True)
                if st.button("Importar registros", type="primary"):
                    st.success(import_records(parsed))
            except Exception as exc:
                st.error(str(exc))
        st.download_button("Descargar plantilla CSV", data="phone,name,line_type,line_type_source,line_type_checked_at,sms_consent,sms_consent_at,sms_consent_source,whatsapp_consent,whatsapp_consent_at,whatsapp_consent_source,carrier,carrier_source,carrier_checked_at\n", file_name="redial_plantilla.csv", mime="text/csv")
    
    data = list_contacts(5000)
    if data:
        search = st.text_input("Filtrar por nombre o número")
        channel = st.selectbox("Vista", ["Todos", "SMS con consentimiento", "WhatsApp con consentimiento", "Móvil", "Fijo", "Desconocido"])
        if search:
            data = [r for r in data if search.lower() in r["name"].lower() or search in r["phone"]]
        if channel == "SMS con consentimiento": data = [r for r in data if r["sms_consent"]]
        elif channel == "WhatsApp con consentimiento": data = [r for r in data if r["whatsapp_consent"]]
        elif channel == "Móvil": data = [r for r in data if r["line_type"] == "mobile"]
        elif channel == "Fijo": data = [r for r in data if r["line_type"] == "fixed"]
        elif channel == "Desconocido": data = [r for r in data if r["line_type"] == "unknown"]
        editable_fields = ["phone", "name", "line_type", "line_type_source", "line_type_checked_at", "sms_consent", "sms_consent_at", "sms_consent_source", "whatsapp_consent", "whatsapp_consent_at", "whatsapp_consent_source", "carrier", "carrier_source", "carrier_checked_at"]
        edited = st.data_editor(
            [{k: (bool(row.get(k)) if k.endswith("_consent") else row.get(k)) for k in editable_fields} for row in data],
            key="contact_editor", use_container_width=True, hide_index=True,
            disabled=["phone"],
            column_config={
                "line_type": st.column_config.SelectboxColumn("Tipo", options=["mobile", "fixed", "unknown"]),
                "sms_consent": st.column_config.CheckboxColumn("Consentimiento SMS"),
                "whatsapp_consent": st.column_config.CheckboxColumn("Consentimiento WhatsApp"),
            },
        )
        if st.button("Guardar cambios de consentimiento y clasificación"):
            original = {r["phone"]: r for r in data}
            for edit in edited:
                base = original.get(edit["phone"], {})
                merged = {**base, **edit}
                upsert(merged)
            st.success("Cambios guardados.")
    else:
        st.caption("Aún no hay contactos. Importa un CSV para comenzar.")


elif menu=="Android":
    st.subheader("RE GREYHOUND Enlace 1.5")
    st.caption("Android 10 o superior · marcador manual")
    apk=Path(__file__).with_name("RE-GREYHOUND-Enlace-v1.5.apk")
    if apk.is_file():
        st.download_button("Descargar APK firmado",apk.read_bytes(),file_name=apk.name,mime="application/vnd.android.package-archive",type="primary")
    else:
        st.info("El APK aún no está incluido en esta publicación. Usa el instalador 1.5 entregado por separado.")
    st.link_button("Abrir receptor en navegador del teléfono", "https://redial-jeipi.streamlit.app/?vista=enlace")
    st.caption("La pestaña Marcador funciona sin vincular: teclado manual y recordatorio de tiempo.")
    st.markdown("**Vinculación**")
    st.markdown("1. Instala Enlace 1.5 y toca la pestaña Enlace.\n2. Accede al mismo espacio de RE GREYHOUND.\n3. Introduce en Web Pad el código que aparece en tu teléfono.")
    st.caption("La APK no coloca llamadas automáticas ni envía el audio del narrador a una llamada SIM.")
