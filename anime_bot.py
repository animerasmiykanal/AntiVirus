# -*- coding: utf-8 -*-
"""
ANIME RASMIY BOT  -  1-bosqich
O'rnatish (Pydroid 3 -> Pip):  pyTelegramBotAPI
Ishga tushirish: TOKEN va OWNER_ID ni to'ldiring, faylni Run qiling.
"""
import telebot, sqlite3, json, time, threading, html
from telebot import types

# ===================== SOZLAMALAR =====================
TOKEN = "9126949917:AAEdhXGLNu2mYeOsAnMORJ2Y1hUAspLS87Q"
OWNER_ID = 8974502192                 # haqiqiy ega (o'zingizning Telegram ID)
MAIN_CHANNEL = "@Anime_Rasmiy_Uz"    # asosiy kanal
DB = "anime_bot.db"
# ======================================================

bot = telebot.TeleBot(TOKEN, parse_mode="HTML", threaded=True)
lock = threading.RLock()
db = sqlite3.connect(DB, check_same_thread=False)
db.row_factory = sqlite3.Row
st = {}  # foydalanuvchi holatlari: {uid: {"s": qadam, "d": {...}}}
esc = html.escape
ICON = {"anime": "🎌", "kino": "🎥", "multfilm": "🧸"}
TNAME = {"anime": "Anime", "kino": "Kino", "multfilm": "Multfilm"}
MENU = {"🎌 Anime": "anime", "🎥 Kino": "kino", "🧸 Multfilm": "multfilm"}


