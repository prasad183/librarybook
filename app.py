from flask import Flask, render_template, request, redirect, url_for
import mysql.connector
from datetime import date
import time

app = Flask(__name__)

# Database configuration
db_config = {
    'host': 'localhost',
    'port': 3307,
    'user': 'user',
    'password': 'userpass',
    'database': 'library'
}

def get_db_connection():
    """Create and return database connection"""
    try:
        conn = mysql.connector.connect(**db_config)
        print("✅ Successfully connected to database!")
        return conn
    except mysql.connector.Error as e:
        print(f"❌ Database connection failed: {e}")
        return None

def initialize_database():
    """Initialize database tables"""
    print("🚀 Creating database tables...")
    
    conn = get_db_connection()
    if not conn:
        print("❌ Cannot create tables - connection failed")
        return False
    
    cursor = conn.cursor()
    
    try:
        # Drop tables if they exist (for clean start)
        cursor.execute("DROP TABLE IF EXISTS issued_books")
        cursor.execute("DROP TABLE IF EXISTS books")
        cursor.execute("DROP TABLE IF EXISTS users")
        
        # Create books table
        cursor.execute('''
            CREATE TABLE books (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                author VARCHAR(255) NOT NULL,
                quantity INT NOT NULL DEFAULT 1
            )
        ''')
        print("✅ Books table created")
        
        # Create users table
        cursor.execute('''
            CREATE TABLE users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255) NOT NULL
            )
        ''')
        print("✅ Users table created")
        
        # Create issued_books table
        cursor.execute('''
            CREATE TABLE issued_books (
                id INT AUTO_INCREMENT PRIMARY KEY,
                book_id INT NOT NULL,
                user_id INT NOT NULL,
                issue_date DATE NOT NULL,
                return_date DATE NULL,
                FOREIGN KEY (book_id) REFERENCES books(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        print("✅ Issued_books table created")
        
        conn.commit()
        
        # Add sample data
        print("📝 Adding sample data...")
        sample_books = [
            ('The Great Gatsby', 'F. Scott Fitzgerald', 5),
            ('To Kill a Mockingbird', 'Harper Lee', 3),
            ('1984', 'George Orwell', 4)
        ]
        cursor.executemany(
            "INSERT INTO books (title, author, quantity) VALUES (%s, %s, %s)",
            sample_books
        )
        
        sample_users = [
            ('John Smith',),
            ('Emma Wilson',),
            ('Michael Brown',)
        ]
        cursor.executemany(
            "INSERT INTO users (name) VALUES (%s)",
            sample_users
        )
        
        conn.commit()
        print("✅ Sample data added successfully!")
        
        return True
        
    except mysql.connector.Error as e:
        print(f"❌ Error creating tables: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

@app.route('/')
def index():
    """Main page - displays all data"""
    conn = get_db_connection()
    if not conn:
        return "❌ Database connection failed. Please check if MySQL is running."
    
    cursor = conn.cursor()
    
    try:
        # Get all books
        cursor.execute("SELECT * FROM books")
        books = cursor.fetchall()
        
        # Get all users
        cursor.execute("SELECT * FROM users")
        users = cursor.fetchall()
        
        # Get issued books with details
        cursor.execute('''
            SELECT ib.*, b.title as book_title, u.name as user_name 
            FROM issued_books ib
            JOIN books b ON ib.book_id = b.id
            JOIN users u ON ib.user_id = u.id
            ORDER BY ib.issue_date DESC
        ''')
        issued_books = cursor.fetchall()
        
        # Create dictionaries for book and user names
        books_dict = {book[0]: book[1] for book in books}
        users_dict = {user[0]: user[1] for user in users}
        
    except mysql.connector.Error as e:
        print(f"Database error in index: {e}")
        books, users, issued_books, books_dict, users_dict = [], [], [], {}, {}
    finally:
        cursor.close()
        conn.close()
    
    return render_template('index.html', 
                         books=books, 
                         users=users, 
                         issued_books=issued_books,
                         books_dict=books_dict,
                         users_dict=users_dict)

@app.route('/add_book', methods=['GET', 'POST'])
def add_book():
    """Add a new book to the library"""
    if request.method == 'POST':
        try:
            # Get form data with error handling
            title = request.form.get('title', '').strip()
            author = request.form.get('author', '').strip()
            quantity_str = request.form.get('quantity', '1')
            
            # Validate required fields
            if not title or not author:
                return "Title and Author are required fields", 400
            
            # Convert quantity to integer
            try:
                quantity = int(quantity_str)
            except ValueError:
                quantity = 1  # Default value
                
            if quantity < 1:
                quantity = 1  # Minimum quantity
                
            print(f"Adding book: {title} by {author}, Quantity: {quantity}")
            
            # Insert into database
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO books (title, author, quantity) VALUES (%s, %s, %s)",
                    (title, author, quantity)
                )
                conn.commit()
                cursor.close()
                conn.close()
                print("✅ Book added successfully!")
            
            return redirect(url_for('index'))
            
        except Exception as e:
            print(f"Error in add_book: {e}")
            return f"Error adding book: {e}", 500
    
    # GET request - show the form
    return render_template('add_book.html')

@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    """Add a new user"""
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            
            if not name:
                return "Name is required", 400
                
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO users (name) VALUES (%s)", (name,))
                conn.commit()
                cursor.close()
                conn.close()
                print("✅ User added successfully!")
            
            return redirect(url_for('index'))
            
        except Exception as e:
            print(f"Error in add_user: {e}")
            return f"Error adding user: {e}", 500
    
    return render_template('add_user.html')

@app.route('/issue_book', methods=['GET', 'POST'])
def issue_book():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed"
    
    if request.method == 'POST':
        try:
            book_id = int(request.form.get('book_id', 0))
            user_id = int(request.form.get('user_id', 0))
            
            cursor = conn.cursor()
            cursor.execute("SELECT quantity FROM books WHERE id = %s", (book_id,))
            book = cursor.fetchone()
            
            if book and book[0] > 0:
                cursor.execute(
                    "INSERT INTO issued_books (book_id, user_id, issue_date) VALUES (%s, %s, %s)",
                    (book_id, user_id, date.today())
                )
                cursor.execute("UPDATE books SET quantity = quantity - 1 WHERE id = %s", (book_id,))
                conn.commit()
                print("✅ Book issued successfully!")
            
            cursor.close()
            conn.close()
            return redirect('/')
            
        except Exception as e:
            print(f"Error in issue_book: {e}")
            return f"Error issuing book: {e}", 500
    
    # GET request - show form
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM books WHERE quantity > 0")
    books = cursor.fetchall()
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('issue_book.html', books=books, users=users)

@app.route('/return_book', methods=['POST'])
def return_book():
    try:
        issue_id = int(request.form.get('issue_id', 0))
        book_id = int(request.form.get('book_id', 0))
        
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE issued_books SET return_date = %s WHERE id = %s",
                (date.today(), issue_id)
            )
            cursor.execute("UPDATE books SET quantity = quantity + 1 WHERE id = %s", (book_id,))
            conn.commit()
            cursor.close()
            conn.close()
            print("✅ Book returned successfully!")
        
        return redirect('/')
        
    except Exception as e:
        print(f"Error in return_book: {e}")
        return f"Error returning book: {e}", 500

@app.route('/delete_book/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    try:
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM books WHERE id = %s", (book_id,))
            conn.commit()
            cursor.close()
            conn.close()
            print("✅ Book deleted successfully!")
        return redirect('/')
    except Exception as e:
        print(f"Error deleting book: {e}")
        return f"Error deleting book: {e}", 500

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    try:
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
            conn.commit()
            cursor.close()
            conn.close()
            print("✅ User deleted successfully!")
        return redirect('/')
    except Exception as e:
        print(f"Error deleting user: {e}")
        return f"Error deleting user: {e}", 500

@app.route('/delete_issue/<int:issue_id>', methods=['POST'])
def delete_issue(issue_id):
    try:
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT book_id, return_date FROM issued_books WHERE id = %s", (issue_id,))
            issue = cursor.fetchone()
            
            if issue and not issue[1]:
                cursor.execute("UPDATE books SET quantity = quantity + 1 WHERE id = %s", (issue[0],))
            
            cursor.execute("DELETE FROM issued_books WHERE id = %s", (issue_id,))
            conn.commit()
            cursor.close()
            conn.close()
            print("✅ Issue record deleted successfully!")
        return redirect('/')
    except Exception as e:
        print(f"Error deleting issue: {e}")
        return f"Error deleting issue: {e}", 500

# Initialize database when app starts
print("=" * 50)
print("STARTING LIBRARY MANAGEMENT SYSTEM")
print("=" * 50)

# Call the initialization function directly
db_initialized = initialize_database()

if db_initialized:
    print("🎉 Database initialization completed!")
else:
    print("💥 Database initialization failed!")
    print("Please check your MySQL connection and restart the app.")

if __name__ == '__main__':
    print("🌐 Starting Flask application...")
    print("📖 Open: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)