"""Dropout-risk parent alert server.

Receives Medium/High risk students from the web page, emails each parent a warning,
and tracks Sent / Seen / Replied. Configure with environment variables (see .env.example).
"""
import base64, hmac, imaplib, os, re, smtplib, sqlite3, ssl, time, uuid
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from functools import wraps
from html import escape

from flask import Flask, Response, jsonify, request

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def need(name):
    value = os.getenv(name)
    if not value:
        raise SystemExit(f"Missing environment variable {name}. See .env.example")
    return value

SMTP_USER = need("SMTP_USER")          # sending account, e.g. college.alerts@gmail.com
SMTP_PASS = need("SMTP_PASS")          # Gmail app password (NOT your normal password)
API_KEY = need("API_KEY")              # secret staff type into the web page
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:5000").rstrip("/")
FROM_NAME = os.getenv("FROM_NAME", "College Student Support Team")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",")]
DB_PATH = os.getenv("DB_PATH", "alerts.db")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")

app = Flask(__name__)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

with db() as c:
    c.execute("""create table if not exists alerts(
        token text primary key, name text, email text, level text, msg_id text,
        sent_at real, opened_at real, replied_at real, error text)""")

@app.after_request
def cors(resp):
    origin = request.headers.get("Origin", "")
    if "*" in ALLOWED_ORIGINS or origin in ALLOWED_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = "*" if "*" in ALLOWED_ORIGINS else origin
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp

def authed(fn):
    @wraps(fn)
    def wrapper(*a, **k):
        if not hmac.compare_digest(request.headers.get("X-API-Key", ""), API_KEY):
            return jsonify(error="Wrong access key"), 401
        return fn(*a, **k)
    return wrapper

def status_of(row):
    if row["error"]: return "Failed"
    if row["replied_at"]: return "Replied"
    if row["opened_at"]: return "Seen by parent"
    return "Sent"

def build(s, token):
    name, level = s["name"], s["level"]
    reasons = [str(x) for x in s.get("reasons", [])][:10]
    actions = [str(x) for x in s.get("actions", [])][:10]
    subject = f"Warning: {name} is at {level.lower()} risk of dropping out"
    text = (f"Dear Parent/Guardian,\n\nThis is a warning from the college about {name}, who is currently "
            f"at {level} risk of dropping out.\n\nReasons:\n" + "\n".join("- " + r for r in reasons) +
            "\n\nWhat we can do together:\n" + "\n".join("- " + a for a in actions) +
            f"\n\nPlease reply to this email to confirm that you have seen it, or contact the college mentor.\n\nRegards,\n{FROM_NAME}")
    li = lambda xs: "".join(f"<li>{escape(x)}</li>" for x in xs)
    html = (f"<p>Dear Parent/Guardian,</p><p>This is a warning from the college about <b>{escape(name)}</b>, "
            f"who is currently at <b>{escape(level)} risk</b> of dropping out.</p><p><b>Reasons</b></p><ul>{li(reasons)}</ul>"
            f"<p><b>What we can do together</b></p><ul>{li(actions)}</ul>"
            f"<p>Please reply to this email to confirm that you have seen it, or contact the college mentor.</p>"
            f"<p>Regards,<br>{escape(FROM_NAME)}</p><img src=\"{PUBLIC_URL}/t/{token}.gif\" width=\"1\" height=\"1\" alt=\"\">")
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, s["parent_email"]
    msg["From"] = formataddr((FROM_NAME, SMTP_USER))
    msg["Date"] = formatdate(localtime=True)
    mid = make_msgid(domain=SMTP_USER.split("@")[-1])
    msg["Message-ID"] = mid
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    return msg, mid

@app.get("/")
def health():
    return jsonify(ok=True)

@app.post("/send-alerts")
@authed
def send_alerts():
    data = request.get_json(force=True, silent=True) or {}
    students = (data.get("students") or [])[:200]
    results = []
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(SMTP_USER, SMTP_PASS)
        for s in students:
            name = str(s.get("name", "")).strip()
            to = str(s.get("parent_email", "")).strip()
            if not name or not EMAIL_RE.match(to) or s.get("level") not in ("Medium", "High"):
                results.append({"name": name, "status": "Failed", "error": "Invalid name, email or level"})
                continue
            s["name"], s["parent_email"] = name, to
            with db() as c:
                dup = c.execute("select 1 from alerts where lower(name)=? and lower(email)=? and error is null",
                                (name.lower(), to.lower())).fetchone()
            if dup and not data.get("resend"):
                results.append({"name": name, "status": "Sent", "note": "already sent earlier"})
                continue
            token = uuid.uuid4().hex
            msg, mid = build(s, token)
            try:
                smtp.send_message(msg); err = None
            except Exception as e:
                err = str(e)[:200]
            with db() as c:
                c.execute("insert into alerts values(?,?,?,?,?,?,?,?,?)",
                          (token, name, to, s["level"], mid, time.time(), None, None, err))
            results.append({"name": name, "status": "Failed" if err else "Sent", "error": err})
            time.sleep(0.5)
    return jsonify(results=results)

@app.get("/t/<token>.gif")
def track(token):
    with db() as c:
        c.execute("update alerts set opened_at=coalesce(opened_at,?) where token=?", (time.time(), token))
    return Response(GIF, mimetype="image/gif", headers={"Cache-Control": "no-store"})

@app.post("/check-replies")
@authed
def check_replies():
    with db() as c:
        rows = c.execute("select token,msg_id,name,email from alerts where replied_at is null and error is null").fetchall()
    found = 0
    try:
        m = imaplib.IMAP4_SSL(IMAP_HOST)
        m.login(SMTP_USER, SMTP_PASS)
        m.select("INBOX", readonly=True)
        for r in rows:
            typ, d = m.search(None, "HEADER", "In-Reply-To", f'"{r["msg_id"]}"')
            hit = typ == "OK" and d[0].split()
            if not hit:   # fallback: a reply from that parent whose subject mentions the student
                typ, d = m.search(None, "FROM", f'"{r["email"]}"', "SUBJECT", f'"{r["name"]}"')
                hit = typ == "OK" and d[0].split()
            if hit:
                with db() as c:
                    c.execute("update alerts set replied_at=? where token=?", (time.time(), r["token"]))
                found += 1
        m.logout()
    except Exception as e:
        return jsonify(error=f"Could not read the inbox: {e}"), 502
    return jsonify(new_replies=found)

@app.get("/status")
@authed
def status():
    with db() as c:
        rows = c.execute("select * from alerts order by sent_at").fetchall()
    return jsonify(statuses={r["name"].lower(): status_of(r) for r in rows})  # latest row wins

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
