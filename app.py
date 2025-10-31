import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
import pymysql
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from translate import Translator
app = Flask(__name__)
app.secret_key = "secret_key"

from functools import wraps
from flask import session, redirect, url_for, flash

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            flash("Please login to access this page!", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# Folders for uploads
UPLOAD_FOLDER = "static/uploads"
BOOK_IMAGE_FOLDER = os.path.join(UPLOAD_FOLDER, "book_images")
CHAPTER_AUDIO_FOLDER = os.path.join(UPLOAD_FOLDER, "chapter_audio")
AUTHOR_PHOTO_FOLDER = os.path.join(UPLOAD_FOLDER, "author_photo")

# Create folders if not exist
os.makedirs(BOOK_IMAGE_FOLDER, exist_ok=True)
os.makedirs(CHAPTER_AUDIO_FOLDER, exist_ok=True)
os.makedirs(AUTHOR_PHOTO_FOLDER, exist_ok=True)

# Database connection
def get_db_connection():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="pra@932214",
        database="audiobook_db",
        cursorclass=pymysql.cursors.DictCursor
    )

# Default language
@app.before_request
def set_default_lang():
    if "lang" not in session:
        session["lang"] = "mr"

@app.route("/set_lang/<lang>")
def set_lang(lang):
    session["lang"] = lang
    return redirect(request.referrer or url_for("index"))

# Home page
@app.route("/")
def index():
    lang = session.get("lang", "mr")
    conn = get_db_connection()
    with conn.cursor() as cursor:
        # Fetch author photo & quote
        cursor.execute("SELECT * FROM author_photo WHERE id=1")
        author_info = cursor.fetchone()

        # Fetch all awards
        cursor.execute("SELECT * FROM awards ORDER BY created_at DESC")
        awards = cursor.fetchall()
    conn.close()

    return render_template("index.html", lang=lang, author_info=author_info, awards=awards)

# Library page
from rapidfuzz import fuzz

from rapidfuzz import fuzz

@app.route("/library")
@login_required
def library():
    lang = session.get("lang", "en")
    table_name = "books_en" if lang == "en" else "books_mr"

    search_query = request.args.get("q", "").strip()

    conn = get_db_connection()
    with conn.cursor() as cursor:
        if search_query:
            # Use the correct column name
            sql = f"SELECT * FROM {table_name} WHERE title LIKE %s"
            cursor.execute(sql, (f"%{search_query}%",))
        else:
            sql = f"SELECT * FROM {table_name}"
            cursor.execute(sql)
        books = cursor.fetchall()
    conn.close()

    return render_template("library.html", books=books, lang=lang, search_query=search_query)



# Book detail page
@app.route("/book/<int:book_id>")
@login_required
def book_detail(book_id):
    lang = session.get("lang", "en")
    table_books = "books_en" if lang == "en" else "books_mr"
    table_chapters = "chapters_en" if lang == "en" else "chapters_mr"
    table_availability = "availability_en" if lang == "en" else "availability_mr"

    conn = get_db_connection()
    with conn.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {table_books} WHERE id=%s", (book_id,))
        book = cursor.fetchone()

        cursor.execute(f"SELECT * FROM {table_chapters} WHERE book_id=%s", (book_id,))
        chapters = cursor.fetchall()

        cursor.execute(f"SELECT * FROM {table_availability} WHERE book_id=%s", (book_id,))
        availability = cursor.fetchall()

    conn.close()
    return render_template("book_detail.html", book=book, chapters=chapters, availability=availability, lang=lang)

# Signup route
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['username']  # keep form field as 'username' for input
        email = request.form['email']
        password = request.form['password']  # store as plain text
        role = 'user'  # default role

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
            (name, email, password, role)
        )
        conn.commit()
        cursor.close()
        conn.close()

        flash('Account created successfully!', 'success')
        return redirect(url_for('login'))

    return render_template('signup.html')


# Login route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']  # plain password

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        # Plain password check
        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['role'] = user['role']
            flash('Login successful', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials', 'danger')

    return render_template('login.html')


# Logout route
@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for("login"))

