# -*- coding: utf-8 -*-
"""
extra.py - 2-bosqich: rangli menyu va qo'shimcha bo'limlar.
anime_bot.py bilan BIR PAPKADA turishi kerak (alohida ishga tushirilmaydi).
"""
import time, random, threading, re, json
from telebot import types, util

try:
    import requests
except ImportError:
    requests = None

CITIES = {"Toshkent": "Tashkent", "Samarqand": "Samarkand", "Buxoro": "Bukhara", "Farg'ona": "Fergana",
          "Andijon": "Andijan", "Namangan": "Namangan", "Qarshi": "Qarshi", "Nukus": "Nukus",
          "Xiva": "Khiva", "Termiz": "Termez", "Jizzax": "Jizzakh", "Guliston": "Gulistan",
          "Navoiy": "Navoi", "Urganch": "Urgench"}
PRAYERS = [("Fajr", "🌅 Bomdod"), ("Sunrise", "☀️ Quyosh"), ("Dhuhr", "🕛 Peshin"),
           ("Asr", "🕒 Asr"), ("Maghrib", "🌇 Shom"), ("Isha", "🌙 Xufton")]
LANGS = {"uz": "🇺🇿 O'zbekcha", "en": "🇬🇧 English", "ru": "🇷🇺 Русский", "tr": "🇹🇷 Türkçe",
         "ar": "🇸🇦 العربية", "de": "🇩🇪 Deutsch", "fr": "🇫🇷 Français", "es": "🇪🇸 Español",
         "ko": "🇰🇷 한국어", "ja": "🇯🇵 日本語", "zh-CN": "🇨🇳 中文"}
MC_CATS = {"mod": "🧩 Modlar", "map": "🗺 Xaritalar", "tex": "🎨 Teksturalar",
           "skin": "👕 Skinlar", "shader": "✨ Shaderlar"}
FORTUNES = ["Bugun omadingiz kulib boqadi 🍀", "Yangi anime topasiz va sevib qolasiz 🎌",
            "Do'stingiz sizni kutilmagan xabar bilan xursand qiladi 💌",
            "Sabr qiling, katta yutuq yaqin ⭐", "Bugun yangi narsa o'rganing, foydasi bor 📚",
            "Tinchlanib dam oling, ertaga kuchli bo'lasiz 🌙"]


