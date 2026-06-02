# Library Management System

A modern, full-stack library management application built with **FastAPI** and **SQLite**, featuring comprehensive book management, user authentication, borrowing tracking, and administrative controls.

## 📋 Overview

This Library Management System is a complete web-based solution designed to streamline library operations. It supports two user roles (Students and Librarians), enables book searching and borrowing, tracks issue history, manages fines, and provides administrative dashboards for librarians to manage books and users.

## ✨ Features

### For All Users
- **User Authentication**: Secure registration and login with JWT tokens
- **Book Search & Discovery**: Advanced search with filters (title, author, ISBN, publisher)
- **Book Details**: View comprehensive book information including reviews and ratings
- **Favorites System**: Save favorite books for quick access
- **User Profile Management**: Update personal information and change passwords
- **Security Questions**: Password recovery using security questions

### For Students
- **Borrow Books**: Request to borrow books with availability checking
- **Borrowing History**: Track all issued and returned books
- **Fine Management**: View and pay overdue fines
- **Book Reviews**: Rate and review books to help other users
- **Personalized Dashboard**: View issued books, due dates, and fines
- **Book Recommendations**: AI-based suggestions based on favorites and ratings

### For Librarians (Admin)
- **Book Management**: Add, edit, and delete books from the catalog
- **User Management**: View and manage all registered users
- **Category Management**: Create and manage book categories
- **Issue Approval/Rejection**: Approve or reject book borrow requests
- **Book Returns**: Process book returns and calculate fines for overdue books
- **Admin Dashboard**: View comprehensive statistics and reports
  - Total books and users
  - Active issues and overdue books
  - Fine collection summary
  - Category breakdown

## 🛠️ Technology Stack

| Component | Technology |
|-----------|-----------|
| **Backend Framework** | FastAPI 0.110.0 |
| **Server** | Uvicorn 0.28.0 |
| **Database** | SQLite3 |
| **Authentication** | JWT (PyJWT 2.8.0) |
| **Frontend** | HTML5, CSS3, JavaScript (Vanilla) |
| **File Handling** | Python-multipart 0.0.9 |
| **Security** | PBKDF2-HMAC-SHA256 password hashing |

## 📁 Project Structure

```
library-management-system/
│
├── app.py                          # Main FastAPI application & routes
├── auth.py                         # JWT token & password hashing utilities
├── database.py                     # SQLite database initialization & management
├── requirements.txt                # Python dependencies
│
└── static/                         # Frontend assets
    ├── index.html                  # Home page
    ├── login.html                  # Login page
    ├── register.html               # Registration page
    ├── dashboard-user.html         # Student dashboard
    ├── dashboard-admin.html        # Admin/Librarian dashboard
    ├── profile.html                # User profile page
    ├── manage-books.html           # Book management (Admin)
    ├── manage-users.html           # User management (Admin)
    ├── search-books.html           # Book search page
    ├── book-details.html           # Individual book details
    ├── issue-tracking.html         # Issue tracking & history
    ├── history.html                # Borrowing history
    ├── reports.html                # Admin reports
    ├── about.html                  # About page
    ├── contact.html                # Contact page
    ├── css/
    │   └── style.css               # Main stylesheet
    ├── js/
    │   └── main.js                 # Client-side JavaScript
    ├── img/                        # Images & assets
    └── uploads/                    # User avatars & book covers
```

## 🚀 Getting Started

### Prerequisites

- **Python 3.8+** installed on your system
- **pip** (Python package manager)
- **Windows**, **macOS**, or **Linux** operating system

### Installation & Setup

1. **Navigate to the project directory**
   ```bash
   cd "path/to/library management system"
   ```

2. **Install required dependencies**
   ```bash
   pip install -r requirements.txt
   ```
   
   This will install:
   - FastAPI (web framework)
   - Uvicorn (ASGI server)
   - PyJWT (JWT authentication)
   - python-multipart (file uploads)

3. **Initialize the database** (automatic on first run)
   
   The `database.py` module automatically creates all required tables and seed data when the application starts.

### Running the Application

1. **Start the server**
   ```bash
   python app.py
   ```

2. **Access the application**
   
   Open your web browser and navigate to:
   ```
   http://localhost:8000
   ```

3. **Stop the server**
   
   Press `Ctrl+C` in your terminal

### Default Credentials (if seeded)

Check the `database.py` file for any seeded test accounts. By default:
- **Librarian Account**: Check `init_db()` function
- **Student Account**: Register a new account through the UI

## 🔄 Project Workflow

### User Registration & Authentication
```
1. User registers with email and password
   → Password hashed with PBKDF2-HMAC-SHA256
   → Security question stored for recovery
2. JWT token generated (7-day expiration)
3. Token stored in HTTP-only cookie
4. User redirected to dashboard
```

### Book Borrowing Process
```
1. Student searches for a book
2. Selects "Request" to borrow
3. Request queued in database
4. Librarian reviews pending requests
5. Librarian approves/rejects
6. If approved: 14-day borrow period starts
7. Student notified (return date shown)
8. If overdue: fine calculated (₹10/day)
9. Librarian processes return
10. Fine added to student account (if applicable)
```

### Administrative Workflow
```
Librarian Dashboard:
├── View Statistics
│   ├── Total books & users
│   ├── Active issues & overdue books
│   ├── Total fines collected
│   └── Category-wise breakdown
│
├── Book Management
│   ├── Add new books with cover uploads
│   ├── Update book details
│   ├── Delete books (if no active issues)
│   └── Manage stock quantity
│
├── Issue Management
│   ├── Approve pending borrow requests
│   ├── Reject requests with reason
│   ├── Process book returns
│   ├── Calculate & apply fines
│   └── Track overdue books
│
└── User Management
    ├── View all registered users
    ├── View user borrowing history
    ├── Monitor user fines
    └── Contact users
```

