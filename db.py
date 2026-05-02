import sqlite3
from datetime import datetime
from config import DB_PATH
from crypto import encrypt, decrypt

_cat = sqlite3.connect(DB_PATH)
_cat_lock = False

def _get_conn():
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA cache_size=-64000")
    return c

def init_db():
    c = _get_conn()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username_enc TEXT, name_enc TEXT, phone_enc TEXT,
            role TEXT DEFAULT 'user', plan_type TEXT DEFAULT 'free',
            language TEXT DEFAULT 'uz', reg_date TEXT
        );
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY, name TEXT, icon TEXT, type TEXT, sort_order INTEGER
        );
        CREATE TABLE IF NOT EXISTS directions (
            id INTEGER PRIMARY KEY, cat_id INTEGER, name TEXT, icon TEXT, sort_order INTEGER
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, dir_id INTEGER, title TEXT, icon TEXT,
            level TEXT, lessons_count INTEGER DEFAULT 0, description TEXT
        );
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER, title TEXT,
            content TEXT, video_url TEXT, quiz_data TEXT, sort_order INTEGER
        );
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, lesson_id INTEGER,
            completed INTEGER DEFAULT 0, quiz_score INTEGER DEFAULT 0, completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, course_id INTEGER,
            code TEXT UNIQUE, issued_at TEXT
        );
        CREATE TABLE IF NOT EXISTS schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, lesson_id INTEGER,
            remind_at TEXT, done INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS bookmarks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, lesson_id INTEGER,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS user_xp (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            total_xp INTEGER DEFAULT 0, current_level INTEGER DEFAULT 1,
            coins INTEGER DEFAULT 0, streak_days INTEGER DEFAULT 0,
            longest_streak INTEGER DEFAULT 0, last_study_date TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE,
            name TEXT, icon TEXT, description TEXT,
            condition_type TEXT, condition_value INTEGER, rarity TEXT
        );
        CREATE TABLE IF NOT EXISTS user_badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, badge_id INTEGER,
            earned_at TEXT, UNIQUE(user_id, badge_id)
        );
        CREATE TABLE IF NOT EXISTS ai_conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            message TEXT, response TEXT, tokens_used INTEGER, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            plan_type TEXT, status TEXT, started_at TEXT, expires_at TEXT,
            payment_method TEXT, amount REAL, currency TEXT
        );
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            subscription_id INTEGER, amount REAL, currency TEXT,
            status TEXT, provider TEXT, transaction_id TEXT, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            type TEXT, title TEXT, message TEXT, is_read INTEGER DEFAULT 0, sent_at TEXT
        );
        CREATE TABLE IF NOT EXISTS user_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            lesson_id INTEGER, content TEXT, is_public INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS study_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER,
            name TEXT, description TEXT, max_members INTEGER DEFAULT 50,
            created_by INTEGER, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER,
            user_id INTEGER, role TEXT DEFAULT 'member', joined_at TEXT
        );
        CREATE TABLE IF NOT EXISTS course_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            course_id INTEGER, rating INTEGER, comment TEXT, created_at TEXT,
            UNIQUE(user_id, course_id)
        );
        CREATE TABLE IF NOT EXISTS study_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            course_id INTEGER, date TEXT, minutes_spent INTEGER DEFAULT 0,
            lessons_completed INTEGER DEFAULT 0
        );
    """)
    # Add new columns to existing users table if missing
    try:
        c.execute("ALTER TABLE users ADD COLUMN plan_type TEXT DEFAULT 'free'")
    except: pass
    try:
        c.execute("ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'uz'")
    except: pass
    if not c.execute("SELECT 1 FROM categories LIMIT 1").fetchone():
        _seed_all(c)
    c.close()

def _seed_all(c):
    cats = [
        (1,"Dasturlash va IT","💻","dasturlash",1),(2,"AI va Data Science","🤖","ai_data",2),
        (3,"Dizayn va Kreativ","🎨","dizayn",3),(4,"Web va Mobile","📱","web_mobile",4),
        (5,"Cloud va DevOps","☁️","cloud",5),(6,"Kiberxavfsizlik","🔒","kiber",6),
        (7,"SMM va Marketing","📣","marketing",7),(8,"Biznes va Buxgalteriya","💰","biznes",8),
        (9,"Kompyuter Savodxonligi","🖥️","office",9),(10,"Arxitektura va Injining","🏗️","arxitektura",10),
        (11,"Tibbiyot","🏥","tibbiyot",11),(12,"Fanlar","🏫","fanlar",12),
        (13,"Qo'shimcha Kasblar","🆕","boshqa",13),
    ]
    c.executemany("INSERT INTO categories VALUES (?,?,?,?,?)", cats)

    # 185 directions — (id, cat_id, name, icon, sort)
    _D = {
        1:[(1,"Python","🐍"),(2,"JavaScript/TypeScript","📜"),(3,"Java","☕"),(4,"C/C++","⚡"),(5,"Rust","🦀"),(6,"Go","🐹"),(7,"PHP","🐘"),(8,"Ruby","💎"),(9,"Swift","🍎"),(10,"Kotlin","📱"),(11,"Flutter/Dart","🦋"),(12,"React Native","⚛️"),(13,"Frontend","🌐"),(14,"Backend","🖥️"),(15,"Database","🗄️"),(16,"Testing","🧪"),(17,"DevOps Asoslari","📦"),(18,"Low-Code/No-Code","🔧"),(19,"C#/.NET","🟣"),(20,"R dasturlash","📊"),(21,"MATLAB","📐"),(22,"Scala","🔴"),(23,"Elixir","🟣"),(24,"Haskell","🟣"),(25,"Lua","🌙")],
        2:[(26,"Machine Learning","🧠"),(27,"Deep Learning","🔥"),(28,"PyTorch","🔥"),(29,"NLP","🗣️"),(30,"Generative AI","🎯"),(31,"Data Science","📊"),(32,"Data Analytics","📈"),(33,"Data Engineering","🏭"),(34,"Big Data","🔢"),(35,"MLOps","🏭"),(36,"Computer Vision","👁️"),(37,"Reinforcement Learning","🎮")],
        3:[(38,"UI/UX Dizayn","🖌️"),(39,"Grafik Dizayn","🖼️"),(40,"Motion Graphics","🎬"),(41,"Video Montaj","🎥"),(42,"3D Modellashtirish","🎮"),(43,"Arxitektura Vizualizatsiyasi","🏗️"),(44,"Interior Design","🏠"),(45,"Audio Production","🎵"),(46,"Fotografiya","📸"),(47,"Illustratsiya","✏️"),(48,"Rangshunoslik","🎨"),(49,"Typography","📝"),(50,"O'yin Dizayni","🎮"),(51,"Concept Art","🎨"),(52,"AR/VR Dizayn","🥽")],
        4:[(53,"Full Stack","🌍"),(54,"PWA","📱"),(55,"E-commerce","🛒"),(56,"CMS Development","📰"),(57,"SEO","🔍"),(58,"Email Marketing","📧"),(59,"Chatbot Dev","🤖"),(60,"Web Performance","⚡"),(61,"Svelte","🧡"),(62,"API Dev","🔌")],
        5:[(63,"AWS","☁️"),(64,"Azure","🔷"),(65,"GCP","🔶"),(66,"Docker","🐳"),(67,"Kubernetes","☸️"),(68,"CI/CD","🔄"),(69,"IaC","🏗️"),(70,"Monitoring","📊"),(71,"Linux","🐧"),(72,"DevSecOps","🔒")],
        6:[(73,"Ethical Hacking","🕵️"),(74,"Pentesting","🔍"),(75,"Web Security","🌐"),(76,"Network Security","🏠"),(77,"Malware Analysis","🦠"),(78,"Digital Forensics","🔍"),(79,"SOC Analyst","🛡️"),(80,"Compliance","📜")],
        7:[(81,"SMM","📱"),(82,"Targetologiya","🎯"),(83,"Content Marketing","✍️"),(84,"Marketing Analytics","📊"),(85,"Influencer Marketing","🤝"),(86,"Brand Management","💼"),(87,"Video Marketing","🎥"),(88,"Email Marketing","📧"),(89,"Community Mgmt","💬"),(90,"Affiliate Marketing","🌐"),(91,"Mobile Marketing","📱"),(92,"SEM","🔍"),(93,"Creative Marketing","🎨"),(94,"Podcast Marketing","🎤"),(95,"Growth Hacking","🚀")],
        8:[(96,"Buxgalteriya","📊"),(97,"Moliya/Bank","💹"),(98,"Iqtisodiyot","📈"),(99,"Menejment","💼"),(100,"Ofis Menejmenti","🏢"),(101,"HR","🤝"),(102,"Biznes Reja","📋"),(103,"Xalqaro Savdo","🌍"),(104,"Davlat Xaridlari","🏛️"),(105,"Huquqshunoslik","⚖️"),(106,"Startup","🚀"),(107,"Logistika","🚚"),(108,"Sug'urta","🛡️"),(109,"Korporativ Boshqaruv","🏛️"),(110,"Innovation Mgmt","💡")],
        9:[(111,"Kompyuter Asoslari","🖥️"),(112,"Excel","📊"),(113,"Word","📝"),(114,"PowerPoint","📽️"),(115,"Outlook","📧"),(116,"Access","🗄️"),(117,"Google Workspace","📋"),(118,"LibreOffice","📄"),(119,"Canva","🎨"),(120,"AI Tools","🤖")],
        10:[(121,"Arxitektura","🏠"),(122,"AutoCAD","📐"),(123,"Revit/BIM","🏢"),(124,"3ds Max","🎨"),(125,"SketchUp","🌿"),(126,"Civil Engineering","🏗️"),(127,"Electrical Eng","⚡"),(128,"Mechanical Eng","🔧"),(129,"Structural Eng","🌉"),(130,"Construction Mgmt","🚧")],
        11:[(131,"Umumiy Tibbiyot","🩺"),(132,"Hamshiralik","🏥"),(133,"Stomatologiya","🦷"),(134,"Oftalmologiya","👁️"),(135,"Lor (ENT)","👂"),(136,"Neyrologiya","🧠"),(137,"Kardiologiya","❤️"),(138,"Pulmonologiya","🫁"),(139,"Ortopediya","🦴"),(140,"Genetika","🧬"),(141,"Laboratoriya","🧪"),(142,"First Aid","🚑"),(143,"Farmatsiya","💊"),(144,"Mental Health","🧘"),(145,"Fitness/Sport","🏃")],
        12:[(146,"Matematika","📐"),(147,"Fizika","🔬"),(148,"Kimyo","⚗️"),(149,"Biologiya","🧬"),(150,"Geografiya","🌍"),(151,"Tarix","📜"),(152,"Huquq","🏛️"),(153,"Iqtisodiyot","💰"),(154,"Psixologiya","🧠"),(155,"Tilshunoslik","🗣️"),(156,"Adabiyot","📚"),(157,"San'atshunoslik","🎨"),(158,"Falsafa","🤔"),(159,"Siyosatshunoslik","🏛️"),(160,"Jurnalistika","📰"),(161,"Pedagogika","🏫"),(162,"Sotsiologiya","👥"),(163,"Ekologiya","🌿"),(164,"Astronomiya","🚀"),(165,"Lingvistika","📝")],
        13:[(166,"Podkast","🎤"),(167,"Kopirayting","📝"),(168,"YouTube","🎥"),(169,"Mobilografiya","📱"),(170,"E-commerce","🛒"),(171,"Streaming","🎮"),(172,"Handmade","🧵"),(173,"Kulinariya","🍳"),(174,"Avtomobil","🚗"),(175,"Real Estate","🏠"),(176,"Qishloq Xo'jaligi","🌾"),(177,"Hayvonlar","🐕"),(178,"Turizm","✈️"),(179,"Event Mgmt","🎭"),(180,"Logistika","🚚"),(181,"Elektrotexnika","⚡"),(182,"Santexnika","🔧"),(183,"Mebel","🪵"),(184,"Tikuvchilik","🧵"),(185,"Sartaroshlik","💇")],
    }
    for cat_id, dir_list in _D.items():
        for i, (did, name, icon) in enumerate(dir_list, 1):
            c.execute("INSERT INTO directions VALUES (?,?,?,?,?)", (did, cat_id, name, icon, i))

    # Generate 680+ courses: 3-6 courses per direction using templates
    _LEVELS = ["beginner","intermediate","advanced"]
    _L_ICONS = {"beginner":"🟢","intermediate":"🟡","advanced":"🔴"}
    _SUFFIXES = {
        "beginner": [("Asoslari","🟢",8),("Kirish","📗",6)],
        "intermediate": [("Professional","🟡",10),("Amaliy","🔧",8)],
        "advanced": [("Advanced","🔴",12),("Expert","⭐",10)],
    }
    course_id = 0
    for cat_id, dir_list in _D.items():
        for (did, dname, dicon) in dir_list:
            n_courses = 3 + (hash(dname) % 4)  # 3-6 courses per direction
            for j in range(n_courses):
                course_id += 1
                lvl = _LEVELS[j % 3]
                if j == 0:
                    title = f"{dname} Asoslari"
                    icon = "🟢"
                    lc = 8 + (hash(dname+str(j)) % 12)
                    desc = f"{dname} sohasida boshlang'ich kurs"
                elif j == 1:
                    title = f"{dname} — Professional"
                    icon = "🟡"
                    lc = 10 + (hash(dname+str(j)) % 10)
                    lvl = "intermediate"
                    desc = f"{dname} sohasida o'rta daraja"
                elif j == 2:
                    title = f"{dname} — Advanced"
                    icon = "🔴"
                    lc = 12 + (hash(dname+str(j)) % 8)
                    lvl = "advanced"
                    desc = f"{dname} sohasida yuqori daraja"
                else:
                    extras = ["Amaliy Loyiha","Sertifikatga Tayyorgarlik","Masterclass","Intensiv Kurs","Bootcamp","Workshop"]
                    title = f"{dname} — {extras[j-3]}"
                    icon = "⭐"
                    lc = 8 + (hash(dname+str(j)) % 10)
                    lvl = _LEVELS[j % 3]
                    desc = f"{dname} {extras[j-3].lower()}"
                c.execute("INSERT INTO courses (dir_id,title,icon,level,lessons_count,description) VALUES (?,?,?,?,?,?)",
                          (did, title, icon, lvl, lc, desc))

    # Generate lessons for each course from a pool
    lessons_pool = [
        ("Kirish va muhit sozlash","Muhitni o'rnating va birinchi qadamni tashlang","https://youtu.be/example",0),
        ("Asosiy tushunchalar","Asosiy konsepsiyalar va terminologiya","https://youtu.be/example",1),
        ("Amaliy mashq — 1","Birinchi amaliy topshiriq","https://youtu.be/example",2),
        ("Chuqurroq o'rganish","Mavzuni chuqurroq o'rganing","https://youtu.be/example",3),
        ("Amaliy mashq — 2","Keyingi amaliy topshiriq","https://youtu.be/example",4),
        ("Murakkab mavzular","Mavzuning murakkab tomonlari","https://youtu.be/example",5),
        ("Amaliy loyiha","Haqiqiy loyihada qo'llash","https://youtu.be/example",6),
        ("Tekshiruv va xulosa","O'rganganlaringizni tekshiring","https://youtu.be/example",7),
    ]
    for cid in range(1, course_id + 1):
        course = c.execute("SELECT lessons_count FROM courses WHERE id=?", (cid,)).fetchone()
        if not course: continue
        lc = min(course[0], len(lessons_pool))
        for i in range(lc):
            t, ct, vid, order = lessons_pool[i]
            quiz = '[{"q":"Bu darsda nima o\'rganildi?","o":["Tushundim","Qisman","Tushunmadim"],"a":0}]'
            c.execute("INSERT INTO lessons (course_id,title,content,video_url,quiz_data,sort_order) VALUES (?,?,?,?,?,?)",
                      (cid, t, ct, vid, quiz, order))
    c.commit()

def get_user(tg_id):
    c = _get_conn()
    r = c.execute("SELECT * FROM users WHERE id=?", (tg_id,)).fetchone()
    c.close()
    if not r: return None
    try:
        return {"id":r[0],"username":decrypt(r[1]),"name":decrypt(r[2]),"phone":decrypt(r[3]),
                "role":r[4],"plan_type":r[5] if len(r)>5 else "free",
                "language":r[6] if len(r)>6 else "uz","reg_date":r[7] if len(r)>7 else r[5]}
    except:
        return {"id":r[0],"username":"?","name":"?","phone":"?",
                "role":r[4],"plan_type":"free","language":"uz","reg_date":r[5] if len(r)>5 else ""}

def add_user(tg_id, username, name, phone):
    c = _get_conn()
    c.execute("INSERT OR IGNORE INTO users (id, username_enc, name_enc, phone_enc, reg_date) VALUES (?,?,?,?,?)",
              (tg_id, encrypt(username), encrypt(name), encrypt(phone), datetime.now().isoformat()))
    c.commit(); c.close()

def get_categories():
    c = _get_conn()
    rows = c.execute("SELECT id, name, icon, type, sort_order FROM categories ORDER BY sort_order").fetchall()
    c.close()
    return [{"id":r[0],"name":r[1],"icon":r[2],"type":r[3]} for r in rows]

def get_directions(cat_id):
    c = _get_conn()
    rows = c.execute("SELECT id, name, icon FROM directions WHERE cat_id=? ORDER BY sort_order", (cat_id,)).fetchall()
    c.close()
    return [{"id":r[0],"name":r[1],"icon":r[2]} for r in rows]

def get_courses_by_dir(dir_id):
    c = _get_conn()
    rows = c.execute("SELECT id, title, icon, level, lessons_count, description FROM courses WHERE dir_id=? ORDER BY id", (dir_id,)).fetchall()
    c.close()
    return [{"id":r[0],"title":r[1],"icon":r[2],"level":r[3],"lessons_count":r[4],"description":r[5]} for r in rows]

def get_lessons(course_id):
    c = _get_conn()
    rows = c.execute("SELECT id, title, content, video_url, quiz_data FROM lessons WHERE course_id=? ORDER BY sort_order", (course_id,)).fetchall()
    c.close()
    return [{"id":r[0],"title":r[1],"content":r[2],"video_url":r[3],"quiz_data":r[4]} for r in rows]

def get_progress(user_id):
    c = _get_conn()
    rows = c.execute("SELECT lesson_id, completed, quiz_score FROM progress WHERE user_id=?", (user_id,)).fetchall()
    c.close()
    return [{"lesson_id":r[0],"completed":r[1],"quiz_score":r[2]} for r in rows]

def mark_complete(user_id, lesson_id, score=0):
    c = _get_conn()
    existing = c.execute("SELECT id FROM progress WHERE user_id=? AND lesson_id=?", (user_id, lesson_id)).fetchone()
    if existing:
        c.execute("UPDATE progress SET completed=1, quiz_score=?, completed_at=? WHERE user_id=? AND lesson_id=?",
                  (score, datetime.now().isoformat(), user_id, lesson_id))
    else:
        c.execute("INSERT INTO progress (user_id, lesson_id, completed, quiz_score, completed_at) VALUES (?,?,?,?,?)",
                  (user_id, lesson_id, 1, score, datetime.now().isoformat()))
    c.commit(); c.close()

def course_progress(user_id, course_id):
    c = _get_conn()
    total = c.execute("SELECT COUNT(*) FROM lessons WHERE course_id=?", (course_id,)).fetchone()[0]
    if total == 0: return 0
    done = c.execute(
        "SELECT COUNT(*) FROM progress p JOIN lessons l ON p.lesson_id=l.id WHERE p.user_id=? AND l.course_id=? AND p.completed=1",
        (user_id, course_id)).fetchone()[0]
    c.close()
    return round(done / total * 100)

def get_all_course_progress(user_id):
    c = _get_conn()
    rows = c.execute("SELECT id, title, icon FROM courses").fetchall()
    out = []
    for r in rows:
        pct = course_progress(user_id, r[0])
        out.append({"id":r[0],"title":r[1],"icon":r[2],"progress":pct})
    c.close()
    return out

def add_certificate(user_id, course_id):
    import random, string
    code = "EH-" + "".join(random.choices(string.digits + string.ascii_uppercase, k=8))
    c = _get_conn()
    c.execute("INSERT INTO certificates (user_id, course_id, code, issued_at) VALUES (?,?,?,?)",
              (user_id, course_id, code, datetime.now().isoformat()))
    c.commit(); c.close()
    return code

def get_certificates(user_id):
    c = _get_conn()
    rows = c.execute("SELECT c.id, c.code, c.issued_at, cr.title FROM certificates c JOIN courses cr ON c.course_id=cr.id WHERE c.user_id=?", (user_id,)).fetchall()
    c.close()
    return [{"id":r[0],"code":r[1],"issued_at":r[2],"course_title":r[3]} for r in rows]

def add_schedule(user_id, lesson_id, remind_at):
    c = _get_conn()
    c.execute("INSERT INTO schedule (user_id, lesson_id, remind_at) VALUES (?,?,?)", (user_id, lesson_id, remind_at))
    c.commit(); c.close()

def get_due_schedules():
    c = _get_conn()
    rows = c.execute("SELECT user_id, lesson_id FROM schedule WHERE remind_at<=? AND done=0", (datetime.now().isoformat(),)).fetchall()
    c.close()
    return [{"user_id":r[0],"lesson_id":r[1]} for r in rows]

def get_all_users():
    c = _get_conn()
    rows = c.execute("SELECT id, username_enc, name_enc, reg_date FROM users WHERE role='user'").fetchall()
    c.close()
    out = []
    for r in rows:
        try: out.append({"id":r[0],"username":decrypt(r[1]),"name":decrypt(r[2]),"reg_date":r[3]})
        except: out.append({"id":r[0],"username":"?","name":"?","reg_date":r[3]})
    return out

def search_courses(query):
    c = _get_conn()
    q = f"%{query}%"
    rows = c.execute("SELECT id, title, icon, level, description FROM courses WHERE title LIKE ? OR description LIKE ? LIMIT 20", (q,q)).fetchall()
    c.close()
    return [{"id":r[0],"title":r[1],"icon":r[2],"level":r[3],"description":r[4]} for r in rows]

def update_user_language(user_id, lang):
    c = _get_conn()
    c.execute("UPDATE users SET language=? WHERE id=?", (lang, user_id))
    c.commit(); c.close()

def add_notification(user_id, ntype, title, message):
    c = _get_conn()
    c.execute("INSERT INTO notifications (user_id,type,title,message,sent_at) VALUES (?,?,?,?,?)",
              (user_id, ntype, title, message, datetime.now().isoformat()))
    c.commit(); c.close()

def get_unread_notifications(user_id):
    c = _get_conn()
    rows = c.execute("SELECT id, type, title, message, sent_at FROM notifications WHERE user_id=? AND is_read=0 ORDER BY sent_at DESC LIMIT 10", (user_id,)).fetchall()
    c.close()
    return [{"id":r[0],"type":r[1],"title":r[2],"message":r[3],"sent_at":r[4]} for r in rows]

def mark_notifications_read(user_id):
    c = _get_conn()
    c.execute("UPDATE notifications SET is_read=1 WHERE user_id=? AND is_read=0", (user_id,))
    c.commit(); c.close()

def add_note(user_id, lesson_id, content, is_public=0):
    c = _get_conn()
    c.execute("INSERT INTO user_notes (user_id,lesson_id,content,is_public,created_at) VALUES (?,?,?,?,?)",
              (user_id, lesson_id, content, is_public, datetime.now().isoformat()))
    c.commit(); c.close()

def get_public_notes(lesson_id):
    c = _get_conn()
    rows = c.execute("SELECT n.id, n.content, n.likes, n.created_at, u.name_enc FROM user_notes n JOIN users u ON n.user_id=u.id WHERE n.lesson_id=? AND n.is_public=1 ORDER BY n.likes DESC LIMIT 10", (lesson_id,)).fetchall()
    c.close()
    out = []
    for r in rows:
        try: name = decrypt(r[4])
        except: name = "User"
        out.append({"id":r[0],"content":r[1],"likes":r[2],"created_at":r[3],"author":name})
    return out

def get_user_notes(user_id):
    c = _get_conn()
    rows = c.execute("SELECT id, lesson_id, content, is_public, created_at FROM user_notes WHERE user_id=? ORDER BY created_at DESC", (user_id,)).fetchall()
    c.close()
    return [{"id":r[0],"lesson_id":r[1],"content":r[2],"is_public":r[3],"created_at":r[4]} for r in rows]

def add_course_review(user_id, course_id, rating, comment=""):
    c = _get_conn()
    c.execute("INSERT OR REPLACE INTO course_reviews (user_id,course_id,rating,comment,created_at) VALUES (?,?,?,?,?)",
              (user_id, course_id, rating, comment, datetime.now().isoformat()))
    c.commit(); c.close()

def get_course_reviews(course_id):
    c = _get_conn()
    rows = c.execute("SELECT r.rating, r.comment, r.created_at, u.name_enc FROM course_reviews r JOIN users u ON r.user_id=u.id WHERE r.course_id=? ORDER BY r.created_at DESC LIMIT 10", (course_id,)).fetchall()
    c.close()
    out = []
    for r in rows:
        try: name = decrypt(r[3])
        except: name = "User"
        out.append({"rating":r[0],"comment":r[1],"created_at":r[2],"author":name})
    return out

def get_course_rating(course_id):
    c = _get_conn()
    r = c.execute("SELECT AVG(rating), COUNT(*) FROM course_reviews WHERE course_id=?", (course_id,)).fetchone()
    c.close()
    return {"avg":round(r[0],1) if r[0] else 0, "count":r[1]}

def get_analytics_summary():
    c = _get_conn()
    total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    today = datetime.now().strftime("%Y-%m-%d")
    active = c.execute("SELECT COUNT(DISTINCT user_id) FROM progress WHERE DATE(completed_at)=?", (today,)).fetchone()[0]
    new_users = c.execute("SELECT COUNT(*) FROM users WHERE DATE(reg_date)=?", (today,)).fetchone()[0]
    premium = c.execute("SELECT COUNT(*) FROM users WHERE plan_type='premium'").fetchone()[0]
    pro = c.execute("SELECT COUNT(*) FROM users WHERE plan_type='pro'").fetchone()[0]
    revenue = c.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='completed'").fetchone()[0]
    lessons_done = c.execute("SELECT COUNT(*) FROM progress WHERE completed=1").fetchone()[0]
    c.close()
    return {"total_users":total,"active_today":active,"new_today":new_users,
            "premium":premium,"pro":pro,"revenue":revenue,"lessons_completed":lessons_done}

def get_study_buddies(user_id, course_id):
    c = _get_conn()
    rows = c.execute("""
        SELECT DISTINCT u.id, u.name_enc FROM progress p
        JOIN users u ON p.user_id=u.id
        JOIN lessons l ON p.lesson_id=l.id
        WHERE l.course_id=? AND p.user_id!=? AND p.completed=1
        LIMIT 5
    """, (course_id, user_id)).fetchall()
    c.close()
    out = []
    for r in rows:
        try: name = decrypt(r[1])
        except: name = "User"
        out.append({"id":r[0],"name":name})
    return out

def log_study(user_id, course_id, minutes=0, lessons=0):
    c = _get_conn()
    today = datetime.now().strftime("%Y-%m-%d")
    existing = c.execute("SELECT id, minutes_spent, lessons_completed FROM study_logs WHERE user_id=? AND course_id=? AND date=?", (user_id, course_id, today)).fetchone()
    if existing:
        c.execute("UPDATE study_logs SET minutes_spent=?, lessons_completed=? WHERE id=?",
                  (existing[1]+minutes, existing[2]+lessons, existing[0]))
    else:
        c.execute("INSERT INTO study_logs (user_id,course_id,date,minutes_spent,lessons_completed) VALUES (?,?,?,?,?)",
                  (user_id, course_id, today, minutes, lessons))
    c.commit(); c.close()
