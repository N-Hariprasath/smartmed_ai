from flask import (
    Flask, render_template, request,
    redirect, url_for, session, jsonify, flash
)
from flask_mysqldb import MySQL  # type: ignore
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import re
import secrets
from datetime import datetime, date, timedelta, time
from functools import wraps

app = Flask(__name__)
app.secret_key = 'mediguard_secret_key_2024_ultra_secure_x9k2'

# MySQL Configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'smartmed'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

# Upload Configuration
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

mysql = MySQL(app)


# ─────────────────────────────────────────────
# Helper Functions
# ─────────────────────────────────────────────

def allowed_file(filename):
    return (
        '.' in filename
        and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            if request.is_json or request.headers.get('X-Requested-With'):
                return jsonify({'success': False, 'message': 'Not authenticated'}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def get_cursor():
    return mysql.connection.cursor()


def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password(password):
    """Returns (is_valid, message)"""
    if len(password) < 8:
        return False, 'Password must be at least 8 characters'
    if not re.search(r'[A-Z]', password):
        return False, 'Password must contain at least one uppercase letter'
    if not re.search(r'[0-9]', password):
        return False, 'Password must contain at least one number'
    return True, 'ok'


def serialize_dates(obj):
    """Convert date/time objects for JSON serialization."""
    if hasattr(obj, 'isoformat'):
        return obj.isoformat()
    return str(obj)


def safe_serialize(rows):
    """Make a list of dicts JSON-safe."""
    result = []
    for row in rows:
        safe_row = {}
        for k, v in row.items():
            if hasattr(v, 'isoformat'):
                safe_row[k] = v.isoformat()
            elif isinstance(v, (bytes, bytearray)):
                safe_row[k] = v.decode('utf-8', errors='replace')
            elif isinstance(v, timedelta):
                total_seconds = int(v.total_seconds())
                hours = (total_seconds // 3600) % 24
                minutes = (total_seconds % 3600) // 60
                safe_row[k] = f"{hours:02d}:{minutes:02d}:00"
            else:
                safe_row[k] = v
        result.append(safe_row)
    return result


def process_rows(rows):
    """Convert MySQL TIME (timedelta) to datetime.time for template and comparison compatibility."""
    if not rows: return rows
    for row in rows:
        for k, v in row.items():
            if isinstance(v, timedelta):
                total_seconds = int(v.total_seconds())
                hours = (total_seconds // 3600) % 24
                minutes = (total_seconds % 3600) // 60
                row[k] = time(hours, minutes)
    return rows


# ─────────────────────────────────────────────
# Auth Routes
# ─────────────────────────────────────────────

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()

        if not email or not password:
            return jsonify({'success': False, 'message': 'Email and password are required'})
        if not validate_email(email):
            return jsonify({'success': False, 'message': 'Invalid email format'})

        try:
            cur = get_cursor()
            cur.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cur.fetchone()
            cur.close()
            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['user_name'] = user['name']
                session['dark_mode'] = user.get('dark_mode', False)
                session['has_pin'] = True if user.get('pin') else False
                return jsonify({
                    'success': True,
                    'redirect': url_for('dashboard')
                })
            return jsonify({'success': False, 'message': 'Invalid email or password'})
        except Exception as e:
            return jsonify({'success': False, 'message': 'Database error. Please try again.'})
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()
        age = request.form.get('age', 0)
        gender = request.form.get('gender', 'other')

        # Validate inputs
        if not name or len(name) < 2:
            return jsonify({'success': False, 'message': 'Full name must be at least 2 characters'})
        if not validate_email(email):
            return jsonify({'success': False, 'message': 'Invalid email address format'})
        pw_valid, pw_msg = validate_password(password)
        if not pw_valid:
            return jsonify({'success': False, 'message': pw_msg})

        try:
            cur = get_cursor()
            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                cur.close()
                return jsonify({
                    'success': False,
                    'message': 'An account with this email already exists'
                })
            hashed_pw = generate_password_hash(password)
            cur.execute(
                "INSERT INTO users (name, email, password, age, gender) VALUES (%s, %s, %s, %s, %s)",
                (name, email, hashed_pw, age, gender)
            )
            mysql.connection.commit()
            cur.close()
            return jsonify({'success': True, 'redirect': url_for('login')})
        except Exception as e:
            return jsonify({'success': False, 'message': 'Registration failed. Please try again.'})
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/forgot-password', methods=['POST'])
def forgot_password():
    """Simulated forgot password – generates a token and shows it in response."""
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    if not email or not validate_email(email):
        return jsonify({'success': False, 'message': 'Valid email required'})
    try:
        cur = get_cursor()
        cur.execute("SELECT id, name FROM users WHERE email = %s", (email,))
        user = cur.fetchone()
        if not user:
            # Don't reveal if email exists
            return jsonify({'success': True, 'message': 'If that email is registered, a reset link has been simulated.'})
        token = secrets.token_urlsafe(32)
        expires = datetime.now() + timedelta(hours=1)
        cur.execute(
            "UPDATE users SET reset_token=%s, reset_token_expires=%s WHERE id=%s",
            (token, expires, user['id'])
        )
        mysql.connection.commit()
        cur.close()
        # In a real app, send email here
        # Simulated: return token in response for demo
        return jsonify({
            'success': True,
            'message': f'Password reset simulated. Token: {token[:12]}… (demo mode – no real email sent)',
            'demo_token': token
        })
    except Exception as e:
        return jsonify({'success': False, 'message': 'Error processing request'})


@app.route('/reset-password', methods=['POST'])
def reset_password():
    data = request.get_json() or {}
    token = data.get('token', '').strip()
    new_password = data.get('password', '').strip()
    if not token or not new_password:
        return jsonify({'success': False, 'message': 'Token and new password required'})
    pw_valid, pw_msg = validate_password(new_password)
    if not pw_valid:
        return jsonify({'success': False, 'message': pw_msg})
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT id FROM users WHERE reset_token=%s AND reset_token_expires > NOW()",
            (token,)
        )
        user = cur.fetchone()
        if not user:
            cur.close()
            return jsonify({'success': False, 'message': 'Invalid or expired token'})
        hashed = generate_password_hash(new_password)
        cur.execute(
            "UPDATE users SET password=%s, reset_token=NULL, reset_token_expires=NULL WHERE id=%s",
            (hashed, user['id'])
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Password reset successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': 'Error resetting password'})


# ─────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    user_id = session['user_id']
    today = date.today()
    try:
        cur = get_cursor()
        # Today's reminders
        cur.execute(
            """
            SELECT r.*, m.name AS medicine_name, m.dosage, m.timing,
                   m.medicine_type, m.color_tag
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s AND r.scheduled_date = %s
            ORDER BY r.reminder_time
            """,
            (user_id, today)
        )
        todays_reminders = process_rows(cur.fetchall())

        # Adherence last 7 days
        week_ago = today - timedelta(days=7)
        cur.execute(
            """
            SELECT status, COUNT(*) as cnt
            FROM reminders
            WHERE user_id = %s AND scheduled_date >= %s
            GROUP BY status
            """,
            (user_id, week_ago)
        )
        stats_rows = cur.fetchall()
        stats = {r['status']: r['cnt'] for r in stats_rows}
        total = sum(stats.values())
        taken = stats.get('taken', 0)
        missed = stats.get('missed', 0)
        adherence = round((taken / total) * 100) if total > 0 else 0

        # Smart suggestions
        cur.execute(
            """
            SELECT m.timing, COUNT(*) as missed_count
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s
              AND r.status = 'missed'
              AND r.scheduled_date >= %s
            GROUP BY m.timing
            ORDER BY missed_count DESC
            LIMIT 3
            """,
            (user_id, week_ago)
        )
        suggestions_raw = cur.fetchall()

        # Medicine count
        cur.execute("SELECT COUNT(*) as cnt FROM medicines WHERE user_id = %s", (user_id,))
        med_count = cur.fetchone()['cnt']

        cur.close()

        suggestions = []
        for s in suggestions_raw:
            if s['missed_count'] >= 2:
                suggestions.append(
                    f"🧠 AI Insight: You frequently miss {s['timing']} doses "
                    f"({s['missed_count']} times recently). Consider shifting them earlier or leveraging family alerts."
                )

        # Low Stock check
        cur.execute("SELECT name, stock FROM medicines WHERE user_id = %s AND stock < 5 AND stock >= 0", (user_id,))
        low_stock_meds = cur.fetchall()
        for lm in low_stock_meds:
            suggestions.append(f"⚠️ Low Stock Alert: Only {lm['stock']} pills of '{lm['name']}' left. Auto-refill suggested.")

        next_reminder = None
        now_time = datetime.now().time()
        for r in todays_reminders:
            if r['status'] == 'pending' and r['reminder_time'] > now_time:
                next_reminder = r
                break

        return render_template(
            'dashboard.html',
            todays_reminders=todays_reminders,
            adherence=adherence,
            taken=taken,
            missed=missed,
            total=total,
            next_reminder=next_reminder,
            suggestions=suggestions,
            med_count=med_count,
            now=datetime.now()
        )
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'error')
        return render_template(
            'dashboard.html',
            todays_reminders=[], adherence=0, taken=0,
            missed=0, total=0, next_reminder=None,
            suggestions=[], med_count=0, now=datetime.now()
        )


# ─────────────────────────────────────────────
# Medicines
# ─────────────────────────────────────────────

@app.route('/medicines')
@login_required
def medicines():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT * FROM medicines WHERE user_id = %s ORDER BY created_at DESC",
            (user_id,)
        )
        meds = cur.fetchall()
        cur.execute("SELECT * FROM patients WHERE user_id = %s", (user_id,))
        patients = cur.fetchall()
        cur.close()
        return render_template('medicines.html', medicines=meds, patients=patients)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('medicines.html', medicines=[], patients=[])


@app.route('/medicines/add', methods=['POST'])
@login_required
def add_medicine():
    user_id = session['user_id']
    name = request.form.get('name', '').strip()
    dosage = request.form.get('dosage', '').strip()
    timing = request.form.get('timing', '').strip()
    frequency = request.form.get('frequency', '').strip()
    reminder_time = request.form.get('reminder_time', '').strip()
    medicine_type = request.form.get('medicine_type', 'tablet').strip()
    color_tag = request.form.get('color_tag', 'blue').strip()
    start_date = request.form.get('start_date', '').strip() or None
    end_date = request.form.get('end_date', '').strip() or None
    notes = request.form.get('notes', '').strip()
    patient_id = request.form.get('patient_id', '').strip() or None
    stock = request.form.get('stock', 0)

    if not name:
        return jsonify({'success': False, 'message': 'Medicine name is required'})
    if not dosage:
        return jsonify({'success': False, 'message': 'Dosage is required'})

    try:
        cur = get_cursor()
        # Check for duplicate
        cur.execute(
            "SELECT id FROM medicines WHERE user_id=%s AND LOWER(name)=LOWER(%s) AND dosage=%s",
            (user_id, name, dosage)
        )
        if cur.fetchone():
            cur.close()
            return jsonify({
                'success': False,
                'message': f'"{name}" ({dosage}) is already in your medicine list'
            })

        cur.execute(
            """
            INSERT INTO medicines
                (user_id, patient_id, name, dosage, timing, frequency, medicine_type, color_tag,
                 stock, start_date, end_date, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, patient_id, name, dosage, timing, frequency, medicine_type, color_tag,
             stock, start_date, end_date, notes)
        )
        med_id = cur.lastrowid
        mysql.connection.commit()

        if reminder_time:
            cur.execute(
                """
                INSERT INTO reminders
                    (medicine_id, user_id, reminder_time, scheduled_date)
                VALUES (%s, %s, %s, %s)
                """,
                (med_id, user_id, reminder_time, date.today())
            )
            mysql.connection.commit()

        cur.close()

        # Auto check interactions when medicine added
        return jsonify({
            'success': True,
            'message': f'"{name}" added successfully',
            'id': med_id
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/medicines/edit/<int:med_id>', methods=['POST'])
@login_required
def edit_medicine(med_id):
    user_id = session['user_id']
    name = request.form.get('name', '').strip()
    dosage = request.form.get('dosage', '').strip()
    timing = request.form.get('timing', '').strip()
    frequency = request.form.get('frequency', '').strip()
    medicine_type = request.form.get('medicine_type', 'tablet').strip()
    color_tag = request.form.get('color_tag', 'blue').strip()
    start_date = request.form.get('start_date', '').strip() or None
    end_date = request.form.get('end_date', '').strip() or None
    notes = request.form.get('notes', '').strip()
    patient_id = request.form.get('patient_id', '').strip() or None
    stock = request.form.get('stock', 0)

    if not name or not dosage:
        return jsonify({'success': False, 'message': 'Name and dosage are required'})

    try:
        cur = get_cursor()
        cur.execute(
            """
            UPDATE medicines
            SET name=%s, dosage=%s, timing=%s, frequency=%s,
                medicine_type=%s, color_tag=%s, start_date=%s, end_date=%s, notes=%s,
                patient_id=%s, stock=%s
            WHERE id=%s AND user_id=%s
            """,
            (name, dosage, timing, frequency, medicine_type, color_tag,
             start_date, end_date, notes, patient_id, stock, med_id, user_id)
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Medicine updated successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/medicines/delete/<int:med_id>', methods=['POST'])
@login_required
def delete_medicine(med_id):
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute(
            "DELETE FROM medicines WHERE id=%s AND user_id=%s",
            (med_id, user_id)
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Medicine deleted successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


# ─────────────────────────────────────────────
# Reminders
# ─────────────────────────────────────────────

@app.route('/reminders')
@login_required
def reminders():
    user_id = session['user_id']
    today = date.today()
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT r.*, m.name AS medicine_name, m.dosage, m.timing,
                   m.medicine_type, m.color_tag
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s AND r.scheduled_date = %s
            ORDER BY r.reminder_time
            """,
            (user_id, today)
        )
        today_reminders = process_rows(cur.fetchall())

        # Recent history (last 7 days)
        week_ago = today - timedelta(days=7)
        cur.execute(
            """
            SELECT rl.*, m.name AS medicine_name
            FROM reminder_logs rl
            LEFT JOIN medicines m ON rl.medicine_id = m.id
            WHERE rl.user_id = %s AND DATE(rl.action_at) >= %s
            ORDER BY rl.action_at DESC
            LIMIT 20
            """,
            (user_id, week_ago)
        )
        history = process_rows(cur.fetchall())
        cur.close()
        return render_template(
            'reminders.html',
            reminders=today_reminders,
            history=history,
            today=today
        )
    except Exception as e:
        flash(str(e), 'error')
        return render_template('reminders.html', reminders=[], history=[], today=today)


@app.route('/reminders/update/<int:rem_id>', methods=['POST'])
@login_required
def update_reminder(rem_id):
    status = request.form.get('status', 'pending')
    snooze_mins = int(request.form.get('snooze_mins', 10))
    user_id = session['user_id']
    try:
        cur = get_cursor()
        # Get reminder details for logging
        cur.execute(
            """
            SELECT r.*, m.name as medicine_name, m.dosage
            FROM reminders r JOIN medicines m ON r.medicine_id = m.id
            WHERE r.id = %s AND r.user_id = %s
            """,
            (rem_id, user_id)
        )
        reminder = process_rows(cur.fetchall())
        reminder = reminder[0] if reminder else None
        if not reminder:
            cur.close()
            return jsonify({'success': False, 'message': 'Reminder not found'})

        if status == 'snoozed':
            snooze_time = datetime.now() + timedelta(minutes=snooze_mins)
            cur.execute(
                "UPDATE reminders SET status=%s, snoozed_until=%s WHERE id=%s AND user_id=%s",
                (status, snooze_time, rem_id, user_id)
            )
        elif status == 'taken':
            cur.execute(
                "UPDATE reminders SET status=%s, taken_at=NOW() WHERE id=%s AND user_id=%s",
                (status, rem_id, user_id)
            )
        else:
            cur.execute(
                "UPDATE reminders SET status=%s WHERE id=%s AND user_id=%s",
                (status, rem_id, user_id)
            )
        mysql.connection.commit()

        # Log the action
        if status in ('taken', 'missed', 'snoozed'):
            cur.execute(
                """
                INSERT INTO reminder_logs
                    (reminder_id, user_id, medicine_id, medicine_name, action, scheduled_time)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (rem_id, user_id, reminder['medicine_id'],
                 reminder['medicine_name'], status, reminder['reminder_time'])
            )
            mysql.connection.commit()

            if status == 'taken':
                cur.execute(
                    "UPDATE medicines SET stock = stock - 1 WHERE id = %s AND stock > 0",
                    (reminder['medicine_id'],)
                )
                mysql.connection.commit()

        # Auto-send family alert on missed dose
        if status == 'missed':
            cur.execute(
                "SELECT id FROM family_contacts WHERE user_id = %s", (user_id,)
            )
            contacts = cur.fetchall()
            msg = f"⚠️ Missed dose: {reminder['medicine_name']} ({reminder.get('dosage', '')})"
            for c in contacts:
                cur.execute(
                    "INSERT INTO alerts_log (user_id, contact_id, alert_type, message, contacts_notified)"
                    " VALUES (%s, %s, 'missed_dose', %s, %s)",
                    (user_id, c['id'], msg, len(contacts))
                )
            mysql.connection.commit()
        else:
            contacts = []

        cur.close()
        return jsonify({'success': True, 'contacts_notified': len(contacts) if status == 'missed' else 0})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/reminders/auto-mark-missed', methods=['POST'])
@login_required
def auto_mark_missed():
    """Mark all pending reminders past their time today as missed."""
    user_id = session['user_id']
    try:
        cur = get_cursor()
        now_time = datetime.now().time()
        today = date.today()
        cur.execute(
            """
            SELECT r.id, r.medicine_id, r.reminder_time, m.name AS medicine_name
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s AND r.scheduled_date = %s
              AND r.status = 'pending' AND r.reminder_time < %s
            """,
            (user_id, today, now_time)
        )
        overdue = cur.fetchall()
        count = 0
        for r in overdue:
            cur.execute(
                "UPDATE reminders SET status='missed' WHERE id=%s AND user_id=%s",
                (r['id'], user_id)
            )
            cur.execute(
                """
                INSERT INTO reminder_logs
                    (reminder_id, user_id, medicine_id, medicine_name, action, scheduled_time)
                VALUES (%s, %s, %s, %s, 'missed', %s)
                """,
                (r['id'], user_id, r['medicine_id'], r['medicine_name'], r['reminder_time'])
            )
            count += 1
        if count > 0:
            mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'marked_missed': count})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/reminders/add', methods=['POST'])
@login_required
def add_reminder():
    """Standalone: add a reminder for an existing medicine."""
    user_id = session['user_id']
    medicine_id = request.form.get('medicine_id', '').strip()
    reminder_time = request.form.get('reminder_time', '').strip()
    scheduled_date = request.form.get('scheduled_date', date.today().isoformat()).strip()

    if not medicine_id or not reminder_time:
        return jsonify({'success': False, 'message': 'medicine_id and reminder_time are required'})
    try:
        cur = get_cursor()
        cur.execute("SELECT id FROM medicines WHERE id=%s AND user_id=%s", (medicine_id, user_id))
        if not cur.fetchone():
            cur.close()
            return jsonify({'success': False, 'message': 'Medicine not found'})
        cur.execute(
            """
            INSERT INTO reminders (medicine_id, user_id, reminder_time, scheduled_date)
            VALUES (%s, %s, %s, %s)
            """,
            (medicine_id, user_id, reminder_time, scheduled_date)
        )
        mysql.connection.commit()
        new_id = cur.lastrowid
        cur.close()
        return jsonify({'success': True, 'id': new_id})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})




@app.route('/medicine_time')
@login_required
def medicine_time():
    user_id = session['user_id']
    today = date.today()
    try:
        cur = get_cursor()
        now_time = datetime.now().time()
        # Find due/pending reminders
        cur.execute(
            """
            SELECT r.*, m.name AS medicine_name, m.dosage, m.timing,
                   m.medicine_type, m.color_tag
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s AND r.scheduled_date = %s
              AND r.status = 'pending'
            ORDER BY r.reminder_time
            """,
            (user_id, today)
        )
        due_reminders = process_rows(cur.fetchall())
        cur.close()
        return render_template('medicine_time.html', due_reminders=due_reminders)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('medicine_time.html', due_reminders=[])

# ─────────────────────────────────────────────
# Drug Interactions
# ─────────────────────────────────────────────

@app.route('/interactions')
@login_required
def interactions():
    return render_template('interactions.html')


@app.route('/interactions/check', methods=['POST'])
@login_required
def check_interaction():
    data = request.get_json()
    med1 = data.get('medicine1', '').strip()
    med2 = data.get('medicine2', '').strip()
    if not med1 or not med2:
        return jsonify({'error': 'Both medicine names are required'}), 400
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT * FROM interactions
            WHERE (medicine1 LIKE %s AND medicine2 LIKE %s)
               OR (medicine1 LIKE %s AND medicine2 LIKE %s)
            """,
            (f'%{med1}%', f'%{med2}%', f'%{med2}%', f'%{med1}%')
        )
        result = cur.fetchone()
        cur.close()
        if result:
            return jsonify({
                'found': True,
                'severity': result['severity'],
                'description': result['description'],
                'medicine1': result['medicine1'],
                'medicine2': result['medicine2']
            })
        return jsonify({
            'found': False,
            'severity': 'safe',
            'description': (
                f'No known interactions found between {med1} and {med2}. '
                'Always consult your doctor or pharmacist.'
            ),
            'medicine1': med1,
            'medicine2': med2
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/interactions/user-check', methods=['POST'])
@login_required
def check_user_medicines_interaction():
    """Check interactions among all medicines of the current user."""
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute("SELECT id, name FROM medicines WHERE user_id = %s", (user_id,))
        meds = cur.fetchall()
        med_names = [m['name'] for m in meds]

        alerts = []
        for i in range(len(med_names)):
            for j in range(i + 1, len(med_names)):
                cur.execute(
                    """
                    SELECT * FROM interactions
                    WHERE (medicine1 LIKE %s AND medicine2 LIKE %s)
                       OR (medicine1 LIKE %s AND medicine2 LIKE %s)
                    """,
                    (
                        f'%{med_names[i]}%', f'%{med_names[j]}%',
                        f'%{med_names[j]}%', f'%{med_names[i]}%'
                    )
                )
                row = cur.fetchone()
                if row:
                    alerts.append({
                        'medicine1': med_names[i],
                        'medicine2': med_names[j],
                        'severity': row['severity'],
                        'description': row['description']
                    })
        cur.close()
        return jsonify({'alerts': alerts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─────────────────────────────────────────────
# Prescriptions
# ─────────────────────────────────────────────

@app.route('/prescriptions')
@login_required
def prescriptions():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT * FROM prescriptions WHERE user_id = %s ORDER BY uploaded_at DESC",
            (user_id,)
        )
        prescriptions_list = cur.fetchall()
        cur.close()
        return render_template('prescriptions.html', prescriptions=prescriptions_list)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('prescriptions.html', prescriptions=[])


@app.route('/prescriptions/upload', methods=['POST'])
@login_required
def upload_prescription():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file selected'})
    file = request.files['file']
    notes = request.form.get('notes', '')
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'})
    if not file or not allowed_file(file.filename):
        return jsonify({'success': False, 'message': 'Invalid file type. Allowed: PNG, JPG, GIF, PDF'})

    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
    filename = timestamp + filename
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    try:
        cur = get_cursor()
        cur.execute(
            "INSERT INTO prescriptions (user_id, file_path, original_filename, notes) VALUES (%s, %s, %s, %s)",
            (session['user_id'], filename, file.filename, notes)
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({
            'success': True,
            'filename': filename,
            'original_filename': file.filename,
            'message': 'Prescription uploaded successfully!'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/prescriptions/delete/<int:pres_id>', methods=['POST'])
@login_required
def delete_prescription(pres_id):
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT file_path FROM prescriptions WHERE id=%s AND user_id=%s",
            (pres_id, session['user_id'])
        )
        row = cur.fetchone()
        if row:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], row['file_path'])
            if os.path.exists(filepath):
                os.remove(filepath)
        cur.execute(
            "DELETE FROM prescriptions WHERE id=%s AND user_id=%s",
            (pres_id, session['user_id'])
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


# ─────────────────────────────────────────────
# Family Contacts
# ─────────────────────────────────────────────

@app.route('/family')
@login_required
def family():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT * FROM family_contacts WHERE user_id = %s ORDER BY created_at DESC",
            (user_id,)
        )
        contacts = cur.fetchall()

        # Recent alert logs
        cur.execute(
            """
            SELECT al.*, fc.name AS contact_name
            FROM alerts_log al
            LEFT JOIN family_contacts fc ON al.contact_id = fc.id
            WHERE al.user_id = %s
            ORDER BY al.sent_at DESC LIMIT 10
            """,
            (user_id,)
        )
        alert_logs = cur.fetchall()
        cur.close()
        return render_template('family.html', contacts=contacts, alert_logs=alert_logs)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('family.html', contacts=[], alert_logs=[])


@app.route('/family/add', methods=['POST'])
@login_required
def add_family():
    data = request.get_json()
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'success': False, 'message': 'Contact name is required'})
    try:
        cur = get_cursor()
        cur.execute(
            """
            INSERT INTO family_contacts (user_id, name, phone, email, relationship)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                session['user_id'],
                name,
                data.get('phone', ''),
                data.get('email', ''),
                data.get('relationship', '')
            )
        )
        mysql.connection.commit()
        new_id = cur.lastrowid
        cur.close()
        return jsonify({'success': True, 'id': new_id})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/family/delete/<int:contact_id>', methods=['POST'])
@login_required
def delete_family(contact_id):
    try:
        cur = get_cursor()
        cur.execute(
            "DELETE FROM family_contacts WHERE id=%s AND user_id=%s",
            (contact_id, session['user_id'])
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/family/alert', methods=['POST'])
@login_required
def send_family_alert():
    data = request.get_json() or {}
    message = data.get('message', 'Dose missed alert')
    alert_type = data.get('type', 'manual')
    try:
        cur = get_cursor()
        cur.execute(
            "SELECT * FROM family_contacts WHERE user_id = %s",
            (session['user_id'],)
        )
        contacts = cur.fetchall()
        for c in contacts:
            cur.execute(
                """
                INSERT INTO alerts_log (user_id, contact_id, alert_type, message, contacts_notified)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (session['user_id'], c['id'], alert_type, message, len(contacts))
            )
            mysql.connection.commit()
        cur.close()
        return jsonify({
            'success': True,
            'contacts_notified': len(contacts),
            'message': f'Alert simulated to {len(contacts)} contact(s)'
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


# ─────────────────────────────────────────────
# Reports
# ─────────────────────────────────────────────

@app.route('/reports')
@login_required
def reports():
    return render_template('reports.html')


@app.route('/reports/weekly')
@login_required
def weekly_report():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        week_ago = date.today() - timedelta(days=6)
        cur.execute(
            """
            SELECT scheduled_date, status, COUNT(*) as count
            FROM reminders
            WHERE user_id = %s AND scheduled_date >= %s
            GROUP BY scheduled_date, status
            ORDER BY scheduled_date
            """,
            (user_id, week_ago)
        )
        rows = cur.fetchall()
        cur.close()

        days = {}
        for i in range(7):
            d = (date.today() - timedelta(days=6 - i)).isoformat()
            days[d] = {'taken': 0, 'missed': 0, 'pending': 0, 'snoozed': 0}
        for r in rows:
            dk = (
                r['scheduled_date'].isoformat()
                if hasattr(r['scheduled_date'], 'isoformat')
                else str(r['scheduled_date'])
            )
            if dk in days:
                days[dk][r['status']] = r['count']

        labels = list(days.keys())
        taken = [days[d]['taken'] for d in labels]
        missed = [days[d]['missed'] for d in labels]
        return jsonify({'labels': labels, 'taken': taken, 'missed': missed})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─────────────────────────────────────────────
# Settings
# ─────────────────────────────────────────────

@app.route('/settings')
@login_required
def settings():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cur.fetchone()
        cur.close()
        return render_template('settings.html', user=user)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('settings.html', user={})


@app.route('/settings/update', methods=['POST'])
@login_required
def update_settings():
    data = request.get_json()
    try:
        cur = get_cursor()
        pin = data.get('pin')
        # if pin is emtpy string, allow wiping it? we'll just set it
        cur.execute(
            """
            UPDATE users
            SET notifications_enabled=%s, dark_mode=%s, language=%s, pin=%s
            WHERE id=%s
            """,
            (
                data.get('notifications', True),
                data.get('dark_mode', False),
                data.get('language', 'en'),
                pin,
                session['user_id']
            )
        )
        mysql.connection.commit()
        cur.close()

        # Update session immediately
        session['dark_mode'] = data.get('dark_mode', False)
        if 'pin' in data:
            session['has_pin'] = True if data.get('pin') else False

        return jsonify({'success': True, 'message': 'Settings updated successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


@app.route('/settings/change-password', methods=['POST'])
@login_required
def change_password():
    data = request.get_json() or {}
    old_pw = data.get('old_password', '').strip()
    new_pw = data.get('new_password', '').strip()
    if not old_pw or not new_pw:
        return jsonify({'success': False, 'message': 'Both old and new passwords are required'})
    pw_valid, pw_msg = validate_password(new_pw)
    if not pw_valid:
        return jsonify({'success': False, 'message': pw_msg})
    try:
        cur = get_cursor()
        cur.execute("SELECT password FROM users WHERE id=%s", (session['user_id'],))
        user = cur.fetchone()
        if not user or not check_password_hash(user['password'], old_pw):
            cur.close()
            return jsonify({'success': False, 'message': 'Current password is incorrect'})
        cur.execute(
            "UPDATE users SET password=%s WHERE id=%s",
            (generate_password_hash(new_pw), session['user_id'])
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Password changed successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


# ─────────────────────────────────────────────
# API Endpoints
# ─────────────────────────────────────────────

@app.route('/api/medicines', methods=['GET'])
@login_required
def api_medicines():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute("SELECT * FROM medicines WHERE user_id = %s", (user_id,))
        meds = safe_serialize(cur.fetchall())
        cur.close()
        return jsonify({'status': 'ok', 'data': meds, 'count': len(meds)})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/reminders', methods=['GET'])
@login_required
def api_reminders():
    user_id = session['user_id']
    today = date.today()
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT r.*, m.name AS medicine_name, m.dosage
            FROM reminders r
            JOIN medicines m ON r.medicine_id = m.id
            WHERE r.user_id = %s AND r.scheduled_date = %s
            """,
            (user_id, today)
        )
        reminders_list = safe_serialize(cur.fetchall())
        cur.close()
        return jsonify({'status': 'ok', 'data': reminders_list, 'date': today.isoformat()})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/interactions', methods=['GET'])
def api_interactions():
    med1 = request.args.get('med1', '')
    med2 = request.args.get('med2', '')
    try:
        cur = get_cursor()
        if med1 and med2:
            cur.execute(
                """
                SELECT * FROM interactions
                WHERE (medicine1 LIKE %s AND medicine2 LIKE %s)
                   OR (medicine1 LIKE %s AND medicine2 LIKE %s)
                """,
                (f'%{med1}%', f'%{med2}%', f'%{med2}%', f'%{med1}%')
            )
        else:
            cur.execute("SELECT * FROM interactions ORDER BY severity DESC LIMIT 50")
        results = safe_serialize(cur.fetchall())
        cur.close()
        return jsonify({'status': 'ok', 'data': results})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    user_id = session['user_id']
    today = date.today()
    week_ago = today - timedelta(days=7)
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT status, COUNT(*) as cnt FROM reminders
            WHERE user_id=%s AND scheduled_date >= %s
            GROUP BY status
            """,
            (user_id, week_ago)
        )
        rows = cur.fetchall()
        cur.close()
        stats = {r['status']: r['cnt'] for r in rows}
        total = sum(stats.values())
        taken = stats.get('taken', 0)
        return jsonify({
            'status': 'ok',
            'adherence_pct': round((taken / total) * 100) if total else 0,
            'taken': taken,
            'missed': stats.get('missed', 0),
            'pending': stats.get('pending', 0),
            'total': total
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/reports', methods=['GET'])
@login_required
def api_reports():
    """Extended reports endpoint for frontend charts."""
    user_id = session['user_id']
    today = date.today()
    week_ago = today - timedelta(days=6)
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT scheduled_date, status, COUNT(*) as cnt
            FROM reminders
            WHERE user_id=%s AND scheduled_date >= %s
            GROUP BY scheduled_date, status
            ORDER BY scheduled_date
            """,
            (user_id, week_ago)
        )
        rows = cur.fetchall()

        # Monthly adherence
        month_ago = today - timedelta(days=29)
        cur.execute(
            """
            SELECT status, COUNT(*) as cnt FROM reminders
            WHERE user_id=%s AND scheduled_date >= %s
            GROUP BY status
            """,
            (user_id, month_ago)
        )
        monthly = {r['status']: r['cnt'] for r in cur.fetchall()}
        cur.close()

        days = {}
        for i in range(7):
            d = (today - timedelta(days=6 - i)).isoformat()
            days[d] = {'taken': 0, 'missed': 0}
        for r in rows:
            dk = r['scheduled_date'].isoformat() if hasattr(r['scheduled_date'], 'isoformat') else str(r['scheduled_date'])
            if dk in days and r['status'] in ('taken', 'missed'):
                days[dk][r['status']] = r['cnt']

        labels = list(days.keys())
        return jsonify({
            'status': 'ok',
            'weekly': {
                'labels': labels,
                'taken': [days[d]['taken'] for d in labels],
                'missed': [days[d]['missed'] for d in labels]
            },
            'monthly': monthly
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/alerts', methods=['GET'])
@login_required
def api_alerts():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute(
            """
            SELECT al.*, fc.name AS contact_name, fc.phone
            FROM alerts_log al
            LEFT JOIN family_contacts fc ON al.contact_id = fc.id
            WHERE al.user_id = %s
            ORDER BY al.sent_at DESC LIMIT 20
            """,
            (user_id,)
        )
        logs = safe_serialize(cur.fetchall())
        cur.close()
        return jsonify({'status': 'ok', 'data': logs, 'count': len(logs)})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ─────────────────────────────────────────────
# Uploaded Files
# ─────────────────────────────────────────────

@app.route('/uploads/<filename>')
@login_required
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ─────────────────────────────────────────────
# Patients
# ─────────────────────────────────────────────

@app.route('/patients')
@login_required
def patients():
    user_id = session['user_id']
    try:
        cur = get_cursor()
        cur.execute("SELECT * FROM patients WHERE user_id = %s ORDER BY created_at DESC", (user_id,))
        pats = cur.fetchall()
        cur.close()
        return render_template('patients.html', patients=pats)
    except Exception as e:
        flash(str(e), 'error')
        return render_template('patients.html', patients=[])

@app.route('/patients/add', methods=['POST'])
@login_required
def add_patient():
    user_id = session['user_id']
    name = request.form.get('name', '').strip()
    age = request.form.get('age', '').strip()
    relation = request.form.get('relation', '').strip()
    if not name:
        return jsonify({'success': False, 'message': 'Name is required'})
    try:
        cur = get_cursor()
        cur.execute(
            "INSERT INTO patients (user_id, name, age, relation) VALUES (%s, %s, %s, %s)",
            (user_id, name, age, relation)
        )
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Patient added successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/patients/delete/<int:pat_id>', methods=['POST'])
@login_required
def delete_patient(pat_id):
    try:
        cur = get_cursor()
        cur.execute("DELETE FROM patients WHERE id=%s AND user_id=%s", (pat_id, session['user_id']))
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True, 'message': 'Patient deleted'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/verify-pin', methods=['POST'])
@login_required
def verify_pin():
    data = request.get_json()
    pin = data.get('pin', '')
    try:
        cur = get_cursor()
        cur.execute("SELECT pin FROM users WHERE id=%s", (session['user_id'],))
        user = cur.fetchone()
        cur.close()
        if user and user['pin'] == pin:
            return jsonify({'success': True})
        return jsonify({'success': False, 'message': 'Invalid PIN'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})


if __name__ == '__main__':
    app.run(debug=True, port=5000)
