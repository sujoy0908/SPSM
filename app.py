from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, Response
import mysql.connector
from werkzeug.utils import secure_filename
import os
import datetime
import io       # For file handling in memory
import csv      # For CSV generation
import zipfile  # For ZIP generation
import subprocess # REQUIRED FOR BACKUPS

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this to a random secret key for security

# --- DATABASE CONFIGURATION ---
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '17062002',      # YOUR PASSWORD
    'database': 'project_db'     # YOUR DATABASE NAME
}

# --- CONFIGURATION FOR FILE UPLOADS & BACKUPS ---
UPLOAD_FOLDER = 'static/uploads'
PROFILE_FOLDER = 'static/profiles'
BACKUP_FOLDER = 'static/backups' # Folder to store SQL backups

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROFILE_FOLDER'] = PROFILE_FOLDER
app.config['BACKUP_FOLDER'] = BACKUP_FOLDER

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROFILE_FOLDER, exist_ok=True)
os.makedirs(BACKUP_FOLDER, exist_ok=True)

# --- IMPORTANT: MYSQLDUMP PATH CONFIGURATION ---
# On Linux/Mac, 'mysqldump' usually works directly.
# On Windows (XAMPP), you often need the full path.
# If backup fails, UNCOMMENT the line below and check your path:
# MYSQL_DUMP_PATH = r"C:\xampp\mysql\bin\mysqldump.exe"
MYSQL_DUMP_PATH = "mysqldump" # Default system command

# --- HELPER: DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(**db_config)

# --- HELPER: DUMMY CSRF TOKEN (Required for your HTML forms) ---
@app.context_processor
def inject_csrf_token():
    return dict(csrf_token=lambda: '')

# =========================================================
# 1. AUTHENTICATION ROUTES
# =========================================================

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html', mode='login')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and user['password'] == password:
            session['user_id'] = user['id']
            session['name'] = user['full_name']
            session['role'] = user['role']
            session['email'] = user['email']
            session['profile_pic'] = user.get('profile_pic')
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid email or password.", "danger")
            return render_template('login.html', mode='login')

    return render_template('login.html', mode='login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Ensure settings table exists
    cursor.execute("CREATE TABLE IF NOT EXISTS settings (id INT PRIMARY KEY, deadline_date DATETIME, reg_open BOOLEAN DEFAULT TRUE)")
    cursor.execute("SELECT reg_open FROM settings WHERE id=1")
    setting = cursor.fetchone()

    if setting and not setting['reg_open']:
        cursor.close()
        conn.close()
        flash("Registration is currently closed by the administrator.", "danger")
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')

        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            flash("Email already registered!", "warning")
            cursor.close()
            conn.close()
            return render_template('login.html', mode='register')

        cursor.execute("INSERT INTO users (full_name, email, password, role) VALUES (%s, %s, %s, %s)",
                       (name, email, password, role))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Registration successful! Please login.", "success")
        return redirect(url_for('login'))

    cursor.close()
    conn.close()
    return render_template('login.html', mode='register')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for('login'))

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        flash("Password reset link sent (Simulation).", "info")
        return redirect(url_for('login'))
    return render_template('login.html', mode='forgot')