def setup(g):
    bot, q, ib, esc, st = g["bot"], g["q"], g["ib"], g["esc"], g["st"]
    is_staff, can_submit, reg, banned = g["is_staff"], g["can_submit"], g["reg"], g["banned"]
    gate, get, add_xp, ask = g["gate"], g["get"], g["add_xp"], g["ask"]

    # ---------- jadvallar ----------
    with g["lock"]:
        g["db"].executescript("""
        CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, chat TEXT, xp INTEGER DEFAULT 0, money INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS task_done(uid INTEGER, tid INTEGER, PRIMARY KEY(uid,tid));
        CREATE TABLE IF NOT EXISTS shop(id INTEGER PRIMARY KEY AUTOINCREMENT, cat TEXT, name TEXT, price INTEGER, vip_days INTEGER DEFAULT 0, content TEXT);
        CREATE TABLE IF NOT EXISTS shop_buy(uid INTEGER, sid INTEGER, PRIMARY KEY(uid,sid));
        CREATE TABLE IF NOT EXISTS mc(id INTEGER PRIMARY KEY AUTOINCREMENT, cat TEXT, name TEXT, ver TEXT, ftype TEXT, file TEXT, downloads INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS shorts(id INTEGER PRIMARY KEY AUTOINCREMENT, file TEXT, caption TEXT, code INTEGER DEFAULT 0, likes INTEGER DEFAULT 0, views INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS short_like(uid INTEGER, sid INTEGER, PRIMARY KEY(uid,sid));
        CREATE TABLE IF NOT EXISTS short_seen(uid INTEGER, sid INTEGER, PRIMARY KEY(uid,sid));
        CREATE TABLE IF NOT EXISTS short_cm(id INTEGER PRIMARY KEY AUTOINCREMENT, sid INTEGER, uid INTEGER, name TEXT, text TEXT);
        CREATE TABLE IF NOT EXISTS contests(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, prize TEXT, chat TEXT, active INTEGER DEFAULT 1, winner INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS contest_u(cid INTEGER, uid INTEGER, PRIMARY KEY(cid,uid));
        CREATE TABLE IF NOT EXISTS cmds(name TEXT PRIMARY KEY, text TEXT);
        CREATE TABLE IF NOT EXISTS dating(uid INTEGER PRIMARY KEY, age INTEGER, gender TEXT, about TEXT);
        CREATE TABLE IF NOT EXISTS prayer(uid INTEGER PRIMARY KEY, city TEXT);
        CREATE TABLE IF NOT EXISTS daily(uid INTEGER PRIMARY KEY, day TEXT);
        """)
        g["db"].commit()

    # ---------- yordamchilar ----------
    def now_uz():
        return time.gmtime(time.time() + 5 * 3600)

    def today():
        t = now_uz()
        return f"{t.tm_year}-{t.tm_mon:02d}-{t.tm_mday:02d}"

    def kb_btn(text, style=None):
        b = types.KeyboardButton(text)
        if style:
            b.style = style          # rangli tugma (Bot API 9.4)
        return b

    def mk(rows):
        kb = types.InlineKeyboardMarkup()
        for r in rows:
            kb.row(*r)
        return kb

    def setst(uid, step, **d):
        st[uid] = {"s": step, "d": d}

    def clear(uid):
        st.pop(uid, None)

    # ---------- menyular (rasmdagi kabi, rangli) ----------
    def main_kb(uid):
        B = kb_btn
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.row(B("🎌 Anime", "primary"), B("🎬 Kino", "primary"), B("🧸 Multfilm", "primary"))
        kb.row(B("🧰 Funksiyalar", "success"))
        kb.row(B("🔎 Qidirish", "danger"), B("🧩 Xizmatlar", "danger"), B("🎬 Shorts", "danger"), B("🌐 Tarjimon", "danger"))
        kb.row(B("📚 Ro'yxat", "primary"), B("⭐ Sevimlilar", "primary"), B("🕘 Ko'rish tarixi", "primary"), B("🏆 Konkurslar", "primary"))
        kb.row(B("🎮 O'yinlar", "success"), B("🕌 Namoz vaqtlari", "success"), B("🎨 Stikerlar", "success"))
        kb.row(B("👤 Profil", "danger"), B("🎯 Vazifalar", "danger"), B("💎 Premium", "danger"), B("💬 Tanishuv", "danger"))
        if can_submit(uid):
            kb.row(B("➕ Kontent qo'shish", "primary"))
        if is_staff(uid):
            kb.row(B("⚙️ Admin panel", "primary"))
        return kb

    def func_kb(uid):
        B = kb_btn
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.row(B("👤 Profil", "danger"), B("🎯 Vazifalar", "danger"), B("💎 Premium", "danger"), B("💬 Tanishuv", "danger"))
        kb.row(B("🌐 Til", "primary"), B("➕ Qo'shish", "primary"), B("📩 Anime so'rash", "primary"), B("❓ Yordam", "primary"))
        kb.row(B("📋 Ro'yxat", "success"), B("🛒 Do'kon", "success"), B("⛏ Minecraft", "success"), B("🎉 Ko'ngilochar", "success"))
        kb.row(B("⌨️ Buyruqlar", "danger"))
        if is_staff(uid):
            kb.row(B("⚙️ Admin panel", "primary"))
        kb.row(B("🔙 Asosiy menu"))
        return kb

    g["main_kb"] = main_kb

    # admin panelga yangi tugmalar
    orig_admin = g["admin_kb"]

    def admin_kb():
        kb = orig_admin()
        kb.add(ib("🎯 Vazifa qo'shish", "x:a:tk"), ib("🗑 Vazifalar", "x:a:tkl"),
               ib("🛒 Do'kon mahsuloti", "x:a:shop"), ib("🎨 Stiker qo'shish", "x:a:stk"),
               ib("🗑 Do'kon/Stiker", "x:a:shl"), ib("⛏ Minecraft fayl", "x:a:mc"),
               ib("🗑 Minecraft", "x:a:mcl"), ib("🎬 Short qo'shish", "x:a:sh"),
               ib("🏆 Konkurs yaratish", "x:a:ct"), ib("🎁 G'olib tanlash", "x:a:ctw"),
               ib("⌨️ Buyruq qo'shish", "x:a:cmd"), ib("🗑 Buyruqlar", "x:a:cmdl"))
        return kb

    g["admin_kb"] = admin_kb

    # ---------- BO'LIMLAR ----------
    # --- Vazifalar ---
    def f_tasks(uid, cid):
        rows = [[ib("🎁 Kunlik bonus (+20 XP)", "x:daily", style="success")]]
        for t in q("SELECT * FROM tasks"):
            done = q("SELECT 1 FROM task_done WHERE uid=? AND tid=?", (uid, t["id"]), one=True)
            rows.append([ib(("✅ " if done else "📌 ") + t["title"] + f" (+{t['xp']} XP)", f"x:tk:{t['id']}")])
        bot.send_message(cid, "🎯 <b>Vazifalar</b>\nBajaring va XP, pul yutib oling. Daraja oshgani sari sovg'alar!",
                         reply_markup=mk(rows))

    # --- Do'kon / Stiker ---
    def f_shop(uid, cid, cat):
        items = q("SELECT * FROM shop WHERE cat=?", (cat,))
        title = "🛒 <b>Do'kon</b>" if cat == "shop" else "🎨 <b>Stikerlar</b>"
        if not items:
            bot.send_message(cid, title + "\nHozircha mahsulot yo'q.")
            return
        rows = [[ib(f"{i['name']} — {i['price']} so'm" if i["price"] else f"{i['name']} — bepul", f"x:sh:{i['id']}")]
                for i in items]
        bot.send_message(cid, title, reply_markup=mk(rows))

    # --- Minecraft ---
    def f_mc(uid, cid):
        rows = [[ib(v, f"x:mc:{k}")] for k, v in MC_CATS.items()]
        bot.send_message(cid, "⛏ <b>Minecraft</b> — modlar, xaritalar, teksturalar. Bo'limni tanlang:", reply_markup=mk(rows))

    # --- Shorts ---
    def short_kb(uid, s):
        liked = q("SELECT 1 FROM short_like WHERE uid=? AND sid=?", (uid, s["id"]), one=True)
        rows = [[ib(("❤️ " if liked else "🤍 ") + str(s["likes"]), f"x:sl:{s['id']}"),
                 ib("💬 Izohlar", f"x:sc:{s['id']}"), ib("⏭ Keyingi", "x:sn")]]
        if s["code"]:
            rows.append([ib("🎬 To'liq ko'rish", f"t:{s['code']}", style="success")])
        return mk(rows)

    def shorts_next(uid, cid):
        if not gate(uid, cid):
            return
        s = q("SELECT * FROM shorts WHERE id NOT IN (SELECT sid FROM short_seen WHERE uid=?) ORDER BY RANDOM() LIMIT 1",
              (uid,), one=True)
        if not s:
            if q("SELECT COUNT(*) c FROM shorts", one=True)["c"] == 0:
                bot.send_message(cid, "🎬 Hozircha shorts yo'q.")
            else:
                bot.send_message(cid, "Hammasini ko'rib chiqdingiz 🎉", reply_markup=mk([[ib("🔄 Qaytadan", "x:sr")]]))
            return
        q("INSERT OR IGNORE INTO short_seen VALUES(?,?)", (uid, s["id"]), commit=True)
        q("UPDATE shorts SET views=views+1 WHERE id=?", (s["id"],), commit=True)
        bot.send_video(cid, s["file"], caption=esc(s["caption"] or ""), reply_markup=short_kb(uid, s))
        add_xp(uid, 1)

    # --- Konkurslar ---
    def f_contests(uid, cid):
        rows = [[ib("🏆 " + c["title"], f"x:ct:{c['id']}")] for c in q("SELECT * FROM contests WHERE active=1")]
        if not rows:
            bot.send_message(cid, "🏆 Hozircha faol konkurs yo'q.")
        else:
            bot.send_message(cid, "🏆 <b>Faol konkurslar</b>", reply_markup=mk(rows))

    # --- O'yinlar ---
    def f_games(uid, cid):
        rows = [[ib("🎲 Zar", "x:g:🎲"), ib("🎯 Dart", "x:g:🎯"), ib("🏀 Basketbol", "x:g:🏀")],
                [ib("⚽ Futbol", "x:g:⚽"), ib("🎳 Boulinq", "x:g:🎳"), ib("🎰 Slot", "x:g:🎰")],
                [ib("🔢 Son topish", "x:guess"), ib("🧠 Matematika", "x:math")],
                [ib("✊ Tosh", "x:rps:tosh"), ib("✌️ Qaychi", "x:rps:qaychi"), ib("🖐 Qog'oz", "x:rps:qogoz")],
                [ib("🔮 Bashorat", "x:fortune")]]
        bot.send_message(cid, "🎮 <b>O'yinlar</b>\nO'ynang va XP yig'ing!", reply_markup=mk(rows))

    # --- Tarjimon ---
    def f_tr(uid, cid):
        items = list(LANGS.items())
        rows = [[ib(items[i][1], f"x:tl:{items[i][0]}")] + ([ib(items[i + 1][1], f"x:tl:{items[i + 1][0]}")] if i + 1 < len(items) else [])
                for i in range(0, len(items), 2)]
        bot.send_message(cid, "🌐 <b>Tarjimon</b>\nQaysi tilga tarjima qilamiz?", reply_markup=mk(rows))

    def translate(text, lang):
        r = requests.get("https://translate.googleapis.com/translate_a/single",
                         params={"client": "gtx", "sl": "auto", "tl": lang, "dt": "t", "q": text}, timeout=12)
        j = r.json()
        return "".join(p[0] for p in j[0] if p and p[0])

    # --- Namoz vaqtlari ---
    pcache = {}

    def ptimes(city):
        key = (city, today())
        if key in pcache:
            return pcache[key]
        for k in list(pcache):
            if k[1] != today():
                del pcache[k]
        r = requests.get("https://api.aladhan.com/v1/timingsByCity",
                         params={"city": city, "country": "Uzbekistan", "method": 3, "school": 1}, timeout=12).json()
        tm = {k: r["data"]["timings"][k][:5] for k, _ in PRAYERS}
        pcache[key] = tm
        return tm

    def f_pray(uid, cid):
        items = list(CITIES)
        rows = [[ib(items[i], f"x:pc:{items[i]}")] + ([ib(items[i + 1], f"x:pc:{items[i + 1]}")] if i + 1 < len(items) else [])
                for i in range(0, len(items), 2)]
        bot.send_message(cid, "🕌 <b>Namoz vaqtlari</b>\nShaharni tanlang:", reply_markup=mk(rows))

    def prayer_loop():
        sent = set()
        while True:
            try:
                t = now_uz()
                hhmm = f"{t.tm_hour:02d}:{t.tm_min:02d}"
                subs = q("SELECT uid, city FROM prayer")
                for city in {s["city"] for s in subs}:
                    tm = ptimes(CITIES[city])
                    for key, label in PRAYERS:
                        mark = (city, today(), key)
                        if tm[key] == hhmm and mark not in sent:
                            sent.add(mark)
                            for s in subs:
                                if s["city"] == city:
                                    try:
                                        bot.send_message(s["uid"], f"🕌 {label} vaqti kirdi — {tm[key]} ({city})")
                                    except Exception:
                                        pass
                if len(sent) > 500:
                    sent.clear()
            except Exception as ex:
                print("Namoz eslatma xatosi:", ex)
            time.sleep(20)

    if requests:
        threading.Thread(target=prayer_loop, daemon=True).start()

    # --- Tanishuv (anonim suhbat) ---
    dchat, dwait, dlock = {}, [], threading.Lock()

    def dkb():
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.row(kb_btn("⏭ Keyingi", "primary"), kb_btn("⛔ Suhbatni tugatish", "danger"))
        return kb

    def d_profile_txt(uid):
        r = q("SELECT * FROM dating WHERE uid=?", (uid,), one=True)
        if not r:
            return "Anketa to'ldirilmagan."
        return f"🎂 Yosh: {r['age'] or '-'}\n⚧ Jins: {r['gender'] or '-'}\n📝 Haqida: {esc(r['about'] or '-')}"

    def f_dating(uid, cid):
        rows = [[ib("🔎 Suhbatdosh topish", "x:df", style="success")],
                [ib("🎂 Yosh", "x:de:age"), ib("⚧ Jins", "x:de:gender")],
                [ib("📝 O'zim haqimda", "x:de:about")]]
        bot.send_message(cid, "💬 <b>Tanishuv</b> — anonim suhbat. Ismingiz va username yashirin qoladi.\n\n"
                              "<b>Sizning anketangiz:</b>\n" + d_profile_txt(uid), reply_markup=mk(rows))

    def d_end(uid):
        with dlock:
            p = dchat.pop(uid, None)
            if p:
                dchat.pop(p, None)
            if uid in dwait:
                dwait.remove(uid)
        if p:
            try:
                bot.send_message(p, "⛔ Suhbatdosh suhbatni tugatdi.", reply_markup=main_kb(p))
            except Exception:
                pass

    def d_find(uid, cid):
        r = q("SELECT * FROM dating WHERE uid=?", (uid,), one=True)
        if not r or not r["age"] or not r["gender"]:
            bot.send_message(cid, "Avval anketada <b>yosh</b> va <b>jins</b> ni kiriting.")
            return
        partner = None
        with dlock:
            if uid in dchat:
                return
            if uid in dwait:
                dwait.remove(uid)
            while dwait:
                p = dwait.pop(0)
                if p != uid and p not in dchat:
                    partner = p
                    break
            if partner:
                dchat[uid], dchat[partner] = partner, uid
            else:
                dwait.append(uid)
        if partner:
            bot.send_message(uid, "✅ Suhbatdosh topildi!\n" + d_profile_txt(partner) + "\n\nYozing, xabarlar yetkaziladi.",
                             reply_markup=dkb())
            bot.send_message(partner, "✅ Suhbatdosh topildi!\n" + d_profile_txt(uid) + "\n\nYozing, xabarlar yetkaziladi.",
                             reply_markup=dkb())
        else:
            bot.send_message(cid, "⏳ Suhbatdosh qidirilmoqda...", reply_markup=dkb())

    @bot.message_handler(func=lambda m: m.from_user.id in dchat or m.from_user.id in dwait,
                         content_types=list(set(util.content_type_media) | {"text"}))
    def relay(m):
        uid, cid = m.from_user.id, m.chat.id
        txt = m.text or ""
        if txt == "⛔ Suhbatni tugatish":
            d_end(uid)
            bot.send_message(cid, "Suhbat tugadi.", reply_markup=main_kb(uid))
            return
        if txt == "⏭ Keyingi":
            d_end(uid)
            d_find(uid, cid)
            return
        p = dchat.get(uid)
        if not p:
            bot.send_message(cid, "⏳ Hali suhbatdosh topilmadi...")
            return
        try:
            bot.copy_message(p, cid, m.message_id)
        except Exception:
            d_end(uid)
            bot.send_message(cid, "Suhbatdosh chiqib ketdi.", reply_markup=main_kb(uid))

    # --- Buyruqlar ---
    def refresh_cmds():
        cmds = [types.BotCommand("start", "Botni ishga tushirish"), types.BotCommand("id", "ID ni bilish"),
                types.BotCommand("bekor", "Amalni bekor qilish")]
        for c in q("SELECT name FROM cmds"):
            cmds.append(types.BotCommand(c["name"], "Maxsus buyruq"))
        try:
            bot.set_my_commands(cmds[:100])
        except Exception as ex:
            print("Buyruqlar xatosi:", ex)

    g["refresh_cmds"] = refresh_cmds

    def f_cmds(uid, cid):
        txt = "⌨️ <b>Buyruqlar</b>\n/start — boshlash\n/id — ID\n/bekor — bekor qilish\n"
        for c in q("SELECT name FROM cmds"):
            txt += f"/{c['name']}\n"
        bot.send_message(cid, txt)

    def cname(m):
        try:
            return m.text[1:].split()[0].split("@")[0].lower()
        except Exception:
            return ""

    @bot.message_handler(func=lambda m: m.content_type == "text" and m.text.startswith("/") and cname(m)
                         and q("SELECT 1 FROM cmds WHERE name=?", (cname(m),), one=True) is not None)
    def custom_cmd(m):
        r = q("SELECT text FROM cmds WHERE name=?", (cname(m),), one=True)
        bot.send_message(m.chat.id, r["text"])

    # ---------- MENYU TUGMALARI ----------
    def sec(m, typ):
        if gate(m.from_user.id, m.chat.id):
            g["section_menu"](m.chat.id, typ)

    def r_main(m):
        bot.send_message(m.chat.id, "🏠 Asosiy menu", reply_markup=main_kb(m.from_user.id))

    def r_search(m):
        setst(m.from_user.id, "search")
        ask(m.chat.id, "🔍 Nom, kod yoki janr yozing:")

    def r_services(m):
        rows = [[ib("🌐 Tarjimon", "x:m:tr"), ib("🕌 Namoz vaqtlari", "x:m:pray")],
                [ib("🎨 Stikerlar", "x:m:stk"), ib("🛒 Do'kon", "x:m:shop")],
                [ib("⛏ Minecraft", "x:m:mc"), ib("🎬 Shorts", "x:m:sh")],
                [ib("🏆 Konkurslar", "x:m:ct"), ib("🎮 O'yinlar", "x:m:g")]]
        bot.send_message(m.chat.id, "🧩 <b>Xizmatlar</b>", reply_markup=mk(rows))

    def r_hist(m):
        uid = m.from_user.id
        rows = q("SELECT h.code, h.num, t.name FROM hist h JOIN titles t ON t.code=h.code WHERE h.uid=? "
                 "AND h.ts=(SELECT MAX(ts) FROM hist WHERE uid=h.uid AND code=h.code) "
                 "GROUP BY h.code ORDER BY h.ts DESC LIMIT 15", (uid,))
        if not rows:
            bot.send_message(m.chat.id, "🕘 Ko'rish tarixi bo'sh.")
            return
        bot.send_message(m.chat.id, "🕘 <b>Ko'rish tarixi</b> (davom ettirish):",
                         reply_markup=mk([[ib(f"▶️ {r['name']} — {r['num']}-qism", f"ep:{r['code']}:{r['num']}")] for r in rows]))

    def r_wish(m):
        setst(m.from_user.id, "x_wish")
        ask(m.chat.id, "📩 Qaysi anime/kino/multfilm kerak? Nomini yozing:")

    def r_add(m):
        if can_submit(m.from_user.id):
            bot.send_message(m.chat.id, "Nima qo'shamiz?", reply_markup=g["add_menu_kb"]())
        else:
            bot.send_message(m.chat.id, "Sizda joylash huquqi yo'q. 📩 <b>Anime so'rash</b> orqali so'rov yuborishingiz mumkin.")

    def r_via_router(m):          # profil, sevimlilar - asosiy routerdagi tayyor kod
        g["router"](m)

    ROUTES = {
        "🎌 Anime": lambda m: sec(m, "anime"), "🎬 Kino": lambda m: sec(m, "kino"),
        "🧸 Multfilm": lambda m: sec(m, "multfilm"),
        "🧰 Funksiyalar": lambda m: bot.send_message(m.chat.id, "🧰 <b>Funksiyalar</b>", reply_markup=func_kb(m.from_user.id)),
        "🔙 Asosiy menu": r_main, "❌ Bekor": lambda m: bot.send_message(m.chat.id, "Bekor qilindi.", reply_markup=main_kb(m.from_user.id)),
        "🔎 Qidirish": r_search, "🧩 Xizmatlar": r_services,
        "🎬 Shorts": lambda m: shorts_next(m.from_user.id, m.chat.id),
        "🌐 Tarjimon": lambda m: f_tr(m.from_user.id, m.chat.id),
        "📚 Ro'yxat": lambda m: g["show_list"](m.chat.id, "*", "all", 0),
        "📋 Ro'yxat": lambda m: g["show_list"](m.chat.id, "*", "all", 0),
        "⭐ Sevimlilar": r_via_router, "👤 Profil": r_via_router,
        "🕘 Ko'rish tarixi": r_hist,
        "🏆 Konkurslar": lambda m: f_contests(m.from_user.id, m.chat.id),
        "🎮 O'yinlar": lambda m: f_games(m.from_user.id, m.chat.id),
        "🎉 Ko'ngilochar": lambda m: f_games(m.from_user.id, m.chat.id),
        "🕌 Namoz vaqtlari": lambda m: f_pray(m.from_user.id, m.chat.id),
        "🎨 Stikerlar": lambda m: f_shop(m.from_user.id, m.chat.id, "sticker"),
        "🛒 Do'kon": lambda m: f_shop(m.from_user.id, m.chat.id, "shop"),
        "⛏ Minecraft": lambda m: f_mc(m.from_user.id, m.chat.id),
        "🎯 Vazifalar": lambda m: f_tasks(m.from_user.id, m.chat.id),
        "💎 Premium": lambda m: g["vip_menu"](m.from_user.id, m.chat.id),
        "💬 Tanishuv": lambda m: f_dating(m.from_user.id, m.chat.id),
        "🌐 Til": lambda m: bot.send_message(m.chat.id, "🌐 Hozircha bot interfeysi faqat o'zbek tilida. "
                                                         "Matn tarjimasi uchun 🌐 Tarjimon bo'limidan foydalaning."),
        "➕ Qo'shish": r_add, "➕ Kontent qo'shish": r_add, "📩 Anime so'rash": r_wish,
        "❓ Yordam": lambda m: bot.send_message(m.chat.id, f"❓ Nom yoki kod yozib qidiring.\n📢 Kanal: {g['MAIN_CHANNEL']}\n"
                                                             "Bekor qilish: /bekor"),
        "⌨️ Buyruqlar": lambda m: f_cmds(m.from_user.id, m.chat.id),
        "⚙️ Admin panel": lambda m: bot.send_message(m.chat.id, "⚙️ <b>Admin panel</b>", reply_markup=g["admin_kb"]())
        if is_staff(m.from_user.id) else None,
    }

    @bot.message_handler(func=lambda m: m.content_type == "text" and m.text in ROUTES)
    def route(m):
        uid = m.from_user.id
        reg(m.from_user)
        if banned(uid):
            return
        clear(uid)
        ROUTES[m.text](m)

    # ---------- HOLATLAR ----------
    @bot.message_handler(func=lambda m: m.from_user.id in st and st[m.from_user.id]["s"].startswith("x_"),
                         content_types=["text", "photo", "video", "document", "animation"])
    def xstate(m):
        uid, cid = m.from_user.id, m.chat.id
        s = st[uid]
        step, d = s["s"], s["d"]
        ct = m.content_type
        txt = (m.text or "").strip()
        parts = [p.strip() for p in txt.split("|")]

        def done(msg="✅ Saqlandi."):
            clear(uid)
            bot.send_message(cid, msg, reply_markup=main_kb(uid))

        def bad(fmt):
            bot.send_message(cid, "❌ Format: " + fmt)

        if ct == "text" and step in ("x_tk_add", "x_shop", "x_mc_name", "x_sh_cap", "x_ct_add", "x_cmd_add") and not is_staff(uid):
            return clear(uid)
        if step == "x_tk_add":
            try:
                q("INSERT INTO tasks(title,chat,xp,money) VALUES(?,?,?,?)",
                  (parts[0], "" if parts[1] == "-" else parts[1], int(parts[2]), int(parts[3])), commit=True)
            except Exception:
                return bad("Sarlavha | @kanal yoki - | XP | So'm")
            return done("✅ Vazifa qo'shildi.")
        if step == "x_shop":
            try:
                q("INSERT INTO shop(cat,name,price,vip_days,content) VALUES(?,?,?,?,?)",
                  (d["cat"], parts[0], int(parts[1]), int(parts[2]), parts[3]), commit=True)
            except Exception:
                return bad("Nomi | narx | VIP kun (0) | matn yoki havola")
            return done("✅ Qo'shildi.")
        if step == "x_mc_name":
            if len(parts) < 2:
                return bad("Nomi | versiya")
            d["name"], d["ver"] = parts[0], parts[1]
            s["s"] = "x_mc_file"
            return ask(cid, "📎 Faylni yuboring (mod/xarita/tekstura):")
        if step == "x_mc_file":
            if ct not in ("document", "video", "photo"):
                return bot.send_message(cid, "Fayl yuboring.")
            fid = m.document.file_id if ct == "document" else (m.video.file_id if ct == "video" else m.photo[-1].file_id)
            ft = "video" if ct == "video" else ("photo" if ct == "photo" else "document")
            q("INSERT INTO mc(cat,name,ver,ftype,file) VALUES(?,?,?,?,?)", (d["cat"], d["name"], d["ver"], ft, fid), commit=True)
            return done("✅ Minecraft fayli qo'shildi.")
        if step == "x_sh_v":
            if ct != "video":
                return bot.send_message(cid, "Video yuboring.")
            d["file"] = m.video.file_id
            s["s"] = "x_sh_cap"
            return ask(cid, "Izoh | anime kodi (ixtiyoriy, masalan: Zo'r lahza | 5)")
        if step == "x_sh_cap":
            code = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            q("INSERT INTO shorts(file,caption,code) VALUES(?,?,?)", (d["file"], parts[0], code), commit=True)
            return done("✅ Short qo'shildi.")
        if step == "x_ct_add":
            try:
                q("INSERT INTO contests(title,prize,chat) VALUES(?,?,?)",
                  (parts[0], parts[1], "" if parts[2] == "-" else parts[2]), commit=True)
            except Exception:
                return bad("Nomi | sovrin | @kanal yoki -")
            return done("✅ Konkurs yaratildi.")
        if step == "x_cmd_add":
            if len(parts) < 2 or not re.fullmatch(r"[a-z0-9_]{1,32}", parts[0].lower().lstrip("/")):
                return bad("nom | javob matni  (nom: lotin harf, raqam, _)")
            q("INSERT OR REPLACE INTO cmds(name,text) VALUES(?,?)", (parts[0].lower().lstrip("/"), "|".join(parts[1:])), commit=True)
            refresh_cmds()
            return done("✅ Buyruq qo'shildi.")
        if step == "x_wish":
            if ct != "text":
                return bot.send_message(cid, "Nomini matn bilan yozing.")
            rid = q("INSERT INTO requests(uid,payload,created) VALUES(?,?,?)",
                    (uid, json.dumps({"kind": "wish", "text": txt[:200]}), int(time.time())), commit=True)
            g["notify_request"](rid)
            return done("📨 So'rovingiz adminlarga yuborildi.")
        if step == "x_tr":
            if ct != "text":
                return bot.send_message(cid, "Matn yuboring.")
            if not requests:
                return bot.send_message(cid, "requests moduli topilmadi.")
            try:
                bot.send_message(cid, "🌐 " + esc(translate(txt, d["lang"])))
            except Exception:
                bot.send_message(cid, "❌ Tarjima xizmati hozir javob bermadi, keyinroq urinib ko'ring.")
            return
        if step == "x_guess":
            if not txt.isdigit():
                return bot.send_message(cid, "Son yozing (1-100).")
            n = int(txt)
            d["t"] += 1
            if n == d["n"]:
                gain = max(5, 30 - d["t"] * 3)
                add_xp(uid, gain)
                return done(f"🎉 To'g'ri! {d['t']} urinishda topdingiz. +{gain} XP")
            return bot.send_message(cid, "⬆️ Kattaroq" if n < d["n"] else "⬇️ Kichikroq")
        if step == "x_math":
            if not txt.lstrip("-").isdigit():
                return bot.send_message(cid, "Javobni raqam bilan yozing.")
            if int(txt) == d["ans"]:
                add_xp(uid, 3)
                a, b = random.randint(2, 20), random.randint(2, 12)
                op = random.choice("+-*")
                d["ans"] = eval(f"{a}{op}{b}")
                return bot.send_message(cid, f"✅ To'g'ri! +3 XP\n\nKeyingisi: <b>{a} {op.replace('*', '×')} {b} = ?</b>")
            return bot.send_message(cid, "❌ Noto'g'ri, yana urinib ko'ring.")
        if step == "x_cm":
            if ct != "text":
                return bot.send_message(cid, "Izohni matn bilan yozing.")
            q("INSERT INTO short_cm(sid,uid,name,text) VALUES(?,?,?,?)",
              (d["sid"], uid, m.from_user.first_name or "", txt[:300]), commit=True)
            return done("✅ Izoh qo'shildi.")
        if step == "x_de":
            if d["f"] == "age":
                if not txt.isdigit() or not 10 <= int(txt) <= 99:
                    return bot.send_message(cid, "Yoshni raqam bilan yozing (10-99).")
                q("INSERT OR IGNORE INTO dating(uid) VALUES(?)", (uid,), commit=True)
                q("UPDATE dating SET age=? WHERE uid=?", (int(txt), uid), commit=True)
            else:
                if ct != "text":
                    return bot.send_message(cid, "Matn yozing.")
                q("INSERT OR IGNORE INTO dating(uid) VALUES(?)", (uid,), commit=True)
                q("UPDATE dating SET about=? WHERE uid=?", (txt[:200], uid), commit=True)
            clear(uid)
            bot.send_message(cid, "✅ Saqlandi.", reply_markup=main_kb(uid))
            return f_dating(uid, cid)

    # ---------- CALLBACKLAR ----------
    ADMIN_ACTS = {"a", "tkd", "shd", "mcd", "cmdd", "ctw", "mca"}

    @bot.callback_query_handler(func=lambda c: c.data.startswith("x:"))
    def xcb(c):
        uid, cid = c.from_user.id, c.message.chat.id
        a = c.data.split(":")
        k = a[1]
        reg(c.from_user)
        if banned(uid):
            return
        try:
            if k in ADMIN_ACTS and not is_staff(uid):
                return bot.answer_callback_query(c.id, "Ruxsat yo'q", show_alert=True)
            bot.answer_callback_query(c.id)
            # --- xizmatlar menyusidan ---
            if k == "m":
                {"tr": lambda: f_tr(uid, cid), "pray": lambda: f_pray(uid, cid),
                 "stk": lambda: f_shop(uid, cid, "sticker"), "shop": lambda: f_shop(uid, cid, "shop"),
                 "mc": lambda: f_mc(uid, cid), "sh": lambda: shorts_next(uid, cid),
                 "ct": lambda: f_contests(uid, cid), "g": lambda: f_games(uid, cid)}[a[2]]()
            # --- vazifalar ---
            elif k == "daily":
                r = q("SELECT day FROM daily WHERE uid=?", (uid,), one=True)
                if r and r["day"] == today():
                    return bot.send_message(cid, "Bugungi bonusni olgansiz. Ertaga qaytib keling!")
                q("INSERT OR REPLACE INTO daily VALUES(?,?)", (uid, today()), commit=True)
                add_xp(uid, 20)
                bot.send_message(cid, "🎁 +20 XP berildi!")
            elif k == "tk":
                t = q("SELECT * FROM tasks WHERE id=?", (int(a[2]),), one=True)
                if not t:
                    return
                rows = []
                if t["chat"]:
                    rows.append([ib("📢 Kanalga o'tish", url=f"https://t.me/{t['chat'].lstrip('@')}")])
                rows.append([ib("✅ Tekshirish", f"x:tkc:{t['id']}", style="success")])
                bot.send_message(cid, f"📌 <b>{esc(t['title'])}</b>\nMukofot: +{t['xp']} XP, +{t['money']} so'm", reply_markup=mk(rows))
            elif k == "tkc":
                t = q("SELECT * FROM tasks WHERE id=?", (int(a[2]),), one=True)
                if not t or q("SELECT 1 FROM task_done WHERE uid=? AND tid=?", (uid, t["id"]), one=True):
                    return bot.send_message(cid, "Bu vazifa allaqachon bajarilgan.")
                if t["chat"]:
                    try:
                        mm = bot.get_chat_member(t["chat"], uid)
                        if mm.status in ("left", "kicked"):
                            return bot.send_message(cid, "❌ Hali obuna bo'lmagansiz!")
                    except Exception:
                        return bot.send_message(cid, "Tekshirib bo'lmadi.")
                q("INSERT INTO task_done VALUES(?,?)", (uid, t["id"]), commit=True)
                q("UPDATE users SET balance=balance+? WHERE id=?", (t["money"], uid), commit=True)
                add_xp(uid, t["xp"])
                bot.send_message(cid, f"🎉 Vazifa bajarildi! +{t['xp']} XP, +{t['money']} so'm")
            # --- do'kon ---
            elif k == "sh":
                i = q("SELECT * FROM shop WHERE id=?", (int(a[2]),), one=True)
                if not i:
                    return
                vip = f"\n💎 +{i['vip_days']} kun VIP" if i["vip_days"] else ""
                bot.send_message(cid, f"<b>{esc(i['name'])}</b>\n💰 Narxi: {i['price']} so'm{vip}",
                                 reply_markup=mk([[ib("🛒 Olish", f"x:shb:{i['id']}", style="success")]]))
            elif k == "shb":
                i = q("SELECT * FROM shop WHERE id=?", (int(a[2]),), one=True)
                if not i:
                    return
                have = q("SELECT 1 FROM shop_buy WHERE uid=? AND sid=?", (uid, i["id"]), one=True)
                if not have:
                    bal = q("SELECT balance, vip_until FROM users WHERE id=?", (uid,), one=True)
                    if bal["balance"] < i["price"]:
                        return bot.send_message(cid, "❌ Balans yetarli emas. Profil → Balans to'ldirish.")
                    vu = bal["vip_until"]
                    if i["vip_days"]:
                        vu = int(max(time.time(), vu) + i["vip_days"] * 86400)
                    q("UPDATE users SET balance=balance-?, vip_until=? WHERE id=?", (i["price"], vu, uid), commit=True)
                    q("INSERT INTO shop_buy VALUES(?,?)", (uid, i["id"]), commit=True)
                bot.send_message(cid, "🎁 <b>" + esc(i["name"]) + "</b>\n" + esc(i["content"] or ""))
            # --- minecraft ---
            elif k == "mc":
                items = q("SELECT * FROM mc WHERE cat=? ORDER BY id DESC LIMIT 40", (a[2],))
                if not items:
                    return bot.send_message(cid, "Bu bo'limda hozircha fayl yo'q.")
                bot.send_message(cid, MC_CATS[a[2]], reply_markup=mk([[ib(f"{i['name']} ({i['ver']})", f"x:mcf:{i['id']}")] for i in items]))
            elif k == "mcf":
                if not gate(uid, cid):
                    return
                i = q("SELECT * FROM mc WHERE id=?", (int(a[2]),), one=True)
                if i:
                    q("UPDATE mc SET downloads=downloads+1 WHERE id=?", (i["id"],), commit=True)
                    cap = f"⛏ <b>{esc(i['name'])}</b>\nVersiya: {esc(i['ver'])}\n📥 {i['downloads'] + 1}"
                    if i["ftype"] == "photo":
                        bot.send_photo(cid, i["file"], caption=cap)
                    else:
                        g["send_file"](cid, i["ftype"], i["file"], cap)
            # --- shorts ---
            elif k == "sn":
                shorts_next(uid, cid)
            elif k == "sr":
                q("DELETE FROM short_seen WHERE uid=?", (uid,), commit=True)
                shorts_next(uid, cid)
            elif k == "sl":
                sid = int(a[2])
                if q("SELECT 1 FROM short_like WHERE uid=? AND sid=?", (uid, sid), one=True):
                    q("DELETE FROM short_like WHERE uid=? AND sid=?", (uid, sid), commit=True)
                    q("UPDATE shorts SET likes=likes-1 WHERE id=?", (sid,), commit=True)
                else:
                    q("INSERT INTO short_like VALUES(?,?)", (uid, sid), commit=True)
                    q("UPDATE shorts SET likes=likes+1 WHERE id=?", (sid,), commit=True)
                s = q("SELECT * FROM shorts WHERE id=?", (sid,), one=True)
                bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=short_kb(uid, s))
            elif k == "sc":
                sid = int(a[2])
                cms = q("SELECT name,text FROM short_cm WHERE sid=? ORDER BY id DESC LIMIT 8", (sid,))
                txt = "💬 <b>Izohlar</b>\n\n" + ("\n\n".join(f"<b>{esc(x['name'])}:</b> {esc(x['text'])}" for x in cms) if cms else "Hali izoh yo'q.")
                bot.send_message(cid, txt, reply_markup=mk([[ib("✍️ Izoh yozish", f"x:scw:{sid}")]]))
            elif k == "scw":
                setst(uid, "x_cm", sid=int(a[2]))
                ask(cid, "✍️ Izohingizni yozing:")
            # --- konkurs ---
            elif k == "ct":
                ct_ = q("SELECT * FROM contests WHERE id=?", (int(a[2]),), one=True)
                n = q("SELECT COUNT(*) c FROM contest_u WHERE cid=?", (int(a[2]),), one=True)["c"]
                bot.send_message(cid, f"🏆 <b>{esc(ct_['title'])}</b>\n🎁 Sovrin: {esc(ct_['prize'])}\n👥 Qatnashchilar: {n}",
                                 reply_markup=mk([[ib("🎉 Qatnashish", f"x:ctj:{ct_['id']}", style="success")]]))
            elif k == "ctj":
                ct_ = q("SELECT * FROM contests WHERE id=? AND active=1", (int(a[2]),), one=True)
                if not ct_:
                    return bot.send_message(cid, "Konkurs tugagan.")
                if ct_["chat"]:
                    try:
                        if bot.get_chat_member(ct_["chat"], uid).status in ("left", "kicked"):
                            return bot.send_message(cid, f"Avval {ct_['chat']} kanaliga obuna bo'ling!")
                    except Exception:
                        pass
                q("INSERT OR IGNORE INTO contest_u VALUES(?,?)", (ct_["id"], uid), commit=True)
                bot.send_message(cid, "✅ Siz konkursda qatnashyapsiz. Omad!")
            # --- o'yinlar ---
            elif k == "g":
                emo = a[2]
                msg = bot.send_dice(cid, emoji=emo)

                def reward():
                    time.sleep(4)
                    v = msg.dice.value
                    if emo == "🎰" and v in (1, 22, 43, 64):
                        add_xp(uid, 50)
                        bot.send_message(cid, "🎰 JACKPOT! +50 XP")
                    else:
                        add_xp(uid, 2)
                threading.Thread(target=reward, daemon=True).start()
            elif k == "guess":
                setst(uid, "x_guess", n=random.randint(1, 100), t=0)
                ask(cid, "🔢 Men 1 dan 100 gacha son o'yladim. Toping!")
            elif k == "math":
                x, y = random.randint(2, 20), random.randint(2, 12)
                op = random.choice("+-*")
                setst(uid, "x_math", ans=eval(f"{x}{op}{y}"))
                ask(cid, f"🧠 <b>{x} {op.replace('*', '×')} {y} = ?</b>")
            elif k == "rps":
                me, bt = a[2], random.choice(["tosh", "qaychi", "qogoz"])
                win = {("tosh", "qaychi"), ("qaychi", "qogoz"), ("qogoz", "tosh")}
                if me == bt:
                    res = "🤝 Durang"
                elif (me, bt) in win:
                    res = "🎉 Siz yutdingiz! +3 XP"
                    add_xp(uid, 3)
                else:
                    res = "😅 Bot yutdi"
                bot.send_message(cid, f"Siz: {me}\nBot: {bt}\n\n{res}")
            elif k == "fortune":
                bot.send_message(cid, "🔮 " + random.choice(FORTUNES))
            # --- tarjimon ---
            elif k == "tl":
                setst(uid, "x_tr", lang=a[2])
                ask(cid, f"{LANGS[a[2]]} tiliga tarjima: matn yuboring.")
            # --- namoz ---
            elif k == "pc":
                city = a[2]
                if not requests:
                    return bot.send_message(cid, "requests moduli topilmadi.")
                try:
                    tm = ptimes(CITIES[city])
                except Exception:
                    return bot.send_message(cid, "❌ Vaqtlarni olib bo'lmadi, keyinroq urinib ko'ring.")
                txt = f"🕌 <b>{city}</b> — bugungi namoz vaqtlari\n\n" + "\n".join(f"{lb}: <b>{tm[kk]}</b>" for kk, lb in PRAYERS)
                txt += "\n\n<i>Vaqtlar taxminiy; masjid taqvimidan 1-2 daqiqa farq qilishi mumkin.</i>"
                on = q("SELECT city FROM prayer WHERE uid=?", (uid,), one=True)
                lbl = "🔕 Eslatmani o'chirish" if on and on["city"] == city else "🔔 Eslatma yoqish"
                bot.send_message(cid, txt, reply_markup=mk([[ib(lbl, f"x:pr:{city}")]]))
            elif k == "pr":
                city = a[2]
                on = q("SELECT city FROM prayer WHERE uid=?", (uid,), one=True)
                if on and on["city"] == city:
                    q("DELETE FROM prayer WHERE uid=?", (uid,), commit=True)
                    bot.send_message(cid, "🔕 Eslatma o'chirildi.")
                else:
                    q("INSERT OR REPLACE INTO prayer VALUES(?,?)", (uid, city), commit=True)
                    bot.send_message(cid, f"🔔 Eslatma yoqildi ({city}). Har namoz vaqtida xabar keladi.")
            # --- tanishuv ---
            elif k == "df":
                d_find(uid, cid)
            elif k == "de":
                if a[2] == "gender":
                    bot.send_message(cid, "Jinsingiz:", reply_markup=mk([[ib("👨 Erkak", "x:dg:Erkak"), ib("👩 Ayol", "x:dg:Ayol")]]))
                else:
                    setst(uid, "x_de", f=a[2])
                    ask(cid, "Yoshingizni yozing:" if a[2] == "age" else "O'zingiz haqingizda qisqacha yozing (200 belgigacha):")
            elif k == "dg":
                q("INSERT OR IGNORE INTO dating(uid) VALUES(?)", (uid,), commit=True)
                q("UPDATE dating SET gender=? WHERE uid=?", (a[2], uid), commit=True)
                f_dating(uid, cid)
            # ===== ADMIN =====
            elif k == "a":
                x = a[2]
                if x == "tk":
                    setst(uid, "x_tk_add")
                    ask(cid, "🎯 Vazifa: <code>Sarlavha | @kanal yoki - | XP | So'm</code>")
                elif x == "tkl":
                    rows = [[ib(f"🗑 {t['title']}", f"x:tkd:{t['id']}")] for t in q("SELECT * FROM tasks")]
                    bot.send_message(cid, "Vazifalar:" if rows else "Vazifa yo'q.", reply_markup=mk(rows))
                elif x in ("shop", "stk"):
                    setst(uid, "x_shop", cat="shop" if x == "shop" else "sticker")
                    ask(cid, "🛒 <code>Nomi | narx | VIP kun (0) | matn yoki havola</code>\nStiker uchun havola: https://t.me/addstickers/...")
                elif x == "shl":
                    rows = [[ib(f"🗑 [{i['cat']}] {i['name']}", f"x:shd:{i['id']}")] for i in q("SELECT * FROM shop")]
                    bot.send_message(cid, "Mahsulotlar:" if rows else "Mahsulot yo'q.", reply_markup=mk(rows))
                elif x == "mc":
                    bot.send_message(cid, "Bo'limni tanlang:", reply_markup=mk([[ib(v, f"x:mca:{kk}")] for kk, v in MC_CATS.items()]))
                elif x == "mcl":
                    rows = [[ib(f"🗑 {i['name']} ({i['cat']})", f"x:mcd:{i['id']}")] for i in q("SELECT * FROM mc ORDER BY id DESC LIMIT 40")]
                    bot.send_message(cid, "Fayllar:" if rows else "Fayl yo'q.", reply_markup=mk(rows))
                elif x == "sh":
                    setst(uid, "x_sh_v")
                    ask(cid, "🎬 Short videoni yuboring:")
                elif x == "ct":
                    setst(uid, "x_ct_add")
                    ask(cid, "🏆 <code>Nomi | sovrin | @kanal yoki -</code>")
                elif x == "ctw":
                    rows = [[ib(f"🎁 {t['title']}", f"x:ctw:{t['id']}")] for t in q("SELECT * FROM contests WHERE active=1")]
                    bot.send_message(cid, "G'olibi tanlanadigan konkurs:" if rows else "Faol konkurs yo'q.", reply_markup=mk(rows))
                elif x == "cmd":
                    setst(uid, "x_cmd_add")
                    ask(cid, "⌨️ <code>nom | javob matni</code>\nMasalan: <code>qoida | Bot qoidalari: ...</code>")
                elif x == "cmdl":
                    rows = [[ib(f"🗑 /{t['name']}", f"x:cmdd:{t['name']}")] for t in q("SELECT name FROM cmds")]
                    bot.send_message(cid, "Buyruqlar:" if rows else "Buyruq yo'q.", reply_markup=mk(rows))
            elif k == "tkd":
                q("DELETE FROM tasks WHERE id=?", (int(a[2]),), commit=True)
                bot.send_message(cid, "🗑 O'chirildi.")
            elif k == "shd":
                q("DELETE FROM shop WHERE id=?", (int(a[2]),), commit=True)
                bot.send_message(cid, "🗑 O'chirildi.")
            elif k == "mcd":
                q("DELETE FROM mc WHERE id=?", (int(a[2]),), commit=True)
                bot.send_message(cid, "🗑 O'chirildi.")
            elif k == "cmdd":
                q("DELETE FROM cmds WHERE name=?", (a[2],), commit=True)
                refresh_cmds()
                bot.send_message(cid, "🗑 O'chirildi.")
            elif k == "mca":
                setst(uid, "x_mc_name", cat=a[2])
                ask(cid, "⛏ <code>Nomi | versiya</code> (masalan: Super Mod | 1.20)")
            elif k == "ctw":
                cid_ = int(a[2])
                users = q("SELECT uid FROM contest_u WHERE cid=?", (cid_,))
                ct_ = q("SELECT * FROM contests WHERE id=?", (cid_,), one=True)
                if not users:
                    return bot.send_message(cid, "Qatnashchi yo'q.")
                w = random.choice(users)["uid"]
                q("UPDATE contests SET active=0, winner=? WHERE id=?", (w, cid_), commit=True)
                wu = q("SELECT name FROM users WHERE id=?", (w,), one=True)
                bot.send_message(cid, f"🎉 G'olib: <a href=\"tg://user?id={w}\">{esc(wu['name'] if wu else str(w))}</a> (ID {w})")
                try:
                    bot.send_message(w, f"🎉 Tabriklaymiz! Siz «{esc(ct_['title'])}» konkursida g'olib bo'ldingiz!\n🎁 {esc(ct_['prize'])}")
                except Exception:
                    pass
        except Exception as ex:
            print("X-CB xato:", ex)

    refresh_cmds()
