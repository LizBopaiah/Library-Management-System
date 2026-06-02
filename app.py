import os
import shutil
import sqlite3
import jwt
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import FastAPI, Request, Response, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from pydantic import BaseModel

# Import local database and auth modules
import database
import auth

# Initialize directories
os.makedirs("static", exist_ok=True)
os.makedirs("static/uploads", exist_ok=True)
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)

# Generate default images if not present
def create_default_assets():
    default_avatar_path = "static/uploads/default_avatar.png"
    default_book_path = "static/uploads/default_book.png"
    
    # Beautiful SVG avatars to avoid raw images and keep it 100% lightweight and vector-perfect
    svg_avatar = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
        <rect width="100%" height="100%" fill="#EBF3F5"/>
        <circle cx="50" cy="40" r="20" fill="#90A4AE"/>
        <path d="M20 85c0-15 15-20 30-20s30 5 30 20v5H20v-5z" fill="#90A4AE"/>
    </svg>"""
    
    svg_book = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 160" width="120" height="160">
        <rect width="100%" height="100%" fill="#F1ECE4" rx="4"/>
        <rect x="10" y="10" width="100" height="140" fill="#FFFFFF" rx="2" stroke="#E5DDD0" stroke-width="2"/>
        <path d="M25 40h70M25 60h70M25 80h50" stroke="#BCAAA4" stroke-width="4" stroke-linecap="round"/>
        <rect x="25" y="110" width="70" height="20" fill="#A5D6A7" rx="2"/>
        <text x="60" y="124" font-family="system-ui, sans-serif" font-size="10" fill="#2E7D32" text-anchor="middle" font-weight="bold">LIBRARY</text>
    </svg>"""

    if not os.path.exists(default_avatar_path):
        with open(default_avatar_path, "w", encoding="utf-8") as f:
            f.write(svg_avatar)
            
    if not os.path.exists(default_book_path):
        with open(default_book_path, "w", encoding="utf-8") as f:
            f.write(svg_book)

create_default_assets()

# Initialize FastAPI App
app = FastAPI(
    title="Library Management System with Search & Issue Tracking",
    description="A complete full stack FastAPI & SQLite project with modern HTML/CSS/JS frontend.",
    version="1.0.0"
)

# ----------------- JWT DEPENDENCY -----------------
async def get_current_user(request: Request):
    """
    Retrieves the logged-in user details from JWT token in request.
    Supports either Cookie ('token') or standard Bearer authorization header.
    """
    token = request.cookies.get("token")
    auth_header = request.headers.get("Authorization")
    
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or not logged in. Please log in again."
        )
        
    payload = auth.decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalid. Please log in again."
        )
        
    conn = database.get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (payload.get("user_id"),)).fetchone()
    conn.close()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists."
        )
    return dict(user)

async def get_admin_user(current_user: dict = Depends(get_current_user)):
    """Ensures that the current logged-in user is a Librarian."""
    if current_user.get("role") != "librarian":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Librarian privileges required."
        )
    return current_user

# ----------------- PYDANTIC MODEL SCHEMAS -----------------
class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str
    security_question: str
    security_answer: str
    age: Optional[int] = None
    contact: Optional[str] = None

class LoginRequest(BaseModel):
    email: str
    password: str

class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    email: str
    security_answer: str
    new_password: str

class ProfileUpdateRequest(BaseModel):
    name: str
    age: Optional[int] = None
    contact: Optional[str] = None

class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str

class BookCreateRequest(BaseModel):
    title: str
    author: str
    isbn: str
    category_id: int
    publisher: Optional[str] = None
    language: Optional[str] = None
    published_year: Optional[int] = None
    quantity: int
    description: Optional[str] = None

class CategoryRequest(BaseModel):
    name: str
    description: Optional[str] = None

class ReviewRequest(BaseModel):
    rating: int
    review_text: Optional[str] = None

# ----------------- AUTHENTICATION API ROUTES -----------------