# Add book (Admin only)
@app.route("/add_book", methods=["GET", "POST"])
def add_book():
    if session.get("role") != "admin":
        flash("Admin access only", "danger")
        return redirect(url_for("login"))

    lang = session.get("lang", "en")
    table_books = "books_en" if lang == "en" else "books_mr"
    table_chapters = "chapters_en" if lang == "en" else "chapters_mr"
    table_availability = "availability_en" if lang == "en" else "availability_mr"

    if request.method == "POST":
        title = request.form["title"]
        author = request.form["author"]
        description = request.form["description"]
        price = request.form["price"]

        # Book images
        front_image = request.files.get("front_image")
        back_image = request.files.get("back_image")

        front_filename = None
        back_filename = None

        if front_image and front_image.filename != "":
            front_filename = secure_filename(front_image.filename)
            front_image.save(os.path.join(BOOK_IMAGE_FOLDER, front_filename))
            front_filename = f"static/uploads/book_images/{front_filename}"

        if back_image and back_image.filename != "":
            back_filename = secure_filename(back_image.filename)
            back_image.save(os.path.join(BOOK_IMAGE_FOLDER, back_filename))
            back_filename = f"static/uploads/book_images/{back_filename}"

        conn = get_db_connection()
        cursor = conn.cursor()

        # Insert book
        cursor.execute(f"""
            INSERT INTO {table_books} (title, author, description, price, front_image, back_image)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (title, author, description, price, front_filename, back_filename))
        book_id = cursor.lastrowid

        # Insert availability
        platforms = request.form.getlist("platform_name[]")
        links = request.form.getlist("link[]")
        addresses = request.form.getlist("offline_address[]")
        for i in range(len(platforms)):
            if platforms[i]:
                cursor.execute(f"""
                    INSERT INTO {table_availability} (book_id, platform_name, link, offline_address)
                    VALUES (%s, %s, %s, %s)
                """, (book_id, platforms[i], links[i], addresses[i]))

        # Insert chapters
        chapter_titles = request.form.getlist("chapter_title[]")
        chapter_audios = request.files.getlist("chapter_audio[]")
        for i, ch_title in enumerate(chapter_titles):
            audio_file = chapter_audios[i]
            audio_filename = secure_filename(audio_file.filename) if audio_file and audio_file.filename else None
            if audio_filename:
                audio_file.save(os.path.join(CHAPTER_AUDIO_FOLDER, audio_filename))
            cursor.execute(f"""
                INSERT INTO {table_chapters} (book_id, chapter_title, audio_file)
                VALUES (%s, %s, %s)
            """, (book_id, ch_title, audio_filename))

        conn.commit()
        cursor.close()
        conn.close()

        flash(f"Book added successfully ({'English' if lang=='en' else 'Marathi'})", "success")
        return redirect(url_for("add_book"))

    return render_template("add_book.html", lang=lang)

# Delete book (Admin only)
@app.route("/delete_book/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    if session.get("role") != "admin":
        flash("Admin access only", "danger")
        return redirect(url_for("library"))

    lang = session.get("lang", "en")
    table_books = "books_en" if lang == "en" else "books_mr"
    table_chapters = "chapters_en" if lang == "en" else "chapters_mr"
    table_availability = "availability_en" if lang == "en" else "availability_mr"

    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Retrieve and Delete Chapters Audio Files
    cursor.execute(f"SELECT audio_file FROM {table_chapters} WHERE book_id=%s", (book_id,))
    chapters = cursor.fetchall()
    for ch in chapters:
        if ch["audio_file"]:
            # NOTE: Assuming audio_file column stores only the filename (e.g., 'chapter1.mp3')
            path = os.path.join(CHAPTER_AUDIO_FOLDER, ch["audio_file"])
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError as e:
                    print(f"Error deleting chapter audio {path}: {e}")

    # 2. Retrieve and Delete Book Images
    cursor.execute(f"SELECT front_image, back_image FROM {table_books} WHERE id=%s", (book_id,))
    book = cursor.fetchone()
    if book:
        for img_field in ["front_image", "back_image"]:
            if book[img_field]:
                # FIX: Extract ONLY the filename from the path stored in the database
                # e.g., converts "static/uploads/book_images/image.jpg" to just "image.jpg"
                filename_only = os.path.split(book[img_field])[-1]
                
                # Construct the correct filesystem path using the base folder
                img_path = os.path.join(BOOK_IMAGE_FOLDER, filename_only)
                
                if os.path.exists(img_path):
                    try:
                        os.remove(img_path)
                    except OSError as e:
                        print(f"Error deleting book image {img_path}: {e}")

    # 3. Delete Database Records
    cursor.execute(f"DELETE FROM {table_chapters} WHERE book_id=%s", (book_id,))
    cursor.execute(f"DELETE FROM {table_availability} WHERE book_id=%s", (book_id,))
    cursor.execute(f"DELETE FROM {table_books} WHERE id=%s", (book_id,))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Book deleted successfully!", "success")
    return redirect(url_for("library"))
# Update book (Admin only)
@app.route("/update_book/<int:book_id>", methods=["GET", "POST"])

def update_book(book_id):
    lang = session.get("lang", "en")
    table_chapters = "chapters_en" if lang == "en" else "chapters_mr"

    if request.method == "POST":
        chapter_title = request.form.get("chapter_title")
        audio_file = request.files.get("chapter_audio")

        if not chapter_title or not audio_file:
            flash("Chapter title and audio file are required!", "warning")
            return redirect(url_for("add_chapter_audio", book_id=book_id))

        filename = secure_filename(audio_file.filename)
        audio_file.save(os.path.join(CHAPTER_AUDIO_FOLDER, filename))

        # Save chapter in database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"""
            INSERT INTO {table_chapters} (book_id, chapter_title, audio_file)
            VALUES (%s, %s, %s)
        """, (book_id, chapter_title, filename))
        conn.commit()
        cursor.close()
        conn.close()

        flash("New chapter audio added successfully!", "success")
        return redirect(url_for("book_detail", book_id=book_id))

    return render_template("update_book.html", book_id=book_id, lang=lang)



@app.route("/feedback", methods=["GET", "POST"])
@login_required
def feedback_combined_page():  # <-- unique name
    lang = session.get("lang", "en")

    if request.method == "POST":
        if "user_id" not in session:
            flash("Please login to add feedback", "warning")
            return redirect(url_for("login"))

        user_name = request.form["user_name"]
        comment = request.form["comment"]
        stars = int(request.form["stars"])
        award = request.form.get("award", "")

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO feedback (user_name, comment, stars, award, lang) VALUES (%s,%s,%s,%s,%s)",
            (user_name, comment, stars, award, lang)
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Feedback submitted successfully!", "success")
        return redirect(url_for("feedback_combined_page"))

    # GET: fetch latest feedback
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM feedback WHERE lang=%s ORDER BY created_at DESC LIMIT 5",
        (lang,)
    )
    latest_feedbacks = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("feedback.html", latest_feedbacks=latest_feedbacks)




def admin_required(f):
    def wrap(*args, **kwargs):
        if session.get('role') != 'admin':  # match the session key
            flash('Admin access required', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    wrap.__name__ = f.__name__
    return wrap



@app.route('/update_author_info', methods=['GET', 'POST'])
@admin_required
def update_author_info():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if author info exists
    cursor.execute("SELECT * FROM author_photo WHERE id=1")
    author_info = cursor.fetchone()

    if request.method == 'POST':
        photo = request.files.get('photo')
        quote_en = request.form.get('quote_en', '').strip()
        quote_mr = request.form.get('quote_mr', '').strip()

        # Handle photo upload
        if photo and photo.filename != '':
            filename = 'author_photo' + os.path.splitext(photo.filename)[1]
            photo_path = os.path.join(AUTHOR_PHOTO_FOLDER, filename)
            photo.save(photo_path)
            db_photo_path = photo_path.replace('\\', '/')  # For Windows paths

        else:
            db_photo_path = author_info['photo_path'] if author_info else ''

        if author_info:
            # Update existing row
            cursor.execute("""
                UPDATE author_photo
                SET photo_path=%s, quote_en=%s, quote_mr=%s
                WHERE id=1
            """, (db_photo_path, quote_en, quote_mr))
        else:
            # Insert new row
            cursor.execute("""
                INSERT INTO author_photo (id, photo_path, quote_en, quote_mr)
                VALUES (1, %s, %s, %s)
            """, (db_photo_path, quote_en, quote_mr))

        conn.commit()
        cursor.close()
        conn.close()
        flash('Author info saved successfully!', 'success')
        return redirect(url_for('update_author_info'))

    cursor.close()
    conn.close()
    return render_template('author_form.html', author_info=author_info, lang=session.get('lang', 'en'))


from deep_translator import GoogleTranslator

@app.route("/admin/add_award", methods=["GET", "POST"])
@admin_required
def admin_add_award():
    if request.method == "POST":
        award_name_mr = request.form.get("award_name_mr")
        award_info_mr = request.form.get("award_info_mr")

        # Translate Marathi -> English
        translator = Translator(to_lang="en", from_lang="mr")
        award_name_en = translator.translate(award_name_mr)
        award_info_en = translator.translate(award_info_mr)

        # Save into database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO awards (award_name_en, award_name_mr, award_info_en, award_info_mr)
            VALUES (%s, %s, %s, %s)
        """, (award_name_en, award_name_mr, award_info_en, award_info_mr))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Award added successfully!", "success")
        return redirect(url_for("admin_add_award"))

    return render_template("add_award.html")

@app.route("/admin/delete_award/<int:award_id>", methods=["POST"])
@admin_required
def delete_award(award_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM awards WHERE id=%s", (award_id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Award deleted successfully!", "success")
    return redirect(url_for("index"))  # or admin awards page



# Run app
if __name__ == "__main__":
    app.run(debug=True)
