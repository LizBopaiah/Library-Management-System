import sqlite3
import os
import hashlib
from datetime import datetime, timedelta

DB_FILE = "library.db"

def get_db_connection():
    """Establishes and returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # Returns results as dictionary-like Row objects
    conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraint checks in SQLite
    return conn

def hash_password_simple(password: str) -> str:
    """
    Hashes a password using standard pbkdf2_hmac.
    Used for initializing seed users securely.
    """
    salt = b"library_system_salt_123!" # Hardcoded or dynamic salt. We'll use a dynamic salt structure for real security.
    # To keep it standard and robust:
    salt_bytes = hashlib.sha256(password.encode()).digest()[:16]
    pwdhash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt_bytes, 100000)
    return salt_bytes.hex() + ":" + pwdhash.hex()

def init_db():
    """Initializes the database by creating all required tables and seeding initial data."""
    print("Initializing Database...")
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Categories Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT
    )
    ''')

    # 2. Users Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('student', 'librarian')),
        security_question TEXT NOT NULL,
        security_answer_hash TEXT NOT NULL,
        age INTEGER,
        contact TEXT,
        profile_image TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 3. Books Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        isbn TEXT UNIQUE NOT NULL,
        category_id INTEGER NOT NULL,
        publisher TEXT,
        language TEXT,
        published_year INTEGER,
        quantity INTEGER NOT NULL DEFAULT 1,
        available_quantity INTEGER NOT NULL DEFAULT 1,
        description TEXT,
        cover_image TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE RESTRICT
    )
    ''')

    # 4. Issued Books Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS issued_books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        issue_date TEXT, -- YYYY-MM-DD
        due_date TEXT NOT NULL, -- YYYY-MM-DD
        return_date TEXT, -- YYYY-MM-DD
        status TEXT NOT NULL DEFAULT 'requested' CHECK(status IN ('requested', 'approved', 'returned', 'rejected')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
    )
    ''')

    # 5. Fines Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS fines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        issue_id INTEGER NOT NULL UNIQUE,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL DEFAULT 0.0,
        status TEXT NOT NULL DEFAULT 'unpaid' CHECK(status IN ('unpaid', 'paid')),
        paid_date TEXT, -- YYYY-MM-DD
        FOREIGN KEY(issue_id) REFERENCES issued_books(id) ON DELETE CASCADE,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')

    # 6. Favorites Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE,
        UNIQUE(user_id, book_id)
    )
    ''')

    # 7. Reviews Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        rating INTEGER CHECK(rating BETWEEN 1 AND 5),
        review_text TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
    )
    ''')

    # --- SEEDING INITIAL DATA ---
    
    # Seeding Categories
    categories_data = [
        ("Computer Science", "Programming languages, algorithms, data structures, and tech guides"),
        ("Fiction", "Imaginary literature, storytelling, and classic novels"),
        ("Science & Tech", "Physics, chemistry, biology, astronomy, and modern technology breakthroughs"),
        ("Mathematics", "Algebra, calculus, geometry, and statistical analysis"),
        ("History & Biography", "Historical reports, timelines, and life stories of prominent people"),
        ("Self-Development", "Productivity, psychology, mindfulness, and personal growth")
    ]
    cursor.executemany("INSERT OR IGNORE INTO categories (name, description) VALUES (?, ?)", categories_data)

    # Seeding Users (Default Librarian and Student)
    # Default Librarian Account: admin@library.com / AdminPassword123
    admin_pw_hash = hash_password_simple("AdminPassword123")
    admin_ans_hash = hash_password_simple("The Hobbit") # Security Answer
    cursor.execute('''
    INSERT OR IGNORE INTO users (name, email, password_hash, role, security_question, security_answer_hash, age, contact, profile_image)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        "Librarian Admin", 
        "admin@library.com", 
        admin_pw_hash, 
        "librarian", 
        "What is your favorite book?", 
        admin_ans_hash, 
        35, 
        "+1-555-0199", 
        "/static/uploads/default_avatar.png"
    ))

    # Default Student Account: student@library.com / StudentPassword123
    student_pw_hash = hash_password_simple("StudentPassword123")
    student_ans_hash = hash_password_simple("Shelter")
    cursor.execute('''
    INSERT OR IGNORE INTO users (name, email, password_hash, role, security_question, security_answer_hash, age, contact, profile_image)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        "John Student", 
        "student@library.com", 
        student_pw_hash, 
        "student", 
        "What is the name of your first pet?", 
        student_ans_hash, 
        21, 
        "+1-555-0102", 
        "/static/uploads/default_avatar.png"
    ))

    # Fetch Category IDs to reference them in books seeding
    cursor.execute("SELECT id, name FROM categories")
    cat_map = {row["name"]: row["id"] for row in cursor.fetchall()}

    # Seeding Starter Books
    books_data = [
        (
            "Clean Code", 
            "Robert C. Martin", 
            "9780132350884", 
            cat_map["Computer Science"], 
            "Prentice Hall", 
            "English", 
            2008, 
            5, 
            5, 
            "A handbook of agile software craftsmanship. Even bad code can function. But if code isn't clean, it can bring a development organization to its knees.",
            "/static/uploads/default_book.png"
        ),
        (
            "Introduction to Algorithms", 
            "Thomas H. Cormen", 
            "9780262033848", 
            cat_map["Computer Science"], 
            "MIT Press", 
            "English", 
            2009, 
            3, 
            3, 
            "A comprehensive guide to the design and analysis of computer algorithms. It covers a broad range of algorithms in depth, yet makes their design accessible.",
            "/static/uploads/default_book.png"
        ),
        (
            "The Great Gatsby", 
            "F. Scott Fitzgerald", 
            "9780743273565", 
            cat_map["Fiction"], 
            "Scribner", 
            "English", 
            1925, 
            4, 
            4, 
            "The story of the mysteriously wealthy Jay Gatsby and his love for the beautiful Daisy Buchanan. A portrait of the Jazz Age in all its decadence and excess.",
            "/static/uploads/default_book.png"
        ),
        (
            "Dune", 
            "Frank Herbert", 
            "9780441172719", 
            cat_map["Fiction"], 
            "Chilton Books", 
            "English", 
            1965, 
            6, 
            6, 
            "Set on the desert planet Arrakis, Dune is the story of the boy Paul Atreides, heir to a noble family tasked with ruling an inhospitable world.",
            "/static/uploads/default_book.png"
        ),
        (
            "A Brief History of Time", 
            "Stephen Hawking", 
            "9780553380163", 
            cat_map["Science & Tech"], 
            "Bantam Books", 
            "English", 
            1998, 
            2, 
            2, 
            "Hawking writes in non-technical terms about the structure, origin, development and eventual fate of the Universe, which is the object of study of astronomy.",
            "/static/uploads/default_book.png"
        ),
        (
            "Atomic Habits", 
            "James Clear", 
            "9780735211292", 
            cat_map["Self-Development"], 
            "Avery", 
            "English", 
            2018, 
            8, 
            8, 
            "No matter your goals, Atomic Habits offers a proven framework for improving—every day. Learn how to form good habits, break bad ones, and master the tiny behaviors.",
            "/static/uploads/default_book.png"
        )
    ]

    for book in books_data:
        cursor.execute('''
        INSERT OR IGNORE INTO books (title, author, isbn, category_id, publisher, language, published_year, quantity, available_quantity, description, cover_image)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', book)

    # Commit all changes and close connection
    conn.commit()
    conn.close()
    print("Database Initialized & Seeded Successfully!")

if __name__ == "__main__":
    init_db()
