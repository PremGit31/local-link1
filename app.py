from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import hashlib
import os

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'

# Database initialization
def init_db():
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            user_type TEXT NOT NULL,  -- 'student' or 'local'
            full_name TEXT NOT NULL,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Local guides table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS local_guides (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            city TEXT NOT NULL,
            country TEXT NOT NULL,
            university TEXT,
            employment TEXT,
            bio TEXT,
            hourly_rate DECIMAL(10,2),
            is_verified BOOLEAN DEFAULT 0,
            verification_status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Sessions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            local_id INTEGER NOT NULL,
            session_type TEXT NOT NULL,
            duration INTEGER NOT NULL,
            total_cost DECIMAL(10,2) NOT NULL,
            status TEXT DEFAULT 'pending',
            scheduled_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES users (id),
            FOREIGN KEY (local_id) REFERENCES local_guides (id)
        )
    ''')
    
    # Reviews table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            local_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES sessions (id),
            FOREIGN KEY (student_id) REFERENCES users (id),
            FOREIGN KEY (local_id) REFERENCES local_guides (id)
        )
    ''')
    
    # Add demo data if tables are empty
    cursor.execute('SELECT COUNT(*) FROM users')
    user_count = cursor.fetchone()[0]
    
    if user_count == 0:
        # Add demo local guides
        demo_locals = [
            ('local_demo', 'local@demo.com', hash_password('password123'), 'local', 'Arjun Sharma', '+420123456789'),
            ('local_demo2', 'priya@demo.com', hash_password('password123'), 'local', 'Priya Patel', '+36123456789'),
            ('local_demo3', 'rahul@demo.com', hash_password('password123'), 'local', 'Rahul Kumar', '+48123456789')
        ]
        
        for local_data in demo_locals:
            cursor.execute('INSERT INTO users (username, email, password_hash, user_type, full_name, phone) VALUES (?, ?, ?, ?, ?, ?)', local_data)
        
        # Add demo local guide profiles
        cursor.execute('SELECT id FROM users WHERE user_type = "local"')
        local_user_ids = [row[0] for row in cursor.fetchall()]
        
        demo_profiles = [
            (local_user_ids[0], 'Prague', 'Czech Republic', 'Charles University', None, 'Experienced guide helping students with housing, transport, and cultural adaptation in Prague.', 25.0, 1, 'approved'),
            (local_user_ids[1], 'Budapest', 'Hungary', None, 'Google', 'Local expert specializing in student life, affordable shopping, and public transport tips.', 20.0, 1, 'approved'),
            (local_user_ids[2], 'Warsaw', 'Poland', 'Warsaw University', None, 'Helping students find affordable housing and navigate Polish bureaucracy with ease.', 22.0, 1, 'approved')
        ]
        
        for profile_data in demo_profiles:
            cursor.execute('INSERT INTO local_guides (user_id, city, country, university, employment, bio, hourly_rate, is_verified, verification_status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', profile_data)
        
        # Add demo student
        cursor.execute('INSERT INTO users (username, email, password_hash, user_type, full_name, phone) VALUES (?, ?, ?, ?, ?, ?)', 
                      ('student_demo', 'student@demo.com', hash_password('password123'), 'student', 'Demo Student', '+420987654321'))
        
        # Add demo sessions
        cursor.execute('SELECT id FROM users WHERE user_type = "student"')
        student_id = cursor.fetchone()[0]
        
        demo_sessions = [
            (student_id, 1, 'housing', 2, 50.0, 'completed', '2024-01-15 10:00:00'),
            (student_id, 2, 'transport', 1, 20.0, 'completed', '2024-01-20 14:00:00')
        ]
        
        for session_data in demo_sessions:
            cursor.execute('INSERT INTO sessions (student_id, local_id, session_type, duration, total_cost, status, scheduled_at) VALUES (?, ?, ?, ?, ?, ?, ?)', session_data)
        
        # Add demo reviews
        demo_reviews = [
            (1, student_id, 1, 5, 'Arjun was amazing! Helped me find a great apartment in Prague.'),
            (2, student_id, 2, 5, 'Priya showed me the best transport routes and saved me so much money!')
        ]
        
        for review_data in demo_reviews:
            cursor.execute('INSERT INTO reviews (session_id, student_id, local_id, rating, comment) VALUES (?, ?, ?, ?, ?)', review_data)
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('local_link.db')
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, user_type, full_name FROM users WHERE username = ? AND password_hash = ?',
                      (username, hash_password(password)))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['user_type'] = user[2]
            session['full_name'] = user[3]
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        user_type = request.form['user_type']
        full_name = request.form['full_name']
        phone = request.form.get('phone', '')
        
        conn = sqlite3.connect('local_link.db')
        cursor = conn.cursor()
        
        try:
            cursor.execute('INSERT INTO users (username, email, password_hash, user_type, full_name, phone) VALUES (?, ?, ?, ?, ?, ?)',
                          (username, email, hash_password(password), user_type, full_name, phone))
            conn.commit()
            
            # Auto-login after successful registration
            cursor.execute('SELECT id, username, user_type, full_name FROM users WHERE username = ?',
                          (username,))
            user = cursor.fetchone()
            
            if user:
                session['user_id'] = user[0]
                session['username'] = user[1]
                session['user_type'] = user[2]
                session['full_name'] = user[3]
                flash('Registration successful! Welcome to LocalLink!', 'success')
                return redirect(url_for('dashboard'))
            
        except sqlite3.IntegrityError as e:
            flash('Username or email already exists. Please choose different credentials.', 'error')
        except Exception as e:
            flash(f'Registration failed: {str(e)}', 'error')
        finally:
            conn.close()
    
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # Get user data from database
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    
    # Get user stats based on type
    if session['user_type'] == 'student':
        # Get student stats
        cursor.execute('SELECT COUNT(*) FROM sessions WHERE student_id = ?', (session['user_id'],))
        sessions_count = cursor.fetchone()[0]
        
        cursor.execute('SELECT SUM(total_cost) FROM sessions WHERE student_id = ? AND status = "completed"', (session['user_id'],))
        total_spent = cursor.fetchone()[0] or 0
        
        cursor.execute('SELECT COUNT(*) FROM reviews WHERE student_id = ?', (session['user_id'],))
        reviews_count = cursor.fetchone()[0]
        
        cursor.execute('SELECT SUM(duration) FROM sessions WHERE student_id = ? AND status = "completed"', (session['user_id'],))
        hours_learning = cursor.fetchone()[0] or 0
        
        conn.close()
        return render_template('student_dashboard.html', 
                             sessions_count=sessions_count,
                             total_spent=total_spent,
                             reviews_count=reviews_count,
                             hours_learning=hours_learning)
    else:
        # Check if local guide profile exists
        cursor.execute('SELECT id, city, country, is_verified, verification_status FROM local_guides WHERE user_id = ?', (session['user_id'],))
        local_profile = cursor.fetchone()
        
        if not local_profile:
            conn.close()
            return render_template('become_local.html')
        
        # Get local guide stats
        cursor.execute('SELECT COUNT(*) FROM sessions WHERE local_id = ?', (local_profile[0],))
        sessions_count = cursor.fetchone()[0]
        
        cursor.execute('SELECT SUM(total_cost * 0.95) FROM sessions WHERE local_id = ? AND status = "completed"', (local_profile[0],))
        total_earnings = cursor.fetchone()[0] or 0
        
        cursor.execute('SELECT AVG(rating) FROM reviews WHERE local_id = ?', (local_profile[0],))
        avg_rating = cursor.fetchone()[0] or 0
        
        cursor.execute('SELECT SUM(duration) FROM sessions WHERE local_id = ? AND status = "completed"', (local_profile[0],))
        hours_helped = cursor.fetchone()[0] or 0
        
        conn.close()
        return render_template('local_dashboard.html',
                             local_profile=local_profile,
                             sessions_count=sessions_count,
                             total_earnings=total_earnings,
                             avg_rating=avg_rating,
                             hours_helped=hours_helped)

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'info')
    return redirect(url_for('index'))

