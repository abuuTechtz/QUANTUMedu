import sqlite3
import threading
import requests
import webbrowser
import hashlib
import os
from urllib.parse import quote

from kivy.app import App
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.image import AsyncImage
from kivy.uix.progressbar import ProgressBar

# ==========================================================
# QUANTUMedu V2.6 - QUANTUM AI
# Original dashboard images and learning features retained; no Study Planner.
# ==========================================================

Window.clearcolor = (0.945, 0.965, 0.99, 1)

BLUE = (0.10, 0.32, 0.78, 1)
BLUE_DARK = (0.055, 0.17, 0.43, 1)
NAVY = (0.055, 0.12, 0.25, 1)
WHITE = (1, 1, 1, 1)
BG = (0.945, 0.965, 0.99, 1)
MUTED = (0.39, 0.46, 0.57, 1)
PALE_BLUE = (0.88, 0.93, 1, 1)
GREEN = (0.10, 0.58, 0.38, 1)
RED = (0.75, 0.20, 0.22, 1)

DB_NAME = "quantumedu.db"

# API keys nyingine zinawekwa hapa kama zilivyokuwa awali.
GOOGLE_BOOKS_API_KEY = "AIzaSyBnVQ_b9YFD9nbvzBDZQJH6foTj-ZPhSFA"
FIREBASE_API_KEY = "AIzaSyCVxYk6XF1oPjh5VcfxDdmFf7Gnfnp3d0M"

# Weka OpenAI API key yako hapa (usiishiriki na mtu mwingine).
OPENAI_API_KEY = ""  # Keep secret keys out of the APK source.

OPENAI_MODEL = "gpt-5.5"
FIREBASE_PROJECT_ID = "quantumedu-cf634"

AUTH_URL = "https://identitytoolkit.googleapis.com/v1"
FIRESTORE_URL = (
    "https://firestore.googleapis.com/v1/projects/"
    + FIREBASE_PROJECT_ID
    + "/databases/(default)/documents"
)

USER_TOKEN = None
USER_UID = None
USER_EMAIL = None


# -------------------- DATABASE --------------------

def get_db():
    return sqlite3.connect(DB_NAME)


