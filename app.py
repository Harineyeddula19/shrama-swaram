"""Shrama Swaram - Telugu voice record of daily-wage work, advances, payments and the balance. No API keys."""
import io, os, re, sqlite3
from datetime import date, timedelta
from flask import Flask, Response, jsonify, request, send_from_directory
try:
    from gtts import gTTS  # optional, needs internet but no key
except ImportError:
    gTTS = None

DB = os.environ.get("DB_PATH", "data/shop.db")
app = Flask(__name__, static_folder="static")
PENDING = {}  # one shopkeeper, one pending confirmation (prototype)

NUM = {"ఒక": 1, "ఒక్క": 1, "ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "ఆరు": 6,
       "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40,
       "యాభై": 50, "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80, "తొంభై": 90, "one": 1, "two": 2,
       "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
       "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
       "eighty": 80, "ninety": 90}
HUNDRED = {"వంద", "వందల", "hundred"}
SPLIT = r"[\s,.:;!?₹()]+"


def numbers(text):
    """Digits, Telugu and English number words -> list of ints, in spoken order."""
    out, cur = [], None
    for tok in re.split(SPLIT, text.lower()):
        if tok.isdigit():
            if cur is not None: out.append(cur); cur = None
            out.append(int(tok))
        elif tok in HUNDRED:
            cur = (cur or 1) * 100
        elif tok in NUM:
            cur = (cur or 0) + NUM[tok]
        elif cur is not None:
            out.append(cur); cur = None
    if cur is not None: out.append(cur)
    return out


def has(t, *words): return any(w in t for w in words)
def rs(x): return "₹" + (f"{x:,.0f}" if x == int(x) else f"{x:,.2f}")
def fmt(x): return f"{x:g}"
def dl(d): return "అర్ధ రోజు" if d == 0.5 else ("1 రోజు" if d == 1 else f"{fmt(d)} రోజులు")


def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c


def run(sql, args=()):
    c = db(); rows = c.execute(sql, args).fetchall(); c.commit(); c.close(); return rows


def add(day, kind, days, rate, amount):
    run("INSERT INTO entries(day,kind,days,rate,amount) VALUES(?,?,?,?,?)", (day, kind, days, rate, amount))


def init(reset=False):
    os.makedirs(os.path.dirname(DB) or ".", exist_ok=True)
    if reset: run("DROP TABLE IF EXISTS entries")
    run("CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY, day TEXT, kind TEXT, days REAL, rate REAL, amount REAL)")
    if not run("SELECT 1 FROM entries"):  # sample data: (days ago, kind, days, rate or amount)
        for ago, kind, d, v in [(12, "work", 1, 500), (11, "work", 1, 500), (10, "advance", 0, 1000), (9, "work", 1, 500),
                                (8, "work", 1, 500), (7, "work", .5, 500), (6, "payment", 0, 1500), (5, "work", 1, 600),
                                (4, "work", 1, 600), (3, "work", 1, 600), (2, "advance", 0, 500)]:
            day = (date.today() - timedelta(days=ago)).isoformat()
            add(day, kind, d, v, d * v) if kind == "work" else add(day, kind, 0, 0, v)


def breakdown():
    """Everything the balance is made of: work grouped by rate, advances, payments."""
    groups = [dict(days=r["d"], rate=r["rate"], amount=r["a"]) for r in
              run("SELECT rate, SUM(days) d, SUM(amount) a FROM entries WHERE kind='work' GROUP BY rate ORDER BY rate")]
    def total(kind):
        r = run("SELECT COALESCE(SUM(amount),0) a, COUNT(*) n FROM entries WHERE kind=?", (kind,))[0]
        return r["a"], r["n"]
    (adv, n_adv), (pay, n_pay) = total("advance"), total("payment")
    earned = sum(g["amount"] for g in groups)
    return dict(groups=groups, days=sum(g["days"] for g in groups), earned=earned, advances=adv, n_adv=n_adv,
                payments=pay, n_pay=n_pay, balance=earned - adv - pay)


def phrase(bal):
    if bal > 0: return f"ఇప్పుడు మీకు {rs(bal)} రావాలి."
    if bal < 0: return f"మీరు సంపాదించిన దానికంటే {rs(-bal)} ఎక్కువ తీసుకున్నారు."
    return "లెక్క సరిపోయింది, మీకు ఏమీ రావలసింది లేదు."


def explain(b):
    """Spoken, step-by-step reason for the balance."""
    if not b["groups"]: return "ఇంకా పని ఎంట్రీలు లేవు."
    out = [f"మీరు మొత్తం {dl(b['days'])} పని చేశారు."]
    out += [f"{dl(g['days'])}, రోజుకు {rs(g['rate'])} చొప్పున {rs(g['amount'])}." for g in b["groups"]]
    out.append(f"మొత్తం సంపాదన {rs(b['earned'])}.")
    if b["advances"]: out.append(f"అడ్వాన్స్‌లు {rs(b['advances'])}, {b['n_adv']} సార్లు తీసుకున్నారు. అవి తీసేయాలి.")
    if b["payments"]: out.append(f"ఇప్పటివరకు {rs(b['payments'])} చెల్లింపులు అందాయి. అవి కూడా తీసేయాలి.")
    out.append(f"{rs(b['earned'])} నుండి {rs(b['advances'] + b['payments'])} తీసేస్తే {rs(abs(b['balance']))} మిగులుతుంది.")
    return " ".join(out) + " " + phrase(b["balance"]).replace("ఇప్పుడు ", "కాబట్టి ")