# =========================================================
# 2. DASHBOARD & DATA ROUTES
# =========================================================

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    data = {
        'total_users': 0,
        'pending_count': 0,
        'total_projects': 0,
        'chart_roles_labels': [],
        'chart_roles_values': [],
        'chart_status_labels': [],
        'chart_status_values': [],
        'recent_users': [],
        'all_projects': [],
        'my_projects': [],
        'notices': [],
        'deadline': None,
        'reg_open': True,
        'is_past_deadline': False
    }

    # Ensure tables exist
    cursor.execute("CREATE TABLE IF NOT EXISTS notices (id INT AUTO_INCREMENT PRIMARY KEY, message TEXT, posted_by VARCHAR(100), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    cursor.execute("CREATE TABLE IF NOT EXISTS projects (id INT AUTO_INCREMENT PRIMARY KEY, student_id INT, title VARCHAR(255), description TEXT, file_path VARCHAR(255), status VARCHAR(50) DEFAULT 'pending', grade VARCHAR(10), remarks TEXT, submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    # Fetch Notices
    cursor.execute("SELECT * FROM notices ORDER BY created_at DESC LIMIT 5")
    data['notices'] = cursor.fetchall()

    # Fetch Settings
    cursor.execute("CREATE TABLE IF NOT EXISTS settings (id INT PRIMARY KEY, deadline_date DATETIME, reg_open BOOLEAN DEFAULT TRUE)")
    cursor.execute("SELECT * FROM settings WHERE id=1")
    setting = cursor.fetchone()

    if setting:
        if setting['deadline_date']:
            data['deadline'] = setting['deadline_date'].strftime('%Y-%m-%d %H:%M:%S')
            if setting['deadline_date'] < datetime.datetime.now():
                data['is_past_deadline'] = True
        data['reg_open'] = bool(setting['reg_open'])
    else:
        cursor.execute("INSERT IGNORE INTO settings (id, reg_open) VALUES (1, 1)")
        conn.commit()
        data['reg_open'] = True

    # Admin Data
    if session['role'] == 'admin':
        cursor.execute("SELECT COUNT(*) as count FROM users")
        data['total_users'] = cursor.fetchone()['count']

        cursor.execute("SELECT COUNT(*) as count FROM projects")
        data['total_projects'] = cursor.fetchone()['count']

        cursor.execute("SELECT COUNT(*) as count FROM projects WHERE status='pending'")
        data['pending_count'] = cursor.fetchone()['count']

        cursor.execute("SELECT role, COUNT(*) as count FROM users GROUP BY role")
        roles = cursor.fetchall()
        data['chart_roles_labels'] = [r['role'].upper() for r in roles]
        data['chart_roles_values'] = [r['count'] for r in roles]

        cursor.execute("SELECT status, COUNT(*) as count FROM projects GROUP BY status")
        statuses = cursor.fetchall()
        data['chart_status_labels'] = [s['status'].upper() for s in statuses]
        data['chart_status_values'] = [s['count'] for s in statuses]

        search_query = request.args.get('search')
        if search_query:
            q = f"%{search_query}%"
            cursor.execute("SELECT * FROM users WHERE full_name LIKE %s OR email LIKE %s", (q, q))
        else:
            cursor.execute("SELECT * FROM users ORDER BY id DESC LIMIT 10")
        data['recent_users'] = cursor.fetchall()

    # Teacher Data
    elif session['role'] == 'teacher':
        cursor.execute("""
            SELECT p.id, p.title, p.description, p.file_path, p.submitted_at, p.status, p.grade, p.remarks,
                   u.full_name, u.email, u.id as student_id
            FROM projects p
            JOIN users u ON p.student_id = u.id
            ORDER BY p.submitted_at DESC
        """)
        data['all_projects'] = cursor.fetchall()

    # Student Data
    elif session['role'] == 'student':
        cursor.execute("SELECT * FROM projects WHERE student_id = %s", (session['user_id'],))
        data['my_projects'] = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('dashboard.html', data=data)

# =========================================================
# 3. PROFILE & SETTINGS
# =========================================================

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session: return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        name = request.form.get('name')
        new_pass = request.form.get('password')

        if 'profile_pic' in request.files:
            file = request.files['profile_pic']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['PROFILE_FOLDER'], filename))
                cursor.execute("UPDATE users SET profile_pic = %s WHERE id = %s", (filename, session['user_id']))
                session['profile_pic'] = filename

        cursor.execute("UPDATE users SET full_name = %s WHERE id = %s", (name, session['user_id']))
        session['name'] = name

        if new_pass:
            cursor.execute("UPDATE users SET password = %s WHERE id = %s", (new_pass, session['user_id']))

        conn.commit()
        flash("Profile updated successfully!", "success")

    cursor.execute("SELECT * FROM users WHERE id = %s", (session['user_id'],))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    return render_template('profile.html', user=user)

# =========================================================
# 4. PROJECT MANAGEMENT
# =========================================================