def setup_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                content TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                score INTEGER,
                total INTEGER
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS saved_books (
                book_id TEXT PRIMARY KEY,
                title TEXT,
                author TEXT,
                publisher TEXT,
                year TEXT,
                description TEXT,
                cover_url TEXT,
                preview_url TEXT
            )
        """)
        for table in ("notes", "scores"):
            columns = [
                row[1] for row in
                db.execute(f"PRAGMA table_info({table})").fetchall()
            ]
            if "cloud_id" not in columns:
                db.execute(f"ALTER TABLE {table} ADD COLUMN cloud_id TEXT")
            db.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS "
                f"idx_{table}_cloud_id ON {table}(cloud_id)"
            )


# -------------------- MODERN UI HELPERS --------------------

def rounded_background(widget, color=WHITE, radius=18):
    with widget.canvas.before:
        Color(*color)
        widget._rounded_rect = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[dp(radius)]
        )
    def update_rect(instance, value):
        instance._rounded_rect.pos = instance.pos
        instance._rounded_rect.size = instance.size
    widget.bind(pos=update_rect, size=update_rect)


def make_label(text, size=16, color=NAVY, height=dp(42),
               align="left", bold=False):
    label = Label(
        text=str(text), font_size=dp(size), color=color,
        bold=bold, size_hint_y=None, height=height,
        halign=align, valign="middle"
    )
    label.bind(size=lambda obj, value: setattr(obj, "text_size", value))
    return label


def make_button(text, callback, color=BLUE, height=dp(50)):
    btn = Button(
        text=text, font_size=dp(14), bold=True,
        size_hint_y=None, height=height,
        background_normal="", background_down="",
        background_color=color, color=WHITE
    )
    btn.bind(on_release=callback)
    return btn


def make_card(orientation="vertical", padding=12, spacing=8,
              height=None, color=WHITE):
    card = BoxLayout(
        orientation=orientation, padding=dp(padding),
        spacing=dp(spacing), size_hint_y=None,
        height=height if height is not None else dp(120)
    )
    rounded_background(card, color, 18)
    return card


def add_scroll(parent, padding=8, spacing=12):
    scroll = ScrollView(do_scroll_x=False)
    content = BoxLayout(
        orientation="vertical", spacing=dp(spacing),
        padding=dp(padding), size_hint_y=None
    )
    content.bind(minimum_height=content.setter("height"))
    scroll.add_widget(content)
    parent.add_widget(scroll)
    return content


def page_layout(title, subtitle=None):
    root = BoxLayout(
        orientation="vertical", padding=[dp(16), dp(12)],
        spacing=dp(9)
    )
    root.add_widget(make_label(title, 23, BLUE_DARK, dp(42), bold=True))
    if subtitle:
        root.add_widget(make_label(subtitle, 12, MUTED, dp(28)))
    return root


def back_button(manager, target="home"):
    return make_button("←  BACK", lambda x: setattr(manager, "current", target),
                       color=BLUE_DARK, height=dp(46))


def run_thread(function, *args):
    threading.Thread(target=function, args=args, daemon=True).start()


def make_input(hint, password=False, height=dp(52), multiline=False):
    field = TextInput(
        hint_text=hint, password=password, multiline=multiline,
        size_hint_y=None, height=height, padding=[dp(14), dp(13)],
        background_normal="", background_active="",
        background_color=(0.965, 0.975, 0.99, 1),
        foreground_color=NAVY, cursor_color=BLUE,
        hint_text_color=MUTED, font_size=dp(14)
    )
    return field


# -------------------- FIREBASE AUTH --------------------

def firebase_auth(email, password, register=False):
    action = "accounts:signUp" if register else "accounts:signInWithPassword"
    url = f"{AUTH_URL}/{action}?key={FIREBASE_API_KEY}"
    try:
        response = requests.post(
            url,
            json={"email": email, "password": password,
                  "returnSecureToken": True},
            timeout=30
        )
    except requests.exceptions.Timeout:
        raise Exception("Connection timed out. Check your internet.")
    except requests.exceptions.ConnectionError:
        raise Exception("Cannot connect to Firebase. Check internet.")
    except requests.exceptions.RequestException as error:
        raise Exception("Network error: " + str(error))

    try:
        data = response.json()
    except ValueError:
        raise Exception(f"Unreadable Firebase response (HTTP {response.status_code}).")

    if response.status_code != 200:
        error_code = data.get("error", {}).get("message", "UNKNOWN_ERROR")
        messages = {
            "EMAIL_EXISTS": "This email already has an account. Use LOGIN.",
            "INVALID_EMAIL": "This email address is not valid.",
            "WEAK_PASSWORD": "Password must have at least 6 characters.",
            "OPERATION_NOT_ALLOWED": "Enable Email/Password in Firebase Authentication.",
            "API_KEY_INVALID": "Firebase API key is invalid. Check main.py.",
            "PROJECT_NOT_FOUND": "Firebase project was not found.",
            "TOO_MANY_ATTEMPTS_TRY_LATER": "Too many attempts. Try again later.",
            "INVALID_LOGIN_CREDENTIALS": "Email or password is incorrect."
        }
        raise Exception(messages.get(error_code, error_code.replace("_", " ")))

    if not data.get("idToken") or not data.get("localId"):
        raise Exception("Firebase response is missing account details.")
    return data


# -------------------- FIRESTORE --------------------

def firestore_headers():
    if not USER_TOKEN or not USER_UID:
        raise Exception("Please login first.")
    return {
        "Authorization": "Bearer " + USER_TOKEN,
        "Content-Type": "application/json"
    }


def firestore_document_url(collection, document_id):
    return (
        FIRESTORE_URL + "/users/" + quote(USER_UID, safe="")
        + "/" + collection + "/" + quote(document_id, safe="")
    )


def firestore_encode(value):
    if isinstance(value, bool):
        return {"booleanValue": value}
    if isinstance(value, int):
        return {"integerValue": str(value)}
    if value is None:
        return {"nullValue": None}
    return {"stringValue": str(value)}


def firestore_decode(value):
    if "stringValue" in value:
        return value["stringValue"]
    if "integerValue" in value:
        return int(value["integerValue"])
    if "booleanValue" in value:
        return value["booleanValue"]
    if "nullValue" in value:
        return None
    return ""


def firestore_upload(collection, document_id, values):
    fields = {key: firestore_encode(value) for key, value in values.items()}
    response = requests.patch(
        firestore_document_url(collection, document_id),
        headers=firestore_headers(), json={"fields": fields}, timeout=25
    )
    if response.status_code not in (200, 201):
        raise Exception("Firestore upload: " + response.text[:250])


def firestore_download(collection):
    url = (
        FIRESTORE_URL + "/users/" + quote(USER_UID, safe="")
        + "/" + collection
    )
    response = requests.get(
        url, headers=firestore_headers(),
        params={"pageSize": 1000}, timeout=25
    )
    if response.status_code == 404:
        return []
    response.raise_for_status()
    result = []
    for document in response.json().get("documents", []):
        doc_id = document.get("name", "").split("/")[-1]
        values = {
            key: firestore_decode(value)
            for key, value in document.get("fields", {}).items()
        }
        values["_document_id"] = doc_id
        result.append(values)
    return result


# -------------------- CLOUD SYNC --------------------

def sync_notes():
    with get_db() as db:
        rows = db.execute(
            "SELECT id,title,content,cloud_id FROM notes"
        ).fetchall()
    for note_id, title, content, cloud_id in rows:
        doc_id = cloud_id or f"note_{note_id}"
        firestore_upload("notes", doc_id, {
            "title": title or "", "content": content or ""
        })
        with get_db() as db:
            db.execute("UPDATE notes SET cloud_id=? WHERE id=?", (doc_id, note_id))
    remote = firestore_download("notes")
    with get_db() as db:
        for item in remote:
            doc_id = item["_document_id"]
            db.execute("""
                INSERT INTO notes(title,content,cloud_id) VALUES(?,?,?)
                ON CONFLICT(cloud_id) DO UPDATE SET
                title=excluded.title, content=excluded.content
            """, (item.get("title", ""), item.get("content", ""), doc_id))


def sync_scores():
    with get_db() as db:
        rows = db.execute(
            "SELECT id,score,total,cloud_id FROM scores"
        ).fetchall()
    for score_id, score, total, cloud_id in rows:
        doc_id = cloud_id or f"score_{score_id}"
        firestore_upload("scores", doc_id, {
            "score": int(score or 0), "total": int(total or 0)
        })
        with get_db() as db:
            db.execute("UPDATE scores SET cloud_id=? WHERE id=?", (doc_id, score_id))
    remote = firestore_download("scores")
    with get_db() as db:
        for item in remote:
            doc_id = item["_document_id"]
            db.execute("""
                INSERT INTO scores(score,total,cloud_id) VALUES(?,?,?)
                ON CONFLICT(cloud_id) DO UPDATE SET
                score=excluded.score, total=excluded.total
            """, (int(item.get("score", 0)), int(item.get("total", 0)), doc_id))


def sync_books():
    with get_db() as db:
        books = db.execute("""
            SELECT book_id,title,author,publisher,year,description,cover_url,preview_url
            FROM saved_books
        """).fetchall()
    for book in books:
        book_id, title, author, publisher, year, description, cover, preview = book
        doc_id = hashlib.sha256(book_id.encode("utf-8")).hexdigest()
        firestore_upload("saved_books", doc_id, {
            "book_id": book_id, "title": title or "", "author": author or "",
            "publisher": publisher or "", "year": year or "",
            "description": description or "", "cover_url": cover or "",
            "preview_url": preview or ""
        })
    remote = firestore_download("saved_books")
    with get_db() as db:
        for item in remote:
            book_id = item.get("book_id", "")
            if book_id:
                db.execute("""
                    INSERT OR IGNORE INTO saved_books
                    (book_id,title,author,publisher,year,description,cover_url,preview_url)
                    VALUES(?,?,?,?,?,?,?,?)
                """, (
                    book_id, item.get("title", ""), item.get("author", ""),
                    item.get("publisher", ""), item.get("year", ""),
                    item.get("description", ""), item.get("cover_url", ""),
                    item.get("preview_url", "")
                ))


def cloud_sync():
    sync_notes()
    sync_scores()
    sync_books()


# -------------------- LOGIN --------------------

class Login(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        outer = BoxLayout(orientation="vertical", padding=dp(22), spacing=dp(12))
        outer.add_widget(Widget(size_hint_y=0.35))
        outer.add_widget(make_label("QUANTUMedu", 31, BLUE, dp(55), "center", True))
        outer.add_widget(make_label("LEARN  •  GROW  •  ACHIEVE", 11, MUTED, dp(30), "center", True))
        card = make_card(padding=18, spacing=12, height=dp(330))
        card.add_widget(make_label("Welcome back", 21, NAVY, dp(38), bold=True))
        card.add_widget(make_label("Sign in to continue learning", 12, MUTED, dp(25)))
        self.email = make_input("Email address")
        self.password = make_input("Password", password=True)
        card.add_widget(self.email)
        card.add_widget(self.password)
        self.message = make_label("", 12, BLUE, dp(48), "center")
        card.add_widget(self.message)
        self.login_button = make_button("LOGIN", self.login)
        self.register_button = make_button("CREATE NEW ACCOUNT", self.register, color=BLUE_DARK)
        card.add_widget(self.login_button)
        card.add_widget(self.register_button)
        outer.add_widget(card)
        outer.add_widget(Widget(size_hint_y=0.4))
        self.add_widget(outer)
        self.busy = False

    def login(self, instance):
        self.authenticate(False)

    def register(self, instance):
        self.authenticate(True)

    def authenticate(self, register):
        if self.busy:
            return
        email = self.email.text.strip()
        password = self.password.text
        if not email or not password:
            self.message.text = "Enter email and password."
            return
        if "@" not in email or "." not in email.split("@")[-1]:
            self.message.text = "Enter a valid email address."
            return
        if len(password) < 6:
            self.message.text = "Password must have at least 6 characters."
            return
        if "WEKA_FIREBASE_API_KEY" in FIREBASE_API_KEY:
            self.message.text = "Add your Firebase API key in main.py first."
            return
        self.busy = True
        self.login_button.disabled = True
        self.register_button.disabled = True
        self.message.text = "Creating account..." if register else "Logging in..."
        run_thread(self.auth_worker, email, password, register)

    def auth_worker(self, email, password, register):
        try:
            data = firebase_auth(email, password, register)
            Clock.schedule_once(lambda dt, result=data: self.auth_success(result, register))
        except Exception as error:
            msg = str(error)
            Clock.schedule_once(lambda dt, message=msg: self.auth_error(message))

    def auth_success(self, data, register=False):
        global USER_TOKEN, USER_UID, USER_EMAIL
        self.busy = False
        self.login_button.disabled = False
        self.register_button.disabled = False
        USER_TOKEN = data["idToken"]
        USER_UID = data["localId"]
        USER_EMAIL = data.get("email", "")
        self.password.text = ""
        self.manager.current = "home"
        home = self.manager.get_screen("home")
        home.update_account()
        home.start_sync()

    def auth_error(self, message):
        self.busy = False
        self.login_button.disabled = False
        self.register_button.disabled = False
        self.message.text = "Could not sign in:\n" + message


# -------------------- HOME DASHBOARD --------------------

class Home(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(10), dp(14), dp(8)],
            spacing=dp(8)
        )

        # Clean top bar
        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        header.add_widget(make_label(
            "QUANTUMedu", 23, BLUE_DARK, dp(46), bold=True
        ))
        header.add_widget(make_label(
            "●", 12, GREEN, dp(46), "right", True
        ))
        root.add_widget(header)

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        body = BoxLayout(
            orientation="vertical",
            spacing=dp(13),
            padding=[dp(1), dp(3), dp(1), dp(12)],
            size_hint_y=None
        )
        body.bind(minimum_height=body.setter("height"))

        # Student dashboard heading is now OUTSIDE the welcome card.
        body.add_widget(make_label(
            "STUDENT DASHBOARD", 13, MUTED, dp(25), bold=True
        ))

        # Welcome card with enough vertical room for all three lines.
        profile = make_card(
            padding=dp(16), spacing=dp(5),
            height=dp(126), color=BLUE_DARK
        )
        profile.add_widget(make_label(
            "WELCOME BACK", 10, (0.80, 0.88, 1, 1),
            dp(20), bold=True
        ))
        self.student_name = make_label(
            "Welcome, Learner!", 21, WHITE, dp(39), bold=True
        )
        profile.add_widget(self.student_name)
        self.account = make_label(
            "Sign in to sync your learning", 11,
            (0.88, 0.92, 1, 1), dp(24)
        )
        profile.add_widget(self.account)
        body.add_widget(profile)

        body.add_widget(make_label(
            "YOUR LEARNING OVERVIEW", 14, NAVY, dp(27), bold=True
        ))

        stats = GridLayout(
            cols=2, spacing=dp(10), size_hint_y=None,
            row_default_height=dp(88), row_force_default=True
        )
        stats.bind(minimum_height=stats.setter("height"))
        self.notes_stat = self.make_stat_card("0", "Study notes", "▤")
        self.quiz_stat = self.make_stat_card("0", "Quiz attempts", "✓")
        self.books_stat = self.make_stat_card("0", "Saved books", "▣")
        self.courses_stat = self.make_stat_card("9", "Available subjects", "◇")
        for item in (
            self.notes_stat, self.quiz_stat,
            self.books_stat, self.courses_stat
        ):
            stats.add_widget(item)
        body.add_widget(stats)

        performance = make_card(
            padding=dp(14), spacing=dp(7), height=dp(112)
        )
        performance.add_widget(make_label(
            "QUIZ PERFORMANCE", 13, BLUE_DARK, dp(24), bold=True
        ))
        self.average_label = make_label(
            "No quiz results yet", 12, MUTED, dp(25)
        )
        performance.add_widget(self.average_label)
        self.progress = ProgressBar(
            max=100, value=0, size_hint_y=None, height=dp(12)
        )
        performance.add_widget(self.progress)
        body.add_widget(performance)

        body.add_widget(make_label(
            "EXPLORE YOUR LEARNING", 14, NAVY, dp(28), bold=True
        ))

        # Feature tiles: restore the original dashboard images from assets.
        # If an image is missing, show a clear icon as a fallback.
        grid = GridLayout(
            cols=2, spacing=dp(10), size_hint_y=None,
            row_default_height=dp(148), row_force_default=True
        )
        grid.bind(minimum_height=grid.setter("height"))

        items = [
            ("courses.png", "◇", "My Courses", "courses", "Explore subjects"),
            ("notes.png", "▤", "Study Notes", "notes", "Write and revise"),
            ("quiz.png", "✓", "Practice Quiz", "quiz", "Test your knowledge"),
            ("results.png", "★", "My Results", "results", "View your scores"),
            ("library.png", "⌕", "Online Library", "online", "Discover books"),
            ("saved.png", "▣", "Saved Books", "saved_books", "Your collection"),
            (None, "▶", "Video Lessons", "videos", "Watch lessons online"),
            (None, "✦", "QUANTUM AI", "ai", "Ask your study assistant")
        ]

        asset_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
        for image_name, symbol, title, screen, desc in items:
            card = make_card(
                padding=dp(9), spacing=dp(3), height=dp(148)
            )

            image_path = os.path.join(asset_dir, image_name) if image_name else None
            if image_path and os.path.isfile(image_path):
                picture = AsyncImage(
                    source=image_path,
                    size_hint=(1, None), height=dp(55),
                    allow_stretch=True, keep_ratio=False
                )
            else:
                picture = make_card(
                    padding=dp(2), spacing=dp(0),
                    height=dp(55), color=PALE_BLUE
                )
                picture.add_widget(make_label(
                    symbol, 29, BLUE_DARK, dp(49), "center", True
                ))
            card.add_widget(picture)

            card.add_widget(make_label(
                title, 12, NAVY, dp(25), bold=True
            ))
            card.add_widget(make_label(
                desc, 9, MUTED, dp(19)
            ))

            btn = Button(
                text="OPEN  →",
                size_hint_y=None, height=dp(25),
                font_size=dp(10), bold=True, color=BLUE,
                background_normal="",
                background_down="",
                background_color=(0, 0, 0, 0)
            )
            btn.bind(
                on_release=lambda x, target=screen:
                setattr(self.manager, "current", target)
            )
            card.add_widget(btn)
            grid.add_widget(card)

        body.add_widget(grid)
        scroll.add_widget(body)
        root.add_widget(scroll)

        actions = BoxLayout(
            size_hint_y=None, height=dp(48), spacing=dp(9)
        )
        actions.add_widget(make_button(
            "↻  SYNC DATA", self.start_sync, color=BLUE,
            height=dp(48)
        ))
        actions.add_widget(make_button(
            "LOGOUT", self.logout, color=BLUE_DARK,
            height=dp(48)
        ))
        root.add_widget(actions)

        self.add_widget(root)
        self.refresh_dashboard()

    def make_stat_card(self, value, caption, symbol):
        card = make_card(
            padding=dp(10), spacing=dp(3), height=dp(88)
        )
        card.add_widget(make_label(
            symbol + "  " + caption, 10, MUTED, dp(22), bold=True
        ))
        value_label = make_label(
            value, 21, BLUE_DARK, dp(32), bold=True
        )
        card.add_widget(value_label)
        card.value_label = value_label
        return card

    def refresh_dashboard(self):
        try:
            with get_db() as db:
                notes_count = db.execute(
                    "SELECT COUNT(*) FROM notes"
                ).fetchone()[0]
                quiz_count = db.execute(
                    "SELECT COUNT(*) FROM scores"
                ).fetchone()[0]
                books_count = db.execute(
                    "SELECT COUNT(*) FROM saved_books"
                ).fetchone()[0]
                totals = db.execute(
                    "SELECT COALESCE(SUM(score),0), "
                    "COALESCE(SUM(total),0) FROM scores"
                ).fetchone()

            self.notes_stat.value_label.text = str(notes_count)
            self.quiz_stat.value_label.text = str(quiz_count)
            self.books_stat.value_label.text = str(books_count)

            if totals[1] > 0:
                average = max(
                    0, min(100, round((totals[0] / totals[1]) * 100))
                )
                self.average_label.text = f"Average score: {average}%"
                self.progress.value = average
            else:
                self.average_label.text = "No quiz results yet"
                self.progress.value = 0
        except Exception:
            pass

        if USER_EMAIL:
            display_name = (
                USER_EMAIL.split("@")[0]
                .replace(".", " ").replace("_", " ").title()
            )
            self.student_name.text = (
                "Welcome, " + (display_name or "Student") + "!"
            )
            self.account.text = USER_EMAIL
        else:
            self.student_name.text = "Welcome, Learner!"
            self.account.text = "Sign in to sync your learning"

    def on_pre_enter(self, *args):
        self.refresh_dashboard()

    def update_account(self):
        self.refresh_dashboard()

    def start_sync(self, instance=None):
        if not USER_TOKEN:
            self.account.text = "Please login to sync."
            return
        self.account.text = "Synchronizing your data..."
        run_thread(self.sync_worker)

    def sync_worker(self):
        try:
            cloud_sync()
            Clock.schedule_once(lambda dt: self.sync_success())
        except Exception as error:
            msg = str(error)
            Clock.schedule_once(
                lambda dt, message=msg: self.sync_error(message)
            )

    def sync_success(self):
        self.account.text = (
            (USER_EMAIL or "") + "  •  Cloud sync completed"
        )
        self.refresh_dashboard()

    def sync_error(self, message):
        self.account.text = "Sync failed: " + message[:100]

    def logout(self, instance):
        global USER_TOKEN, USER_UID, USER_EMAIL
        USER_TOKEN = USER_UID = USER_EMAIL = None
        self.refresh_dashboard()
        self.manager.current = "login"


# -------------------- VIDEO LESSONS --------------------

class VideoLessons(Screen):
    """Opens educational YouTube search results in the device browser."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("VIDEO LESSONS", "Find educational videos for your subjects")
        root.add_widget(make_label(
            "Search for a topic or choose a subject below. An internet connection is required.",
            12, MUTED, dp(48)
        ))
        self.search_input = make_input("Example: Newton's laws of motion")
        root.add_widget(self.search_input)
        root.add_widget(make_button("SEARCH VIDEO LESSONS", self.search_topic))
        content = add_scroll(root, padding=4, spacing=dp(8))
        content.add_widget(make_label("POPULAR SUBJECTS", 13, BLUE_DARK, dp(30), bold=True))
        subjects = [
            "Mathematics lessons", "Physics lessons", "Chemistry lessons",
            "Biology lessons", "Computer Science lessons",
            "English language lessons", "Study skills for university"
        ]
        for subject in subjects:
            content.add_widget(make_button(
                subject, lambda button, query=subject: self.open_video_search(query),
                color=BLUE_DARK, height=dp(44)
            ))
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def search_topic(self, instance):
        topic = self.search_input.text.strip()
        if not topic:
            self.search_input.hint_text = "Please enter a topic first"
            return
        self.open_video_search(topic)

    def open_video_search(self, topic):
        search_url = "https://www.youtube.com/results?search_query=" + quote(topic + " educational lesson")
        webbrowser.open(search_url)


