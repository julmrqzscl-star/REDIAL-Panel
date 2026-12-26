import time
import streamlit as st
import individual_link as link
from store import connect, select_account

def db_account():
    select_account(st.session_state.get("operator"))
    return connect()

def now(): return int(time.time())

def receiver():
    st.subheader("RE GREYHOUND · Receptor individual")
    st.caption("Solo abre el marcador por decisión tuya. Ninguna llamada se inicia automáticamente.")
    with db_account() as db:
        link.setup(db)
        if "individual_rx" not in st.session_state:
            key,code=link.create(db,now())
            st.session_state.individual_rx=key
            st.session_state.individual_code=code
    key=st.session_state.individual_rx
    @st.fragment(run_every="4s")
    def refresh():
        with db_account() as db:
            r=link.heartbeat(db,key,now())
        if not r:
            st.warning("Vínculo vencido o retirado. No se recupera automáticamente.")
            if st.button("Generar vínculo nuevo",key="individual_new"):
                st.session_state.pop("individual_rx",None)
                st.session_state.pop("individual_code",None)
                st.rerun()
            return
        if st.button("Desvincular teléfono",key="individual_rx_disconnect"):
            with db_account() as db: link.disconnect(db,key)
            st.rerun()
        if not r["claimed"]:
            code=st.session_state.individual_code
            st.info("Introduce este código de un solo uso en Web Pad. Caduca y no debes compartirlo.")
            st.code("-".join(code[i:i+4] for i in range(0,len(code),4)),language=None)
        else:
            st.success("Vínculo individual activo")
        if r["number"]:
            st.write("Número recibido:",r["number"])
            st.markdown(f'<a href="tel:{r["number"]}" target="_self">Abrir marcador (confirmación manual)</a>',unsafe_allow_html=True)
            st.caption("La llamada solo empieza al pulsar Llamar. No se envía voz por la SIM.")
            if st.button("Descartar número",key="individual_rx_discard"):
                with db_account() as db: link.clear(db,key,r["offer_id"],now(),"Descartado")
                st.rerun(scope="fragment")
        else:
            st.caption("Esperando número individual…" if not r["result"] else r["result"])
    refresh()

def panel():
    st.markdown("### Enlace individual")
    st.caption("RE GREYHOUND Enlace 1.5 · enlace privado por código; solo una llamada confirmada manualmente.")
    with db_account() as db: link.setup(db)
    @st.fragment(run_every="4s")
    def controls():
        key=st.session_state.get("individual_tx")
        with db_account() as db: r=link.state(db,key,now()) if key else None
        if not r:
            st.session_state.pop("individual_tx",None)
            with st.form("individual_claim",clear_on_submit=True):
                code=st.text_input("Código del teléfono",max_chars=16)
                submit=st.form_submit_button("Vincular dispositivo")
            if submit:
                with db_account() as db: claimed=link.claim(db,code,now())
                if claimed:
                    st.session_state.individual_tx=claimed
                    st.rerun(scope="fragment")
                else: st.error("Código inválido, usado, vencido o sin señal.")
            return
        online=now()-r["seen"]<=link.HEARTBEAT_TTL
        if online: st.success("Receptor individual en línea")
        else: st.warning("Sin señal; no se puede enviar otro número.")
        if st.button("Desvincular desde PC",key="individual_tx_disconnect"):
            with db_account() as db: link.disconnect(db,key)
            st.session_state.pop("individual_tx",None)
            st.rerun(scope="fragment")
        if r["number"]:
            st.info("Número recibido en el teléfono (no confirma llamada)." if r["received"] else "Número preparado; esperando recepción.")
            if st.button("Retirar número",key="individual_tx_cancel"):
                with db_account() as db: link.clear(db,key,r["offer_id"],now(),"Retirado")
                st.rerun(scope="fragment")
        else:
            if r["result"]: st.caption(r["result"])
            with st.form("individual_send",clear_on_submit=True):
                number=st.text_input("Número de prueba o contacto autorizado")
                send=st.form_submit_button("Pasar al marcador",disabled=not online)
            if send:
                try:
                    with db_account() as db: ok=link.offer(db,key,number,now())
                    if ok: st.rerun(scope="fragment")
                    else: st.error("No disponible. Comprueba la conexión.")
                except ValueError as e: st.error(str(e))
    controls()