def q(sql, args=(), one=False, commit=False):
    with lock:
        cur = db.execute(sql, args)
        if commit:
            db.commit()
            return cur.lastrowid
        rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def init():
    with lock:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, username TEXT,
            balance INTEGER DEFAULT 0, vip_until INTEGER DEFAULT 0, xp INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0, joined INTEGER);
        CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY, role TEXT, direct INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS titles(code INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, name TEXT,
            descr TEXT, genre TEXT, poster TEXT, ptype TEXT, total INTEGER DEFAULT 0,
            status TEXT DEFAULT 'davom', premium INTEGER DEFAULT 0, views INTEGER DEFAULT 0, created INTEGER);
        CREATE TABLE IF NOT EXISTS episodes(id INTEGER PRIMARY KEY AUTOINCREMENT, code INTEGER, num INTEGER,
            ftype TEXT, file TEXT, price INTEGER DEFAULT 0, note TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS force(id INTEGER PRIMARY KEY AUTOINCREMENT, chat TEXT, title_code INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, payload TEXT,
            status TEXT DEFAULT 'kutilmoqda', created INTEGER);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS favs(uid INTEGER, code INTEGER, PRIMARY KEY(uid, code));
        CREATE TABLE IF NOT EXISTS buys(uid INTEGER, code INTEGER, num INTEGER, PRIMARY KEY(uid, code, num));
        CREATE TABLE IF NOT EXISTS hist(uid INTEGER, code INTEGER, num INTEGER, ts INTEGER);
        """)
        db.commit()


def get(k, default=""):
    r = q("SELECT v FROM settings WHERE k=?", (k,), one=True)
    return r["v"] if r else default


def setv(k, v):
    q("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)", (k, str(v)), commit=True)


def ib(text, cb=None, url=None, style=None):
    b = types.InlineKeyboardButton(text, url=url, callback_data=cb)
    if style:
        b.style = style   # primary (ko'k) / success (yashil) / danger (qizil)
    return b


def _style_patch(cls):
    """Tugma rangi (Bot API 9.4): eski kutubxona versiyasida ham ishlashi uchun."""
    orig = cls.to_dict

    def to_dict(self):
        d = orig(self)
        s = getattr(self, "style", None)
        if s:
            d["style"] = s
        return d
    cls.to_dict = to_dict


_style_patch(types.InlineKeyboardButton)
_style_patch(types.KeyboardButton)


# ===================== HUQUQLAR =====================
def role(uid):
    if uid == OWNER_ID:
        return "owner"
    r = q("SELECT role FROM staff WHERE id=?", (uid,), one=True)
    return r["role"] if r else None


def is_staff(uid):      # admin panelga kira oladi
    return role(uid) in ("owner", "admin")


def can_submit(uid):    # kontent qo'sha oladi (muharrir ham)
    return role(uid) is not None


def can_direct(uid):    # tasdiqsiz to'g'ridan-to'g'ri qo'sha oladi
    if uid == OWNER_ID:
        return True
    r = q("SELECT direct FROM staff WHERE id=?", (uid,), one=True)
    return bool(r and r["direct"])


def approvers():
    ids = {OWNER_ID}
    for r in q("SELECT id FROM staff WHERE role='admin'"):
        ids.add(r["id"])
    return ids


# ===================== FOYDALANUVCHI =====================
def reg(u):
    if not q("SELECT 1 FROM users WHERE id=?", (u.id,), one=True):
        q("INSERT INTO users(id,name,username,joined) VALUES(?,?,?,?)",
          (u.id, u.first_name or "", u.username or "", int(time.time())), commit=True)


def banned(uid):
    r = q("SELECT banned FROM users WHERE id=?", (uid,), one=True)
    return bool(r and r["banned"])


def vip_active(uid):
    r = q("SELECT vip_until FROM users WHERE id=?", (uid,), one=True)
    return bool(r and r["vip_until"] > time.time())


def level_of(xp):
    return min(1000, xp // 20 + 1)


def add_xp(uid, n):
    r = q("SELECT xp FROM users WHERE id=?", (uid,), one=True)
    if not r:
        return
    old = level_of(r["xp"])
    q("UPDATE users SET xp=xp+? WHERE id=?", (n, uid), commit=True)
    new = level_of(r["xp"] + n)
    if new > old and new % 5 == 0:   # har 5-darajada 1 kun VIP sovg'a
        base = max(time.time(), q("SELECT vip_until FROM users WHERE id=?", (uid,), one=True)["vip_until"])
        q("UPDATE users SET vip_until=? WHERE id=?", (int(base + 86400), uid), commit=True)
        try:
            bot.send_message(uid, f"🎉 Tabriklaymiz! {new}-darajaga chiqdingiz.\n🎁 Sovg'a: 1 kunlik VIP!")
        except Exception:
            pass


def main_kb(uid):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=3)
    kb.add("🎌 Anime", "🎥 Kino", "🧸 Multfilm")
    kb.add("🔍 Qidiruv", "🔥 Top", "⭐ Sevimlilar")
    kb.add("👤 Profil", "💎 VIP", "ℹ️ Yordam")
    if can_submit(uid):
        kb.add("➕ Kontent qo'shish")
    if is_staff(uid):
        kb.add("⚙️ Admin panel")
    return kb


# ===================== MAJBURIY OBUNA =====================
def not_joined(uid, code=0):
    res = []
    for r in q("SELECT chat FROM force WHERE title_code IN (0,?)", (code,)):
        try:
            m = bot.get_chat_member(r["chat"], uid)
            if m.status in ("left", "kicked"):
                res.append(r["chat"])
        except Exception:
            pass   # bot kanalda admin emas bo'lsa tekshirib bo'lmaydi
    return res


def gate(uid, chat_id, code=0, num=0):
    if is_staff(uid):
        return True
    miss = not_joined(uid, code)
    if not miss:
        return True
    kb = types.InlineKeyboardMarkup(row_width=1)
    for c in miss:
        kb.add(ib(f"📢 {c}", url=f"https://t.me/{c.lstrip('@')}"))
    kb.add(ib("✅ Tekshirish", f"chk:{code}:{num}"))
    bot.send_message(chat_id, "❗️ Davom etish uchun quyidagi kanallarga obuna bo'ling, so'ng «Tekshirish» ni bosing:",
                     reply_markup=kb)
    return False


# ===================== KATALOG =====================
def title_text(t):
    n = q("SELECT COUNT(*) c FROM episodes WHERE code=?", (t["code"],), one=True)["c"]
    tot = f"{n}/{t['total']}" if t["total"] else str(n)
    st_txt = "✅ Tugallangan" if t["status"] == "tugadi" else "⏳ Davom etmoqda"
    prem = "\n💎 Premium" if t["premium"] else ""
    return (f"{ICON.get(t['type'], '🎬')} <b>{esc(t['name'])}</b>\n\n{esc(t['descr'] or '')[:600]}\n\n"
            f"🏷 Janr: {esc(t['genre'] or '-')}\n📌 Holat: {st_txt}{prem}\n"
            f"🎞 Qismlar: {tot}\n🔢 Kod: <code>{t['code']}</code>\n👁 {t['views']}")


def ep_kb(code, uid, page=0):
    eps = q("SELECT num, price FROM episodes WHERE code=? ORDER BY num", (code,))
    kb = types.InlineKeyboardMarkup(row_width=5)
    chunk = eps[page * 30:(page + 1) * 30]
    kb.add(*[ib(("💰" if e["price"] > 0 else "") + str(e["num"]), f"ep:{code}:{e['num']}") for e in chunk])
    nav = []
    if page > 0:
        nav.append(ib("◀️", f"eps:{code}:{page - 1}"))
    if (page + 1) * 30 < len(eps):
        nav.append(ib("▶️", f"eps:{code}:{page + 1}"))
    if nav:
        kb.row(*nav)
    fav = q("SELECT 1 FROM favs WHERE uid=? AND code=?", (uid, code), one=True)
    kb.row(ib("💔 Sevimlidan olish" if fav else "⭐ Sevimlilarga", f"fav:{code}"))
    return kb


def show_title(uid, chat_id, code):
    t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
    if not t:
        bot.send_message(chat_id, "❌ Bunday kod topilmadi.")
        return
    if not gate(uid, chat_id, code):
        return
    kb = ep_kb(code, uid)
    txt = title_text(t)
    try:
        if t["poster"] and t["ptype"] == "video":
            bot.send_video(chat_id, t["poster"], caption=txt, reply_markup=kb)
        elif t["poster"] and t["ptype"] == "animation":
            bot.send_animation(chat_id, t["poster"], caption=txt, reply_markup=kb)
        elif t["poster"]:
            bot.send_photo(chat_id, t["poster"], caption=txt, reply_markup=kb)
        else:
            bot.send_message(chat_id, txt, reply_markup=kb)
    except Exception:
        bot.send_message(chat_id, txt, reply_markup=kb)


def send_file(chat, ftype, fid, caption=None, kb=None):
    if ftype == "document":
        return bot.send_document(chat, fid, caption=caption, reply_markup=kb)
    return bot.send_video(chat, fid, caption=caption, reply_markup=kb)


def send_episode(uid, chat_id, code, num):
    t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
    e = q("SELECT * FROM episodes WHERE code=? AND num=?", (code, num), one=True)
    if not t or not e:
        bot.send_message(chat_id, "❌ Qism topilmadi.")
        return
    if not is_staff(uid):
        if not gate(uid, chat_id, code, num):
            return
        if t["premium"] and not vip_active(uid):
            kb = types.InlineKeyboardMarkup()
            kb.add(ib("💎 VIP olish", "vipmenu"))
            bot.send_message(chat_id, "💎 Bu kontent faqat <b>VIP</b> a'zolar uchun.", reply_markup=kb)
            return
        if e["price"] > 0 and not q("SELECT 1 FROM buys WHERE uid=? AND code=? AND num=?", (uid, code, num), one=True):
            kb = types.InlineKeyboardMarkup()
            kb.add(ib(f"💰 Sotib olish ({e['price']} so'm)", f"buy:{code}:{num}"))
            bot.send_message(chat_id, f"💰 {num}-qism pullik: <b>{e['price']} so'm</b>", reply_markup=kb)
            return
    kb = types.InlineKeyboardMarkup()
    row = []
    if q("SELECT 1 FROM episodes WHERE code=? AND num=?", (code, num - 1), one=True):
        row.append(ib("◀️ Oldingi", f"ep:{code}:{num - 1}"))
    row.append(ib("📋 Qismlar", f"t:{code}"))
    if q("SELECT 1 FROM episodes WHERE code=? AND num=?", (code, num + 1), one=True):
        row.append(ib("Keyingi ▶️", f"ep:{code}:{num + 1}"))
    kb.row(*row)
    cap = (f"🎬 <b>{esc(t['name'])}</b>\n🎞 {num}-qism\n🔢 Kod: {code}\n\n📢 {MAIN_CHANNEL}")
    if e["note"]:
        cap += f"\n\n{esc(e['note'])}"
    send_file(chat_id, e["ftype"], e["file"], cap, kb)
    q("UPDATE titles SET views=views+1 WHERE code=?", (code,), commit=True)
    q("INSERT INTO hist VALUES(?,?,?,?)", (uid, code, num, int(time.time())), commit=True)
    add_xp(uid, 5)


def show_list(chat_id, typ, mode, page, msg=None):
    where, args = ("1=1", []) if typ == "*" else ("type=?", [typ])
    order = "code DESC"
    if mode == "top":
        order = "views DESC"
    elif mode == "all":
        order = "name COLLATE NOCASE ASC"
    elif mode == "done":
        where += " AND status='tugadi'"
    elif mode == "prem":
        where += " AND premium=1"
    elif mode.startswith("g="):
        where += " AND genre LIKE ?"
        args.append("%" + mode[2:] + "%")
    total = q(f"SELECT COUNT(*) c FROM titles WHERE {where}", args, one=True)["c"]
    rows = q(f"SELECT * FROM titles WHERE {where} ORDER BY {order} LIMIT 10 OFFSET ?", args + [page * 10])
    kb = types.InlineKeyboardMarkup(row_width=1)
    for r in rows:
        kb.add(ib(f"{ICON.get(r['type'], '🎬')} {r['name']} · #{r['code']}", f"t:{r['code']}"))
    nav = []
    if page > 0:
        nav.append(ib("◀️ Orqaga", f"sec:{typ}:{mode}:{page - 1}"))
    if (page + 1) * 10 < total:
        nav.append(ib("Keyingi ▶️", f"sec:{typ}:{mode}:{page + 1}"))
    if nav:
        kb.row(*nav)
    if typ != "*":
        kb.add(ib("🔙 Bo'lim", f"secm:{typ}"))
    txt = f"📚 Jami: {total} ta" if rows else "😕 Hozircha hech narsa yo'q."
    if msg:
        try:
            bot.edit_message_text(txt, chat_id, msg.message_id, reply_markup=kb)
            return
        except Exception:
            pass
    bot.send_message(chat_id, txt, reply_markup=kb)


def section_menu(chat_id, typ):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(ib("🆕 Yangilari", f"sec:{typ}:new:0"), ib("🔥 Mashhur", f"sec:{typ}:top:0"),
           ib("📚 Barchasi", f"sec:{typ}:all:0"), ib("✅ Tugallangan", f"sec:{typ}:done:0"),
           ib("💎 Premium", f"sec:{typ}:prem:0"), ib("🏷 Janrlar", f"gen:{typ}"))
    bot.send_message(chat_id, f"{ICON[typ]} <b>{TNAME[typ]}</b> bo'limi.\nNom yoki kod yozib ham qidirishingiz mumkin.",
                     reply_markup=kb)


def search(uid, chat_id, text):
    text = text.strip()
    if text.isdigit():
        if q("SELECT 1 FROM titles WHERE code=?", (int(text),), one=True):
            show_title(uid, chat_id, int(text))
            return
    like = f"%{text}%"
    rows = q("SELECT * FROM titles WHERE name LIKE ? OR genre LIKE ? ORDER BY views DESC LIMIT 15", (like, like))
    if not rows:
        bot.send_message(chat_id, "😕 Hech narsa topilmadi. Boshqa nom, kod yoki janr yozing.")
        return
    kb = types.InlineKeyboardMarkup(row_width=1)
    for r in rows:
        kb.add(ib(f"{ICON.get(r['type'], '🎬')} {r['name']} · #{r['code']}", f"t:{r['code']}"))
    bot.send_message(chat_id, f"🔍 Natijalar: {len(rows)} ta", reply_markup=kb)


# ===================== KONTENT JOYLASH =====================
def next_num(code):
    r = q("SELECT MAX(num) m FROM episodes WHERE code=?", (code,), one=True)
    return (r["m"] or 0) + 1


def apply_payload(p):
    """So'rov yoki to'g'ridan-to'g'ri joylash. Natija matni qaytariladi."""
    kind = p["kind"]
    if kind == "new":
        t = p["title"]
        code = q("INSERT INTO titles(type,name,descr,genre,poster,ptype,total,created) VALUES(?,?,?,?,?,?,?,?)",
                 (t["type"], t["name"], t["descr"], t["genre"], t.get("poster"), t.get("ptype"),
                  t.get("total", 0), int(time.time())), commit=True)
        threading.Thread(target=announce_title, args=(code,), daemon=True).start()
        first = add_eps(code, p["eps"])
        return f"✅ Joylandi!\n🔢 Kod: {code}\n🎞 Qismlar: {len(p['eps'])} ta"
    if kind == "eps":
        code = p["code"]
        if not q("SELECT 1 FROM titles WHERE code=?", (code,), one=True):
            return "❌ Bunday kod yo'q."
        add_eps(code, p["eps"])
        return f"✅ {len(p['eps'])} ta qism qo'shildi (kod {code})."
    if kind == "topup":
        q("UPDATE users SET balance=balance+? WHERE id=?", (p["amount"], p["uid"]), commit=True)
        try:
            bot.send_message(p["uid"], f"✅ Balansingiz {p['amount']} so'mga to'ldirildi.")
        except Exception:
            pass
        return "✅ Balans to'ldirildi."
    if kind == "wish":
        return f"✅ Qabul qilindi: {p['text']}. Shu kontentni joylang."
    return "❌ Noma'lum so'rov."


def add_eps(code, eps):
    if not eps:
        return 0
    first = next_num(code)
    n = first
    for e in eps:   # raqam avtomatik: oxirgi qismdan davom etadi
        q("INSERT INTO episodes(code,num,ftype,file) VALUES(?,?,?,?)", (code, n, e["t"], e["f"]), commit=True)
        n += 1
    threading.Thread(target=announce_eps, args=(code, first, n - 1), daemon=True).start()
    return first


def deep(code, num=None):
    me = bot.get_me().username
    return f"https://t.me/{me}?start=" + (f"w_{code}_{num}" if num else f"t_{code}")


def announce_title(code):
    """Poster alohida post bo'lib kanalga chiqadi (qismlar bilan aralashmaydi)."""
    t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
    ch = get("post_channel", MAIN_CHANNEL)
    kb = types.InlineKeyboardMarkup()
    kb.add(ib("📖 Botda ochish", url=deep(code)))
    cap = title_text(t) + f"\n\n📢 {MAIN_CHANNEL}"
    try:
        if t["poster"] and t["ptype"] == "video":
            bot.send_video(ch, t["poster"], caption=cap, reply_markup=kb)
        elif t["poster"] and t["ptype"] == "animation":
            bot.send_animation(ch, t["poster"], caption=cap, reply_markup=kb)
        elif t["poster"]:
            bot.send_photo(ch, t["poster"], caption=cap, reply_markup=kb)
        else:
            bot.send_message(ch, cap, reply_markup=kb)
    except Exception as ex:
        print("Poster post xatosi:", ex)


def announce_eps(code, first, last):
    t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
    ch = get("post_channel", MAIN_CHANNEL)
    tot = f" ({t['total']} dan)" if t["total"] else ""
    btn = get("post_btn", "▶️ Botda tomosha qilish")
    for n in range(first, last + 1):
        # Kanalga VIDEO chiqmaydi: faqat matn + tugma
        txt = (f"🎬 <b>{esc(t['name'])}</b>\n🎞 {n}-qism{tot}\n🔢 Kod: {code}\n\n📢 Asosiy kanal: {MAIN_CHANNEL}")
        kb = types.InlineKeyboardMarkup()
        kb.add(ib(btn, url=deep(code, n)))
        try:
            bot.send_message(ch, txt, reply_markup=kb)
        except Exception as ex:
            print("Qism post xatosi:", ex)
        time.sleep(3.2)
    if get("notify", "1") == "1":
        rng = f"{first}-qism" if first == last else f"{first}–{last}-qismlar"
        txt = f"🆕 <b>{esc(t['name'])}</b> — {rng} chiqdi!"
        kb = types.InlineKeyboardMarkup()
        kb.add(ib("▶️ Ko'rish", url=deep(code, first)))
        for u in q("SELECT id FROM users WHERE banned=0"):
            try:
                bot.send_message(u["id"], txt, reply_markup=kb)
            except Exception:
                pass
            time.sleep(0.05)


def submit(uid, chat_id, payload):
    if can_direct(uid):
        bot.send_message(chat_id, "⏳ Joylanmoqda...", reply_markup=main_kb(uid))

        def run():
            try:
                bot.send_message(chat_id, apply_payload(payload))
            except Exception as ex:
                bot.send_message(chat_id, f"❌ Xato: {esc(str(ex))}")
        threading.Thread(target=run, daemon=True).start()
        return
    rid = q("INSERT INTO requests(uid,payload,created) VALUES(?,?,?)",
            (uid, json.dumps(payload), int(time.time())), commit=True)
    bot.send_message(chat_id, "📨 So'rovingiz adminga yuborildi. Tasdiqlangach joylanadi.", reply_markup=main_kb(uid))
    notify_request(rid)


def req_summary(rid):
    r = q("SELECT * FROM requests WHERE id=?", (rid,), one=True)
    p = json.loads(r["payload"])
    if p["kind"] == "new":
        s = f"🆕 {TNAME[p['title']['type']]}: <b>{esc(p['title']['name'])}</b>, {len(p['eps'])} ta qism"
    elif p["kind"] == "eps":
        s = f"🎞 Kod {p['code']} ga {len(p['eps'])} ta qism"
    elif p["kind"] == "wish":
        s = f"📩 Anime so'rovi: <b>{esc(p['text'])}</b>"
    else:
        s = f"💳 Balans to'ldirish: {p['amount']} so'm (ID {p['uid']})"
    return f"📝 So'rov #{rid}\n👤 ID: {r['uid']}\n{s}"


def notify_request(rid):
    kb = types.InlineKeyboardMarkup()
    kb.row(ib("✅ Tasdiqlash", f"rq:ok:{rid}"), ib("❌ Rad etish", f"rq:no:{rid}"))
    txt = req_summary(rid)
    r = q("SELECT * FROM requests WHERE id=?", (rid,), one=True)
    p = json.loads(r["payload"])
    for a in approvers():
        try:
            if p["kind"] == "topup" and p.get("photo"):
                bot.send_photo(a, p["photo"], caption=txt, reply_markup=kb)
            else:
                bot.send_message(a, txt, reply_markup=kb)
        except Exception:
            pass


# ===================== ADMIN PANEL =====================
def admin_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(ib("➕ Kontent qo'shish", "add"), ib("🛠 Boshqarish", "a:mgp"),
           ib("📋 Ro'yxat", "a:lst"), ib("📝 So'rovlar", "a:rqs"),
           ib("📢 Majburiy obuna", "a:frc"), ib("📰 Post kanali", "a:pch"),
           ib("📨 Xabar yuborish", "a:bc"), ib("👥 Foydalanuvchilar", "a:usr"),
           ib("✏️ Start matni", "a:stx"), ib("💳 Karta matni", "a:crd"),
           ib("💰 VIP narxlari", "a:vpr"), ib("🔔 Yangi qism xabari", "a:ntf"),
           ib("🔘 Post tugma matni", "a:pbt"), ib("📊 Statistika", "a:stt"),
           ib("💾 Zaxira nusxa", "a:bak"))
    return kb


def add_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(ib("🎌 Yangi anime", "addn:anime"), ib("🎥 Yangi kino", "addn:kino"),
           ib("🧸 Yangi multfilm", "addn:multfilm"), ib("🎞 Mavjud kontentga qism qo'shish", "addn:eps"))
    return kb


def mg_kb(code):
    t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
    kb = types.InlineKeyboardMarkup(row_width=3)
    kb.add(*[ib(("✔️ " if t["type"] == k else "") + TNAME[k], f"mg:type:{code}:{k}") for k in TNAME])
    kb.add(ib("💎 Premium: " + ("ha" if t["premium"] else "yo'q"), f"mg:prem:{code}"),
           ib("📌 Holat: " + ("tugagan" if t["status"] == "tugadi" else "davom"), f"mg:stat:{code}"))
    kb.add(ib("✏️ Nom", f"mg:name:{code}"), ib("📝 Tavsif", f"mg:descr:{code}"),
           ib("🏷 Janr", f"mg:genre:{code}"), ib("🖼 Poster", f"mg:poster:{code}"),
           ib("💰 Qism narxi", f"mg:price:{code}"), ib("📢 Majburiy kanal", f"mg:frc:{code}"),
           ib("🗑 Qism o'chirish", f"mg:delep:{code}"), ib("🔢 Jami qism soni", f"mg:total:{code}"))
    kb.add(ib("❌ Butunlay o'chirish", f"mg:del:{code}"))
    return kb


def user_card(uid):
    u = q("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if not u:
        return None, None
    vip = "ha" if u["vip_until"] > time.time() else "yo'q"
    txt = (f"👤 <b>{esc(u['name'])}</b> @{esc(u['username'] or '-')}\n🆔 {u['id']}\n💰 Balans: {u['balance']}\n"
           f"💎 VIP: {vip}\n⭐ Daraja: {level_of(u['xp'])}\n🚫 Bloklangan: {'ha' if u['banned'] else 'yo`q'}")
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(ib("✅ Blokdan chiqarish" if u["banned"] else "🚫 Bloklash", f"um:ban:{uid}"),
           ib("💰 Balans +/-", f"um:bal:{uid}"), ib("💎 VIP kun berish", f"um:vip:{uid}"))
    return txt, kb


# ===================== BUYRUQLAR =====================
@bot.message_handler(commands=["start"])
def cmd_start(m):
    uid = m.from_user.id
    st.pop(uid, None)
    reg(m.from_user)
    if banned(uid):
        return
    parts = m.text.split(maxsplit=1)
    arg = parts[1] if len(parts) > 1 else ""
    try:
        if arg.startswith("w_"):
            _, c, n = arg.split("_")
            send_episode(uid, m.chat.id, int(c), int(n))
            return
        if arg.startswith("t_"):
            show_title(uid, m.chat.id, int(arg[2:]))
            return
    except Exception:
        pass
    if not gate(uid, m.chat.id):
        return
    txt = get("start_text", "Assalomu alaykum, {name}! 🎌\n<b>Anime Rasmiy</b> botiga xush kelibsiz.\n"
                            "Anime, kino va multfilmlarni shu yerda tomosha qiling!")
    bot.send_message(m.chat.id, txt.replace("{name}", esc(m.from_user.first_name or "")), reply_markup=main_kb(uid))


@bot.message_handler(commands=["admin"])
def cmd_admin(m):
    if is_staff(m.from_user.id):
        bot.send_message(m.chat.id, "⚙️ <b>Admin panel</b>", reply_markup=admin_kb())


@bot.message_handler(commands=["bekor"])
def cmd_cancel(m):
    st.pop(m.from_user.id, None)
    bot.send_message(m.chat.id, "Bekor qilindi.", reply_markup=main_kb(m.from_user.id))


@bot.message_handler(commands=["id"])
def cmd_id(m):
    bot.send_message(m.chat.id, f"🆔 ID: <code>{m.from_user.id}</code>")


@bot.message_handler(commands=["admin_qosh"])
def cmd_admin_add(m):
    if m.from_user.id != OWNER_ID:
        return
    a = m.text.split()
    if len(a) < 3 or not a[1].isdigit() or a[2] not in ("admin", "muharrir"):
        bot.send_message(m.chat.id, "Format: /admin_qosh ID admin|muharrir [tasdiqsiz:1/0]\n"
                                    "admin — panelga kiradi. muharrir — faqat kontent qo'shadi.")
        return
    uid = int(a[1])
    if uid == OWNER_ID:
        return
    direct = int(a[3]) if len(a) > 3 and a[3] in "01" else (1 if a[2] == "admin" else 0)
    q("INSERT OR REPLACE INTO staff(id,role,direct) VALUES(?,?,?)", (uid, a[2], direct), commit=True)
    bot.send_message(m.chat.id, f"✅ {uid} → {a[2]}, tasdiqsiz joylash: {'ha' if direct else 'yo`q'}")


@bot.message_handler(commands=["admin_ol"])
def cmd_admin_del(m):
    if m.from_user.id != OWNER_ID:
        return
    a = m.text.split()
    if len(a) == 2 and a[1].isdigit() and int(a[1]) != OWNER_ID:   # egani olib bo'lmaydi
        q("DELETE FROM staff WHERE id=?", (int(a[1]),), commit=True)
        bot.send_message(m.chat.id, "✅ Olib tashlandi.")


@bot.message_handler(commands=["adminlar"])
def cmd_admins(m):
    if m.from_user.id != OWNER_ID:
        return
    rows = q("SELECT * FROM staff")
    txt = "👑 Ega: " + str(OWNER_ID) + "\n" + "\n".join(
        f"• {r['id']} — {r['role']} (tasdiqsiz: {'ha' if r['direct'] else 'yo`q'})" for r in rows)
    bot.send_message(m.chat.id, txt)


# ===================== HOLATLAR (QADAMLAR) =====================
def ask(cid, text, cancel=True):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("❌ Bekor")
    bot.send_message(cid, text, reply_markup=kb)


def handle_state(m):
    uid = m.from_user.id
    s = st[uid]
    step, d = s["s"], s["d"]
    ct = m.content_type
    txt = (m.text or "").strip()
    cid = m.chat.id

    def need_text():
        if ct != "text":
            bot.send_message(cid, "✍️ Iltimos, matn yuboring.")
            return True
        return False

    # ---- yangi kontent ----
    if step == "name":
        if need_text(): return True
        d["name"] = txt
        s["s"] = "descr"
        ask(cid, "📝 Tavsifini yozing:")
        return True
    if step == "descr":
        if need_text(): return True
        d["descr"] = txt[:700]
        s["s"] = "genre"
        ask(cid, "🏷 Janr(lar)ni vergul bilan yozing (masalan: Jangari, Romantika):")
        return True
    if step == "genre":
        if need_text(): return True
        d["genre"] = txt
        s["s"] = "poster"
        ask(cid, "🖼 Poster yuboring (rasm yoki 5 daqiqagacha video).\nO'tkazish uchun: <b>yo'q</b>")
        return True
    if step == "poster":
        if ct == "text" and txt.lower() in ("yo'q", "yoq", "yo‘q"):
            pass
        elif ct == "photo":
            d["poster"], d["ptype"] = m.photo[-1].file_id, "photo"
        elif ct == "video":
            if m.video.duration > 300:
                bot.send_message(cid, "⚠️ Poster videosi 5 daqiqadan oshmasligi kerak.")
                return True
            d["poster"], d["ptype"] = m.video.file_id, "video"
        elif ct == "animation":
            d["poster"], d["ptype"] = m.animation.file_id, "animation"
        else:
            bot.send_message(cid, "Rasm/video yuboring yoki «yo'q» deb yozing.")
            return True
        s["s"] = "total"
        ask(cid, "🔢 Jami nechta qism bo'ladi? (raqam, bilmasangiz 0)")
        return True
    if step == "total":
        if not txt.isdigit():
            bot.send_message(cid, "Raqam yozing.")
            return True
        d["total"] = int(txt)
        s["s"] = "eps"
        d["eps"] = []
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.add("✅ Tayyor", "❌ Bekor")
        bot.send_message(cid, "🎞 Endi qismlarni ketma-ket yuboring (video yoki fayl). "
                              "Raqamlar avtomatik 1,2,3... bo'ladi.\nTugatgach «✅ Tayyor» ni bosing.", reply_markup=kb)
        return True
    if step == "eps_code":
        if not txt.isdigit() or not q("SELECT 1 FROM titles WHERE code=?", (int(txt),), one=True):
            bot.send_message(cid, "❌ Bunday kod yo'q. Qayta yozing.")
            return True
        d["code"], d["eps"] = int(txt), []
        s["s"] = "eps"
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.add("✅ Tayyor", "❌ Bekor")
        nn = next_num(int(txt))
        bot.send_message(cid, f"🎞 Qismlarni yuboring. Raqam {nn}-qismdan davom etadi.\nTugatgach «✅ Tayyor».",
                         reply_markup=kb)
        return True
    if step == "eps":
        if ct == "text" and txt == "✅ Tayyor":
            if not d["eps"]:
                bot.send_message(cid, "Hali qism yuborilmadi.")
                return True
            st.pop(uid)
            if d["kind"] == "new":
                p = {"kind": "new", "title": {k: d.get(k) for k in ("type", "name", "descr", "genre", "poster", "ptype", "total")},
                     "eps": d["eps"]}
                p["title"]["total"] = d.get("total", 0)
            else:
                p = {"kind": "eps", "code": d["code"], "eps": d["eps"]}
            submit(uid, cid, p)
            return True
        if ct == "video":
            d["eps"].append({"t": "video", "f": m.video.file_id})
        elif ct == "document":
            d["eps"].append({"t": "document", "f": m.document.file_id})
        else:
            bot.send_message(cid, "Video yoki fayl yuboring, tugatish uchun «✅ Tayyor».")
            return True
        bot.send_message(cid, f"✅ {len(d['eps'])} ta qabul qilindi")
        return True

    # ---- boshqarish ----
    if step == "mg_code":
        if need_text(): return True
        if not txt.isdigit() or not q("SELECT 1 FROM titles WHERE code=?", (int(txt),), one=True):
            bot.send_message(cid, "❌ Bunday kod yo'q.")
            return True
        st.pop(uid)
        t = q("SELECT * FROM titles WHERE code=?", (int(txt),), one=True)
        bot.send_message(cid, title_text(t), reply_markup=mg_kb(int(txt)))
        bot.send_message(cid, "Tanlang 👆", reply_markup=main_kb(uid))
        return True
    if step == "mg_in":
        code, f = d["code"], d["field"]
        if f in ("name", "descr", "genre"):
            if need_text(): return True
            q(f"UPDATE titles SET {f}=? WHERE code=?", (txt, code), commit=True)
        elif f == "total":
            if not txt.isdigit():
                bot.send_message(cid, "Raqam yozing.")
                return True
            q("UPDATE titles SET total=? WHERE code=?", (int(txt), code), commit=True)
        elif f == "poster":
            if ct == "photo":
                q("UPDATE titles SET poster=?, ptype='photo' WHERE code=?", (m.photo[-1].file_id, code), commit=True)
            elif ct == "video" and m.video.duration <= 300:
                q("UPDATE titles SET poster=?, ptype='video' WHERE code=?", (m.video.file_id, code), commit=True)
            else:
                bot.send_message(cid, "Rasm yoki 5 daqiqagacha video yuboring.")
                return True
        elif f == "price":
            a = txt.split()
            if len(a) == 1 and a[0].isdigit():
                q("UPDATE episodes SET price=? WHERE code=?", (int(a[0]), code), commit=True)
            elif len(a) == 2 and a[0].isdigit() and a[1].isdigit():
                q("UPDATE episodes SET price=? WHERE code=? AND num=?", (int(a[1]), code, int(a[0])), commit=True)
            else:
                bot.send_message(cid, "Format: <code>5000</code> (hammasi) yoki <code>3 5000</code> (3-qism).")
                return True
        elif f == "delep":
            if not txt.isdigit():
                bot.send_message(cid, "Qism raqamini yozing.")
                return True
            q("DELETE FROM episodes WHERE code=? AND num=?", (code, int(txt)), commit=True)
        elif f == "frc":
            if need_text(): return True
            if not add_force(cid, txt, code):
                return True
        st.pop(uid)
        bot.send_message(cid, "✅ Saqlandi.", reply_markup=main_kb(uid))
        bot.send_message(cid, "🛠 Boshqaruv:", reply_markup=mg_kb(code))
        return True

    # ---- sozlamalar ----
    if step == "setv":
        if need_text(): return True
        setv(d["key"], txt)
        st.pop(uid)
        bot.send_message(cid, "✅ Saqlandi.", reply_markup=main_kb(uid))
        return True
    if step == "post_ch":
        if need_text(): return True
        try:
            bot.get_chat(txt)
        except Exception:
            bot.send_message(cid, "❌ Kanal topilmadi yoki bot kanalda admin emas. @username yozing.")
            return True
        setv("post_channel", txt)
        st.pop(uid)
        bot.send_message(cid, "✅ Post kanali o'zgardi.", reply_markup=main_kb(uid))
        return True
    if step == "vpr":
        a = txt.split()
        if len(a) == 2 and a[0] in ("7", "30", "90", "365") and a[1].isdigit():
            setv("vip_" + a[0], a[1])
            st.pop(uid)
            bot.send_message(cid, "✅ Narx saqlandi.", reply_markup=main_kb(uid))
        else:
            bot.send_message(cid, "Format: <code>30 35000</code> (kun va narx). Kunlar: 7, 30, 90, 365")
        return True
    if step == "f_global":
        if need_text(): return True
        if add_force(cid, txt, 0):
            st.pop(uid)
            bot.send_message(cid, "✅ Majburiy kanal qo'shildi.", reply_markup=main_kb(uid))
        return True
    if step == "f_tcode":
        if not txt.isdigit() or not q("SELECT 1 FROM titles WHERE code=?", (int(txt),), one=True):
            bot.send_message(cid, "❌ Kod topilmadi.")
            return True
        s["s"], d["code"] = "f_tchan", int(txt)
        bot.send_message(cid, "Kanal @username ini yozing:")
        return True
    if step == "f_tchan":
        if need_text(): return True
        if add_force(cid, txt, d["code"]):
            st.pop(uid)
            bot.send_message(cid, "✅ Qo'shildi.", reply_markup=main_kb(uid))
        return True
    if step == "bc":
        st.pop(uid)
        users = q("SELECT id FROM users WHERE banned=0")
        bot.send_message(cid, f"📨 {len(users)} ta foydalanuvchiga yuborilmoqda...", reply_markup=main_kb(uid))

        def run():
            ok = 0
            for u in users:
                try:
                    bot.copy_message(u["id"], cid, m.message_id)
                    ok += 1
                except Exception:
                    pass
                time.sleep(0.05)
            bot.send_message(cid, f"✅ Yuborildi: {ok}/{len(users)}")
        threading.Thread(target=run, daemon=True).start()
        return True
    if step == "u_find":
        if not txt.isdigit() or not q("SELECT 1 FROM users WHERE id=?", (int(txt),), one=True):
            bot.send_message(cid, "❌ Foydalanuvchi topilmadi (ID yozing).")
            return True
        st.pop(uid)
        t, kb = user_card(int(txt))
        bot.send_message(cid, t, reply_markup=kb)
        return True
    if step == "u_in":
        a = txt.lstrip("-")
        if not a.isdigit():
            bot.send_message(cid, "Raqam yozing.")
            return True
        n, tid = int(txt), d["uid"]
        if d["field"] == "bal":
            q("UPDATE users SET balance=balance+? WHERE id=?", (n, tid), commit=True)
        else:
            base = max(time.time(), q("SELECT vip_until FROM users WHERE id=?", (tid,), one=True)["vip_until"])
            q("UPDATE users SET vip_until=? WHERE id=?", (int(base + n * 86400), tid), commit=True)
        st.pop(uid)
        bot.send_message(cid, "✅ Bajarildi.", reply_markup=main_kb(uid))
        t, kb = user_card(tid)
        bot.send_message(cid, t, reply_markup=kb)
        return True

    # ---- foydalanuvchi ----
    if step == "search":
        if need_text(): return True
        st.pop(uid)
        search(uid, cid, txt)
        bot.send_message(cid, "👆", reply_markup=main_kb(uid))
        return True
    if step == "topup_amt":
        if not txt.isdigit() or int(txt) < 1000:
            bot.send_message(cid, "Summani raqam bilan yozing (kamida 1000).")
            return True
        d["amount"], s["s"] = int(txt), "topup_pic"
        bot.send_message(cid, f"💳 {get('card_text', 'Karta ma`lumoti hali kiritilmagan.')}\n\n"
                              f"To'lov qilib, <b>chek rasmini</b> yuboring.")
        return True
    if step == "topup_pic":
        if ct != "photo":
            bot.send_message(cid, "Chek rasmini yuboring.")
            return True
        st.pop(uid)
        rid = q("INSERT INTO requests(uid,payload,created) VALUES(?,?,?)",
                (uid, json.dumps({"kind": "topup", "uid": uid, "amount": d["amount"], "photo": m.photo[-1].file_id}),
                 int(time.time())), commit=True)
        bot.send_message(cid, "📨 Chek adminga yuborildi. Tasdiqlangach balans to'ldiriladi.", reply_markup=main_kb(uid))
        notify_request(rid)
        return True
    return False


def add_force(cid, chat, code):
    chat = chat.strip()
    if not chat.startswith("@"):
        bot.send_message(cid, "❌ Kanal @username ko'rinishida bo'lsin.")
        return False
    try:
        bot.get_chat(chat)
    except Exception:
        bot.send_message(cid, "❌ Kanal topilmadi. Botni kanalga admin qiling va qayta yozing.")
        return False
    q("INSERT INTO force(chat,title_code) VALUES(?,?)", (chat, code), commit=True)
    return True


# ===================== QO'SHIMCHA MODUL (extra.py) =====================
try:
    import extra
    extra.setup(globals())
except ImportError:
    print("extra.py topilmadi - faqat asosiy funksiyalar ishlaydi")


# ===================== ASOSIY ROUTER =====================
@bot.message_handler(content_types=["text", "photo", "video", "document", "animation"])
def router(m):
    uid, cid = m.from_user.id, m.chat.id
    reg(m.from_user)
    if banned(uid):
        return
    txt = (m.text or "").strip() if m.content_type == "text" else ""
    if txt == "❌ Bekor":
        st.pop(uid, None)
        bot.send_message(cid, "Bekor qilindi.", reply_markup=main_kb(uid))
        return
    if uid in st and handle_state(m):
        return
    if m.content_type != "text":
        return
    if txt in MENU:
        if gate(uid, cid):
            section_menu(cid, MENU[txt])
    elif txt == "🔥 Top":
        if gate(uid, cid):
            show_list(cid, "*", "top", 0)
    elif txt == "🔍 Qidiruv":
        st[uid] = {"s": "search", "d": {}}
        ask(cid, "🔍 Nom, kod yoki janr yozing:")
    elif txt == "⭐ Sevimlilar":
        rows = q("SELECT t.* FROM favs f JOIN titles t ON t.code=f.code WHERE f.uid=?", (uid,))
        if not rows:
            bot.send_message(cid, "⭐ Sevimlilar bo'sh.")
        else:
            kb = types.InlineKeyboardMarkup(row_width=1)
            for r in rows:
                kb.add(ib(f"{ICON.get(r['type'], '🎬')} {r['name']}", f"t:{r['code']}"))
            bot.send_message(cid, "⭐ Sevimlilaringiz:", reply_markup=kb)
    elif txt == "👤 Profil":
        u = q("SELECT * FROM users WHERE id=?", (uid,), one=True)
        vip = "faol ✅" if vip_active(uid) else "yo'q"
        watched = q("SELECT COUNT(DISTINCT code||'-'||num) c FROM hist WHERE uid=?", (uid,), one=True)["c"]
        favn = q("SELECT COUNT(*) c FROM favs WHERE uid=?", (uid,), one=True)["c"]
        lv = level_of(u["xp"])
        kb = types.InlineKeyboardMarkup()
        kb.add(ib("💳 Balans to'ldirish", "topup"))
        bot.send_message(cid, f"👤 <b>{esc(u['name'])}</b>\n🆔 <code>{uid}</code>\n"
                              f"⭐ Daraja: {lv}/1000 (XP {u['xp']})\n💰 Balans: {u['balance']} so'm\n"
                              f"💎 VIP: {vip}\n🎞 Ko'rilgan qismlar: {watched}\n❤️ Sevimlilar: {favn}", reply_markup=kb)
    elif txt == "💎 VIP":
        vip_menu(uid, cid)
    elif txt == "ℹ️ Yordam":
        bot.send_message(cid, f"ℹ️ Kod yoki nom yozib anime qidiring.\n📢 Kanal: {MAIN_CHANNEL}\n"
                              "Bekor qilish: /bekor")
    elif txt == "➕ Kontent qo'shish" and can_submit(uid):
        bot.send_message(cid, "Nima qo'shamiz?", reply_markup=add_menu_kb())
    elif txt == "⚙️ Admin panel" and is_staff(uid):
        bot.send_message(cid, "⚙️ <b>Admin panel</b>", reply_markup=admin_kb())
    elif not txt.startswith("/"):
        if gate(uid, cid):
            search(uid, cid, txt)


def vip_menu(uid, cid):
    kb = types.InlineKeyboardMarkup(row_width=1)
    default = {"7": 10000, "30": 30000, "90": 80000, "365": 250000}
    for d_, p in default.items():
        price = int(get("vip_" + d_, p))
        kb.add(ib(f"💎 {d_} kun — {price} so'm", f"vip:{d_}:{price}"))
    u = q("SELECT balance FROM users WHERE id=?", (uid,), one=True)
    kb.add(ib("💳 Balans to'ldirish", "topup"))
    bot.send_message(cid, f"💎 <b>VIP obuna</b>\n💰 Balansingiz: {u['balance']} so'm\nTarifni tanlang:", reply_markup=kb)


# ===================== CALLBACKLAR =====================
@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    uid, cid = c.from_user.id, c.message.chat.id
    a = c.data.split(":")
    k = a[0]
    reg(c.from_user)
    if banned(uid):
        return
    try:
        if k == "chk":
            code, num = int(a[1]), int(a[2])
            if not_joined(uid, code):
                bot.answer_callback_query(c.id, "❌ Hali obuna bo'lmadingiz!", show_alert=True)
                return
            bot.answer_callback_query(c.id, "✅ Rahmat!")
            try:
                bot.delete_message(cid, c.message.message_id)
            except Exception:
                pass
            if num:
                send_episode(uid, cid, code, num)
            elif code:
                show_title(uid, cid, code)
            else:
                bot.send_message(cid, "✅ Obuna tasdiqlandi!", reply_markup=main_kb(uid))
            return
        if k == "t":
            bot.answer_callback_query(c.id)
            show_title(uid, cid, int(a[1]))
        elif k == "ep":
            bot.answer_callback_query(c.id)
            send_episode(uid, cid, int(a[1]), int(a[2]))
        elif k == "eps":
            bot.answer_callback_query(c.id)
            bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=ep_kb(int(a[1]), uid, int(a[2])))
        elif k == "fav":
            code = int(a[1])
            if q("SELECT 1 FROM favs WHERE uid=? AND code=?", (uid, code), one=True):
                q("DELETE FROM favs WHERE uid=? AND code=?", (uid, code), commit=True)
                bot.answer_callback_query(c.id, "Sevimlidan olindi")
            else:
                q("INSERT INTO favs VALUES(?,?)", (uid, code), commit=True)
                bot.answer_callback_query(c.id, "⭐ Qo'shildi")
            bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=ep_kb(code, uid))
        elif k == "sec":
            bot.answer_callback_query(c.id)
            show_list(cid, a[1], ":".join(a[2:-1]), int(a[-1]), c.message)
        elif k == "secm":
            bot.answer_callback_query(c.id)
            section_menu(cid, a[1])
        elif k == "gen":
            bot.answer_callback_query(c.id)
            gs = set()
            for r in q("SELECT genre FROM titles WHERE type=?", (a[1],)):
                for g in (r["genre"] or "").split(","):
                    if g.strip():
                        gs.add(g.strip()[:20])
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(*[ib(g, f"sec:{a[1]}:g={g}:0") for g in sorted(gs)[:40]])
            bot.send_message(cid, "🏷 Janrni tanlang:" if gs else "Janrlar hali yo'q.", reply_markup=kb)
        elif k == "buy":
            code, num = int(a[1]), int(a[2])
            e = q("SELECT price FROM episodes WHERE code=? AND num=?", (code, num), one=True)
            u = q("SELECT balance FROM users WHERE id=?", (uid,), one=True)
            if not e:
                return
            if u["balance"] < e["price"]:
                bot.answer_callback_query(c.id, "❌ Balans yetarli emas. Profil → Balans to'ldirish.", show_alert=True)
                return
            q("UPDATE users SET balance=balance-? WHERE id=?", (e["price"], uid), commit=True)
            q("INSERT OR IGNORE INTO buys VALUES(?,?,?)", (uid, code, num), commit=True)
            bot.answer_callback_query(c.id, "✅ Sotib olindi")
            send_episode(uid, cid, code, num)
        elif k == "vipmenu":
            bot.answer_callback_query(c.id)
            vip_menu(uid, cid)
        elif k == "vip":
            days, price = int(a[1]), int(get("vip_" + a[1], a[2]))
            u = q("SELECT balance, vip_until FROM users WHERE id=?", (uid,), one=True)
            if u["balance"] < price:
                bot.answer_callback_query(c.id, "❌ Balans yetarli emas.", show_alert=True)
                return
            base = max(time.time(), u["vip_until"])
            q("UPDATE users SET balance=balance-?, vip_until=? WHERE id=?", (price, int(base + days * 86400), uid), commit=True)
            bot.answer_callback_query(c.id, "✅ VIP faollashdi!", show_alert=True)
        elif k == "topup":
            bot.answer_callback_query(c.id)
            st[uid] = {"s": "topup_amt", "d": {}}
            ask(cid, "💰 Qancha so'm to'ldirmoqchisiz? (raqam)")
        elif k == "add":
            bot.answer_callback_query(c.id)
            if can_submit(uid):
                bot.send_message(cid, "Nima qo'shamiz?", reply_markup=add_menu_kb())
        elif k == "addn":
            if not can_submit(uid):
                return
            bot.answer_callback_query(c.id)
            if a[1] == "eps":
                st[uid] = {"s": "eps_code", "d": {"kind": "eps"}}
                ask(cid, "🔢 Qaysi kodga qism qo'shamiz? (kodni yozing)")
            else:
                st[uid] = {"s": "name", "d": {"kind": "new", "type": a[1]}}
                ask(cid, f"{ICON[a[1]]} Nomini yozing:")
        elif k == "rq":
            if uid not in approvers():
                return
            r = q("SELECT * FROM requests WHERE id=?", (int(a[2]),), one=True)
            if not r or r["status"] != "kutilmoqda":
                bot.answer_callback_query(c.id, "Allaqachon ko'rib chiqilgan.", show_alert=True)
                return
            if a[1] == "ok":
                res = apply_payload(json.loads(r["payload"]))
                q("UPDATE requests SET status='tasdiqlandi' WHERE id=?", (r["id"],), commit=True)
                bot.send_message(r["uid"], "✅ So'rovingiz tasdiqlandi.")
            else:
                res = "❌ Rad etildi."
                q("UPDATE requests SET status='rad' WHERE id=?", (r["id"],), commit=True)
                bot.send_message(r["uid"], "❌ So'rovingiz rad etildi.")
            bot.answer_callback_query(c.id, "Bajarildi")
            bot.send_message(cid, res)
        elif k in ("a", "mg", "um", "fdel") and is_staff(uid):
            admin_cb(c, a)
        else:
            bot.answer_callback_query(c.id)
    except Exception as ex:
        print("CB xato:", ex)
        try:
            bot.answer_callback_query(c.id, "Xatolik yuz berdi")
        except Exception:
            pass


