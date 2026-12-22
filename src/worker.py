"""Cloudflare Python Worker: Flask + D1, using the original assignment rules."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time

from flask import Flask, jsonify, request, make_response
from js import crypto, Uint8Array, fetch
from pyodide.ffi import run_sync, to_js
from workers import wsgi
from kurallar import (BASLANGIC_KOTA, GIRIS_HAKKI, dogrulama, isim_gecerli,
                      kagit_hesapla, parola_gecerli, rakam_mi)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16384
SESSION = "__Host-portal_session"
CSRF = "__Host-portal_csrf"
# Cloudflare Web Crypto limits PBKDF2 to 100,000 iterations.
# A separate secret pepper protects against offline guesses after a DB-only leak.
ITERATIONS = 100000
RESET_TTL = 1200
RESET_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def env():
    return request.environ["workers.env"]


def get_env(name, default=""):
    try:
        value = getattr(env(), name)
        if value is None or str(value) in ("undefined", "null"):
            return default
        return str(value)
    except AttributeError:
        return default


def now():
    return int(time.time())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def token():
    return secrets.token_urlsafe(32)


def stmt(sql, *args):
    query = env().DB.prepare(sql)
    return query.bind(*args) if args else query


def execute(sql, *args):
    return run_sync(stmt(sql, *args).run())


def query(sql, *args):
    result = run_sync(stmt(sql, *args).all())
    # The SDK converts D1 results to a Python list on current Workers.
    records = result.results
    return records if isinstance(records, list) else records.to_py()


def row(sql, *args):
    result = query(sql, *args)
    return result[0] if result else None


def bytes_js(data):
    return Uint8Array.new(to_js(list(data)))


def pbkdf(password, salt, iterations=ITERATIONS):
    pepper = get_env("PW_PEPPER")
    if not pepper:
        raise RuntimeError("Password pepper not configured")
    material = hmac.new(pepper.encode(), password.encode(), hashlib.sha256).digest()
    key = run_sync(crypto.subtle.importKey("raw", bytes_js(material),
                   "PBKDF2", False, to_js(["deriveBits"])))
    params = json.dumps({"name": "PBKDF2", "iterations": iterations, "hash": "SHA-256"})
    from js import JSON
    settings = JSON.parse(params)
    settings.salt = bytes_js(salt)
    bits = run_sync(crypto.subtle.deriveBits(settings, key, 256))
    return bytes(Uint8Array.new(bits).to_py())


def password_hash(password):
    salt = secrets.token_bytes(16)
    computed = pbkdf(password, salt)
    return f"pbkdf2-sha256${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(computed).decode()}"


def password_matches(password, encoded):
    try:
        _, iterations, salt, expected = encoded.split("$")
        computed = pbkdf(password, base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(computed, base64.b64decode(expected))
    except (ValueError, TypeError):
        return False


def fail(message, status=400, **extra):
    return jsonify(ok=False, message=message, **extra), status


def body():
    value = request.get_json(silent=True)
    return value if isinstance(value, dict) else {}


def email_valid(value):
    return isinstance(value, str) and len(value) <= 254 and bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value))


def set_cookie(response, name, value, age):
    response.set_cookie(name, value, max_age=age, secure=True, httponly=True, samesite="Strict", path="/")


def remove_cookie(response, name):
    response.delete_cookie(name, secure=True, httponly=True, samesite="Strict", path="/")


def auth_response(**extra):
    csrf = token()
    response = jsonify(ok=True, csrf=csrf, **extra)
    set_cookie(response, CSRF, csrf, 4 * 3600)
    return response


def student():
    cookie = request.cookies.get(SESSION, "")
    if not cookie or len(cookie) > 128:
        return None
    return row("""SELECT st.* FROM students st JOIN sessions ss ON st.id=ss.student_id
                  WHERE ss.digest=? AND ss.expires>? AND ss.auth_version=st.auth_version
                  AND st.attempts<4""", digest(cookie), now())


def limit(action, count, window, identity=None):
    ip = identity if identity is not None else request.headers.get("CF-Connecting-IP", "local")
    stamp = now()
    key = digest(action + "|" + ip)
    record = row("""INSERT INTO throttle(key,until,count) VALUES(?,?,1)
             ON CONFLICT(key) DO UPDATE SET
               count=CASE WHEN until<=? THEN 1 ELSE count+1 END,
               until=CASE WHEN until<=? THEN excluded.until ELSE until END
             RETURNING count""", key, stamp + window, stamp, stamp)
    return record is not None and record["count"] <= count


@app.before_request
def csrf_protection():
    if request.method != "GET":
        current = request.cookies.get(CSRF, "")
        given = request.headers.get("X-CSRF-Token", "")
        origin = request.headers.get("Origin")
        if not current or not given or not hmac.compare_digest(current, given):
            return fail("Oturum doğrulanamadı. Sayfayı yenileyiniz.", 403)
        if origin and origin != get_env("PUBLIC_ORIGIN"):
            return fail("Geçersiz istek kaynağı.", 403)


@app.after_request
def response_headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.get("/health")
def health():
    result = row("SELECT 1 AS ok")
    return jsonify(ok=bool(result and result["ok"] == 1))


@app.get("/api/state")
def state():
    return auth_response(authenticated=bool(student()))


@app.post("/api/register")
def register():
    data = body()
    first, last, number, email, password, answer = [data.get(key, "") for key in
        ("first_name", "last_name", "number", "email", "password", "answer")]
    if not isim_gecerli(first) or not isim_gecerli(last):
        return fail("Ad ve soyad yalnızca harf ve boşluk içermelidir.")
    if not rakam_mi(number) or len(number) > 64:
        return fail("Okul numarası yalnızca rakamlardan oluşmalıdır.")
    if not email_valid(email):
        return fail("Geçerli e-posta adresi giriniz.")
    if not parola_gecerli(password):
        return fail("Parola 8–128 karakter ve en az bir rakam içermelidir.")
    if not rakam_mi(answer) or len(answer) > 64 or int(answer) != dogrulama(number):
        return fail("Doğrulama başarısız. Parolanızı yeniden belirleyiniz.", clear_password=True)
    if not limit("register", 8, 3600):
        return fail("Çok fazla kayıt isteği. Daha sonra tekrar deneyiniz.", 429)
    if row("SELECT id FROM students WHERE number=? OR email=?", number, email.lower()):
        return fail("Bu okul numarası veya e-posta adresi kayıtlı olabilir.", 409)
    try:
        execute("""INSERT INTO students(first_name,last_name,number,email,password_hash)
                   VALUES(?,?,?,?,?)""", first.strip(), last.strip(), number, email.lower(), password_hash(password))
    except Exception:
        app.logger.exception("Registration failed")
        return fail("Kayıt tamamlanamadı. Bilgileri kontrol ediniz.", 409)
    return jsonify(ok=True, message="Kayıt tamamlandı. Parolanızla giriş yapabilirsiniz.")


@app.post("/api/login")
def login():
    data = body()
    number, password = data.get("number"), data.get("password")
    if not rakam_mi(number) or len(number) > 64 or not isinstance(password, str) or len(password) > 128:
        return fail("Okul numarası veya parola geçersiz.", 401)
    if not limit("login", 20, 300):
        return fail("Çok fazla deneme. Birkaç dakika sonra tekrar deneyiniz.", 429)
    account = row("SELECT * FROM students WHERE number=?", number)
    if not account:
        return fail("Okul numarası veya parola geçersiz.", 401)
    if account["attempts"] >= GIRIS_HAKKI:
        return fail("Parola bloke oldu. E-posta ile sıfırlayınız.", 423, blocked=True)
    if not password_matches(password, account["password_hash"]):
        result = row("""UPDATE students SET attempts=MIN(attempts+1,4)
                         WHERE id=? AND auth_version=? RETURNING attempts""",
                     account["id"], account["auth_version"])
        remaining = GIRIS_HAKKI - result["attempts"] if result else 0
        return fail("Parola bloke oldu. E-posta ile sıfırlayınız." if remaining <= 0 else
                    f"Yanlış parola. Kalan deneme hakkı: {remaining}",
                    423 if remaining <= 0 else 401, blocked=remaining <= 0)
    confirmed = row("""UPDATE students SET attempts=0
           WHERE id=? AND auth_version=? AND attempts<4 RETURNING id,auth_version""",
           account["id"], account["auth_version"])
    if not confirmed:
        return fail("Hesap durumu değişti. Yeniden giriş yapınız.", 401)
    old = request.cookies.get(SESSION, "")
    if old:
        execute("DELETE FROM sessions WHERE digest=?", digest(old))
    secret = token()
    execute("INSERT INTO sessions(digest,student_id,auth_version,expires) VALUES(?,?,?,?)",
            digest(secret), confirmed["id"], confirmed["auth_version"], now()+14400)
    response = auth_response()
    set_cookie(response, SESSION, secret, 14400)
    return response


@app.post("/api/logout")
def logout():
    old = request.cookies.get(SESSION, "")
    if old:
        execute("DELETE FROM sessions WHERE digest=?", digest(old))
    response = auth_response()
    remove_cookie(response, SESSION)
    return response


@app.get("/api/dashboard")
def dashboard():
    account = student()
    if not account:
        return fail("Giriş yapınız.", 401)
    uid = account["id"]
    stats = row("""SELECT COUNT(*) AS jobs, COALESCE(SUM(pages*copies),0) AS pages,
                   COALESCE(SUM(sheets),0) AS sheets FROM print_jobs WHERE student_id=?""", uid)
    history = query("""SELECT pages,copies,mode,sheets,created FROM print_jobs
                      WHERE student_id=? ORDER BY id DESC LIMIT 50""", uid)
    return jsonify(ok=True, student={key: account[key] for key in
                   ("first_name","last_name","number","quota")}, stats=stats, history=history)


@app.post("/api/print")
def print_job():
    account = student()
    if not account:
        return fail("Giriş yapınız.", 401)
    data = body()
    pages, copies, mode = data.get("pages"), data.get("copies"), data.get("mode")
    try:
        sheets = kagit_hesapla(pages, copies, mode)
    except ValueError as exc:
        return fail(str(exc))
    # Daha fazla kota gerekirse kayıt oluşmaz. Trigger aynı atomik işlemde kotayı düşürür.
    result = row("""INSERT INTO print_jobs(student_id,pages,copies,mode,sheets,created)
                    SELECT id,?,?,?,?,? FROM students WHERE id=? AND quota>=?
                    AND auth_version=? AND attempts<4 RETURNING id""",
                    pages,copies,mode,sheets,now(),account["id"],sheets,account["auth_version"])
    if not result:
        current = row("SELECT quota FROM students WHERE id=?", account["id"])
        return fail(f"Yetersiz kota. Gereken {sheets}, kalan {current['quota']} kâğıt.")
    return jsonify(ok=True, message=f"Yazdırma simülasyonu tamamlandı. {sheets} kâğıt kullanıldı.")


def send_mail(recipient, subject, message):
    from js import JSON
    api_key = get_env("RESEND_API_KEY")
    if not api_key:
        return False
    post = {
        "method": "POST",
        "headers": {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
        "body": json.dumps({"from": "Öğrenci Yazdırma Portalı <" + get_env("MAIL_FROM") + ">",
                            "to": [recipient], "subject": subject, "text": message})
    }
    response = run_sync(fetch("https://api.resend.com/emails", JSON.parse(json.dumps(post))))
    return bool(response.ok)


def send_email(recipient, secret):
    return send_mail(
        recipient,
        "Parolanızı sıfırlayın",
        "Parola sıfırlama bağlantınız 20 dakika geçerlidir ve yalnızca bir kez kullanılabilir.\n\n"
        + get_env("PUBLIC_ORIGIN") + "/#reset=" + secret
        + "\n\nBu işlemi siz başlatmadıysanız e-postayı yok sayınız."
    )


def reset_record(secret):
    if not isinstance(secret, str) or not RESET_TOKEN_PATTERN.fullmatch(secret):
        return None
    return row("""SELECT rt.student_id,rt.version,st.email FROM reset_tokens rt
                  JOIN students st ON st.id=rt.student_id AND st.auth_version=rt.version
                  WHERE rt.digest=? AND rt.expires>?""", digest(secret), now())


@app.post("/api/forgot")
def forgot():
    email = body().get("email")
    if not email_valid(email):
        return fail("Geçerli e-posta adresi giriniz.")
    if not get_env("RESEND_API_KEY"):
        return fail("E-posta hizmeti henüz etkin değil.", 503)
    if not limit("forgot", 5, 3600):
        return fail("Çok fazla istek. Daha sonra tekrar deneyiniz.", 429)
    generic = "Adres kayıtlıysa parola sıfırlama bağlantısı gönderilecektir."
    # Apply the same per-recipient limit whether or not the address exists.
    # A distributed caller cannot flood one mailbox by rotating IP addresses.
    if not limit("forgot-recipient", 3, 3600, email.lower()):
        return jsonify(ok=True, message=generic)
    account = row("""UPDATE students SET last_reset=? WHERE email=? AND last_reset<=?
                      RETURNING id,email,auth_version""", now(),email.lower(),now()-300)
    if not account:
        return jsonify(ok=True, message=generic)
    secret=token()
    execute("DELETE FROM reset_tokens WHERE student_id=?", account["id"])
    execute("INSERT INTO reset_tokens(digest,student_id,expires,version) VALUES(?,?,?,?)",
            digest(secret),account["id"],now()+RESET_TTL,account["auth_version"])
    try:
        delivered=send_email(account["email"], secret)
    except Exception:
        delivered=False
    if not delivered:
        execute("DELETE FROM reset_tokens WHERE digest=?", digest(secret))
    return jsonify(ok=True, message=generic)


@app.post("/api/reset/check")
def check_reset():
    if not limit("reset-check", 20, 300):
        return fail("Çok fazla istek. Birkaç dakika sonra yeniden deneyiniz.", 429)
    if not reset_record(body().get("token")):
        return fail("Bağlantı geçersiz veya süresi dolmuş.", 400, invalid_token=True)
    return jsonify(ok=True)


@app.post("/api/reset")
def reset_password():
    data = body()
    secret, password = data.get("token"), data.get("password")
    if not limit("reset", 10, 300):
        return fail("Çok fazla istek. Birkaç dakika sonra yeniden deneyiniz.", 429)
    if not parola_gecerli(password):
        return fail("Parola 8–128 karakter ve en az bir rakam içermelidir.")
    if password != data.get("confirm_password"):
        return fail("Girdiğiniz parolalar aynı değil.")
    record = reset_record(secret)
    if not record:
        return fail("Bağlantı geçersiz veya süresi dolmuş.", 400, invalid_token=True)
    # auth_version yalnızca bir sıfırlama talebinin başarıyla tamamlanmasını sağlar.
    changed = row("""UPDATE students SET password_hash=?, attempts=0, auth_version=auth_version+1
                     WHERE id=? AND auth_version=? AND EXISTS(
                       SELECT 1 FROM reset_tokens WHERE digest=? AND expires>?)
                     RETURNING id""", password_hash(password),record["student_id"],
                     record["version"],digest(secret),now())
    if not changed:
        return fail("Bağlantı geçersiz veya süresi dolmuş.", 400, invalid_token=True)
    execute("DELETE FROM reset_tokens WHERE student_id=?",record["student_id"])
    execute("DELETE FROM sessions WHERE student_id=?",record["student_id"])
    # An account owner receives a change notification, never the new password.
    try:
        send_mail(record["email"], "Parolanız değiştirildi",
                  "Yazdırma portalı parolanız değiştirildi ve önceki oturumlarınız sonlandırıldı. "
                  "Bu işlem size ait değilse yeni bir parola sıfırlama bağlantısı isteyin.")
    except Exception:
        app.logger.warning("Password change notification failed")
    response = auth_response(message="Parola yenilendi. Yeniden giriş yapabilirsiniz.")
    remove_cookie(response, SESSION)
    return response


Default = wsgi.entrypoint(app)
