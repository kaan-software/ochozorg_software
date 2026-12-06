"""Ocho Zorg lokale demonstratie (v0.8). Uitsluitend fictieve gegevens."""
import base64, binascii, hashlib, hmac, json, secrets, sqlite3, threading, time, webbrowser
from datetime import datetime, timezone, timedelta
from http import cookies
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
DOCUMENT_LIMIT=2*1024*1024
DB=ROOT/'demo_v03.sqlite3'  # bestandsnaam ongewijzigd, zodat bestaande demodata behouden blijft
HOST='127.0.0.1'; PORT=8765
SESSIONS={}; SESSION_LOCK=threading.Lock(); TTL=60*60*4
ROLES=('admin','therapist','patient')

def db():
    c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c

def hash_password(password,salt=None):
    salt=salt or secrets.token_bytes(16)
    return salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt,260000).hex()

def check_password(password,stored):
    try:
        salt,digest=stored.split(':',1)
        return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),260000),bytes.fromhex(digest))
    except (ValueError,TypeError):return False

def setup():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS therapists(id INTEGER PRIMARY KEY,name TEXT NOT NULL,languages TEXT NOT NULL,specialty TEXT NOT NULL,available INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY,name TEXT NOT NULL,language TEXT NOT NULL,specialty TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Nieuw',therapist_id INTEGER REFERENCES therapists(id));
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','therapist','patient')),display_name TEXT NOT NULL,therapist_id INTEGER UNIQUE REFERENCES therapists(id),client_id INTEGER UNIQUE REFERENCES clients(id),active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,created_at TEXT NOT NULL,user_id INTEGER,action TEXT NOT NULL,detail TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS appointments(id INTEGER PRIMARY KEY,client_id INTEGER NOT NULL REFERENCES clients(id),therapist_id INTEGER NOT NULL REFERENCES therapists(id),start_at TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL, UNIQUE(therapist_id,start_at));
        CREATE TABLE IF NOT EXISTS availability_slots(id INTEGER PRIMARY KEY,therapist_id INTEGER NOT NULL REFERENCES therapists(id),start_at TEXT NOT NULL,duration_minutes INTEGER NOT NULL DEFAULT 60 CHECK(duration_minutes IN (30,45,60)),created_at TEXT NOT NULL,UNIQUE(therapist_id,start_at));
        CREATE TABLE IF NOT EXISTS care_notes(id INTEGER PRIMARY KEY,client_id INTEGER NOT NULL REFERENCES clients(id),therapist_id INTEGER NOT NULL REFERENCES therapists(id),appointment_id INTEGER REFERENCES appointments(id),title TEXT NOT NULL,body TEXT NOT NULL,shared_with_patient INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS care_documents(id INTEGER PRIMARY KEY,client_id INTEGER NOT NULL REFERENCES clients(id),therapist_id INTEGER NOT NULL REFERENCES therapists(id),title TEXT NOT NULL,filename TEXT NOT NULL,content BLOB NOT NULL,shared_with_patient INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);''')
        c.execute('CREATE TABLE IF NOT EXISTS wait_times(id INTEGER PRIMARY KEY,specialty TEXT NOT NULL,suggested_weeks INTEGER,published_weeks INTEGER NOT NULL CHECK(published_weeks BETWEEN 0 AND 104),basis TEXT NOT NULL,set_by INTEGER REFERENCES users(id),created_at TEXT NOT NULL)')
        if 'title' not in [r[1] for r in c.execute('PRAGMA table_info(availability_slots)')]:
            c.execute("ALTER TABLE availability_slots ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        if not c.execute('SELECT 1 FROM therapists LIMIT 1').fetchone():
            c.executemany('INSERT INTO therapists(name,languages,specialty,available) VALUES(?,?,?,?)',[
                ('Dr. Sara Demir','Nederlands, Turks','Angst',1),('Dr. Youssef Haddad','Nederlands, Arabisch','Trauma',1),('Dr. Anna Petrova','Nederlands, Russisch, Oekraïens','Depressie',1),('Dr. Eva de Vries','Nederlands, Engels','Angst',0)])
        if not c.execute('SELECT 1 FROM clients LIMIT 1').fetchone():
            c.executemany('INSERT INTO clients(name,language,specialty,status,therapist_id) VALUES(?,?,?,?,?)',[
                ('Cliënt 001','Turks','Angst','Gekoppeld',1),('Cliënt 002','Arabisch','Trauma','Wachtlijst',None),('Cliënt 003','Russisch','Depressie','Nieuw',None)])
        if not c.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            demo=[('admin@ocho.test','admin','OchoDemo!Admin2026','admin','ICT Beheerder',None,None),('sara@ocho.test','sara','OchoDemo!Therapeut2026','therapist','Dr. Sara Demir',1,None),('patient001@ocho.test','patient001','OchoDemo!Patient2026','patient','Cliënt 001',None,1)]
            for email,username,pw,role,name,tid,cid in demo:
                c.execute('INSERT INTO users(email,username,password_hash,role,display_name,therapist_id,client_id,created_at) VALUES(?,?,?,?,?,?,?,?)',(email,username,hash_password(pw),role,name,tid,cid,now()))


        # Demo-afspraken en vrijgegeven/intern gebleven dossiernotities: uitsluitend fictief.
        if not c.execute('SELECT 1 FROM appointments LIMIT 1').fetchone():
            today=datetime.now()
            earlier=(today-timedelta(days=14)).replace(hour=11,minute=0,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
            soon=(today+timedelta(days=7)).replace(hour=10,minute=0,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
            c.execute('INSERT INTO appointments(client_id,therapist_id,start_at,created_at) VALUES(1,1,?,?)',(earlier,now()))
            a=c.execute('SELECT last_insert_rowid()').fetchone()[0]
            c.execute('INSERT INTO care_notes(client_id,therapist_id,appointment_id,title,body,shared_with_patient,created_at) VALUES(1,1,?,?,?,?,?)',(a,'Samenvatting kennismaking','Kennismakingsgesprek afgerond. Vervolgafspraak besproken.',1,now()))
            c.execute('INSERT INTO care_notes(client_id,therapist_id,appointment_id,title,body,shared_with_patient,created_at) VALUES(1,1,?,?,?,?,?)',(a,'Interne werkaantekening','Interne werkaantekening voor de behandelaar.',0,now()))
            c.execute('INSERT INTO appointments(client_id,therapist_id,start_at,created_at) VALUES(1,1,?,?)',(soon,now()))
            for days,hour in ((9,10),(10,14),(12,11)):
                slot=(today+timedelta(days=days)).replace(hour=hour,minute=0,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
                c.execute('INSERT INTO availability_slots(therapist_id,start_at,duration_minutes,created_at) VALUES(1,?,?,?)',(slot,60,now()))
            # v0.8: enkele tijdsloten voor een tweede behandelaar, zodat het wachttijdvoorstel iets laat zien.
            for days,hour in ((8,9),(15,9)):
                slot=(today+timedelta(days=days)).replace(hour=hour,minute=0,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
                c.execute('INSERT INTO availability_slots(therapist_id,start_at,duration_minutes,created_at) VALUES(3,?,?,?)',(slot,60,now()))
            sample=ROOT/'voorbeelden'/'demo_voorbeeld.pdf'
            if sample.exists():
                c.execute('INSERT INTO care_documents(client_id,therapist_id,title,filename,content,shared_with_patient,created_at) VALUES(1,1,?,?,?,?,?)',('Afsprakenoverzicht','demo_voorbeeld.pdf',sample.read_bytes(),1,now()))

def slot_overlap(c, therapist_id, start, duration, exclude_id=None):
    """Check occupied intervals, including existing appointments (60 min assumed)."""
    start_dt=datetime.strptime(start,'%Y-%m-%dT%H:%M')
    end_dt=start_dt+timedelta(minutes=duration)
    for row in c.execute('SELECT id,start_at,duration_minutes FROM availability_slots WHERE therapist_id=?',(therapist_id,)):
        if exclude_id is not None and row['id']==exclude_id:continue
        other=datetime.strptime(row['start_at'],'%Y-%m-%dT%H:%M')
        if start_dt<other+timedelta(minutes=row['duration_minutes']) and other<end_dt:return True
    for row in c.execute('SELECT start_at FROM appointments WHERE therapist_id=?',(therapist_id,)):
        other=datetime.fromisoformat(row['start_at'])
        if start_dt<other+timedelta(minutes=60) and other<end_dt:return True
    return False

def valid_slot(raw):
    value=clean(raw,25)
    try:
        dt=datetime.strptime(value,'%Y-%m-%dT%H:%M')
        if dt<=datetime.now():raise ValueError('Datum ligt niet in toekomst')
        if dt.minute not in (0,15,30,45):raise ValueError('Gebruik kwartiergrenzen')
        return value
    except ValueError:raise ValueError('Kies een toekomstige datum en tijd op een kwartiergrens')

WAITING_STATUSES=('Nieuw','Wachtlijst')
PLANNING_WEEKS=4

def wait_time_suggestions(c):
    """Berekent per specialisatie een voorstel voor de wachttijd tot intake.
    Het systeem stelt alleen voor; een beheerder stelt de wachttijd zelf vast.
    Rekenregel: wachtende aanmeldingen / vrije tijdsloten per week (komende 4 weken), naar boven afgerond."""
    start=datetime.now().strftime('%Y-%m-%dT%H:%M');end=(datetime.now()+timedelta(weeks=PLANNING_WEEKS)).strftime('%Y-%m-%dT%H:%M')
    specs=sorted({r[0].strip() for r in c.execute('SELECT specialty FROM therapists UNION SELECT specialty FROM clients') if r[0] and r[0].strip()},key=str.casefold)
    out=[]
    for spec in specs:
        waiting=c.execute(f"SELECT COUNT(*) FROM clients WHERE lower(specialty)=lower(?) AND therapist_id IS NULL AND status IN ({','.join('?'*len(WAITING_STATUSES))})",(spec,*WAITING_STATUSES)).fetchone()[0]
        therapists=c.execute('SELECT COUNT(*) FROM therapists WHERE lower(specialty)=lower(?) AND available=1',(spec,)).fetchone()[0]
        free=c.execute('SELECT COUNT(*) FROM availability_slots s JOIN therapists t ON t.id=s.therapist_id WHERE lower(t.specialty)=lower(?) AND t.available=1 AND s.start_at>? AND s.start_at<=? AND NOT EXISTS(SELECT 1 FROM appointments a WHERE a.therapist_id=s.therapist_id AND a.start_at=s.start_at)',(spec,start,end)).fetchone()[0]
        per_week=free/PLANNING_WEEKS
        if waiting==0:weeks,reason=0,'Geen wachtende aanmeldingen'
        elif per_week==0:weeks,reason=None,'Geen vrije tijdsloten in de komende 4 weken; wachttijd handmatig bepalen'
        else:
            weeks=-(-waiting*PLANNING_WEEKS//free)  # naar boven afgerond: wachtend / (vrij per week)
            reason=f"{waiting} wachtend / {per_week:.1f} vrije tijdsloten per week".replace('.',',')
        last=c.execute('SELECT w.published_weeks,w.suggested_weeks,w.created_at,u.username FROM wait_times w LEFT JOIN users u ON u.id=w.set_by WHERE lower(w.specialty)=lower(?) ORDER BY w.id DESC LIMIT 1',(spec,)).fetchone()
        out.append({'specialty':spec,'waiting':waiting,'therapists':therapists,'free_slots':free,'slots_per_week':round(per_week,1),'suggested_weeks':weeks,'reason':reason,'published':dict(last) if last else None})
    return out

def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def audit(c,user,action,detail=''):
    c.execute('INSERT INTO audit(created_at,user_id,action,detail) VALUES(?,?,?,?)',(now(),user['id'] if user else None,action,detail[:250]))
def clean(v,limit=100):return str(v or '').strip()[:limit]
def public_user(u):return {k:u[k] for k in ('id','email','username','role','display_name','therapist_id','client_id','active')}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args):pass
    def json(self,code,data,extra=None):
        b=json.dumps(data,ensure_ascii=False).encode('utf-8');self.send_response(code)
        self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        if extra:
            for k,v in extra.items():self.send_header(k,v)
        self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def error(self,code,msg):self.json(code,{'error':msg})
    def session(self):
        jar=cookies.SimpleCookie()
        try:jar.load(self.headers.get('Cookie',''))
        except cookies.CookieError:return None
        sid=jar.get('ocho_session');sid=sid.value if sid else None
        if not sid:return None
        with SESSION_LOCK:
            s=SESSIONS.get(sid)
            if not s:return None
            if s['expires']<time.time():SESSIONS.pop(sid,None);return None
            return s
    def auth(self,roles=None):
        s=self.session()
        if not s:self.error(401,'Log eerst in');return None
        with db() as c:u=c.execute('SELECT * FROM users WHERE id=? AND active=1',(s['user_id'],)).fetchone()
        if not u:self.error(401,'Account niet actief');return None
        if roles and u['role'] not in roles:self.error(403,'Geen toegang voor deze rol');return None
        return u
    def read_body(self):
        n=int(self.headers.get('Content-Length','0'))
        if n<1 or n>3200000:raise ValueError('Ongeldige verzoekgrootte')
        d=json.loads(self.rfile.read(n))
        if not isinstance(d,dict):raise ValueError('Ongeldige invoer')
        return d
    def do_GET(self):
        p=urlparse(self.path).path
        if p in ('/','/index.html','/assets/ocho-zorg-logo.png','/assets/availability.js'):
            filename={'/':'index.html','/index.html':'index.html','/assets/ocho-zorg-logo.png':'assets/ocho-zorg-logo.png','/assets/availability.js':'assets/availability.js'}[p]
            b=(ROOT/filename).read_bytes();self.send_response(200);self.send_header('Content-Type','image/png' if filename.endswith('png') else 'application/javascript; charset=utf-8' if filename.endswith('.js') else 'text/html; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
        if p=='/api/me':
            u=self.auth();return self.json(200,public_user(u)) if u else None
        if p=='/api/state':
            u=self.auth()
            if not u:return
            with db() as c:
                if u['role']=='admin':
                    clients=[dict(r) for r in c.execute('SELECT c.*,t.name therapist_name FROM clients c LEFT JOIN therapists t ON c.therapist_id=t.id ORDER BY c.id DESC')]
                    therapists=[dict(r) for r in c.execute('SELECT * FROM therapists ORDER BY id DESC')]
                    users=[public_user(r) for r in c.execute('SELECT * FROM users ORDER BY id DESC')]
                    appointments=[dict(r) for r in c.execute('SELECT a.*,cl.name client_name,t.name therapist_name FROM appointments a JOIN clients cl ON cl.id=a.client_id JOIN therapists t ON t.id=a.therapist_id ORDER BY a.start_at')]
                    logs=[dict(r) for r in c.execute('SELECT a.created_at,a.action,a.detail,u.username FROM audit a LEFT JOIN users u ON a.user_id=u.id ORDER BY a.id DESC LIMIT 40')]
                    return self.json(200,{'clients':clients,'therapists':therapists,'users':users,'audit':logs,'appointments':appointments})
                if u['role']=='therapist':
                    clients=[dict(r) for r in c.execute('SELECT c.*,t.name therapist_name FROM clients c LEFT JOIN therapists t ON c.therapist_id=t.id WHERE c.therapist_id=? ORDER BY c.id DESC',(u['therapist_id'],))]
                    therapist=c.execute('SELECT * FROM therapists WHERE id=?',(u['therapist_id'],)).fetchone()
                    return self.json(200,{'clients':clients,'therapists':[dict(therapist)] if therapist else [],'users':[],'audit':[],'appointments':[]})
                client=c.execute('SELECT c.*,t.name therapist_name FROM clients c LEFT JOIN therapists t ON c.therapist_id=t.id WHERE c.id=?',(u['client_id'],)).fetchone()
                return self.json(200,{'clients':[dict(client)] if client else [],'therapists':[],'users':[],'audit':[],'appointments':[]})
        if p.startswith('/api/document/'):
            u=self.auth()
            if not u:return
            try: doc_id=int(p.rsplit('/',1)[-1])
            except ValueError:return self.error(404,'Niet gevonden')
            with db() as c:
                doc=c.execute('SELECT * FROM care_documents WHERE id=?',(doc_id,)).fetchone()
                if not doc:return self.error(404,'Document niet gevonden')
                allowed=u['role']=='admin' or (u['role']=='therapist' and doc['therapist_id']==u['therapist_id'] and c.execute('SELECT 1 FROM clients WHERE id=? AND therapist_id=?',(doc['client_id'],u['therapist_id'])).fetchone()) or (u['role']=='patient' and doc['client_id']==u['client_id'] and doc['shared_with_patient'])
                if not allowed:return self.error(403,'Geen toegang tot dit document')
                audit(c,u,'DOCUMENT_VIEWED',f'document {doc_id}')
                b=doc['content'];self.send_response(200);self.send_header('Content-Type','application/pdf');self.send_header('Content-Disposition',f'inline; filename="document-{doc_id}.pdf"');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"sandbox; default-src 'none'");self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
            return
        if p=='/api/wait-times':
            u=self.auth(('admin',))
            if not u:return
            with db() as c:
                history=[dict(r) for r in c.execute('SELECT w.specialty,w.suggested_weeks,w.published_weeks,w.created_at,u.username FROM wait_times w LEFT JOIN users u ON u.id=w.set_by ORDER BY w.id DESC LIMIT 20')]
                return self.json(200,{'suggestions':wait_time_suggestions(c),'history':history,'planning_weeks':PLANNING_WEEKS})
        if p=='/api/care':
            u=self.auth()
            if not u:return
            with db() as c:
                if u['role']=='patient':
                    cid=u['client_id'];tid=None
                    cl=c.execute('SELECT therapist_id FROM clients WHERE id=?',(cid,)).fetchone()
                    tid=cl['therapist_id'] if cl else None
                    ap=[dict(x) for x in c.execute('SELECT a.id,a.start_at,a.therapist_id,a.client_id,t.name therapist_name FROM appointments a JOIN therapists t ON t.id=a.therapist_id WHERE a.client_id=? ORDER BY a.start_at',(cid,))]
                    ns=[dict(x) for x in c.execute('SELECT id,client_id,therapist_id,appointment_id,title,body,shared_with_patient,created_at FROM care_notes WHERE client_id=? AND shared_with_patient=1 ORDER BY created_at DESC',(cid,))]
                    ds=[dict(x) for x in c.execute('SELECT id,client_id,therapist_id,title,filename,shared_with_patient,created_at FROM care_documents WHERE client_id=? AND shared_with_patient=1 ORDER BY created_at DESC',(cid,))]
                    slots=[dict(x) for x in c.execute('SELECT s.id,s.start_at,s.duration_minutes,s.title FROM availability_slots s WHERE s.therapist_id=? AND s.start_at>? AND NOT EXISTS(SELECT 1 FROM appointments a WHERE a.therapist_id=s.therapist_id AND a.start_at=s.start_at) ORDER BY s.start_at LIMIT 80',(tid,datetime.now().strftime('%Y-%m-%dT%H:%M')))] if tid else []
                    return self.json(200,{'appointments':ap,'notes':ns,'documents':ds,'slots':slots})
                if u['role']=='therapist':
                    tid=u['therapist_id']
                    ap=[dict(x) for x in c.execute('SELECT a.id,a.start_at,a.client_id,cl.name client_name FROM appointments a JOIN clients cl ON cl.id=a.client_id WHERE a.therapist_id=? AND cl.therapist_id=? ORDER BY a.start_at',(tid,tid))]
                    ns=[dict(x) for x in c.execute('SELECT n.id,n.client_id,n.therapist_id,n.appointment_id,n.title,n.body,n.shared_with_patient,n.created_at FROM care_notes n JOIN clients cl ON cl.id=n.client_id WHERE n.therapist_id=? AND cl.therapist_id=? ORDER BY n.created_at DESC',(tid,tid))]
                    ds=[dict(x) for x in c.execute('SELECT d.id,d.client_id,d.title,d.filename,d.shared_with_patient,d.created_at FROM care_documents d JOIN clients cl ON cl.id=d.client_id WHERE d.therapist_id=? AND cl.therapist_id=? ORDER BY d.created_at DESC',(tid,tid))]
                    slots=[dict(x) for x in c.execute('SELECT s.id,s.start_at,s.duration_minutes,s.title,CASE WHEN a.id IS NULL THEN 0 ELSE 1 END booked FROM availability_slots s LEFT JOIN appointments a ON a.therapist_id=s.therapist_id AND a.start_at=s.start_at WHERE s.therapist_id=? ORDER BY s.start_at DESC LIMIT 160',(tid,))]
                    return self.json(200,{'appointments':ap,'notes':ns,'documents':ds,'slots':slots})
                return self.json(200,{'appointments':[],'notes':[],'documents':[],'slots':[]})
        self.error(404,'Niet gevonden')
    def do_POST(self):
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://{HOST}:{PORT}',f'http://localhost:{PORT}'):
            return self.error(403,'Ongeldige herkomst')
        p=urlparse(self.path).path
        try:
            d={} if p=='/api/logout' else self.read_body()
            if p=='/api/login':
                login=clean(d.get('login'),120).lower();password=str(d.get('password',''))
                with db() as c:
                    u=c.execute('SELECT * FROM users WHERE (lower(email)=? OR lower(username)=?) AND active=1',(login,login)).fetchone()
                    if not u or not check_password(password,u['password_hash']):
                        time.sleep(.25);return self.error(401,'Onjuiste inloggegevens')
                    audit(c,u,'LOGIN','Lokale demo')
                sid=secrets.token_urlsafe(32)
                with SESSION_LOCK:SESSIONS[sid]={'user_id':u['id'],'expires':time.time()+TTL}
                return self.json(200,{'user':public_user(u)},{'Set-Cookie':f'ocho_session={sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age={TTL}'})
            if p=='/api/logout':
                jar=cookies.SimpleCookie();jar.load(self.headers.get('Cookie',''));sid=jar.get('ocho_session')
                if sid:
                    with SESSION_LOCK:SESSIONS.pop(sid.value,None)
                return self.json(200,{'ok':True},{'Set-Cookie':'ocho_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'})
            u=self.auth()
            if not u:return
            if p=='/api/wait-time':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                spec=clean(d.get('specialty'),50);weeks=d.get('weeks')
                if isinstance(weeks,bool) or not isinstance(weeks,int) or not 0<=weeks<=104:return self.error(400,'Vul een wachttijd in hele weken in (0 t/m 104)')
                with db() as c:
                    current=next((x for x in wait_time_suggestions(c) if x['specialty'].casefold()==spec.casefold()),None)
                    if not current:return self.error(404,'Specialisatie niet gevonden')
                    basis=f"{current['waiting']} wachtend; {current['free_slots']} vrije tijdsloten in {PLANNING_WEEKS} weken"
                    c.execute('INSERT INTO wait_times(specialty,suggested_weeks,published_weeks,basis,set_by,created_at) VALUES(?,?,?,?,?,?)',(current['specialty'],current['suggested_weeks'],weeks,basis,u['id'],now()))
                    audit(c,u,'WAITTIME_SET',f"{current['specialty']}: voorstel {current['suggested_weeks'] if current['suggested_weeks'] is not None else '-'} wk, vastgesteld {weeks} wk")
                return self.json(200,{'ok':True})
            if p=='/api/match-candidates':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                cid=int(d.get('client_id') or 0)
                with db() as c:
                    client=c.execute('SELECT * FROM clients WHERE id=?',(cid,)).fetchone()
                    if not client:return self.error(404,'Cliënt niet gevonden')
                    results=[]
                    for t in c.execute('SELECT * FROM therapists ORDER BY name'):
                        language=client['language'].casefold() in [x.strip().casefold() for x in t['languages'].split(',')]
                        specialty=client['specialty'].casefold()==t['specialty'].casefold()
                        suitable=bool(t['available'] and language and specialty)
                        results.append({'id':t['id'],'name':t['name'],'suitable':suitable,'criteria':{'language':language,'specialty':specialty,'available':bool(t['available'])}})
                return self.json(200,{'candidates':sorted(results,key=lambda x:(not x['suitable'],x['name']))})
            if p=='/api/client-update':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                cid=int(d.get('client_id') or 0)
                name=clean(d.get('name'),90);lang=clean(d.get('language'),40);spec=clean(d.get('specialty'),50)
                if not all((name,lang,spec)):return self.error(400,'Naam, taal en specialisatie zijn verplicht')
                with db() as c:
                    old=c.execute('SELECT * FROM clients WHERE id=?',(cid,)).fetchone()
                    if not old:return self.error(404,'Cliënt niet gevonden')
                    changed=old['language']!=lang or old['specialty']!=spec
                    c.execute("UPDATE clients SET name=?,language=?,specialty=?,therapist_id=CASE WHEN ? THEN NULL ELSE therapist_id END,status=CASE WHEN ? AND therapist_id IS NOT NULL THEN 'Intake' ELSE status END WHERE id=?",(name,lang,spec,int(changed),int(changed),cid))
                    audit(c,u,'CLIENT_UPDATED',f'client {cid}; matching herbeoordelen={changed}')
                return self.json(200,{'ok':True,'matching_reset':changed})
            if p=='/api/therapist-update':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                tid=int(d.get('therapist_id') or 0)
                languages=clean(d.get('languages'),200);spec=clean(d.get('specialty'),50);name=clean(d.get('name'),90);available=int(bool(d.get('available')))
                if not all((languages,spec,name)):return self.error(400,'Alle velden zijn verplicht')
                with db() as c:
                    if not c.execute('UPDATE therapists SET name=?,languages=?,specialty=?,available=? WHERE id=?',(name,languages,spec,available,tid)).rowcount:return self.error(404,'Behandelaar niet gevonden')
                    affected=c.execute('SELECT c.id,c.language,c.specialty FROM clients c WHERE c.therapist_id=?',(tid,)).fetchall()
                    for cl in affected:
                        if not available or cl['specialty'].casefold()!=spec.casefold() or cl['language'].casefold() not in [x.strip().casefold() for x in languages.split(',')]:
                            c.execute("UPDATE clients SET therapist_id=NULL,status='Intake' WHERE id=?",(cl['id'],))
                    audit(c,u,'THERAPIST_UPDATED',f'therapist {tid}; gekoppelde cliënten gecontroleerd')
                return self.json(200,{'ok':True})
            if p=='/api/appointments':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                cid=int(d.get('client_id') or 0);tid=int(d.get('therapist_id') or 0);date=clean(d.get('start_at'),40)
                try: datetime.fromisoformat(date)
                except ValueError:return self.error(400,'Datum/tijd ongeldig')
                with db() as c:
                    cl=c.execute('SELECT * FROM clients WHERE id=?',(cid,)).fetchone()
                    t=c.execute('SELECT * FROM therapists WHERE id=?',(tid,)).fetchone()
                    if not cl or not t:return self.error(404,'Cliënt of behandelaar ontbreekt')
                    if cl['therapist_id']!=tid:return self.error(400,'Koppel eerst deze behandelaar aan de cliënt')
                    if not t['available']:return self.error(400,'Behandelaar is niet beschikbaar')
                    if c.execute('SELECT 1 FROM appointments WHERE client_id=? AND start_at=?',(cid,date)).fetchone():return self.error(409,'Cliënt heeft op dit tijdstip al een afspraak')
                    c.execute('INSERT INTO appointments(client_id,therapist_id,start_at,created_at) VALUES(?,?,?,?)',(cid,tid,date,now()))
                    audit(c,u,'APPOINTMENT_CREATED',f'client {cid}; therapist {tid}; {date}')
                return self.json(200,{'ok':True})
            if p=='/api/availability':
                if u['role']!='therapist':return self.error(403,'Alleen behandelaar')
                start=valid_slot(d.get('start_at'));duration=int(d.get('duration_minutes') or 60)
                if duration not in (30,45,60):return self.error(400,'Ongeldige duur')
                with db() as c:
                    if not c.execute('SELECT 1 FROM therapists WHERE id=? AND available=1',(u['therapist_id'],)).fetchone():return self.error(400,'Behandelaar staat niet op beschikbaar')
                    if slot_overlap(c,u['therapist_id'],start,duration):return self.error(409,'Dit tijdslot overlapt met bestaande beschikbaarheid of een afspraak')
                    c.execute('INSERT INTO availability_slots(therapist_id,start_at,duration_minutes,title,created_at) VALUES(?,?,?,?,?)',(u['therapist_id'],start,duration,f'{duration} minuten - Beschikbaar gesteld',now()))
                    audit(c,u,'SLOT_CREATED',f'{start}; {duration} minuten')
                return self.json(200,{'ok':True})
            if p=='/api/availability-update':
                if u['role']!='therapist':return self.error(403,'Alleen behandelaar')
                sid=int(d.get('slot_id') or 0)
                title=clean(d.get('title'),120)
                if not title:return self.error(400,'Vul een titel in')
                start=clean(d.get('start_at'),25)
                duration=int(d.get('duration_minutes') or 0)
                if duration not in (30,45,60):return self.error(400,'Ongeldige duur')
                with db() as c:
                    row=c.execute('SELECT * FROM availability_slots WHERE id=? AND therapist_id=?',(sid,u['therapist_id'])).fetchone()
                    if not row:return self.error(404,'Tijdslot niet gevonden')
                    if start != row['start_at']:
                        start=valid_slot(start)
                    booked=c.execute('SELECT 1 FROM appointments WHERE therapist_id=? AND start_at=?',(u['therapist_id'],row['start_at'])).fetchone()
                    if booked and (start!=row['start_at'] or duration!=row['duration_minutes']):return self.error(409,'Een geboekte afspraak kan niet worden verplaatst of verkort')
                    if not booked and slot_overlap(c,u['therapist_id'],start,duration,sid):return self.error(409,'Dit tijdslot overlapt met bestaande beschikbaarheid of een afspraak')
                    c.execute('UPDATE availability_slots SET title=?,start_at=?,duration_minutes=? WHERE id=?',(title,start,duration,sid))
                    audit(c,u,'SLOT_UPDATED',f'slot {sid}; {start}; {duration} minuten')
                return self.json(200,{'ok':True})
            if p=='/api/availability-remove':
                if u['role']!='therapist':return self.error(403,'Alleen behandelaar')
                slot=int(d.get('slot_id') or 0)
                with db() as c:
                    row=c.execute('SELECT * FROM availability_slots WHERE id=? AND therapist_id=?',(slot,u['therapist_id'])).fetchone()
                    if not row:return self.error(404,'Tijdslot niet gevonden')
                    if c.execute('SELECT 1 FROM appointments WHERE therapist_id=? AND start_at=?',(u['therapist_id'],row['start_at'])).fetchone():return self.error(409,'Geboekte afspraak kan niet als beschikbaarheid worden verwijderd')
                    c.execute('DELETE FROM availability_slots WHERE id=?',(slot,));audit(c,u,'SLOT_REMOVED',f'slot {slot}')
                return self.json(200,{'ok':True})
            if p=='/api/book':
                if u['role']!='patient':return self.error(403,'Alleen patiënt')
                sid=int(d.get('slot_id') or 0)
                with db() as c:
                    cl=c.execute('SELECT therapist_id FROM clients WHERE id=?',(u['client_id'],)).fetchone()
                    if not cl or not cl['therapist_id']:return self.error(400,'Nog geen behandelaar gekoppeld')
                    slot=c.execute('SELECT * FROM availability_slots WHERE id=? AND therapist_id=?',(sid,cl['therapist_id'])).fetchone()
                    if not slot:return self.error(404,'Tijdslot niet gevonden')
                    if slot['start_at']<=datetime.now().strftime('%Y-%m-%dT%H:%M'):return self.error(400,'Tijdslot verlopen')
                    if c.execute('SELECT 1 FROM appointments WHERE therapist_id=? AND start_at=?',(cl['therapist_id'],slot['start_at'])).fetchone():return self.error(409,'Tijdslot is niet meer vrij')
                    if c.execute('SELECT 1 FROM appointments WHERE client_id=? AND start_at=?',(u['client_id'],slot['start_at'])).fetchone():return self.error(409,'Er is al een afspraak op dit moment')
                    c.execute('INSERT INTO appointments(client_id,therapist_id,start_at,created_at) VALUES(?,?,?,?)',(u['client_id'],cl['therapist_id'],slot['start_at'],now()))
                    audit(c,u,'APPOINTMENT_BOOKED',f'slot {sid}; client {u["client_id"]}')
                return self.json(200,{'ok':True})
            if p=='/api/care-note':
                if u['role']!='therapist':return self.error(403,'Alleen behandelaar')
                cid=int(d.get('client_id') or 0);aid=int(d.get('appointment_id') or 0) or None
                title=clean(d.get('title'),100);body=clean(d.get('body'),4000);shared=int(d.get('shared_with_patient') is True)
                if not title or not body:return self.error(400,'Titel en notitie zijn verplicht')
                with db() as c:
                    if not c.execute('SELECT 1 FROM clients WHERE id=? AND therapist_id=?',(cid,u['therapist_id'])).fetchone():return self.error(403,'Niet uw patiënt')
                    if aid and not c.execute('SELECT 1 FROM appointments WHERE id=? AND client_id=? AND therapist_id=?',(aid,cid,u['therapist_id'])).fetchone():return self.error(400,'Deze afspraak hoort niet bij de patiënt')
                    c.execute('INSERT INTO care_notes(client_id,therapist_id,appointment_id,title,body,shared_with_patient,created_at) VALUES(?,?,?,?,?,?,?)',(cid,u['therapist_id'],aid,title,body,shared,now()))
                    audit(c,u,'NOTE_CREATED',f'client {cid}; gedeeld={shared}')
                return self.json(200,{'ok':True})
            if p=='/api/care-document':
                if u['role']!='therapist':return self.error(403,'Alleen behandelaar')
                cid=int(d.get('client_id') or 0);title=clean(d.get('title'),100);filename=clean(d.get('filename'),100)
                shared=int(d.get('shared_with_patient') is True)
                try: content=base64.b64decode(str(d.get('content_base64','')),validate=True)
                except (ValueError,binascii.Error):return self.error(400,'Bestand is ongeldig')
                if not title or not filename.lower().endswith('.pdf') or not 8<=len(content)<=DOCUMENT_LIMIT or not content.startswith(b'%PDF-'):
                    return self.error(400,'Alleen PDF tot 2 MB met geldige PDF-header toegestaan')
                with db() as c:
                    if not c.execute('SELECT 1 FROM clients WHERE id=? AND therapist_id=?',(cid,u['therapist_id'])).fetchone():return self.error(403,'Niet uw patiënt')
                    c.execute('INSERT INTO care_documents(client_id,therapist_id,title,filename,content,shared_with_patient,created_at) VALUES(?,?,?,?,?,?,?)',(cid,u['therapist_id'],title,filename,content,shared,now()))
                    audit(c,u,'PDF_UPLOADED',f'client {cid}; bytes {len(content)}; gedeeld={shared}')
                return self.json(200,{'ok':True})
            if p=='/api/users':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                role=clean(d.get('role'),20);email=clean(d.get('email'),120).lower();username=clean(d.get('username'),60).lower();password=str(d.get('password',''));name=clean(d.get('display_name'),90)
                if role not in ROLES or not email or '@' not in email or not username or not name or len(password)<12:return self.error(400,'Controleer rol, e-mail, gebruikersnaam, naam en wachtwoord (minimaal 12 tekens)')
                tid=cid=None
                with db() as c:
                    if role=='therapist':
                        tid=int(d.get('therapist_id') or 0)
                        if not c.execute('SELECT 1 FROM therapists WHERE id=?',(tid,)).fetchone():return self.error(400,'Kies een bestaande behandelaar')
                    if role=='patient':
                        cid=int(d.get('client_id') or 0)
                        if not c.execute('SELECT 1 FROM clients WHERE id=?',(cid,)).fetchone():return self.error(400,'Kies een bestaande cliënt')
                    c.execute('INSERT INTO users(email,username,password_hash,role,display_name,therapist_id,client_id,created_at) VALUES(?,?,?,?,?,?,?,?)',(email,username,hash_password(password),role,name,tid,cid,now()))
                    audit(c,u,'USER_CREATED',f'{role}: {username}')
                return self.json(200,{'ok':True})
            if p=='/api/clients':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                name=clean(d.get('name'),90);lang=clean(d.get('language'),40);spec=clean(d.get('specialty'),50)
                if not all((name,lang,spec)):return self.error(400,'Vul alle velden in')
                with db() as c:c.execute('INSERT INTO clients(name,language,specialty) VALUES(?,?,?)',(name,lang,spec));audit(c,u,'CLIENT_CREATED',name)
                return self.json(200,{'ok':True})
            if p=='/api/therapists':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                name=clean(d.get('name'),90);langs=clean(d.get('languages'),200);spec=clean(d.get('specialty'),50)
                if not all((name,langs,spec)):return self.error(400,'Vul alle velden in')
                with db() as c:c.execute('INSERT INTO therapists(name,languages,specialty,available) VALUES(?,?,?,?)',(name,langs,spec,int(bool(d.get('available')))));audit(c,u,'THERAPIST_CREATED',name)
                return self.json(200,{'ok':True})
            if p=='/api/match':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                cid=int(d.get('client_id'));tid=int(d.get('therapist_id'))
                with db() as c:
                    client=c.execute('SELECT * FROM clients WHERE id=?',(cid,)).fetchone();t=c.execute('SELECT * FROM therapists WHERE id=?',(tid,)).fetchone()
                    if not client or not t:return self.error(404,'Cliënt of behandelaar niet gevonden')
                    if not t['available'] or client['specialty'].casefold()!=t['specialty'].casefold() or client['language'].casefold() not in [x.strip().casefold() for x in t['languages'].split(',')]:return self.error(400,'Taal, specialisatie of beschikbaarheid voldoet niet')
                    c.execute("UPDATE clients SET therapist_id=?,status='Gekoppeld' WHERE id=?",(tid,cid));audit(c,u,'CLIENT_MATCHED',f'client {cid} -> therapist {tid}')
                return self.json(200,{'ok':True})
            if p=='/api/status':
                if u['role']!='admin':return self.error(403,'Alleen ICT-beheerder')
                status=clean(d.get('status'),30);cid=int(d.get('client_id'))
                if status not in ('Nieuw','Wachtlijst','Intake','Gekoppeld','Afgerond'):return self.error(400,'Ongeldige status')
                if status=='Gekoppeld':
                    with db() as c:
                        if not c.execute('SELECT 1 FROM clients WHERE id=? AND therapist_id IS NOT NULL',(cid,)).fetchone():return self.error(400,'Koppel eerst een behandelaar')
                with db() as c:
                    if not c.execute('UPDATE clients SET status=? WHERE id=?',(status,cid)).rowcount:return self.error(404,'Cliënt niet gevonden')
                    audit(c,u,'STATUS_UPDATED',f'client {cid}: {status}')
                return self.json(200,{'ok':True})
            if p=='/api/password':
                old=str(d.get('old_password',''));new=str(d.get('new_password',''))
                if len(new)<12:return self.error(400,'Nieuw wachtwoord moet minimaal 12 tekens bevatten')
                if not check_password(old,u['password_hash']):return self.error(400,'Huidig wachtwoord klopt niet')
                with db() as c:c.execute('UPDATE users SET password_hash=? WHERE id=?',(hash_password(new),u['id']));audit(c,u,'PASSWORD_CHANGED','')
                return self.json(200,{'ok':True})
            return self.error(404,'Niet gevonden')
        except sqlite3.IntegrityError:return self.error(409,'E-mail, gebruikersnaam of profiel is al gekoppeld')
        except (ValueError,TypeError,KeyError,json.JSONDecodeError):return self.error(400,'Ongeldige invoer')
        except Exception:return self.error(500,'Interne fout')

if __name__=='__main__':
    setup()
    try:server=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError:
        print('Poort 8765 is al in gebruik. Sluit de vorige demo en probeer opnieuw.');raise SystemExit(1)
    print(f'Ocho Zorg-portaal: http://{HOST}:{PORT}')
    threading.Timer(1,lambda:webbrowser.open(f'http://{HOST}:{PORT}')).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