def admin_cb(c, a):
    uid, cid = c.from_user.id, c.message.chat.id
    k = a[0]
    bot.answer_callback_query(c.id)
    if k == "a":
        x = a[1]
        if x == "mgp":
            st[uid] = {"s": "mg_code", "d": {}}
            ask(cid, "🔢 Boshqariladigan kontent kodini yozing:")
        elif x == "lst":
            rows = q("SELECT code,type,name,(SELECT COUNT(*) FROM episodes e WHERE e.code=t.code) n FROM titles t ORDER BY type, code")
            if not rows:
                bot.send_message(cid, "Hozircha kontent yo'q.")
                return
            out, cur = "", ""
            for r in rows:
                line = f"{ICON.get(r['type'], '')} <code>{r['code']}</code> {esc(r['name'])} ({r['n']} qism)\n"
                if len(out) + len(line) > 3800:
                    bot.send_message(cid, out)
                    out = ""
                out += line
            bot.send_message(cid, out)
        elif x == "rqs":
            rows = q("SELECT id FROM requests WHERE status='kutilmoqda' ORDER BY id LIMIT 20")
            if not rows:
                bot.send_message(cid, "📝 Kutilayotgan so'rov yo'q.")
            for r in rows:
                kb = types.InlineKeyboardMarkup()
                kb.row(ib("✅ Tasdiqlash", f"rq:ok:{r['id']}"), ib("❌ Rad etish", f"rq:no:{r['id']}"))
                bot.send_message(cid, req_summary(r["id"]), reply_markup=kb)
        elif x == "frc":
            kb = types.InlineKeyboardMarkup(row_width=1)
            for r in q("SELECT * FROM force"):
                lbl = "umumiy" if r["title_code"] == 0 else f"kod {r['title_code']}"
                kb.add(ib(f"🗑 {r['chat']} ({lbl})", f"fdel:{r['id']}"))
            kb.add(ib("➕ Umumiy kanal qo'shish", "a:fg"), ib("➕ Alohida anime uchun kanal", "a:ft"))
            bot.send_message(cid, "📢 Majburiy obuna kanallari (botni kanalda admin qiling):", reply_markup=kb)
        elif x == "fg":
            st[uid] = {"s": "f_global", "d": {}}
            ask(cid, "Kanal @username ini yozing:")
        elif x == "ft":
            st[uid] = {"s": "f_tcode", "d": {}}
            ask(cid, "Anime/kino kodini yozing:")
        elif x == "pch":
            st[uid] = {"s": "post_ch", "d": {}}
            ask(cid, f"Hozirgi post kanali: {get('post_channel', MAIN_CHANNEL)}\nYangi @kanal yozing (bot admin bo'lsin):")
        elif x == "bc":
            st[uid] = {"s": "bc", "d": {}}
            ask(cid, "📨 Hammaga yuboriladigan xabarni yuboring (matn/rasm/video):")
        elif x == "usr":
            st[uid] = {"s": "u_find", "d": {}}
            ask(cid, "👤 Foydalanuvchi ID sini yozing:")
        elif x == "stx":
            st[uid] = {"s": "setv", "d": {"key": "start_text"}}
            ask(cid, "✏️ Yangi /start matnini yozing. Ismni qo'yish uchun: {name}")
        elif x == "crd":
            st[uid] = {"s": "setv", "d": {"key": "card_text"}}
            ask(cid, "💳 To'lov uchun karta ma'lumotini yozing (raqam, egasi):")
        elif x == "pbt":
            st[uid] = {"s": "setv", "d": {"key": "post_btn"}}
            ask(cid, "🔘 Kanal postidagi tugma matnini yozing (masalan: ▶️ Botda tomosha qilish):")
        elif x == "vpr":
            st[uid] = {"s": "vpr", "d": {}}
            cur = ", ".join(f"{d_} kun={get('vip_' + d_, p)}" for d_, p in
                            {"7": 10000, "30": 30000, "90": 80000, "365": 250000}.items())
            ask(cid, f"💰 Hozirgi narxlar: {cur}\nO'zgartirish: <code>30 35000</code>")
        elif x == "ntf":
            v = "0" if get("notify", "1") == "1" else "1"
            setv("notify", v)
            bot.send_message(cid, "🔔 Yangi qism haqida xabar: " + ("yoqildi ✅" if v == "1" else "o'chirildi ❌"))
        elif x == "stt":
            n = lambda s_, *ar: q(s_, ar, one=True)[0]
            txt = (f"📊 <b>Statistika</b>\n👥 Foydalanuvchilar: {n('SELECT COUNT(*) FROM users')}\n"
                   f"💎 VIP: {n('SELECT COUNT(*) FROM users WHERE vip_until>?', time.time())}\n"
                   f"🚫 Bloklangan: {n('SELECT COUNT(*) FROM users WHERE banned=1')}\n"
                   f"🎌 Anime: {n('SELECT COUNT(*) FROM titles WHERE type=?', 'anime')}\n"
                   f"🎥 Kino: {n('SELECT COUNT(*) FROM titles WHERE type=?', 'kino')}\n"
                   f"🧸 Multfilm: {n('SELECT COUNT(*) FROM titles WHERE type=?', 'multfilm')}\n"
                   f"🎞 Qismlar: {n('SELECT COUNT(*) FROM episodes')}\n"
                   f"📝 Kutilayotgan so'rov: {n('SELECT COUNT(*) FROM requests WHERE status=?', 'kutilmoqda')}")
            bot.send_message(cid, txt)
        elif x == "bak":
            with lock:
                db.commit()
            with open(DB, "rb") as f:
                bot.send_document(cid, f, caption="💾 Zaxira nusxa")
    elif k == "fdel":
        q("DELETE FROM force WHERE id=?", (int(a[1]),), commit=True)
        bot.send_message(cid, "🗑 O'chirildi.")
    elif k == "mg":
        act, code = a[1], int(a[2])
        t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
        if not t:
            return
        if act == "type":
            q("UPDATE titles SET type=? WHERE code=?", (a[3], code), commit=True)
        elif act == "prem":
            q("UPDATE titles SET premium=? WHERE code=?", (0 if t["premium"] else 1, code), commit=True)
        elif act == "stat":
            q("UPDATE titles SET status=? WHERE code=?", ("davom" if t["status"] == "tugadi" else "tugadi", code), commit=True)
        elif act in ("name", "descr", "genre", "poster", "price", "frc", "delep", "total"):
            prompts = {"name": "Yangi nom:", "descr": "Yangi tavsif:", "genre": "Yangi janr(lar):",
                       "poster": "Yangi poster (rasm yoki 5 daqiqagacha video):",
                       "price": "Narx: <code>5000</code> (barcha qism) yoki <code>3 5000</code> (3-qism). Bepul: 0",
                       "frc": "Shu kontent uchun majburiy kanal @username:", "delep": "O'chiriladigan qism raqami:",
                       "total": "Jami qism soni:"}
            st[uid] = {"s": "mg_in", "d": {"code": code, "field": act}}
            ask(cid, prompts[act])
            return
        elif act == "del":
            kb = types.InlineKeyboardMarkup()
            kb.row(ib("✅ Ha, o'chirish", f"mg:delok:{code}"), ib("↩️ Yo'q", f"mg:back:{code}"))
            bot.send_message(cid, f"❗️ «{esc(t['name'])}» va barcha qismlari o'chiriladi. Ishonchingiz komilmi?", reply_markup=kb)
            return
        elif act == "delok":
            q("DELETE FROM episodes WHERE code=?", (code,), commit=True)
            q("DELETE FROM titles WHERE code=?", (code,), commit=True)
            q("DELETE FROM force WHERE title_code=?", (code,), commit=True)
            bot.send_message(cid, "🗑 O'chirildi.")
            return
        t = q("SELECT * FROM titles WHERE code=?", (code,), one=True)
        try:
            bot.edit_message_text(title_text(t), cid, c.message.message_id, reply_markup=mg_kb(code))
        except Exception:
            bot.send_message(cid, title_text(t), reply_markup=mg_kb(code))
    elif k == "um":
        act, tid = a[1], int(a[2])
        if tid == OWNER_ID:
            return
        if act == "ban":
            r = q("SELECT banned FROM users WHERE id=?", (tid,), one=True)
            q("UPDATE users SET banned=? WHERE id=?", (0 if r["banned"] else 1, tid), commit=True)
            t, kb = user_card(tid)
            bot.edit_message_text(t, cid, c.message.message_id, reply_markup=kb)
        else:
            st[uid] = {"s": "u_in", "d": {"uid": tid, "field": act}}
            ask(cid, "Raqam yozing (balans uchun so'm, minus ham mumkin; VIP uchun kun):")


# ===================== ISHGA TUSHIRISH =====================
if __name__ == "__main__":
    init()
    if "refresh_cmds" in globals():
        refresh_cmds()
    else:
        bot.set_my_commands([types.BotCommand("start", "Botni ishga tushirish"),
                             types.BotCommand("id", "ID ni bilish"),
                             types.BotCommand("bekor", "Amalni bekor qilish")])
    print("Bot ishga tushdi...")
    bot.infinity_polling(skip_pending=True, timeout=30)