@app.route('/upload_project', methods=['GET', 'POST'])
def upload_project():
    if 'user_id' not in session or session['role'] != 'student':
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT deadline_date FROM settings WHERE id=1")
    setting = cursor.fetchone()

    if setting and setting['deadline_date'] and setting['deadline_date'] < datetime.datetime.now():
        cursor.close()
        conn.close()
        flash("Submission deadline has passed!", "danger")
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        title = request.form.get('title')
        desc = request.form.get('description')
        file = request.files.get('file')

        if not file or file.filename == '':
            flash("No file selected", "danger")
        else:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

            cursor.execute("""
                INSERT INTO projects (student_id, title, description, file_path, status)
                VALUES (%s, %s, %s, %s, 'pending')
            """, (session['user_id'], title, desc, filename))
            conn.commit()
            flash("Project uploaded successfully!", "success")

            cursor.close()
            conn.close()
            return redirect(url_for('dashboard'))

    cursor.close()
    conn.close()
    return render_template('upload_project.html')

@app.route('/delete_project/<int:project_id>', methods=['POST'])
def delete_project(project_id):
    if 'user_id' not in session: return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    if session['role'] == 'student':
        cursor.execute("DELETE FROM projects WHERE id = %s AND student_id = %s", (project_id, session['user_id']))
    else:
        cursor.execute("DELETE FROM projects WHERE id = %s", (project_id,))

    conn.commit()
    cursor.close()
    conn.close()
    flash("Project deleted.", "info")
    return redirect(url_for('dashboard'))

@app.route('/update_grade', methods=['POST'])
def update_grade():
    if session['role'] not in ['teacher', 'admin']: return redirect(url_for('login'))
    p_id = request.form.get('project_id')
    grade = request.form.get('grade')
    remarks = request.form.get('remarks')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE projects SET grade=%s, remarks=%s, status='approved' WHERE id=%s", (grade, remarks, p_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Grade updated!", "success")
    return redirect(url_for('dashboard'))

@app.route('/reject_project/<int:project_id>', methods=['POST'])
def reject_project(project_id):
    if session['role'] not in ['teacher', 'admin']: return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE projects SET status='rejected', grade=NULL WHERE id=%s", (project_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Project rejected.", "warning")
    return redirect(url_for('dashboard'))

