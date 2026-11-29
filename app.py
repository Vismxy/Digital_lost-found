import os
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, session, flash
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from difflib import SequenceMatcher
from datetime import datetime
from flask_mail import Mail, Message
import random

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-me')

app.config['MAIL_SERVER']='smtp.gmail.com'
app.config['MAIL_PORT']=587
app.config['MAIL_USE_TLS']=True
app.config['MAIL_USERNAME']=os.environ.get('MAIL_USERNAME')
app.config['MAIL_PASSWORD']=os.environ.get('MAIL_PASSWORD')

mail = Mail(app)

# ---------------- MYSQL CONFIG ----------------
app.config['MYSQL_HOST'] = os.environ.get('MYSQL_HOST', 'localhost')
app.config['MYSQL_USER'] = os.environ.get('MYSQL_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.environ.get('MYSQL_PASSWORD', '')
app.config['MYSQL_DB'] = os.environ.get('MYSQL_DB', 'lost_found_db')

mysql = MySQL(app)

# ---------------- UPLOAD CONFIG ----------------
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- HELPER (AI LOGIC) ----------------
def text_similarity(a, b):
    if not a or not b:
        return 0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

# ---------------- HOME ----------------
@app.route('/')
def home():
    return redirect('/login')

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute("SELECT id, password, role FROM users WHERE email=%s", (email,))
        user = cur.fetchone()

        if user and check_password_hash(user[1], password):

            session.clear()

            role = user[2].strip().lower()   # 🔥 FIX

            session['user_id'] = user[0]
            session['role'] = role

            print("ROLE FROM DB =", user[2])
            print("ROLE AFTER CLEAN =", role)

            if role == 'admin':
                return redirect('/admin/lost')
            else:
                return redirect('/dashboard')

        else:
            error = "Invalid email or password"

    return render_template('login.html', error=error)



# ---------------- SIGNUP ----------------
@app.route('/signup', methods=['GET','POST'])
def signup():

    if request.method=="POST":

        # check if email already exists
        cur=mysql.connection.cursor()

        cur.execute(
            "SELECT id FROM users WHERE email=%s",
            (request.form['email'],)
        )

        if cur.fetchone():
            return render_template(
                'signup.html',
                error="Email already registered"
            )


        otp=str(random.randint(100000,999999))

        session['signup_name']=request.form['name']
        session['signup_email']=request.form['email']
        session['signup_password']=generate_password_hash(
            request.form['password']
        )
        session['signup_role']=request.form['role'].strip().lower()

        session['signup_otp']=otp


        msg=Message(
            "Email Verification OTP",
            sender=app.config['MAIL_USERNAME'],
            recipients=[request.form['email']]
        )

        msg.html=f"""
        <h2>SRM Digital Lost & Found</h2>

        <p>Hello {session['signup_name']},</p>

        <p>Your verification OTP is:</p>

        <h1 style="
        letter-spacing:6px;
        color:#4361ee;">
        {otp}
        </h1>

        <p>This OTP is valid for 5 minutes.</p>

        <hr>

        <p>Do not share this code with anyone.</p>

        <p>Team Digital Lost & Found</p>
        """

        mail.send(msg)

        return redirect('/verify-signup-otp')

    return render_template('signup.html')



@app.route('/verify-signup-otp',methods=['GET','POST'])
def verify_signup_otp():

    if request.method=="POST":

        if request.form['otp']==session['signup_otp']:

            cur=mysql.connection.cursor()

            # backup duplicate check
            cur.execute(
                "SELECT id FROM users WHERE email=%s",
                (session['signup_email'],)
            )

            if cur.fetchone():
                return "Account already exists"


            cur.execute("""
            INSERT INTO users(name,email,password,role)
            VALUES(%s,%s,%s,%s)
            """,(
                session['signup_name'],
                session['signup_email'],
                session['signup_password'],
                session['signup_role']
            ))

            mysql.connection.commit()

            # optional cleanup
            session.pop('signup_otp',None)

            return redirect('/login')


        return "Wrong OTP"

    return render_template('verify_otp.html')

# ---------------- DASHBOARD (USER ONLY) ----------------
@app.route('/dashboard')
def dashboard():
    if 'role' not in session:
        return redirect('/login')

    if session['role'] == 'admin':
        return redirect('/admin/lost')

    return render_template('dashboard.html', role=session['role'])


# ---------------- REPORT LOST ----------------
@app.route('/report-lost', methods=['GET', 'POST'])
def report_lost():
    if 'user_id' not in session:
        return redirect('/login')

    if session['role'] == 'admin':
        return redirect('/admin/lost')

    if request.method == 'POST':
        image = None
        img = request.files.get('image')
        if img and img.filename:
            image = secure_filename(img.filename)
            img.save(os.path.join(UPLOAD_FOLDER, image))

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO lost_items
            (user_id,item_name,category,description,location,lost_date,image)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            session['user_id'],
            request.form['item_name'],
            request.form['category'],
            request.form['description'],
            request.form['location'],
            request.form['lost_date'],
            image
        ))
        mysql.connection.commit()
        flash('Lost item reported successfully!', 'success')
        return redirect('/report-lost')

    return render_template('report_lost.html')