@app.post("/api/auth/register")
def register_user(req: RegisterRequest, response: Response):
    """
    Registers a new student or librarian.
    Auto-logs the user in upon successful registration, setting token in cookies.
    """
    if req.role not in ['student', 'librarian']:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'student' or 'librarian'.")
        
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Check if email is already taken
    existing = cursor.execute("SELECT id FROM users WHERE email = ?", (req.email,)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
        
    # Hash password & security answer
    pw_hash = auth.hash_password(req.password)
    ans_hash = auth.hash_password(req.security_answer.strip().lower())
    
    try:
        cursor.execute('''
        INSERT INTO users (name, email, password_hash, role, security_question, security_answer_hash, age, contact, profile_image)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            req.name, 
            req.email, 
            pw_hash, 
            req.role, 
            req.security_question, 
            ans_hash, 
            req.age, 
            req.contact, 
            "/static/uploads/default_avatar.png"
        ))
        user_id = cursor.lastrowid
        conn.commit()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Database registration failure: {e}")
        
    # Auto-login: Create JWT token and set cookie
    token_data = {"user_id": user_id, "email": req.email, "role": req.role}
    token = auth.create_access_token(token_data)
    response.set_cookie(key="token", value=token, httponly=True, max_age=60*60*24*7)
    
    # Fetch registered details
    user = cursor.execute("SELECT id, name, email, role, age, contact, profile_image FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    
    return {"status": "success", "message": "Registered and logged in successfully", "token": token, "user": dict(user)}

@app.post("/api/auth/login")
def login_user(req: LoginRequest, response: Response):
    """
    Authenticates a user.
    Sets HttpOnly cookie and returns user profile + token.
    """
    conn = database.get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (req.email,)).fetchone()
    conn.close()
    
    if not user or not auth.verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password. Please try again.")
        
    token_data = {"user_id": user["id"], "email": user["email"], "role": user["role"]}
    token = auth.create_access_token(token_data)
    
    # Set standard cookie for page routing authentication
    response.set_cookie(key="token", value=token, httponly=True, max_age=60*60*24*7)
    
    return {
        "status": "success", 
        "token": token, 
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "age": user["age"],
            "contact": user["contact"],
            "profile_image": user["profile_image"]
        }
    }

@app.post("/api/auth/logout")
def logout_user(response: Response):
    """Clears the session cookie."""
    response.delete_cookie("token")
    return {"status": "success", "message": "Logged out successfully"}

@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    """Returns the profile metadata of the current authenticated user."""
    return user

@app.post("/api/auth/forgot-password-question")
def get_security_question(req: ForgotPasswordRequest):
    """Retrieves the security question registered by the user."""
    conn = database.get_db_connection()
    user = conn.execute("SELECT security_question FROM users WHERE email = ?", (req.email,)).fetchone()
    conn.close()
    
    if not user:
        raise HTTPException(status_code=404, detail="No registered account found with this email.")
    return {"email": req.email, "security_question": user["security_question"]}

@app.post("/api/auth/reset-password")
def reset_password(req: ResetPasswordRequest):
    """Verifies the security answer and sets a new password."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    user = cursor.execute("SELECT id, security_answer_hash FROM users WHERE email = ?", (req.email,)).fetchone()
    if not user:
        conn.close()
        raise HTTPException(status_code=404, detail="Account not found.")
        
    # Verify security answer
    # Standardize input by stripping spaces and converting to lowercase for robustness
    if not auth.verify_password(req.security_answer.strip().lower(), user["security_answer_hash"]):
        conn.close()
        raise HTTPException(status_code=400, detail="Verification failed. The security answer is incorrect.")
        
    # If correct, hash new password and update
    new_hash = auth.hash_password(req.new_password)
    cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user["id"]))
    conn.commit()
    conn.close()
    
    return {"status": "success", "message": "Password updated successfully! You can now log in."}


# ----------------- USER PROFILE API ROUTES -----------------

@app.put("/api/profile/update")
def update_profile(req: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    """Updates profile metadata: name, age, and contact information."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET name = ?, age = ?, contact = ? WHERE id = ?",
        (req.name, req.age, req.contact, user["id"])
    )
    conn.commit()
    
    updated_user = cursor.execute("SELECT id, name, email, role, age, contact, profile_image FROM users WHERE id = ?", (user["id"],)).fetchone()
    conn.close()
    return {"status": "success", "user": dict(updated_user)}

@app.put("/api/profile/password")
def change_password(req: PasswordChangeRequest, user: dict = Depends(get_current_user)):
    """Allows current user to change password securely."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    db_user = cursor.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
    if not auth.verify_password(req.current_password, db_user["password_hash"]):
        conn.close()
        raise HTTPException(status_code=400, detail="Current password entered is incorrect.")
        
    new_hash = auth.hash_password(req.new_password)
    cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user["id"]))
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Password updated successfully!"}

@app.post("/api/profile/avatar")
async def upload_avatar(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """Saves and updates profile photo for current user."""
    # Ensure it is an image
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be a valid image format.")
        
    file_ext = os.path.splitext(file.filename)[1]
    filename = f"avatar_{user['id']}{file_ext}"
    filepath = os.path.join("static/uploads", filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    avatar_url = f"/static/uploads/{filename}"
    
    conn = database.get_db_connection()
    conn.execute("UPDATE users SET profile_image = ? WHERE id = ?", (avatar_url, user["id"]))
    conn.commit()
    conn.close()
    
    return {"status": "success", "profile_image": avatar_url}


# ----------------- CATEGORIES API ROUTES -----------------

@app.get("/api/categories")
def list_categories():
    """Lists all available categories."""
    conn = database.get_db_connection()
    categories = conn.execute("SELECT * FROM categories ORDER BY name ASC").fetchall()
    conn.close()
    return [dict(cat) for cat in categories]

@app.post("/api/categories")
def add_category(req: CategoryRequest, admin: dict = Depends(get_admin_user)):
    """Adds a new category (Librarian/Admin only)."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (req.name, req.description))
        conn.commit()
        cat_id = cursor.lastrowid
        new_cat = cursor.execute("SELECT * FROM categories WHERE id = ?", (cat_id,)).fetchone()
        conn.close()
        return {"status": "success", "category": dict(new_cat)}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="A category with this name already exists.")

@app.delete("/api/categories/{cat_id}")
def delete_category(cat_id: int, admin: dict = Depends(get_admin_user)):
    """Deletes a category if no books are linked to it (Librarian/Admin only)."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Check if books are in this category
    linked_books = cursor.execute("SELECT id FROM books WHERE category_id = ?", (cat_id,)).fetchone()
    if linked_books:
        conn.close()
        raise HTTPException(status_code=400, detail="Cannot delete category. There are books linked to it.")
        
    cursor.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Category deleted successfully."}


# ----------------- BOOK SEARCH & LISTINGS ROUTES -----------------

@app.get("/api/books")
def search_books(
    q: Optional[str] = "", 
    category_id: Optional[int] = None, 
    page: int = 1, 
    limit: int = 12
):
    """
    Search and filter books with built-in pagination.
    Supports title, author, isbn, publisher search queries.
    """
    conn = database.get_db_connection()
    offset = (page - 1) * limit
    
    query = """
    SELECT b.*, c.name as category_name 
    FROM books b
    JOIN categories c ON b.category_id = c.id
    WHERE 1=1
    """
    params = []
    
    if q:
        query += " AND (b.title LIKE ? OR b.author LIKE ? OR b.isbn LIKE ? OR b.publisher LIKE ?)"
        term = f"%{q}%"
        params.extend([term, term, term, term])
        
    if category_id:
        query += " AND b.category_id = ?"
        params.append(category_id)
        
    # Count total results for pagination
    count_query = f"SELECT COUNT(*) FROM ({query})"
    total_count = conn.execute(count_query, params).fetchone()[0]
    
    # Add limit and offset
    query += " ORDER BY b.title ASC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    books = conn.execute(query, params).fetchall()
    
    # Fetch ratings for each book
    result_books = []
    for b in books:
        book_dict = dict(b)
        # Average rating
        avg_rating = conn.execute("SELECT AVG(rating) FROM reviews WHERE book_id = ?", (b["id"],)).fetchone()[0]
        book_dict["avg_rating"] = round(avg_rating, 1) if avg_rating else 0.0
        result_books.append(book_dict)
        
    conn.close()
    return {
        "books": result_books,
        "total": total_count,
        "page": page,
        "pages": (total_count + limit - 1) // limit if total_count > 0 else 1
    }

@app.get("/api/books/recommendations")
def get_recommendations(user: dict = Depends(get_current_user)):
    """
    AI-based recommendation system (pure Python & highly dynamic):
    Analyzes student's favorite categories, ratings history, and borrowing patterns.
    Recommends top books they haven't borrowed yet!
    """
    conn = database.get_db_connection()
    user_id = user["id"]
    
    # Step 1: Find user's favorite categories from favorites and issued books
    favorite_categories = conn.execute('''
        SELECT category_id, COUNT(*) as count 
        FROM (
            SELECT b.category_id FROM favorites f JOIN books b ON f.book_id = b.id WHERE f.user_id = ?
            UNION ALL
            SELECT b.category_id FROM issued_books ib JOIN books b ON ib.book_id = b.id WHERE ib.user_id = ?
        ) 
        GROUP BY category_id 
        ORDER BY count DESC 
        LIMIT 2
    ''', (user_id, user_id)).fetchall()
    
    rec_books = []
    
    if favorite_categories:
        cat_ids = [row["category_id"] for row in favorite_categories]
        # Step 2: Recommend highly rated books in these categories that user hasn't read or requested yet
        placeholders = ",".join("?" for _ in cat_ids)
        query = f'''
            SELECT b.*, c.name as category_name
            FROM books b
            JOIN categories c ON b.category_id = c.id
            WHERE b.category_id IN ({placeholders})
            AND b.id NOT IN (SELECT book_id FROM issued_books WHERE user_id = ?)
            ORDER BY b.available_quantity DESC, b.id DESC
            LIMIT 5
        '''
        params = cat_ids + [user_id]
        rec_books = conn.execute(query, params).fetchall()
        
    # Fallback: Recommend highest rated books overall
    if len(rec_books) < 3:
        exclude_id = user_id
        query = '''
            SELECT b.*, c.name as category_name, AVG(r.rating) as avg_r
            FROM books b
            JOIN categories c ON b.category_id = c.id
            LEFT JOIN reviews r ON b.id = r.book_id
            WHERE b.id NOT IN (SELECT book_id FROM issued_books WHERE user_id = ?)
            GROUP BY b.id
            ORDER BY avg_r DESC, b.available_quantity DESC
            LIMIT 5
        '''
        rec_books = conn.execute(query, [user_id]).fetchall()
        
    result = [dict(b) for b in rec_books]
    conn.close()
    return result

@app.get("/api/books/{book_id}")
def get_book_details(book_id: int):
    """Retrieves specific details of a single book, including categories and rating averages."""
    conn = database.get_db_connection()
    book = conn.execute('''
        SELECT b.*, c.name as category_name 
        FROM books b
        JOIN categories c ON b.category_id = c.id
        WHERE b.id = ?
    ''', (book_id,)).fetchone()
    
    if not book:
        conn.close()
        raise HTTPException(status_code=404, detail="Book not found.")
        
    book_dict = dict(book)
    # Average rating
    avg_rating = conn.execute("SELECT AVG(rating) FROM reviews WHERE book_id = ?", (book_id,)).fetchone()[0]
    book_dict["avg_rating"] = round(avg_rating, 1) if avg_rating else 0.0
    
    # Reviews list
    reviews = conn.execute('''
        SELECT r.*, u.name as user_name, u.profile_image 
        FROM reviews r 
        JOIN users u ON r.user_id = u.id 
        WHERE r.book_id = ? 
        ORDER BY r.created_at DESC
    ''', (book_id,)).fetchall()
    
    book_dict["reviews"] = [dict(rev) for rev in reviews]
    
    conn.close()
    return book_dict


# ----------------- BOOK CRUD OPERATIONS (LIBRARIAN ONLY) -----------------

@app.post("/api/books")
async def create_book(
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(...),
    category_id: int = Form(...),
    publisher: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    published_year: Optional[int] = Form(None),
    quantity: int = Form(...),
    description: Optional[str] = Form(None),
    cover_image: Optional[UploadFile] = File(None),
    admin: dict = Depends(get_admin_user)
):
    """Creates a new book inventory record. Supports book cover uploading."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Unique check for ISBN
    existing = cursor.execute("SELECT id FROM books WHERE isbn = ?", (isbn,)).fetchone()
    if existing:
        conn.close()
        raise HTTPException(status_code=400, detail="A book with this ISBN already exists in the system.")
        
    cover_url = "/static/uploads/default_book.png"
    
    if cover_image and cover_image.filename:
        # Validate image format
        if not cover_image.content_type.startswith("image/"):
            conn.close()
            raise HTTPException(status_code=400, detail="Book cover cover_image must be a valid image file.")
            
        file_ext = os.path.splitext(cover_image.filename)[1]
        filename = f"cover_{isbn}{file_ext}"
        filepath = os.path.join("static/uploads", filename)
        
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(cover_image.file, buffer)
        cover_url = f"/static/uploads/{filename}"
        
    try:
        cursor.execute('''
        INSERT INTO books (title, author, isbn, category_id, publisher, language, published_year, quantity, available_quantity, description, cover_image)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (title, author, isbn, category_id, publisher, language, published_year, quantity, quantity, description, cover_url))
        conn.commit()
        book_id = cursor.lastrowid
        conn.close()
        return {"status": "success", "message": "Book added successfully!", "book_id": book_id}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Database book creation failed: {e}")

@app.put("/api/books/{book_id}")
async def update_book(
    book_id: int,
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(...),
    category_id: int = Form(...),
    publisher: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    published_year: Optional[int] = Form(None),
    quantity: int = Form(...),
    description: Optional[str] = Form(None),
    cover_image: Optional[UploadFile] = File(None),
    admin: dict = Depends(get_admin_user)
):
    """Updates book inventory details. Adjusts available quantity dynamically."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    book = cursor.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not book:
        conn.close()
        raise HTTPException(status_code=404, detail="Book not found.")
        
    # Check ISBN uniqueness if changed
    if isbn != book["isbn"]:
        existing = cursor.execute("SELECT id FROM books WHERE isbn = ? AND id != ?", (isbn, book_id)).fetchone()
        if existing:
            conn.close()
            raise HTTPException(status_code=400, detail="This ISBN is already assigned to another book.")
            
    cover_url = book["cover_image"]
    
    if cover_image and cover_image.filename:
        if not cover_image.content_type.startswith("image/"):
            conn.close()
            raise HTTPException(status_code=400, detail="Book cover cover_image must be a valid image file.")
            
        file_ext = os.path.splitext(cover_image.filename)[1]
        filename = f"cover_{isbn}{file_ext}"
        filepath = os.path.join("static/uploads", filename)
        
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(cover_image.file, buffer)
        cover_url = f"/static/uploads/{filename}"
        
    # Calculate available quantity adjustments
    diff = quantity - book["quantity"]
    new_available = book["available_quantity"] + diff
    if new_available < 0:
        new_available = 0 # Avoid negative stocks
        
    try:
        cursor.execute('''
        UPDATE books 
        SET title = ?, author = ?, isbn = ?, category_id = ?, publisher = ?, language = ?, published_year = ?, quantity = ?, available_quantity = ?, description = ?, cover_image = ?
        WHERE id = ?
        ''', (title, author, isbn, category_id, publisher, language, published_year, quantity, new_available, description, cover_url, book_id))
        conn.commit()
        conn.close()
        return {"status": "success", "message": "Book details updated successfully!"}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"Database update failure: {e}")

@app.delete("/api/books/{book_id}")
def delete_book(book_id: int, admin: dict = Depends(get_admin_user)):
    """Deletes a book from the catalog (Admin only). Checks for active borrow records."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Check if there are active approved borrow logs
    active_borrows = cursor.execute("SELECT id FROM issued_books WHERE book_id = ? AND status = 'approved'", (book_id,)).fetchone()
    if active_borrows:
        conn.close()
        raise HTTPException(status_code=400, detail="Cannot delete book. It is currently issued to a student.")
        
    cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Book deleted from system."}


# ----------------- FAVORITES & REVIEWS ROUTES -----------------

@app.post("/api/books/{book_id}/favorite")
def toggle_favorite(book_id: int, user: dict = Depends(get_current_user)):
    """Toggles saving a book to user's favorites."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    existing = cursor.execute("SELECT id FROM favorites WHERE user_id = ? AND book_id = ?", (user["id"], book_id)).fetchone()
    if existing:
        cursor.execute("DELETE FROM favorites WHERE id = ?", (existing["id"],))
        message = "Removed from favorites."
        favorited = False
    else:
        cursor.execute("INSERT INTO favorites (user_id, book_id) VALUES (?, ?)", (user["id"], book_id))
        message = "Added to favorites."
        favorited = True
        
    conn.commit()
    conn.close()
    return {"status": "success", "message": message, "favorited": favorited}

@app.get("/api/books/favorites/list")
def list_favorites(user: dict = Depends(get_current_user)):
    """Lists current student's favorite books."""
    conn = database.get_db_connection()
    books = conn.execute('''
        SELECT b.*, c.name as category_name
        FROM favorites f
        JOIN books b ON f.book_id = b.id
        JOIN categories c ON b.category_id = c.id
        WHERE f.user_id = ?
        ORDER BY b.title ASC
    ''', (user["id"],)).fetchall()
    conn.close()
    return [dict(b) for b in books]

@app.post("/api/books/{book_id}/review")
def add_book_review(book_id: int, req: ReviewRequest, user: dict = Depends(get_current_user)):
    """Adds a review/rating to a book. Restricts duplicates - updates if existing."""
    if req.rating < 1 or req.rating > 5:
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5 stars.")
        
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Check if user already reviewed
    existing = cursor.execute("SELECT id FROM reviews WHERE user_id = ? AND book_id = ?", (user["id"], book_id)).fetchone()
    if existing:
        cursor.execute("UPDATE reviews SET rating = ?, review_text = ? WHERE id = ?", (req.rating, req.review_text, existing["id"]))
        message = "Your review was updated!"
    else:
        cursor.execute("INSERT INTO reviews (user_id, book_id, rating, review_text) VALUES (?, ?, ?, ?)", (user["id"], book_id, req.rating, req.review_text))
        message = "Review submitted successfully!"
        
    conn.commit()
    conn.close()
    return {"status": "success", "message": message}


# ----------------- BOOK BORROW & ISSUE TRACKING LOGIC -----------------

@app.post("/api/books/{book_id}/request")
def request_book_issue(book_id: int, user: dict = Depends(get_current_user)):
    """
    Submits a request to issue a book.
    Ensures:
    - User has no active requests or issue logs for the SAME book.
    - Book is in stock.
    """
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    # Check if book exists and has stock
    book = cursor.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not book:
        conn.close()
        raise HTTPException(status_code=404, detail="Book not found.")
        
    if book["available_quantity"] <= 0:
        conn.close()
        raise HTTPException(status_code=400, detail="This book is currently out of stock.")
        
    # Check for active requests or current borrow logs for this user/book
    active = cursor.execute('''
        SELECT id, status FROM issued_books 
        WHERE user_id = ? AND book_id = ? AND status IN ('requested', 'approved')
    ''', (user["id"], book_id)).fetchone()
    
    if active:
        conn.close()
        state = "approved and issued" if active["status"] == "approved" else "already requested"
        raise HTTPException(status_code=400, detail=f"You have already {state} this book.")
        
    # Standard due date placeholder. Approved sets actual 14 days.
    # Insert Issue Request
    due_placeholder = (datetime.utcnow() + timedelta(days=14)).strftime("%Y-%m-%d")
    cursor.execute('''
        INSERT INTO issued_books (user_id, book_id, due_date, status)
        VALUES (?, ?, ?, 'requested')
    ''', (user["id"], book_id, due_placeholder))
    
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Issue request submitted successfully! Awaiting librarian approval."}

@app.get("/api/user/issued-books")
def get_user_issues(user: dict = Depends(get_current_user)):
    """Retrieves borrowing history and overdue fine summary for logged-in student."""
    conn = database.get_db_connection()
    issues = conn.execute('''
        SELECT ib.*, b.title, b.author, b.isbn, b.cover_image, f.amount as fine_amount, f.status as fine_status
        FROM issued_books ib
        JOIN books b ON ib.book_id = b.id
        LEFT JOIN fines f ON ib.id = f.issue_id
        WHERE ib.user_id = ?
        ORDER BY ib.created_at DESC
    ''', (user["id"],)).fetchall()
    
    result = []
    today = datetime.utcnow().date()
    
    # Process dynamically overdue tracking
    for issue in issues:
        row = dict(issue)
        due_date = datetime.strptime(row["due_date"], "%Y-%m-%d").date()
        
        # Determine overdue status and dynamic fine calculation
        row["overdue_days"] = 0
        row["calculated_fine"] = 0.0
        
        if row["status"] == "approved":
            if today > due_date:
                overdue_days = (today - due_date).days
                row["overdue_days"] = overdue_days
                # Standard fine = $1.00 per day
                row["calculated_fine"] = float(overdue_days * 1.0)
                
                # Automatically upsert fine record in DB for consistency
                cursor = conn.cursor()
                existing_fine = cursor.execute("SELECT id, status FROM fines WHERE issue_id = ?", (row["id"],)).fetchone()
                if not existing_fine:
                    cursor.execute("INSERT INTO fines (issue_id, user_id, amount, status) VALUES (?, ?, ?, 'unpaid')", (row["id"], user["id"], row["calculated_fine"]))
                    conn.commit()
                elif existing_fine["status"] == "unpaid":
                    cursor.execute("UPDATE fines SET amount = ? WHERE id = ?", (row["calculated_fine"], existing_fine["id"]))
                    conn.commit()
        elif row["status"] == "returned" and row["fine_amount"] and row["fine_status"] == "unpaid":
            row["calculated_fine"] = row["fine_amount"]
            
        result.append(row)
        
    conn.close()
    return result

@app.get("/api/admin/issued-books")
def get_all_issues(admin: dict = Depends(get_admin_user)):
    """Retrieves all borrow transactions and requests (Librarian/Admin only)."""
    conn = database.get_db_connection()
    issues = conn.execute('''
        SELECT ib.*, b.title, b.author, b.isbn, u.name as user_name, u.email as user_email, f.amount as fine_amount, f.status as fine_status
        FROM issued_books ib
        JOIN books b ON ib.book_id = b.id
        JOIN users u ON ib.user_id = u.id
        LEFT JOIN fines f ON ib.id = f.issue_id
        ORDER BY ib.status DESC, ib.created_at DESC
    ''', ()).fetchall()
    
    result = []
    today = datetime.utcnow().date()
    
    for issue in issues:
        row = dict(issue)
        due_date = datetime.strptime(row["due_date"], "%Y-%m-%d").date()
        row["overdue_days"] = 0
        row["calculated_fine"] = 0.0
        
        if row["status"] == "approved" and today > due_date:
            overdue_days = (today - due_date).days
            row["overdue_days"] = overdue_days
            row["calculated_fine"] = float(overdue_days * 1.0)
            
        result.append(row)
        
    conn.close()
    return result

@app.post("/api/admin/issued-books/{issue_id}/approve")
def approve_issue_request(issue_id: int, admin: dict = Depends(get_admin_user)):
    """
    Approves a book issue request.
    Reduces available book stock. Sets standard due date to 14 days.
    """
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    issue = cursor.execute("SELECT * FROM issued_books WHERE id = ?", (issue_id,)).fetchone()
    if not issue:
        conn.close()
        raise HTTPException(status_code=404, detail="Issue log not found.")
        
    if issue["status"] != "requested":
        conn.close()
        raise HTTPException(status_code=400, detail=f"Request cannot be approved. Current status is '{issue['status']}'.")
        
    # Check book quantity before final approval
    book = cursor.execute("SELECT available_quantity, title FROM books WHERE id = ?", (issue["book_id"],)).fetchone()
    if book["available_quantity"] <= 0:
        conn.close()
        raise HTTPException(status_code=400, detail="Cannot approve. Book stock is exhausted.")
        
    # Approve and set timeline
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    due_str = (datetime.utcnow() + timedelta(days=14)).strftime("%Y-%m-%d")
    
    cursor.execute('''
        UPDATE issued_books 
        SET status = 'approved', issue_date = ?, due_date = ?
        WHERE id = ?
    ''', (today_str, due_str, issue_id))
    
    # Decrement available book quantity
    cursor.execute("UPDATE books SET available_quantity = available_quantity - 1 WHERE id = ?", (issue["book_id"],))
    
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Issue request approved successfully!"}

@app.post("/api/admin/issued-books/{issue_id}/reject")
def reject_issue_request(issue_id: int, admin: dict = Depends(get_admin_user)):
    """Rejects a book issue request."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    issue = cursor.execute("SELECT * FROM issued_books WHERE id = ?", (issue_id,)).fetchone()
    if not issue:
        conn.close()
        raise HTTPException(status_code=404, detail="Issue request not found.")
        
    if issue["status"] != "requested":
        conn.close()
        raise HTTPException(status_code=400, detail="Only pending requests can be rejected.")
        
    cursor.execute("UPDATE issued_books SET status = 'rejected' WHERE id = ?", (issue_id,))
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Issue request rejected."}

@app.post("/api/admin/issued-books/{issue_id}/return")
def return_book(issue_id: int, admin: dict = Depends(get_admin_user)):
    """
    Returns an issued book.
    Increments available book stock.
    Calculates overdue fine automatically and locks it into the fines table if overdue.
    """
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    issue = cursor.execute("SELECT * FROM issued_books WHERE id = ?", (issue_id,)).fetchone()
    if not issue:
        conn.close()
        raise HTTPException(status_code=404, detail="Issue record not found.")
        
    if issue["status"] != "approved":
        conn.close()
        raise HTTPException(status_code=400, detail="Only approved/issued books can be returned.")
        
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    due_date = datetime.strptime(issue["due_date"], "%Y-%m-%d").date()
    today_date = datetime.utcnow().date()
    
    # Calculate overdue fine
    fine_amount = 0.0
    if today_date > due_date:
        overdue_days = (today_date - due_date).days
        fine_amount = float(overdue_days * 1.0) # $1.00 per day
        
    # Update issued book status to returned
    cursor.execute('''
        UPDATE issued_books 
        SET status = 'returned', return_date = ? 
        WHERE id = ?
    ''', (today_str, issue_id))
    
    # Re-increment available book inventory
    cursor.execute("UPDATE books SET available_quantity = available_quantity + 1 WHERE id = ?", (issue["book_id"],))
    
    # Handle Fine Lock-in
    if fine_amount > 0:
        existing_fine = cursor.execute("SELECT id, status FROM fines WHERE issue_id = ?", (issue_id,)).fetchone()
        if not existing_fine:
            cursor.execute('''
                INSERT INTO fines (issue_id, user_id, amount, status)
                VALUES (?, ?, ?, 'unpaid')
            ''', (issue_id, issue["user_id"], fine_amount))
        else:
            if existing_fine["status"] == "unpaid":
                cursor.execute("UPDATE fines SET amount = ? WHERE id = ?", (fine_amount, existing_fine["id"]))
                
    conn.commit()
    conn.close()
    return {"status": "success", "message": "Book returned successfully!", "fine": fine_amount}

@app.get("/api/user/fines")
def get_user_fines(user: dict = Depends(get_current_user)):
    """Retrieves all fines associated with the current user."""
    conn = database.get_db_connection()
    fines = conn.execute('''
        SELECT f.*, b.title as book_title, ib.issue_date, ib.due_date, ib.return_date
        FROM fines f
        JOIN issued_books ib ON f.issue_id = ib.id
        JOIN books b ON ib.book_id = b.id
        WHERE f.user_id = ?
        ORDER BY f.status ASC, f.id DESC
    ''', (user["id"],)).fetchall()
    conn.close()
    return [dict(f) for f in fines]

@app.post("/api/user/fines/{fine_id}/pay")
def pay_user_fine(fine_id: int, user: dict = Depends(get_current_user)):
    """Simulates payment of an overdue fine."""
    conn = database.get_db_connection()
    cursor = conn.cursor()
    
    fine = cursor.execute("SELECT * FROM fines WHERE id = ? AND user_id = ?", (fine_id, user["id"])).fetchone()
    if not fine:
        conn.close()
        raise HTTPException(status_code=404, detail="Fine record not found.")
        
    if fine["status"] == "paid":
        conn.close()
        return {"status": "success", "message": "This fine has already been paid."}
        
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    cursor.execute("UPDATE fines SET status = 'paid', paid_date = ? WHERE id = ?", (today_str, fine_id))
    conn.commit()
    conn.close()
    
    return {"status": "success", "message": "Fine payment successful! Thank you."}


# ----------------- ADMIN DASHBOARD STATISTICS ROUTES -----------------

@app.get("/api/admin/users")
def get_all_users(admin: dict = Depends(get_admin_user)):
    """Lists all registered students/users (Librarian/Admin only)."""
    conn = database.get_db_connection()
    users = conn.execute('''
        SELECT id, name, email, age, contact, profile_image, created_at 
        FROM users 
        WHERE role = 'student'
        ORDER BY name ASC
    ''').fetchall()
    conn.close()
    return [dict(u) for u in users]

@app.get("/api/admin/stats")
def get_dashboard_stats(admin: dict = Depends(get_admin_user)):
    """
    Generates summary statistics for the Librarian dashboard.
    Returns counts for total books, users, active issues, overdue, and fines.
    """
    conn = database.get_db_connection()
    
    total_books = conn.execute("SELECT SUM(quantity) FROM books").fetchone()[0] or 0
    unique_titles = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] or 0
    total_users = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'student'").fetchone()[0] or 0
    issued_count = conn.execute("SELECT COUNT(*) FROM issued_books WHERE status = 'approved'").fetchone()[0] or 0
    available_books = conn.execute("SELECT SUM(available_quantity) FROM books").fetchone()[0] or 0
    
    # Overdue count calculation
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    overdue_count = conn.execute('''
        SELECT COUNT(*) FROM issued_books 
        WHERE status = 'approved' AND due_date < ?
    ''', (today_str,)).fetchone()[0] or 0
    
    # Fine summary
    total_fines = conn.execute("SELECT SUM(amount) FROM fines").fetchone()[0] or 0.0
    collected_fines = conn.execute("SELECT SUM(amount) FROM fines WHERE status = 'paid'").fetchone()[0] or 0.0
    pending_fines = total_fines - collected_fines
    
    # Add a reading categories breakdown chart data
    categories_breakdown = conn.execute('''
        SELECT c.name, COUNT(b.id) as count
        FROM categories c
        LEFT JOIN books b ON b.category_id = c.id
        GROUP BY c.id
    ''').fetchall()
    
    conn.close()
    return {
        "total_books": total_books,
        "unique_titles": unique_titles,
        "total_users": total_users,
        "issued_books_count": issued_count,
        "overdue_books": overdue_count,
        "available_books": available_books,
        "fine_summary": {
            "total": round(total_fines, 2),
            "collected": round(collected_fines, 2),
            "pending": round(pending_fines, 2)
        },
        "category_stats": [dict(row) for row in categories_breakdown]
    }


# ----------------- ROUTING TO FRONTEND STATIC PAGES -----------------

@app.get("/")
def home_redirect():
    """Redirects base URL to public index home page."""
    return RedirectResponse(url="/static/index.html")

# Serve all static files under static folder (frontend pages, styles, js, assets)
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    # Start uvicorn server locally on port 8000
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