@app.route('/demo/student')
def demo_student():
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, user_type, full_name FROM users WHERE username = ? AND password_hash = ?',
                  ('student_demo', hash_password('password123')))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        session['user_id'] = user[0]
        session['username'] = user[1]
        session['user_type'] = user[2]
        session['full_name'] = user[3]
        flash('Logged in as Demo Student!', 'success')
        return redirect(url_for('dashboard'))
    else:
        flash('Demo account not found', 'error')
        return redirect(url_for('login'))

@app.route('/demo/local')
def demo_local():
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, user_type, full_name FROM users WHERE username = ? AND password_hash = ?',
                  ('local_demo', hash_password('password123')))
    user = cursor.fetchone()
    conn.close()
    
    if user:
        session['user_id'] = user[0]
        session['username'] = user[1]
        session['user_type'] = user[2]
        session['full_name'] = user[3]
        flash('Logged in as Demo Local Guide!', 'success')
        return redirect(url_for('dashboard'))
    else:
        flash('Demo account not found', 'error')
        return redirect(url_for('login'))

@app.route('/find-locals')
def find_locals():
    if 'user_id' not in session or session['user_type'] != 'student':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT lg.id, u.full_name, lg.city, lg.country, lg.bio, lg.hourly_rate, lg.is_verified
        FROM local_guides lg
        JOIN users u ON lg.user_id = u.id
        WHERE lg.is_verified = 1
        ORDER BY lg.created_at DESC
    ''')
    locals = cursor.fetchall()
    conn.close()
    
    return render_template('find_locals.html', locals=locals)

@app.route('/become-local', methods=['GET', 'POST'])
def become_local():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        city = request.form['city']
        country = request.form['country']
        university = request.form.get('university', '')
        employment = request.form.get('employment', '')
        bio = request.form['bio']
        hourly_rate = request.form['hourly_rate']
        
        conn = sqlite3.connect('local_link.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO local_guides (user_id, city, country, university, employment, bio, hourly_rate)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], city, country, university, employment, bio, hourly_rate))
        conn.commit()
        conn.close()
        
        flash('Local guide profile created! Verification pending.', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('become_local.html')

@app.route('/book-session/<int:local_id>', methods=['GET', 'POST'])
def book_session(local_id):
    if 'user_id' not in session or session['user_type'] != 'student':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT lg.id, u.full_name, lg.city, lg.country, lg.hourly_rate
        FROM local_guides lg
        JOIN users u ON lg.user_id = u.id
        WHERE lg.id = ? AND lg.is_verified = 1
    ''', (local_id,))
    local = cursor.fetchone()
    
    if not local:
        flash('Local guide not found', 'error')
        return redirect(url_for('find_locals'))
    
    if request.method == 'POST':
        session_type = request.form['session_type']
        duration = int(request.form['duration'])
        total_cost = local[4] * duration  # hourly_rate * duration
        
        cursor.execute('''
            INSERT INTO sessions (student_id, local_id, session_type, duration, total_cost, scheduled_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], local_id, session_type, duration, total_cost, request.form['scheduled_at']))
        conn.commit()
        conn.close()
        
        flash('Session booked successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    conn.close()
    return render_template('book_session.html', local=local)

@app.route('/verification')
def verification():
    if 'user_id' not in session or session['user_type'] != 'local':
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('local_link.db')
    cursor = conn.cursor()
    cursor.execute('SELECT verification_status FROM local_guides WHERE user_id = ?', (session['user_id'],))
    result = cursor.fetchone()
    conn.close()
    
    if not result:
        return redirect(url_for('become_local'))
    
    return render_template('verification.html', status=result[0])

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