# =========================================================
# 5. ADMIN UTILITIES & TOGGLES
# =========================================================

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if session['role'] != 'admin': return redirect(url_for('dashboard'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id=%s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("User deleted.", "success")
    return redirect(url_for('dashboard'))

@app.route('/update_role', methods=['POST'])
def update_role():
    if session['role'] != 'admin': return redirect(url_for('dashboard'))
    user_id = request.form.get('user_id')
    new_role = request.form.get('new_role')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET role=%s WHERE id=%s", (new_role, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Role updated.", "success")
    return redirect(url_for('dashboard'))

@app.route('/admin_reset_password/<int:user_id>', methods=['POST'])
def admin_reset_password(user_id):
    if session['role'] != 'admin': return redirect(url_for('dashboard'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET password='123456' WHERE id=%s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Password reset to 123456.", "warning")
    return redirect(url_for('dashboard'))

@app.route('/update_deadline', methods=['POST'])
def update_deadline():
    if session['role'] != 'admin': return redirect(url_for('dashboard'))
    date_str = request.form.get('deadline_date')
    if date_str:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT IGNORE INTO settings (id, reg_open) VALUES (1, 1)")
        cursor.execute("UPDATE settings SET deadline_date=%s WHERE id=1", (date_str,))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Deadline updated.", "success")
    return redirect(url_for('dashboard'))

@app.route('/toggle_registration', methods=['POST'])
def toggle_registration():
    if session['role'] != 'admin': return redirect(url_for('dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT reg_open FROM settings WHERE id=1")
    row = cursor.fetchone()

    if row:
        new_status = not row['reg_open']
        cursor.execute("UPDATE settings SET reg_open=%s WHERE id=1", (new_status,))
        msg = "Registration is now OPEN." if new_status else "Registration is now LOCKED."
        cat = "success" if new_status else "warning"
    else:
        cursor.execute("INSERT INTO settings (id, reg_open) VALUES (1, 0)")
        msg = "Registration is now LOCKED."
        cat = "warning"

    conn.commit()
    cursor.close()
    conn.close()

    flash(msg, cat)
    return redirect(url_for('dashboard'))

@app.route('/add_notice', methods=['POST'])
def add_notice():
    if session['role'] == 'student': return redirect(url_for('dashboard'))
    msg = request.form.get('message')
    if msg:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO notices (message, posted_by) VALUES (%s, %s)", (msg, session['name']))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Notice posted.", "success")
    return redirect(url_for('dashboard'))

@app.route('/delete_notice/<int:notice_id>', methods=['POST'])
def delete_notice(notice_id):
    if session['role'] == 'student': return redirect(url_for('dashboard'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM notices WHERE id=%s", (notice_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Notice deleted.", "info")
    return redirect(url_for('dashboard'))

# =========================================================
# 6. DOWNLOADS AND REPORTS
# =========================================================

@app.route('/export_grades')
def export_grades():
    if session['role'] not in ['teacher', 'admin']:
        return redirect(url_for('dashboard'))

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT u.id, u.full_name, u.email, p.title, p.grade, p.status, p.submitted_at
            FROM users u
            LEFT JOIN projects p ON u.id = p.student_id
            WHERE u.role = 'student'
        """
        cursor.execute(query)
        data = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Student ID', 'Name', 'Email', 'Project Title', 'Grade', 'Status', 'Submitted At'])
        writer.writerows(data)

        output.seek(0)
        conn.close()

        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment;filename=grades_report.csv"}
        )
    except Exception as e:
        return f"Error creating CSV: {str(e)}"

@app.route('/download_project_zip/<int:project_id>')
def download_project_zip(project_id):
    if session['role'] not in ['teacher', 'admin']:
        return redirect(url_for('dashboard'))

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT file_path, student_id FROM projects WHERE id = %s", (project_id,))
        project = cursor.fetchone()
        conn.close()

        if not project or not project['file_path']:
            flash("File not found in database.", "danger")
            return redirect(url_for('dashboard'))

        filename = project['file_path']
        full_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        if not os.path.exists(full_path):
            return f"Error: File '{filename}' not found on server disk.", 404

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            zip_file.write(full_path, arcname=filename)

        zip_buffer.seek(0)

        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'project_{project_id}.zip'
        )
    except Exception as e:
        return f"Error zipping file: {str(e)}"

@app.route('/download_all_zip')
def download_all_zip():
    if session['role'] != 'admin' and session['role'] != 'teacher':
        flash("Access denied.", "danger")
        return redirect(url_for('dashboard'))

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT file_path, student_id FROM projects WHERE status != 'rejected'")
        projects = cursor.fetchall()
        conn.close()

        if not projects:
            flash("No projects found to download.", "info")
            return redirect(url_for('dashboard'))

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            for p in projects:
                filename = p['file_path']
                full_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                if os.path.exists(full_path):
                    arcname = f"student_{p['student_id']}_{filename}"
                    zf.write(full_path, arcname=arcname)

        zip_buffer.seek(0)
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name='all_projects.zip'
        )
    except Exception as e:
        return f"Error creating bulk ZIP: {str(e)}"

# --- FIXED BACKUP ROUTE ---
@app.route('/backup_db')
def backup_db():
    # 1. Security Check
    if session.get('role') != 'admin':
        flash("Access denied.", "danger")
        return redirect(url_for('dashboard'))

    try:
        # 2. File Setup
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        filename = f"backup_{timestamp}.sql"
        filepath = os.path.join(app.config['BACKUP_FOLDER'], filename)

        # 3. Credentials
        user = db_config['user']
        password = db_config['password']
        host = db_config['host']
        database = db_config['database']

        # 4. Construct Command
        # NOTE: If this fails with "mysqldump not found" on Windows,
        # ensure MYSQL_DUMP_PATH at top of file points to your mysqldump.exe
        cmd = f"\"{MYSQL_DUMP_PATH}\" -h {host} -u {user} -p{password} {database} > \"{filepath}\""

        # 5. Execute
        # shell=True required for redirection (>) to work
        process = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if process.returncode != 0:
            raise Exception(f"Backup failed. Error: {process.stderr}")

        # 6. Send File
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filename,
            mimetype='application/sql'
        )

    except Exception as e:
        flash(f"Error creating backup: {str(e)}", "danger")
        print(f"Backup Error: {e}") # Log to console
        return redirect(url_for('dashboard'))

@app.route('/download_certificate/<int:project_id>')
def download_certificate(project_id):
    flash("Certificate generation is currently under maintenance.", "info")
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