# ---------------- REPORT FOUND ----------------
@app.route('/report-found', methods=['GET', 'POST'])
def report_found():
    if 'user_id' not in session:
        return redirect('/login')

    if session['role'] == 'admin':
        return redirect('/admin/lost')

    if request.method == 'POST':
        image = None
        img = request.files.get('image')
        if img and img.filename:
            image = secure_filename(img.filename)
            img.save(os.path.join(UPLOAD_FOLDER, image))

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO found_items
            (user_id,item_name,category,description,location,found_date,image)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            session['user_id'],
            request.form['item_name'],
            request.form['category'],
            request.form['description'],
            request.form['location'],
            request.form['found_date'],
            image
        ))
        mysql.connection.commit()
        return redirect('/dashboard')

    return render_template('report_found.html')

# ---------------- MY REPORTS ----------------
@app.route('/my-reports')
def my_reports():
    if 'user_id' not in session:
        return redirect('/login')

    if session['role'] == 'admin':
        return redirect('/admin/lost')

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT item_name, category, location, lost_date,
               status, image, rejection_reason
        FROM lost_items
        WHERE user_id=%s
        ORDER BY created_at DESC
    """, (session['user_id'],))

    return render_template('my_reports.html', reports=cur.fetchall())

# ================= ADMIN SECTION =================

@app.route('/admin')
def admin_root():
    if session.get('role') != 'admin':
        return redirect('/login')
    return redirect('/admin/lost')

@app.route('/admin/lost')
def admin_lost():
    if session.get('role') != 'admin':
        return redirect('/login')

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT l.id,u.name,u.email,l.item_name,l.category,
               l.location,l.lost_date,l.status,l.image
        FROM lost_items l
        JOIN users u ON l.user_id=u.id
        ORDER BY l.created_at DESC
    """)
    return render_template('admin_lost.html', items=cur.fetchall())

@app.route('/admin/found')
def admin_found():
    if session.get('role') != 'admin':
        return redirect('/login')

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT f.id,u.name,u.email,f.item_name,f.category,
               f.location,f.found_date,f.status,f.image
        FROM found_items f
        JOIN users u ON f.user_id=u.id
        ORDER BY f.created_at DESC
    """)
    return render_template('admin_found.html', items=cur.fetchall())

@app.route('/admin/match')
def admin_match():
    if session.get('role') != 'admin':
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT 
            l.id, f.id,
            l.item_name, f.item_name,
            l.description, f.description,
            l.category, l.location,
            l.image, f.image,
            l.lost_date, f.found_date
        FROM lost_items l, found_items f
        WHERE l.status='reported'
        AND f.status='reported'
    """)

    rows = cur.fetchall()
    matches = []

    for r in rows:

        name_score = text_similarity(r[2], r[3]) * 40
        desc_score = text_similarity(r[4], r[5]) * 30

        date_score = 0
        if r[10] and r[11]:
            try:
                d1 = datetime.strptime(str(r[10]), "%Y-%m-%d")
                d2 = datetime.strptime(str(r[11]), "%Y-%m-%d")
                diff = abs((d1 - d2).days)

                if diff <= 1: date_score = 20
                elif diff <= 3: date_score = 15
                elif diff <= 7: date_score = 10
            except:
                pass

        total = name_score + desc_score + date_score

        print(r[2], "vs", r[3], "=", total)  # debug

        if total >= 35:
            matches.append((
                r[0], r[1], r[2], r[3],
                r[6], r[7], r[8], r[9],
                round(total, 1)
            ))

    return render_template("admin_match.html", matches=matches)

