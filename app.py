import os
import sqlite3
import secrets
from pathlib import Path
from functools import wraps
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, g, abort
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "online_courses.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "change-this-secret-key-before-deployment"
)
app.config["WTF_CSRF_ENABLED"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
csrf = CSRFProtect(app)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 5000")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def table_columns(db, table_name):
    return {row["name"] for row in db.execute(
        f'PRAGMA table_info("{table_name}")'
    ).fetchall()}


def ensure_column(db, table, column, declaration):
    if column not in table_columns(db, table):
        db.execute(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {declaration}')


def init_database():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")

    try:
        existing = {r["name"] for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()}

        if "users" in existing:
            cols = table_columns(db, "users")
            if "full_name" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
                source = next((c for c in ("username", "name", "fio") if c in cols), None)
                if source:
                    db.execute(
                        f'UPDATE users SET full_name = COALESCE(NULLIF("{source}", \'\'), \'Пользователь\')'
                    )
                else:
                    db.execute("UPDATE users SET full_name = 'Пользователь' WHERE full_name IS NULL OR full_name = ''")
            else:
                db.execute("UPDATE users SET full_name = 'Пользователь' WHERE full_name IS NULL OR full_name = ''")

            cols = table_columns(db, "users")
            if "email" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN email TEXT")
            if "role" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'студент'")
            if "password" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN password TEXT")


        if "courses" in existing:
            cols = table_columns(db, "courses")

            if "instructor_id" not in cols and "teacher_id" in cols:
                db.execute("ALTER TABLE courses ADD COLUMN instructor_id INTEGER")
                db.execute("UPDATE courses SET instructor_id = teacher_id WHERE instructor_id IS NULL")
                cols = table_columns(db, "courses")

            if "status" not in cols:
                db.execute("ALTER TABLE courses ADD COLUMN status TEXT NOT NULL DEFAULT 'опубликован'")
            if "price" not in cols:
                db.execute("ALTER TABLE courses ADD COLUMN price REAL NOT NULL DEFAULT 0")
            if "level" not in cols:
                db.execute("ALTER TABLE courses ADD COLUMN level TEXT NOT NULL DEFAULT 'начальный'")
            if "created_at" not in cols:
                db.execute("ALTER TABLE courses ADD COLUMN created_at TEXT")
                db.execute("UPDATE courses SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL")

        if "lessons" in existing:
            cols = table_columns(db, "lessons")
            if "lesson_order" not in cols:
                db.execute("ALTER TABLE lessons ADD COLUMN lesson_order INTEGER NOT NULL DEFAULT 1")
            if "duration_min" not in cols:
                db.execute("ALTER TABLE lessons ADD COLUMN duration_min INTEGER NOT NULL DEFAULT 10")

        if "enrollments" in existing:
            cols = table_columns(db, "enrollments")
            if "status" not in cols:
                db.execute("ALTER TABLE enrollments ADD COLUMN status TEXT NOT NULL DEFAULT 'активно'")
            if "enrolled_at" not in cols:
                db.execute("ALTER TABLE enrollments ADD COLUMN enrolled_at TEXT")
                db.execute("UPDATE enrollments SET enrolled_at = CURRENT_TIMESTAMP WHERE enrolled_at IS NULL")

        db.executescript("""
        CREATE TABLE IF NOT EXISTS lesson_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            lesson_id INTEGER NOT NULL,
            completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, lesson_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, course_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS certificates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            certificate_code TEXT NOT NULL UNIQUE,
            issued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, course_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lesson_id INTEGER NOT NULL UNIQUE,
            title TEXT NOT NULL DEFAULT 'Тест по уроку',
            FOREIGN KEY(lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            question_text TEXT NOT NULL,
            FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL,
            answer_text TEXT NOT NULL,
            is_correct INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(question_id) REFERENCES questions(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quiz_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL DEFAULT 0,
            total_questions INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS quiz_result_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            result_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            answer_id INTEGER,
            is_correct INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(result_id) REFERENCES quiz_results(id) ON DELETE CASCADE,
            FOREIGN KEY(question_id) REFERENCES questions(id) ON DELETE CASCADE,
            FOREIGN KEY(answer_id) REFERENCES answers(id) ON DELETE SET NULL
        );
        """)
        db.commit()
    finally:
        db.close()

init_database()

@app.before_request
def load_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id:
        # full_name создаётся init_database даже в старой базе.
        g.user = get_db().execute(
            "SELECT id, full_name, email, role FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        if g.user is None:
            session.clear()


@app.context_processor
def inject_user():
    return {"current_user": g.get("user")}


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Для продолжения необходимо войти.", "info")
            return redirect(url_for("login"))
        return view(**kwargs)
    return wrapped_view


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if g.user["role"] not in roles:
                abort(403)
            return view(**kwargs)
        return wrapped_view
    return decorator


def get_course(course_id):
    course = get_db().execute("""
        SELECT courses.*, users.full_name AS instructor_name,
               categories.name AS category_name
        FROM courses
        JOIN users ON users.id = courses.instructor_id
        JOIN categories ON categories.id = courses.category_id
        WHERE courses.id = ?
    """, (course_id,)).fetchone()
    if course is None:
        abort(404)
    return course


def can_manage_course(course):
    if g.user is None:
        return False
    if g.user["role"] == "администратор":
        return True
    return (g.user["role"] == "преподаватель" and
            course["instructor_id"] == g.user["id"])


def is_enrolled(course_id):
    if g.user is None or g.user["role"] != "студент":
        return False
    return get_db().execute("""
        SELECT id FROM enrollments WHERE user_id = ? AND course_id = ?
    """, (g.user["id"], course_id)).fetchone() is not None


def can_access_lesson(course):
    if can_manage_course(course):
        return True
    if course["status"] != "опубликован":
        return False
    return is_enrolled(course["id"])


def get_lesson_with_course(lesson_id):
    lesson = get_db().execute("""
        SELECT lessons.*, courses.title AS course_title,
               courses.id AS course_id, courses.instructor_id,
               courses.status AS course_status
        FROM lessons JOIN courses ON courses.id = lessons.course_id
        WHERE lessons.id = ?
    """, (lesson_id,)).fetchone()
    if lesson is None:
        abort(404)
    return lesson


def require_lesson_access(lesson):
    course = {"id": lesson["course_id"],
              "instructor_id": lesson["instructor_id"],
              "status": lesson["course_status"]}
    if not can_access_lesson(course):
        abort(403)


def safe_float(value, default=-1):
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default

@app.route("/")
def index():
    db = get_db()
    search = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)
    query = """
        SELECT courses.*, users.full_name AS instructor_name,
               categories.name AS category_name
        FROM courses
        JOIN users ON users.id = courses.instructor_id
        JOIN categories ON categories.id = courses.category_id
        WHERE courses.status = 'опубликован'
    """
    params = []
    if search:
        query += " AND (courses.title LIKE ? OR courses.description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if category_id:
        query += " AND courses.category_id = ?"
        params.append(category_id)
    query += " ORDER BY courses.id DESC"
    courses = db.execute(query, params).fetchall()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    enrolled_ids = set()
    if g.user and g.user["role"] == "студент":
        enrolled_ids = {r["course_id"] for r in db.execute(
            "SELECT course_id FROM enrollments WHERE user_id = ?",
            (g.user["id"],)).fetchall()}
    return render_template("index.html", courses=courses,
                           categories=categories, search=search,
                           selected_category=category_id,
                           enrolled_ids=enrolled_ids)


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_again = request.form.get("password_again", "")
        error = None
        if not full_name or not email or not password:
            error = "Заполните все поля."
        elif "@" not in email:
            error = "Введите корректный адрес электронной почты."
        elif password != password_again:
            error = "Пароли не совпадают."
        elif len(password) < 8:
            error = "Пароль должен содержать минимум 8 символов."
        if error is None:
            try:
                cur = get_db().execute("""
                    INSERT INTO users (full_name, email, password, role)
                    VALUES (?, ?, ?, 'студент')
                """, (full_name, email, generate_password_hash(password)))
                get_db().commit()
                session.clear()
                session["user_id"] = cur.lastrowid
                flash("Регистрация успешно завершена!", "success")
                return redirect(url_for("index"))
            except sqlite3.IntegrityError:
                error = "Пользователь с такой почтой уже существует."
        flash(error, "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE lower(email) = ?", (email,)
        ).fetchone()
        valid = False
        if user:
            stored = user["password"] or ""
            try:
                valid = check_password_hash(stored, password)
            except (ValueError, TypeError):
                valid = False
            # Поддержка старых аккаунтов с паролем в открытом виде:
            if not valid and stored == password:
                valid = True
                get_db().execute("UPDATE users SET password = ? WHERE id = ?",
                                 (generate_password_hash(password), user["id"]))
                get_db().commit()
        if not valid:
            flash("Неверная почта или пароль.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash("Вы успешно вошли в систему!", "success")
            return redirect(url_for("index"))
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "info")
    return redirect(url_for("index"))


@app.route("/profile")
@login_required
def profile():
    db = get_db()
    if g.user["role"] == "студент":
        total = db.execute("SELECT COUNT(*) FROM enrollments WHERE user_id = ?",
                           (g.user["id"],)).fetchone()[0]
        completed = db.execute("SELECT COUNT(*) FROM enrollments WHERE user_id = ? AND status = 'завершено'",
                               (g.user["id"],)).fetchone()[0]
    elif g.user["role"] == "преподаватель":
        total = db.execute("SELECT COUNT(*) FROM courses WHERE instructor_id = ?",
                           (g.user["id"],)).fetchone()[0]
        completed = 0
    else:
        total = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        completed = 0
    return render_template("profile.html", total_courses=total,
                           completed_courses=completed)


@app.route("/course/<int:course_id>")
def course_detail(course_id):
    db = get_db()
    course = get_course(course_id)
    owner = can_manage_course(course)

    if course["status"] != "опубликован" and not owner:
        abort(404)

    lessons = db.execute("""
        SELECT id, course_id, title, lesson_order, duration_min
        FROM lessons
        WHERE course_id = ?
        ORDER BY lesson_order
    """, (course_id,)).fetchall()

    review_stats = db.execute("""
        SELECT AVG(rating) AS average, COUNT(*) AS count
        FROM reviews
        WHERE course_id = ?
    """, (course_id,)).fetchone()

    reviews = db.execute("""
        SELECT reviews.*, users.full_name
        FROM reviews
        JOIN users ON users.id = reviews.user_id
        WHERE reviews.course_id = ?
        ORDER BY reviews.created_at DESC
    """, (course_id,)).fetchall()

    return render_template(
        "course_detail.html",
        course=course,
        lessons=lessons,
        is_enrolled=is_enrolled(course_id),
        is_owner=owner,
        review_stats=review_stats,
        reviews=reviews
    )

@app.post("/course/<int:course_id>/enroll")
@login_required
@role_required("студент")
def enroll(course_id):
    course = get_course(course_id)
    if course["status"] != "опубликован":
        abort(404)
    db = get_db()
    db.execute("INSERT OR IGNORE INTO enrollments (user_id, course_id, status) VALUES (?, ?, 'активно')",
               (g.user["id"], course_id))
    db.commit()
    flash("Вы записаны на курс!", "success")
    return redirect(url_for("course_detail", course_id=course_id))


@app.route("/my-courses")
@login_required
def my_courses():
    db = get_db()
    if g.user["role"] == "студент":
        courses = db.execute("""
            SELECT courses.*, enrollments.status AS enrollment_status,
                   users.full_name AS instructor_name, categories.name AS category_name
            FROM enrollments JOIN courses ON courses.id = enrollments.course_id
            JOIN users ON users.id = courses.instructor_id
            JOIN categories ON categories.id = courses.category_id
            WHERE enrollments.user_id = ? ORDER BY enrollments.id DESC
        """, (g.user["id"],)).fetchall()
        title = "Моё обучение"
    elif g.user["role"] == "преподаватель":
        courses = db.execute("""
            SELECT courses.*, courses.status AS enrollment_status,
                   users.full_name AS instructor_name, categories.name AS category_name
            FROM courses JOIN users ON users.id = courses.instructor_id
            JOIN categories ON categories.id = courses.category_id
            WHERE courses.instructor_id = ? ORDER BY courses.id DESC
        """, (g.user["id"],)).fetchall()
        title = "Мои курсы"
    else:
        courses = db.execute("""
            SELECT courses.*, courses.status AS enrollment_status,
                   users.full_name AS instructor_name, categories.name AS category_name
            FROM courses JOIN users ON users.id = courses.instructor_id
            JOIN categories ON categories.id = courses.category_id
            ORDER BY courses.id DESC
        """).fetchall()
        title = "Все курсы"
    return render_template("my_courses.html", courses=courses, page_title=title)


@app.route("/lesson/<int:lesson_id>")
@login_required
def lesson_detail(lesson_id):
    lesson = get_lesson_with_course(lesson_id)
    require_lesson_access(lesson)
    progress = get_db().execute("SELECT id FROM lesson_progress WHERE user_id = ? AND lesson_id = ?",
                                (g.user["id"], lesson_id)).fetchone()
    quiz = get_db().execute("SELECT id, title FROM quizzes WHERE lesson_id = ?",
                            (lesson_id,)).fetchone()
    return render_template("lesson_detail.html", lesson=lesson,
                           is_completed=progress is not None, quiz=quiz)


@app.post("/lesson/<int:lesson_id>/complete")
@login_required
@role_required("студент")
def complete_lesson(lesson_id):
    lesson = get_lesson_with_course(lesson_id)
    require_lesson_access(lesson)
    db = get_db()
    db.execute("INSERT OR IGNORE INTO lesson_progress (user_id, lesson_id) VALUES (?, ?)",
               (g.user["id"], lesson_id))
    total = db.execute("SELECT COUNT(*) FROM lessons WHERE course_id = ?",
                       (lesson["course_id"],)).fetchone()[0]
    done = db.execute("""
        SELECT COUNT(*) FROM lesson_progress lp JOIN lessons l ON l.id = lp.lesson_id
        WHERE lp.user_id = ? AND l.course_id = ?
    """, (g.user["id"], lesson["course_id"])).fetchone()[0]
    if total > 0 and done >= total:
        db.execute("UPDATE enrollments SET status = 'завершено' WHERE user_id = ? AND course_id = ?",
                   (g.user["id"], lesson["course_id"]))
        db.execute("""
            INSERT OR IGNORE INTO certificates (user_id, course_id, certificate_code)
            VALUES (?, ?, ?)
        """, (g.user["id"], lesson["course_id"], secrets.token_hex(8).upper()))
    db.commit()
    flash("Урок отмечен как завершённый.", "success")
    return redirect(url_for("lesson_detail", lesson_id=lesson_id))


@app.route("/my-learning")
@login_required
@role_required("студент")
def my_learning():
    rows = get_db().execute("""
        SELECT c.id, c.title, c.status, u.full_name AS instructor_name,
               COUNT(DISTINCT l.id) AS total_lessons,
               COUNT(DISTINCT lp.lesson_id) AS completed_lessons
        FROM enrollments e JOIN courses c ON c.id = e.course_id
        JOIN users u ON u.id = c.instructor_id
        LEFT JOIN lessons l ON l.course_id = c.id
        LEFT JOIN lesson_progress lp ON lp.lesson_id = l.id AND lp.user_id = e.user_id
        WHERE e.user_id = ? GROUP BY c.id ORDER BY e.id DESC
    """, (g.user["id"],)).fetchall()
    return render_template("my_learning.html", courses=rows)

@app.route("/teacher/create-course", methods=["GET", "POST"])
@login_required
@role_required("преподаватель", "администратор")
def create_course():
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id", type=int)
        level = request.form.get("level", "начальный")
        status = request.form.get("status", "черновик")
        price = safe_float(request.form.get("price", "0"))
        exists = db.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
        if not title or not description:
            flash("Заполните название и описание.", "error")
        elif not exists:
            flash("Выберите существующую категорию.", "error")
        elif level not in {"начальный", "средний", "продвинутый"}:
            flash("Некорректный уровень сложности.", "error")
        elif status not in {"черновик", "опубликован"} or price < 0:
            flash("Проверьте статус и стоимость курса.", "error")
        else:
            cur = db.execute("""
                INSERT INTO courses (title, description, instructor_id, category_id, price, level, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (title, description, g.user["id"], category_id, price, level, status))
            db.commit()
            flash("Курс успешно создан!", "success")
            return redirect(url_for("manage_lessons", course_id=cur.lastrowid))
    return render_template("create_course.html", categories=categories)


@app.route("/teacher/course/<int:course_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("преподаватель", "администратор")
def edit_course(course_id):
    db = get_db()
    course = get_course(course_id)
    if not can_manage_course(course):
        abort(403)
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id", type=int)
        level = request.form.get("level", "")
        status = request.form.get("status", "")
        price = safe_float(request.form.get("price", "0"))
        exists = db.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
        if not title or not description:
            flash("Заполните все обязательные поля.", "error")
        elif not exists:
            flash("Выберите категорию.", "error")
        elif level not in {"начальный", "средний", "продвинутый"}:
            flash("Некорректный уровень сложности.", "error")
        elif status not in {"черновик", "опубликован"} or price < 0:
            flash("Проверьте стоимость и статус.", "error")
        else:
            db.execute("""UPDATE courses SET title=?, description=?, category_id=?, price=?, level=?, status=? WHERE id=?""",
                       (title, description, category_id, price, level, status, course_id))
            db.commit()
            flash("Изменения сохранены.", "success")
            return redirect(url_for("course_detail", course_id=course_id))
    return render_template("edit_course.html", course=course, categories=categories)


@app.post("/teacher/course/<int:course_id>/delete")
@login_required
@role_required("преподаватель", "администратор")
def delete_course(course_id):
    course = get_course(course_id)
    if not can_manage_course(course):
        abort(403)
    db = get_db()
    try:
        db.execute("DELETE FROM enrollments WHERE course_id = ?", (course_id,))
        db.execute("DELETE FROM lessons WHERE course_id = ?", (course_id,))
        db.execute("DELETE FROM courses WHERE id = ?", (course_id,))
        db.commit()
    except sqlite3.Error:
        db.rollback()
        flash("Не удалось удалить курс. Проверьте связанные данные.", "error")
        return redirect(url_for("my_courses"))
    flash("Курс удалён.", "success")
    return redirect(url_for("my_courses"))


@app.route("/teacher/course/<int:course_id>/lessons", methods=["GET", "POST"])
@login_required
@role_required("преподаватель", "администратор")
def manage_lessons(course_id):
    db = get_db()
    course = get_course(course_id)
    if not can_manage_course(course):
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        duration = request.form.get("duration_min", type=int)
        if not title or not content:
            flash("Заполните название и содержание урока.", "error")
        elif duration is None or duration < 1:
            flash("Укажите правильную продолжительность.", "error")
        else:
            order = db.execute("SELECT COALESCE(MAX(lesson_order), 0) + 1 FROM lessons WHERE course_id = ?",
                               (course_id,)).fetchone()[0]
            db.execute("INSERT INTO lessons (course_id, title, content, lesson_order, duration_min) VALUES (?, ?, ?, ?, ?)",
                       (course_id, title, content, order, duration))
            db.commit()
            flash("Урок добавлен!", "success")
            return redirect(url_for("manage_lessons", course_id=course_id))
    lessons = db.execute("SELECT * FROM lessons WHERE course_id = ? ORDER BY lesson_order", (course_id,)).fetchall()
    return render_template("manage_lessons.html", course=course, lessons=lessons)


@app.post("/teacher/lesson/<int:lesson_id>/delete")
@login_required
@role_required("преподаватель", "администратор")
def delete_lesson(lesson_id):
    lesson = get_lesson_with_course(lesson_id)
    course = get_course(lesson["course_id"])
    if not can_manage_course(course):
        abort(403)
    get_db().execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
    get_db().commit()
    flash("Урок удалён.", "success")
    return redirect(url_for("manage_lessons", course_id=course["id"]))

@app.route("/course/<int:course_id>/reviews", methods=["GET", "POST"])
@login_required
def course_reviews(course_id):
    course = get_course(course_id)
    if course["status"] != "опубликован" and not can_manage_course(course):
        abort(404)
    db = get_db()
    if request.method == "POST":
        if g.user["role"] != "студент" or not is_enrolled(course_id):
            abort(403)
        rating = request.form.get("rating", type=int)
        comment = request.form.get("comment", "").strip()
        if rating not in range(1, 6):
            flash("Оценка должна быть от 1 до 5.", "error")
        else:
            db.execute("""
                INSERT INTO reviews (user_id, course_id, rating, comment)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, course_id) DO UPDATE SET
                    rating=excluded.rating, comment=excluded.comment,
                    created_at=CURRENT_TIMESTAMP
            """, (g.user["id"], course_id, rating, comment))
            db.commit()
            flash("Отзыв сохранён.", "success")
            return redirect(url_for("course_reviews", course_id=course_id))
    reviews = db.execute("""
        SELECT reviews.*, users.full_name FROM reviews
        JOIN users ON users.id = reviews.user_id
        WHERE reviews.course_id = ? ORDER BY reviews.created_at DESC
    """, (course_id,)).fetchall()
    my_review = None
    if g.user:
        my_review = db.execute("SELECT * FROM reviews WHERE user_id=? AND course_id=?",
                               (g.user["id"], course_id)).fetchone()
    return render_template("reviews.html", course=course, reviews=reviews, my_review=my_review)


@app.route("/certificates")
@login_required
@role_required("студент")
def certificates():
    rows = get_db().execute("""
        SELECT certificates.*, courses.title AS course_title,
               users.full_name AS student_name
        FROM certificates JOIN courses ON courses.id = certificates.course_id
        JOIN users ON users.id = certificates.user_id
        WHERE certificates.user_id = ? ORDER BY certificates.issued_at DESC
    """, (g.user["id"],)).fetchall()
    return render_template("certificates.html", certificates=rows)

@app.route("/teacher/lesson/<int:lesson_id>/quiz", methods=["GET", "POST"])
@login_required
@role_required("преподаватель", "администратор")
def manage_quiz(lesson_id):
    lesson = get_lesson_with_course(lesson_id)
    course = get_course(lesson["course_id"])
    if not can_manage_course(course):
        abort(403)
    db = get_db()
    quiz = db.execute("SELECT * FROM quizzes WHERE lesson_id = ?", (lesson_id,)).fetchone()
    if request.method == "POST":
        title = request.form.get("title", "Тест по уроку").strip() or "Тест по уроку"
        question_text = request.form.get("question_text", "").strip()
        answers_text = [request.form.get(f"answer_{i}", "").strip() for i in range(1, 5)]
        correct = request.form.get("correct_answer", type=int)
        if quiz is None:
            cur = db.execute("INSERT INTO quizzes (lesson_id, title) VALUES (?, ?)", (lesson_id, title))
            quiz_id = cur.lastrowid
        else:
            quiz_id = quiz["id"]
            db.execute("UPDATE quizzes SET title = ? WHERE id = ?", (title, quiz_id))
        if question_text:
            if any(not a for a in answers_text) or correct not in (1, 2, 3, 4):
                flash("Заполните все четыре варианта и отметьте правильный.", "error")
            else:
                cur = db.execute("INSERT INTO questions (quiz_id, question_text) VALUES (?, ?)",
                                 (quiz_id, question_text))
                question_id = cur.lastrowid
                for i, answer_text in enumerate(answers_text, start=1):
                    db.execute("INSERT INTO answers (question_id, answer_text, is_correct) VALUES (?, ?, ?)",
                               (question_id, answer_text, int(i == correct)))
                db.commit()
                flash("Вопрос добавлен.", "success")
                return redirect(url_for("manage_quiz", lesson_id=lesson_id))
        else:
            db.commit()
            flash("Название теста сохранено.", "success")
            return redirect(url_for("manage_quiz", lesson_id=lesson_id))
    quiz = db.execute("SELECT * FROM quizzes WHERE lesson_id = ?", (lesson_id,)).fetchone()
    questions = []
    if quiz:
        questions = db.execute("SELECT * FROM questions WHERE quiz_id = ? ORDER BY id", (quiz["id"],)).fetchall()
    return render_template("manage_quiz.html", lesson=lesson, quiz=quiz, questions=questions)


@app.route("/quiz/<int:quiz_id>", methods=["GET", "POST"])
@login_required
@role_required("студент")
def take_quiz(quiz_id):
    db = get_db()
    quiz = db.execute("""
        SELECT quizzes.*, lessons.id AS lesson_id, lessons.course_id,
               courses.instructor_id, courses.status AS course_status
        FROM quizzes JOIN lessons ON lessons.id = quizzes.lesson_id
        JOIN courses ON courses.id = lessons.course_id WHERE quizzes.id = ?
    """, (quiz_id,)).fetchone()
    if quiz is None:
        abort(404)
    require_lesson_access(quiz)
    questions = db.execute("SELECT * FROM questions WHERE quiz_id = ? ORDER BY id", (quiz_id,)).fetchall()
    if request.method == "POST":
        if not questions:
            flash("В этом тесте пока нет вопросов.", "error")
            return redirect(url_for("take_quiz", quiz_id=quiz_id))
        score = 0
        selected = []
        for question in questions:
            answer_id = request.form.get(f"question_{question['id']}", type=int)
            answer = db.execute("SELECT id, is_correct FROM answers WHERE id = ? AND question_id = ?",
                                (answer_id, question["id"])).fetchone() if answer_id else None
            correct = bool(answer and answer["is_correct"])
            score += int(correct)
            selected.append((question["id"], answer_id if answer else None, int(correct)))
        cur = db.execute("INSERT INTO quiz_results (quiz_id, user_id, score, total_questions) VALUES (?, ?, ?, ?)",
                         (quiz_id, g.user["id"], score, len(questions)))
        result_id = cur.lastrowid
        for qid, aid, correct in selected:
            db.execute("INSERT INTO quiz_result_answers (result_id, question_id, answer_id, is_correct) VALUES (?, ?, ?, ?)",
                       (result_id, qid, aid, correct))
        db.commit()
        return redirect(url_for("quiz_result_detail", result_id=result_id))
    question_data = []
    for q in questions:
        options = db.execute("SELECT id, answer_text FROM answers WHERE question_id = ? ORDER BY id",
                             (q["id"],)).fetchall()
        question_data.append({"question": q, "answers": options})
    return render_template("quiz_detail.html", quiz=quiz, questions=question_data)


@app.route("/quiz-results")
@login_required
def quiz_results():
    if g.user["role"] == "студент":
        rows = get_db().execute("""
            SELECT quiz_results.*, quizzes.title AS quiz_title
            FROM quiz_results
            JOIN quizzes ON quizzes.id = quiz_results.quiz_id
            WHERE quiz_results.user_id = ?
            ORDER BY quiz_results.id DESC
        """, (g.user["id"],)).fetchall()

    elif g.user["role"] == "администратор":
        rows = get_db().execute("""
            SELECT quiz_results.*, quizzes.title AS quiz_title
            FROM quiz_results
            JOIN quizzes ON quizzes.id = quiz_results.quiz_id
            ORDER BY quiz_results.id DESC
        """).fetchall()

    else:
        rows = get_db().execute("""
            SELECT qr.*, q.title AS quiz_title
            FROM quiz_results qr
            JOIN quizzes q ON q.id = qr.quiz_id
            JOIN lessons l ON l.id = q.lesson_id
            JOIN courses c ON c.id = l.course_id
            WHERE c.instructor_id = ?
            ORDER BY qr.id DESC
        """, (g.user["id"],)).fetchall()

    return render_template("quiz_results.html", results=rows)

@app.route("/quiz-results/<int:result_id>")
@login_required
def quiz_result_detail(result_id):
    result = get_db().execute("""
        SELECT qr.*, q.title AS quiz_title FROM quiz_results qr
        JOIN quizzes q ON q.id = qr.quiz_id WHERE qr.id = ?
    """, (result_id,)).fetchone()
    if result is None:
        abort(404)
    allowed = (g.user["role"] == "администратор" or result["user_id"] == g.user["id"])
    if g.user["role"] == "преподаватель":
        allowed = get_db().execute("""
            SELECT 1 FROM quizzes q JOIN lessons l ON l.id=q.lesson_id
            JOIN courses c ON c.id=l.course_id
            WHERE q.id=? AND c.instructor_id=?
        """, (result["quiz_id"], g.user["id"])).fetchone() is not None
    if not allowed:
        abort(403)
    details = get_db().execute("""
        SELECT q.question_text, a.answer_text, ra.is_correct
        FROM quiz_result_answers ra JOIN questions q ON q.id=ra.question_id
        LEFT JOIN answers a ON a.id=ra.answer_id
        WHERE ra.result_id=? ORDER BY q.id
    """, (result_id,)).fetchall()
    return render_template("quiz_result_detail.html", result=result, details=details)

@app.route("/admin")
@login_required
@role_required("администратор")
def admin():
    db = get_db()
    users = db.execute("SELECT id, full_name, email, role FROM users ORDER BY id").fetchall()
    courses = db.execute("""
        SELECT courses.*, users.full_name AS instructor_name
        FROM courses JOIN users ON users.id = courses.instructor_id
        ORDER BY courses.id DESC
    """).fetchall()
    statistics = {
        "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "courses": db.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
        "enrollments": db.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0]
    }
    return render_template("admin.html", users=users, courses=courses,
                           statistics=statistics)


@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403,
                           message="У вас нет доступа к этой странице."), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404,
                           message="Запрашиваемая страница не найдена."), 404


if __name__ == "__main__":
    app.run(debug=True)
