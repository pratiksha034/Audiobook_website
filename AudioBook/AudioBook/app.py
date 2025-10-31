import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
import pymysql
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret_key"

# Folders for uploads
UPLOAD_FOLDER = "static/uploads"
BOOK_IMAGE_FOLDER = os.path.join(UPLOAD_FOLDER, "book_images")
CHAPTER_AUDIO_FOLDER = os.path.join(UPLOAD_FOLDER, "chapter_audio")

# Create folders if not exist
os.makedirs(BOOK_IMAGE_FOLDER, exist_ok=True)
os.makedirs(CHAPTER_AUDIO_FOLDER, exist_ok=True)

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
        session["lang"] = "en"

@app.route("/set_lang/<lang>")
def set_lang(lang):
    session["lang"] = lang
    return redirect(request.referrer or url_for("index"))

# Home page
@app.route("/")
def index():
    return render_template("index.html", lang=session["lang"])

# Library page
from rapidfuzz import fuzz

from rapidfuzz import fuzz

@app.route("/library")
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

    # Delete chapters audio files
    cursor.execute(f"SELECT audio_file FROM {table_chapters} WHERE book_id=%s", (book_id,))
    chapters = cursor.fetchall()
    for ch in chapters:
        if ch["audio_file"]:
            path = os.path.join(CHAPTER_AUDIO_FOLDER, ch["audio_file"])
            if os.path.exists(path):
                os.remove(path)

    # Delete book images
    cursor.execute(f"SELECT front_image, back_image FROM {table_books} WHERE id=%s", (book_id,))
    book = cursor.fetchone()
    if book:
        for img_field in ["front_image", "back_image"]:
            if book[img_field]:
                img_path = os.path.join(BOOK_IMAGE_FOLDER, os.path.basename(book[img_field]))
                if os.path.exists(img_path):
                    os.remove(img_path)

    # Delete chapters, availability, and book record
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
    if session.get("role") != "admin":
        flash("Admin access only", "danger")
        return redirect(url_for("login"))

    lang = session.get("lang", "en")
    table_books = "books_en" if lang == "en" else "books_mr"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(f"SELECT * FROM {table_books} WHERE id=%s", (book_id,))
    book = cursor.fetchone()

    if request.method == "POST":
        title = request.form["title"]
        author = request.form["author"]
        description = request.form["description"]
        price = request.form["price"]

        front_image = request.files.get("front_image")
        back_image = request.files.get("back_image")

        front_filename = book['front_image']
        back_filename = book['back_image']

        if front_image and front_image.filename != "":
            front_filename = secure_filename(front_image.filename)
            front_image.save(os.path.join(BOOK_IMAGE_FOLDER, front_filename))
            front_filename = f"static/uploads/book_images/{front_filename}"

        if back_image and back_image.filename != "":
            back_filename = secure_filename(back_image.filename)
            back_image.save(os.path.join(BOOK_IMAGE_FOLDER, back_filename))
            back_filename = f"static/uploads/book_images/{back_filename}"

        cursor.execute(f"""
            UPDATE {table_books}
            SET title=%s, author=%s, description=%s, price=%s, front_image=%s, back_image=%s
            WHERE id=%s
        """, (title, author, description, price, front_filename, back_filename, book_id))

        conn.commit()
        cursor.close()
        conn.close()
        flash("Book updated successfully!", "success")
        return redirect(url_for("book_detail", book_id=book_id))

    cursor.close()
    conn.close()
    return render_template("update_book.html", book=book, lang=lang)

# Run app
if __name__ == "__main__":
    app.run(debug=True)