@app.route('/admin/confirm-match', methods=['POST'])
def confirm_match():
    if session.get('role') != 'admin':
        return redirect('/login')

    lost_id = request.form['lost_id']
    found_id = request.form['found_id']

    cur = mysql.connection.cursor()

    # Update lost item
    cur.execute("""
        UPDATE lost_items
        SET status='matched'
        WHERE id=%s
    """, (lost_id,))

    # Update found item
    cur.execute("""
        UPDATE found_items
        SET status='matched'
        WHERE id=%s
    """, (found_id,))

    mysql.connection.commit()

    return redirect('/admin/lost')


@app.route('/admin/analytics')
def admin_analytics():
    if session.get('role') != 'admin':
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("SELECT COUNT(*) FROM lost_items")
    total_lost = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM found_items")
    total_found = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM lost_items WHERE status='matched'")
    matched = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM lost_items WHERE status='rejected'")
    rejected = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM lost_items WHERE status='reported'")
    pending = cur.fetchone()[0]

    return render_template(
        'admin_analytics.html',
        total_lost=total_lost,
        total_found=total_found,
        matched=matched,
        rejected=rejected,
        pending=pending
    )

# ------------------------UPDATE STATUS --------------------#
@app.route('/update-status', methods=['POST'])
def update_status():
    if session.get('role') != 'admin':
        return redirect('/login')

    item_id = request.form['item_id']
    status = request.form['status']
    reason = request.form.get('reason')

    cur = mysql.connection.cursor()

    # 🔥 DELETE (NEW)
    if status == 'delete':
        cur.execute("DELETE FROM lost_items WHERE id=%s", (item_id,))
        mysql.connection.commit()
        return redirect('/admin/lost')

    # 🔥 DUPLICATE / FAKE (NEW → treated as rejected)
    elif status in ['duplicate', 'fake']:
        reason_text = "Marked as " + status

        cur.execute("""
            UPDATE lost_items
            SET status='rejected', rejection_reason=%s
            WHERE id=%s
        """, (reason_text, item_id))

        status = 'rejected'
        reason = reason_text

    # EXISTING REJECT
    elif status == 'rejected':
        cur.execute("""
            UPDATE lost_items
            SET status=%s, rejection_reason=%s
            WHERE id=%s
        """, (status, reason, item_id))

    # OTHER STATUS
    else:
        cur.execute("""
            UPDATE lost_items
            SET status=%s, rejection_reason=NULL
            WHERE id=%s
        """, (status, item_id))

    # 🔔 NOTIFICATIONS (unchanged but now works for duplicate/fake too)
    cur.execute("""
        INSERT INTO notifications (user_id, item_name, status, reason)
        SELECT user_id, item_name, %s, %s
        FROM lost_items
        WHERE id=%s
    """, (status, reason, item_id))

    mysql.connection.commit()
    return redirect('/admin/lost')

#---------SEARCH---------------------------#