# -------------------- COURSES --------------------

class Courses(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("MY COURSES", "Choose a subject and keep learning")
        content = add_scroll(root)
        courses = [
            ("Mathematics", "Numbers, logic and problem solving"),
            ("Computer Science", "Understand computing concepts"),
            ("Physics", "Explore the laws of nature"),
            ("Programming", "Build skills through code"),
            ("Database Systems", "Learn how data is organised"),
            ("Computer Networks", "Understand connected systems"),
            ("Information Technology", "Technology for the real world"),
            ("Statistics", "Explore data and evidence"),
            ("Academic Writing", "Communicate ideas clearly")
        ]
        for name, desc in courses:
            card = make_card(height=dp(82), padding=12, spacing=2)
            card.add_widget(make_label("▰  " + name, 16, BLUE_DARK, dp(32), bold=True))
            card.add_widget(make_label(desc, 11, MUTED, dp(25)))
            content.add_widget(card)
        root.add_widget(back_button(self.manager))
        self.add_widget(root)


# -------------------- NOTES --------------------

class Notes(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("STUDY NOTES", "Capture important ideas from your classes")
        form = make_card(height=dp(315), padding=14, spacing=10)
        self.title_input = make_input("Note title")
        self.content_input = make_input("Write your lecture notes here...", height=dp(150), multiline=True)
        form.add_widget(self.title_input)
        form.add_widget(self.content_input)
        self.message = make_label("", 12, BLUE, dp(35), "center")
        form.add_widget(self.message)
        form.add_widget(make_button("SAVE NOTE", self.save_note))
        root.add_widget(form)
        root.add_widget(make_button("VIEW SAVED NOTES", self.view_notes, color=BLUE_DARK))
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def save_note(self, instance):
        title = self.title_input.text.strip()
        content = self.content_input.text.strip()
        if not title or not content:
            self.message.text = "Enter both title and content."
            return
        with get_db() as db:
            db.execute("INSERT INTO notes(title,content) VALUES (?,?)", (title, content))
        self.title_input.text = ""
        self.content_input.text = ""
        self.message.text = "✓ Note saved on this device. Sync from Home when ready."

    def view_notes(self, instance):
        self.manager.current = "saved_notes"


class SavedNotes(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("SAVED NOTES", "Your personal study notebook")
        self.content = add_scroll(root)
        root.add_widget(back_button(self.manager, "notes"))
        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.content.clear_widgets()
        with get_db() as db:
            rows = db.execute("SELECT title,content FROM notes ORDER BY id DESC").fetchall()
        if not rows:
            self.content.add_widget(make_label("No notes saved yet.", 14, MUTED, dp(60), "center"))
        for title, content in rows:
            card = make_card(height=dp(125), padding=12, spacing=5)
            card.add_widget(make_label(title or "Untitled", 16, BLUE_DARK, dp(30), bold=True))
            card.add_widget(make_label(content or "", 12, NAVY, dp(75)))
            self.content.add_widget(card)


# -------------------- QUIZ --------------------

class Quiz(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.questions = [
            ("What does CPU stand for?", ["Central Processing Unit", "Computer Personal Unit", "Central Program Unit"], 0),
            ("Which language is used in this app?", ["Java", "Python", "HTML"], 1),
            ("What does RAM mean?", ["Random Access Memory", "Read Access Module", "Run All Memory"], 0),
            ("Which one is an operating system?", ["Microsoft Word", "Linux", "Google Chrome"], 1),
            ("Which one is a database?", ["SQLite", "HTML", "CSS"], 0)
        ]
        self.index = 0
        self.score = 0
        self.finished = False
        self.saved = False
        root = page_layout("QUANTUM QUIZ", "Practice and improve your knowledge")
        self.progress = make_label("", 12, MUTED, dp(30), "center")
        root.add_widget(self.progress)
        panel = make_card(height=dp(145), padding=15, spacing=8)
        self.question = make_label("", 19, NAVY, dp(110), "center", True)
        panel.add_widget(self.question)
        root.add_widget(panel)
        self.feedback = make_label("", 13, BLUE, dp(40), "center")
        root.add_widget(self.feedback)
        self.buttons = []
        for _ in range(3):
            btn = make_button("", lambda x, n=len(self.buttons): self.answer(n))
            self.buttons.append(btn)
            root.add_widget(btn)
        root.add_widget(make_button("RESTART QUIZ", self.restart, color=BLUE_DARK))
        root.add_widget(back_button(self.manager))
        self.add_widget(root)
        self.load_question()

    def load_question(self):
        if self.index >= len(self.questions):
            self.finished = True
            self.question.text = "QUIZ COMPLETED!"
            self.feedback.text = f"Your score: {self.score}/{len(self.questions)}"
            if not self.saved:
                with get_db() as db:
                    db.execute("INSERT INTO scores(score,total) VALUES (?,?)",
                               (self.score, len(self.questions)))
                self.saved = True
            for btn in self.buttons:
                btn.text = "Completed"
                btn.disabled = True
            self.progress.text = "WELL DONE"
            return
        question, options, correct = self.questions[self.index]
        self.question.text = question
        self.progress.text = f"QUESTION {self.index + 1} OF {len(self.questions)}"
        self.feedback.text = "Choose the correct answer"
        for i, btn in enumerate(self.buttons):
            btn.text = options[i]
            btn.disabled = False

    def answer(self, choice):
        if self.finished:
            return
        correct = self.questions[self.index][2]
        self.feedback.text = "✓ Correct!" if choice == correct else "Not quite. Keep going!"
        if choice == correct:
            self.score += 1
        self.index += 1
        for btn in self.buttons:
            btn.disabled = True
        Clock.schedule_once(lambda dt: self.load_question(), 0.8)

    def restart(self, instance):
        self.index = 0
        self.score = 0
        self.finished = False
        self.saved = False
        self.load_question()


# -------------------- RESULTS --------------------

class Results(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("MY RESULTS", "Track your quiz performance")
        self.content = add_scroll(root)
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.content.clear_widgets()
        with get_db() as db:
            rows = db.execute("SELECT score,total FROM scores ORDER BY id DESC").fetchall()
        if not rows:
            self.content.add_widget(make_label("No quiz results yet.", 14, MUTED, dp(60), "center"))
        for i, (score, total) in enumerate(rows, 1):
            percent = int((score / total) * 100) if total else 0
            card = make_card(height=dp(85), padding=12, spacing=3)
            card.add_widget(make_label(f"QUIZ {i}  •  {score}/{total}", 16, BLUE_DARK, dp(30), bold=True))
            card.add_widget(make_label(f"Your score: {percent}%", 12, MUTED, dp(25)))
            self.content.add_widget(card)


# -------------------- SAVED BOOKS --------------------

class SavedBooks(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("MY SAVED BOOKS", "Your personal reading collection")
        self.content = add_scroll(root)
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.refresh_books()

    def refresh_books(self):
        self.content.clear_widgets()
        with get_db() as db:
            books = db.execute("""
                SELECT book_id,title,author,publisher,year,description,cover_url,preview_url
                FROM saved_books ORDER BY rowid DESC
            """).fetchall()
        if not books:
            self.content.add_widget(make_label("No saved books yet. Visit Online Library to discover books.",
                                               14, MUTED, dp(75), "center"))
            return
        for book in books:
            book_id, title, author, publisher, year, description, cover_url, preview_url = book
            card = make_card(height=dp(340), padding=12, spacing=6)
            card.add_widget(make_label(title or "Unknown title", 16, BLUE_DARK, dp(38), bold=True))
            if cover_url:
                card.add_widget(AsyncImage(source=cover_url, size_hint_y=None,
                                           height=dp(145), allow_stretch=True, keep_ratio=True))
            card.add_widget(make_label("Author: " + (author or "Unknown"), 12, NAVY, dp(26)))
            card.add_widget(make_label("Publisher: " + (publisher or "Unknown"), 11, MUTED, dp(24)))
            row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(7))
            row.add_widget(make_button("VIEW BOOK", lambda x, url=preview_url: self.open_book(url)))
            row.add_widget(make_button("REMOVE", lambda x, bid=book_id: self.remove_book(bid),
                                       color=RED))
            card.add_widget(row)
            self.content.add_widget(card)

    def open_book(self, url):
        if url:
            webbrowser.open(url)

    def remove_book(self, book_id):
        with get_db() as db:
            db.execute("DELETE FROM saved_books WHERE book_id=?", (book_id,))
        self.refresh_books()


# -------------------- ONLINE LIBRARY --------------------

class OnlineLibrary(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = page_layout("ONLINE LIBRARY", "Search books from Google Books")
        self.search_input = make_input("Search e.g. Computer Science")
        root.add_widget(self.search_input)
        root.add_widget(make_button("SEARCH GOOGLE BOOKS", self.search_books))
        root.add_widget(make_button("MY SAVED BOOKS", self.open_saved_books, color=BLUE_DARK))
        self.results = add_scroll(root)
        self.results.add_widget(make_label("Discover books, explore covers and save your favourites.",
                                           13, MUTED, dp(70), "center"))
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def open_saved_books(self, instance):
        self.manager.current = "saved_books"

    def search_books(self, instance):
        query = self.search_input.text.strip()
        if not query:
            self.results.clear_widgets()
            self.results.add_widget(make_label("Please enter a search term.", 14, MUTED, dp(55), "center"))
            return
        if "WEKA_GOOGLE_BOOKS_API_KEY" in GOOGLE_BOOKS_API_KEY:
            self.results.clear_widgets()
            self.results.add_widget(make_label("Add your Google Books API key in main.py first.",
                                                13, RED, dp(60), "center"))
            return
        self.results.clear_widgets()
        self.results.add_widget(make_label("Searching Google Books...", 14, BLUE, dp(55), "center"))
        run_thread(self.fetch_books, query)

    def fetch_books(self, query):
        try:
            response = requests.get(
                "https://www.googleapis.com/books/v1/volumes",
                params={"q": query, "maxResults": 10, "printType": "books",
                        "orderBy": "relevance", "key": GOOGLE_BOOKS_API_KEY},
                timeout=25
            )
            response.raise_for_status()
            books = response.json().get("items", [])
            Clock.schedule_once(lambda dt, result=books: self.show_books(result))
        except Exception as error:
            msg = str(error)
            Clock.schedule_once(lambda dt, message=msg: self.show_error(message))

    def show_error(self, message):
        self.results.clear_widgets()
        self.results.add_widget(make_label("Unable to load books. Check your internet.\n" + message,
                                           13, RED, dp(100), "center"))

    def show_books(self, books):
        self.results.clear_widgets()
        if not books:
            self.results.add_widget(make_label("No books found. Try another search.",
                                               14, MUTED, dp(65), "center"))
            return
        self.results.add_widget(make_label(f"FOUND {len(books)} BOOKS", 16, BLUE, dp(38), bold=True))
        for book in books:
            info = book.get("volumeInfo", {})
            book_id = book.get("id", "")
            title = info.get("title", "Unknown title")
            authors = info.get("authors", [])
            author = ", ".join(authors[:3]) if authors else "Unknown author"
            publisher = info.get("publisher", "Unknown publisher")
            year = info.get("publishedDate", "Unknown")
            description = info.get("description", "No description available.")
            if len(description) > 260:
                description = description[:260] + "..."
            links = info.get("imageLinks", {})
            cover_url = links.get("thumbnail") or links.get("smallThumbnail") or ""
            if cover_url:
                cover_url = cover_url.replace("http://", "https://", 1)
            preview_url = info.get("previewLink") or info.get("infoLink") or ""
            with get_db() as db:
                saved = db.execute("SELECT 1 FROM saved_books WHERE book_id=?", (book_id,)).fetchone()
            card = make_card(height=dp(440), padding=12, spacing=6)
            card.add_widget(make_label(title, 16, BLUE_DARK, dp(42), bold=True))
            if cover_url:
                card.add_widget(AsyncImage(source=cover_url, size_hint_y=None,
                                           height=dp(160), allow_stretch=True, keep_ratio=True))
            else:
                card.add_widget(make_label("BOOK COVER NOT AVAILABLE", 11, MUTED, dp(55), "center"))
            card.add_widget(make_label("Author: " + author, 12, NAVY, dp(26)))
            card.add_widget(make_label("Publisher: " + publisher + "  •  " + year,
                                       11, MUTED, dp(25)))
            card.add_widget(make_label(description, 11, NAVY, dp(62)))
            if preview_url:
                card.add_widget(make_button("VIEW BOOK", lambda x, url=preview_url: self.open_book(url)))
            save_btn = make_button("SAVED ✓" if saved else "♡  SAVE BOOK",
                                   lambda x, data=(book_id, title, author, publisher,
                                                   year, description, cover_url, preview_url):
                                   self.save_book(data, x),
                                   color=GREEN if saved else BLUE_DARK)
            if saved:
                save_btn.disabled = True
            card.add_widget(save_btn)
            self.results.add_widget(card)

    def save_book(self, data, button):
        book_id, title, author, publisher, year, description, cover_url, preview_url = data
        if not book_id:
            return
        with get_db() as db:
            db.execute("""
                INSERT OR IGNORE INTO saved_books
                (book_id,title,author,publisher,year,description,cover_url,preview_url)
                VALUES(?,?,?,?,?,?,?,?)
            """, (book_id, title, author, publisher, year, description, cover_url, preview_url))
        button.text = "SAVED ✓"
        button.disabled = True

    def open_book(self, url):
        if url:
            webbrowser.open(url)


# -------------------- QUANTUM AI --------------------

class QuantumAI(Screen):
    """Educational chat assistant powered by the OpenAI Responses API."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.history = []
        self.busy = False

        root = BoxLayout(
            orientation="vertical", padding=[dp(14), dp(10)], spacing=dp(8)
        )
        root.add_widget(make_label("✦  QUANTUM AI", 23, BLUE_DARK, dp(42), bold=True))
        root.add_widget(make_label(
            "Your study assistant • Ask questions about any subject",
            11, MUTED, dp(25)
        ))

        self.chat = add_scroll(root, padding=dp(5), spacing=dp(8))
        self.add_message(
            "QUANTUM AI",
            "Hello! I can help you understand Mathematics, Physics, Chemistry, "
            "Computer Science and other subjects. What would you like to learn today?",
            False
        )

        self.status = make_label("Ready", 10, MUTED, dp(22))
        root.add_widget(self.status)

        self.question = make_input(
            "Type your question here...", height=dp(88), multiline=True
        )
        root.add_widget(self.question)

        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.send_button = make_button("SEND  ➤", self.send_question, color=BLUE)
        actions.add_widget(self.send_button)
        actions.add_widget(make_button("CLEAR CHAT", self.clear_chat,
                                      color=BLUE_DARK, height=dp(48)))
        root.add_widget(actions)
        root.add_widget(back_button(self.manager))
        self.add_widget(root)

    def add_message(self, speaker, message, is_user):
        color = PALE_BLUE if is_user else WHITE
        card = make_card(padding=dp(10), spacing=dp(5), color=color)
        card.add_widget(make_label(
            speaker, 10, BLUE if is_user else BLUE_DARK, dp(20), bold=True
        ))
        # Keep long answers readable and allow the chat to scroll.
        text_label = Label(
            text=str(message), color=NAVY, font_size=dp(13),
            size_hint_y=None, halign="left", valign="top"
        )
        text_label.bind(width=lambda obj, width: setattr(obj, "text_size", (width, None)))
        text_label.bind(texture_size=lambda obj, size: setattr(obj, "height", size[1] + dp(8)))
        text_label.height = dp(40)
        card.add_widget(text_label)
        card.bind(minimum_height=card.setter("height"))
        self.chat.add_widget(card)
        Clock.schedule_once(lambda dt: self._scroll_to_bottom(), 0.1)

    def _scroll_to_bottom(self):
        try:
            scroll = self.chat.parent
            scroll.scroll_y = 0
        except Exception:
            pass

    def send_question(self, instance):
        question = self.question.text.strip()
        if not question:
            self.status.text = "Type a question first."
            return
        if self.busy:
            return
        if not OPENAI_API_KEY:
            self.status.text = "OpenAI API key haijawekwa."
            self.add_message(
                "QUANTUM AI",
                "OpenAI API key haijawekwa. Fungua main.py, tafuta sehemu ya OPENAI_API_KEY "
                "na weka key yako hapo. Usishiriki key hiyo.",
                False
            )
            return

        self.question.text = ""
        self.add_message("YOU", question, True)
        self.history.append({"role": "user", "content": question})
        self.history = self.history[-12:]
        self.busy = True
        self.send_button.disabled = True
        self.status.text = "QUANTUM AI is thinking..."
        run_thread(self.ask_openai, list(self.history))

    def ask_openai(self, history):
        try:
            response = requests.post(
                "https://api.openai.com/v1/responses",
                headers={
                    "Authorization": "Bearer " + OPENAI_API_KEY,
                    "Content-Type": "application/json"
                },
                json={
                    "model": OPENAI_MODEL,
                    "instructions": (
                        "You are QUANTUM AI, a friendly educational assistant inside "
                        "the QUANTUMedu learning app. Help students learn step by step. "
                        "Explain concepts clearly, use simple language, show worked "
                        "examples when useful, and ask a short check-for-understanding "
                        "question when appropriate. Reply in the language used by the "
                        "student (English or Swahili). Be honest when unsure."
                    ),
                    "input": history,
                    "max_output_tokens": 900
                },
                timeout=60
            )
            try:
                data = response.json()
            except ValueError:
                raise Exception("The AI service returned an unreadable response.")

            if response.status_code != 200:
                error_info = data.get("error", {})
                code = error_info.get("code", "")
                message = error_info.get("message", "")
                if response.status_code == 401:
                    raise Exception("OpenAI API key is invalid. Check OPENAI_API_KEY in main.py.")
                if response.status_code == 429:
                    raise Exception("API limit or available balance reached. Check your API account.")
                raise Exception(message or ("OpenAI request failed (HTTP " + str(response.status_code) + ")."))

            answer_parts = []
            for item in data.get("output", []):
                if item.get("type") == "message":
                    for part in item.get("content", []):
                        if part.get("type") == "output_text" and part.get("text"):
                            answer_parts.append(part["text"])
            answer = "\n".join(answer_parts).strip()
            if not answer:
                answer = "I could not create a text answer. Please try again."
            Clock.schedule_once(lambda dt, text=answer: self.show_answer(text))
        except requests.exceptions.Timeout:
            Clock.schedule_once(lambda dt: self.show_error("Request timed out. Check your connection and try again."))
        except requests.exceptions.ConnectionError:
            Clock.schedule_once(lambda dt: self.show_error("Cannot connect. Check your internet connection."))
        except Exception as error:
            message = str(error)
            Clock.schedule_once(lambda dt, text=message: self.show_error(text))

    def show_answer(self, answer):
        self.busy = False
        self.send_button.disabled = False
        self.history.append({"role": "assistant", "content": answer})
        self.history = self.history[-12:]
        self.add_message("QUANTUM AI", answer, False)
        self.status.text = "Answer received"

    def show_error(self, message):
        self.busy = False
        self.send_button.disabled = False
        self.status.text = "Could not get an answer."
        self.add_message("CONNECTION MESSAGE", message, False)

    def clear_chat(self, instance):
        if self.busy:
            return
        self.history = []
        self.chat.clear_widgets()
        self.add_message(
            "QUANTUM AI",
            "Chat cleared. Ask me a question whenever you are ready.",
            False
        )
        self.status.text = "Ready"


# -------------------- APP START --------------------

class QuantumEduApp(App):
    def build(self):
        self.title = "QUANTUMedu"
        setup_database()
        manager = ScreenManager()
        manager.add_widget(Login(name="login"))
        manager.add_widget(Home(name="home"))
        manager.add_widget(Courses(name="courses"))
        manager.add_widget(Notes(name="notes"))
        manager.add_widget(SavedNotes(name="saved_notes"))
        manager.add_widget(Quiz(name="quiz"))
        manager.add_widget(Results(name="results"))
        manager.add_widget(OnlineLibrary(name="online"))
        manager.add_widget(SavedBooks(name="saved_books"))
        manager.add_widget(VideoLessons(name="videos"))
        manager.add_widget(QuantumAI(name="ai"))
        manager.current = "login"
        Window.bind(on_keyboard=self.on_keyboard)
        return manager

    def on_keyboard(self, window, key, *args):
        if key == 27:
            if self.root.current == "home":
                return True
            if self.root.current != "login":
                self.root.current = "home"
                return True
            return True
        return False


if __name__ == "__main__":
    QuantumEduApp().run()