def state():
    return dict(b=breakdown(), ledger=[dict(r) for r in run("SELECT * FROM entries ORDER BY day DESC, id DESC LIMIT 12")])


def last_rate():
    r = run("SELECT rate FROM entries WHERE kind='work' ORDER BY day DESC, id DESC LIMIT 1")
    return r[0]["rate"] if r else 0


def confirm_text():
    p = PENDING; when = {0: "ఈ రోజు ", 1: "నిన్న "}.get(p.get("ago", 0), "")
    if p["type"] == "work":
        return f"{when}{dl(p['days'])} పని, రోజుకు {rs(p['rate'])}, మొత్తం {rs(p['days'] * p['rate'])}. సరేనా?"
    if p["type"] == "advance": return f"అడ్వాన్స్ {rs(p['amount'])} తీసుకున్నారు. సరేనా?"
    return f"{rs(p['amount'])} చెల్లింపు అందింది. సరేనా?"


def commit():
    p = dict(PENDING); PENDING.clear()
    day = (date.today() - timedelta(days=p.get("ago", 0))).isoformat()
    if p["type"] == "work": add(day, "work", p["days"], p["rate"], p["days"] * p["rate"])
    else: add(day, p["type"], 0, 0, p["amount"])
    return "సేవ్ అయింది. " + phrase(breakdown()["balance"])


def handle(t):
    nums = numbers(t)
    if PENDING:
        if has(t, "కాదు", "వద్దు") or re.search(r"\bno\b", t):
            if nums:  # spoken correction: "రెండు కాదు, మూడు" or "కాదు, 600"
                if PENDING["type"] == "work":
                    big = [n for n in nums if n >= 50]
                    if big: PENDING["rate"] = big[-1]
                    else: PENDING["days"] = nums[-1]
                else: PENDING["amount"] = nums[-1]
                return confirm_text()
            PENDING.clear(); return "సరే, రద్దు చేశాను."
        if has(t, "అవును", "సరే", "yes", "ok"): return commit()
        PENDING.clear()  # a new command replaces the old question
    if has(t, "వెనక్కి", "undo"):
        last = run("SELECT id FROM entries ORDER BY id DESC LIMIT 1")
        if not last: return "వెనక్కి తీసుకోవడానికి ఏమీ లేదు."
        run("DELETE FROM entries WHERE id=?", (last[0]["id"],)); return "చివరి ఎంట్రీ రద్దు చేశాను."
    if has(t, "ఎన్ని రోజులు", "how many days"):
        d = run("SELECT COALESCE(SUM(days),0) d FROM entries WHERE kind='work' AND day>=?",
                (date.today().replace(day=1).isoformat(),))[0]["d"]
        return f"ఈ నెల మొత్తం {dl(d)} పని చేశారు." if d else "ఈ నెల ఇంకా పని ఎంట్రీలు లేవు."
    if has(t, "బాకీ", "రావాలి", "బ్యాలెన్స్", "balance", "owe", "లెక్క"): return explain(breakdown())
    if has(t, "అడ్వాన్స్", "advance"):
        if not nums: return "ఎంత మొత్తం?"
        PENDING.update(type="advance", amount=nums[-1]); return confirm_text()
    if has(t, "ఇచ్చారు", "ఇచ్చాడు", "చెల్లించారు", "వచ్చాయి", "వచ్చింది", "received", "paid"):
        if not nums: return "ఎంత మొత్తం?"
        PENDING.update(type="payment", amount=nums[-1]); return confirm_text()
    if has(t, "పని", "వెళ్ళాను", "వెళ్లాను", "worked", "work"):
        big, small = [n for n in nums if n >= 50], [n for n in nums if n < 50]
        rate = big[0] if big else last_rate()
        if not rate: return "రోజు కూలి ఎంత?"
        days = 0.5 if has(t, "అర్ధ", "half") else (small[0] if small else 1)
        PENDING.update(type="work", days=days, rate=rate, ago=1 if has(t, "నిన్న", "yesterday") else 0)
        return confirm_text()
    return "క్షమించండి, అర్థం కాలేదు. ఉదాహరణ: 'ఈ రోజు పనికి వెళ్ళాను, రోజుకు ₹500'."


@app.post("/api/talk")
def talk():
    t = ((request.get_json(silent=True) or {}).get("text") or "").strip()
    reply = handle(t.lower()) if t else "వినిపించలేదు, మళ్ళీ చెప్పండి."
    return jsonify(reply=reply, pending=bool(PENDING), **state())


@app.get("/api/summary")
def summary(): return jsonify(**state())


@app.post("/api/reset")
def reset(): PENDING.clear(); init(True); return jsonify(**state())


@app.get("/api/tts")
def tts():
    """Fallback Telugu voice for devices with no Telugu speech voice installed."""
    text = request.args.get("text", "")[:400]
    if not gTTS or not text: return ("TTS unavailable", 503)
    try:
        buf = io.BytesIO(); gTTS(text, lang="te").write_to_fp(buf)
    except Exception: return ("TTS unavailable", 503)
    return Response(buf.getvalue(), mimetype="audio/mpeg")


@app.get("/")
def home(): return send_from_directory("static", "index.html")


init()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