@app.route('/search-items', methods=['GET','POST'])
def search_items():

    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()
    mysql.connection.commit()  # ← FIX: forces fresh DB snapshot
    results = []

    # check whether user is approved to claim
    cur.execute("""
    SELECT id
    FROM lost_items
    WHERE user_id=%s
    AND status='matched'
    """, (session['user_id'],))

    approved_user = cur.fetchone() is not None

    # DEFAULT LOAD
    if request.method == 'GET':

        cur.execute("""
        SELECT id, item_name, category, location, found_date, image
        FROM found_items
        ORDER BY created_at DESC
        """)

        results = cur.fetchall()

    # SEARCH
    elif request.method == 'POST':

        keyword = request.form['keyword'].strip()

        cur.execute("""
        SELECT id, item_name, category, location, found_date, image
        FROM found_items
        WHERE (
            item_name LIKE %s
            OR category LIKE %s
            OR location LIKE %s
        )
        """, (
            '%' + keyword + '%',
            '%' + keyword + '%',
            '%' + keyword + '%'
        ))

        results = cur.fetchall()

    return render_template(
        'search_items.html',
        results=results,
        approved_user=approved_user
    )

#-----NOTIFICATIONS------#

@app.route('/notifications')
def notifications():
    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT item_name, status, reason
        FROM notifications
        WHERE user_id=%s
        ORDER BY created_at DESC
    """, (session['user_id'],))

    return render_template('notifications.html', notifications=cur.fetchall())

#----CLAIM ITEM-----#
@app.route('/claim-item', methods=['POST'])
def claim_item():

    if 'user_id' not in session:
        return redirect('/login')

    user_id=session['user_id']
    found_id=request.form['found_id']

    cur=mysql.connection.cursor()


    # user must be approved to claim
    cur.execute("""
    SELECT id
    FROM lost_items
    WHERE user_id=%s
    AND status='matched'
    """,(user_id,))

    if not cur.fetchone():
        flash(
        "⚠ Your lost item must be approved/matched before claiming.",
        "warning"
        )
        return redirect('/search-items')


    # prevent multiple claims
    cur.execute("""
    SELECT *
    FROM claims
    WHERE found_item_id=%s
    AND status='pending'
    """,(found_id,))

    if cur.fetchone():
        flash(
        "⚠ This item is already claimed by someone else.",
        "warning"
        )
        return redirect('/search-items')


    # get user's lost item
    cur.execute("""
    SELECT id
    FROM lost_items
    WHERE user_id=%s
    AND status='matched'
    ORDER BY created_at DESC
    LIMIT 1
    """,(user_id,))

    lost=cur.fetchone()

    if not lost:
        flash(
        "⚠ You must have an approved lost report first.",
        "warning"
        )
        return redirect('/search-items')


    lost_id=lost[0]


    # insert claim
    cur.execute("""
    INSERT INTO claims
    (user_id,lost_item_id,found_item_id)
    VALUES(%s,%s,%s)
    """,(user_id,lost_id,found_id))

    mysql.connection.commit()


    flash(
    "✅ Claim sent! Visit Lost & Found Office with ID proof.",
    "success"
    )

    return redirect('/search-items')
@app.route('/admin/approve-claim', methods=['POST'])
def approve_claim():
    if session.get('role') != 'admin':
        return redirect('/login')

    claim_id = request.form['claim_id']

    cur = mysql.connection.cursor()

    # approve claim
    cur.execute("""
        UPDATE claims SET status='approved'
        WHERE id=%s
    """, (claim_id,))

    # update lost item
    cur.execute("""
        UPDATE lost_items
        SET status='recovered'
        WHERE id = (
            SELECT lost_item_id FROM claims WHERE id=%s
        )
    """, (claim_id,))

    # update found item
    cur.execute("""
        UPDATE found_items
        SET status='recovered'
        WHERE id = (
            SELECT found_item_id FROM claims WHERE id=%s
        )
    """, (claim_id,))

    mysql.connection.commit()

    return redirect('/admin/claims')

@app.route('/admin/claims')
def admin_claims():
    if session.get('role') != 'admin':
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT c.id, u.name, l.item_name, f.item_name, c.status
        FROM claims c
        JOIN users u ON c.user_id = u.id
        JOIN lost_items l ON c.lost_item_id = l.id
        JOIN found_items f ON c.found_item_id = f.id
        ORDER BY c.created_at DESC
    """)

    return render_template('admin_claims.html', claims=cur.fetchall())

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