## 🔐 Authentication & Security

- **JWT Tokens**: 7-day expiration
- **Password Hashing**: PBKDF2-HMAC-SHA256 with random salt
- **Foreign Key Constraints**: Enabled for data integrity
- **Role-Based Access**: Separate permissions for Students and Librarians
- **Security Questions**: Password recovery mechanism
- **Cookie-Based Sessions**: HTTP-only token cookies

## 📡 API Endpoints

### Authentication
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `POST` | `/api/auth/register` | Register new user | ❌ |
| `POST` | `/api/auth/login` | Login user | ❌ |
| `POST` | `/api/auth/logout` | Logout user | ✅ |
| `GET` | `/api/auth/me` | Get current user | ✅ |
| `POST` | `/api/auth/forgot-password-question` | Get security question | ❌ |
| `POST` | `/api/auth/reset-password` | Reset password | ❌ |

### User Profile
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `PUT` | `/api/profile/update` | Update profile info | ✅ |
| `PUT` | `/api/profile/password` | Change password | ✅ |
| `POST` | `/api/profile/avatar` | Upload profile photo | ✅ |

### Books
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `GET` | `/api/books` | Search & filter books | ✅ |
| `GET` | `/api/books/{book_id}` | Get book details | ✅ |
| `GET` | `/api/books/recommendations` | Get recommendations | ✅ |
| `POST` | `/api/books` | Create book (Librarian) | ✅ |
| `PUT` | `/api/books/{book_id}` | Update book (Librarian) | ✅ |
| `DELETE` | `/api/books/{book_id}` | Delete book (Librarian) | ✅ |

### Favorites & Reviews
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `POST` | `/api/books/{book_id}/favorite` | Toggle favorite | ✅ |
| `GET` | `/api/books/favorites/list` | Get favorite books | ✅ |
| `POST` | `/api/books/{book_id}/review` | Add/update review | ✅ |

### Book Borrowing & Issues
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `POST` | `/api/books/{book_id}/request` | Request to borrow book | ✅ |
| `GET` | `/api/user/issued-books` | Get student's issued books | ✅ |
| `GET` | `/api/admin/issued-books` | Get all issues (Librarian) | ✅ |
| `POST` | `/api/admin/issued-books/{issue_id}/approve` | Approve issue (Librarian) | ✅ |
| `POST` | `/api/admin/issued-books/{issue_id}/reject` | Reject issue (Librarian) | ✅ |
| `POST` | `/api/admin/issued-books/{issue_id}/return` | Return book (Librarian) | ✅ |

### Fines
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `GET` | `/api/user/fines` | Get user's fines | ✅ |
| `POST` | `/api/user/fines/{fine_id}/pay` | Pay fine | ✅ |

### Categories
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `GET` | `/api/categories` | List categories | ✅ |
| `POST` | `/api/categories` | Create category (Librarian) | ✅ |
| `DELETE` | `/api/categories/{cat_id}` | Delete category (Librarian) | ✅ |

### Admin Dashboard
| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---|
| `GET` | `/api/admin/stats` | Get dashboard statistics | ✅ |
| `GET` | `/api/admin/users` | List all users (Librarian) | ✅ |

## 💾 Database Schema Overview

### Core Tables
- **users**: Stores user information (name, email, password hash, role, contact info)
- **books**: Book catalog (title, author, ISBN, publisher, quantity)
- **book_categories**: Links books to categories (many-to-many relationship)
- **categories**: Book categories (fiction, history, science, etc.)
- **issued_books**: Borrowing transactions (issue date, due date, return date)
- **book_reviews**: User reviews and ratings
- **fines**: Overdue charges for students
- **user_favorites**: Bookmarks for favorite books

## 🎯 User Roles & Permissions

### Student
- ✅ Search & browse books
- ✅ Request to borrow books
- ✅ View borrowing history
- ✅ Rate & review books
- ✅ Save favorite books
- ✅ Pay fines
- ❌ Cannot manage books or users
- ❌ Cannot approve issues

### Librarian
- ✅ Perform all student actions
- ✅ Add/edit/delete books
- ✅ Create book categories
- ✅ Approve/reject borrow requests
- ✅ Process book returns
- ✅ View admin statistics
- ✅ Manage all users
- ✅ View all borrowing records

## 🐛 Troubleshooting

### Issue: `ModuleNotFoundError: No module named 'jwt'`
**Solution**: Run `pip install -r requirements.txt` to install all dependencies

### Issue: Port 8000 already in use
**Solution**: 
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# macOS/Linux
lsof -i :8000
kill -9 <PID>
```

### Issue: Database errors
**Solution**: Delete `library.db` file and restart the app to reinitialize the database

### Issue: Cannot upload files
**Solution**: Ensure `static/uploads/` directory exists and has write permissions

## 📝 Development Notes

- The application uses SQLite for simplicity; for production, migrate to PostgreSQL
- JWT secret key is stored in environment variable `JWT_SECRET` (fallback: hardcoded key)
- Default password expiration: 7 days
- Fine amount: ₹10 per day for overdue books
- Book borrow period: 14 days
- Avatar and book cover uploads use SVG for lightweight storage

## 📄 License

This project is open source and available for educational and commercial use.

## 👨‍💻 Support

For questions or issues, refer to the inline code comments in:
- `app.py` - API endpoint documentation
- `auth.py` - Authentication logic
- `database.py` - Database schema and initialization

---

**Happy Reading! 📚**
