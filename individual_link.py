"""Single-number, attended handoff. No campaign queue or call execution."""
import hashlib
import re
import secrets

HEARTBEAT_TTL=25
SESSION_TTL=1800
OFFER_TTL=120

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS individual_links(
     id TEXT PRIMARY KEY, pin_hash TEXT NOT NULL UNIQUE, seen INTEGER NOT NULL,
     expires INTEGER NOT NULL, claimed INTEGER NOT NULL DEFAULT 0,
     number TEXT, offer_id TEXT, offer_expires INTEGER, received INTEGER,
     result TEXT)""")

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def cleanup(db, now):
    db.execute("DELETE FROM individual_links WHERE expires<=?",(now,))
    db.execute("""UPDATE individual_links SET number=NULL,offer_id=NULL,offer_expires=NULL,
      result='Vencido',received=NULL WHERE offer_expires<=?""",(now,))

def create(db,now):
    cleanup(db,now)
    key=secrets.token_urlsafe(24)
    code=secrets.token_hex(6).upper()
    db.execute("INSERT INTO individual_links(id,pin_hash,seen,expires) VALUES(?,?,?,?)",
               (key,digest(code),now,now+SESSION_TTL))
    return key,code

def state(db,key,now):
    cleanup(db,now)
    r=db.execute("SELECT * FROM individual_links WHERE id=? AND expires>?",(key,now)).fetchone()
    return dict(r) if r else None

def heartbeat(db,key,now):
    n=db.execute("UPDATE individual_links SET seen=? WHERE id=? AND expires>?",(now,key,now)).rowcount
    if n:
        db.execute("UPDATE individual_links SET received=? WHERE id=? AND number IS NOT NULL AND offer_expires>? AND received IS NULL",(now,key,now))
    return state(db,key,now) if n else None

def claim(db,code,now):
    code=code.replace("-","").replace(" ","").upper()
    if not re.fullmatch("[A-F0-9]{12}",code): return None
    r=db.execute("""UPDATE individual_links SET claimed=1
      WHERE pin_hash=? AND claimed=0 AND expires>? AND seen>=? RETURNING id""",
      (digest(code),now,now-HEARTBEAT_TTL)).fetchone()
    return r[0] if r else None

def normalize(number):
    number=re.sub(r"[ ()-]","",number)
    if not re.fullmatch(r"(?:\+52)?[2-9][0-9]{9}",number):
        raise ValueError("Escribe un número mexicano de 10 dígitos.")
    return number if number.startswith("+52") else "+52"+number

def offer(db,key,number,now):
    number=normalize(number)
    state(db,key,now)
    return bool(db.execute("""UPDATE individual_links SET number=?,offer_id=?,offer_expires=?,received=NULL,result=NULL
      WHERE id=? AND claimed=1 AND expires>? AND seen>=? AND number IS NULL""",
      (number,secrets.token_hex(12),now+OFFER_TTL,key,now,now-HEARTBEAT_TTL)).rowcount)

def clear(db,key,offer_id,now,result):
    if result not in ("Retirado","Descartado"): raise ValueError("Estado inválido")
    return bool(db.execute("""UPDATE individual_links SET number=NULL,offer_id=NULL,offer_expires=NULL,
      received=NULL,result=? WHERE id=? AND offer_id=? AND expires>?""",(result,key,offer_id,now)).rowcount)

def disconnect(db,key):
    db.execute("DELETE FROM individual_links WHERE id=?",(key,))
