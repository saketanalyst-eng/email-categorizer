from flask import Flask, render_template_string, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import imaplib
import email
from email.header import decode_header
import threading
import time
import json
# Add this import at the top of app_realtime_email.py
from advance_classifier import AdvancedEmailClassifier

# Initialize the advanced classifier (after app creation)
advanced_classifier = AdvancedEmailClassifier()

# Train or load existing model
if not advanced_classifier.is_trained:
    print("🔄 Training advanced classifier...")
    advanced_classifier.train()

app = Flask(__name__)
app.secret_key = 'secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///realtime_email.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Store active email monitors
email_monitors = {}

# ============ DATABASE MODELS ============
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(200))
    imap_email = db.Column(db.String(120))
    imap_password = db.Column(db.String(200))
    imap_server = db.Column(db.String(100))
    monitoring = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, pwd):
        self.password_hash = generate_password_hash(pwd)
    
    def check_password(self, pwd):
        return check_password_hash(self.password_hash, pwd)

class Email(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    message_id = db.Column(db.String(200), unique=True)
    sender = db.Column(db.String(200))
    subject = db.Column(db.String(500))
    body = db.Column(db.Text)
    category = db.Column(db.String(50))
    confidence = db.Column(db.Integer)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ============ EMAIL FETCHING FUNCTIONS ============
def fetch_emails_from_imap(email_address, password, imap_server):
    """Fetch recent emails from IMAP server"""
    try:
        # Connect to server
        mail = imaplib.IMAP4_SSL(imap_server, 993, timeout=30)
        mail.login(email_address, password)
        mail.select('INBOX')
        
        # Search for recent emails (last 7 days)
        date_since = (datetime.now() - timedelta(days=7)).strftime("%d-%b-%Y")
        status, messages = mail.search(None, f'(SINCE "{date_since}")')
        
        if status != 'OK':
            return {'success': False, 'emails': [], 'message': 'Failed to search emails'}
        
        email_ids = messages[0].split()
        
        if not email_ids:
            return {'success': True, 'emails': [], 'message': 'No recent emails found'}
        
        # Get last 20 emails
        emails = []
        for email_id in email_ids[-20:]:
            status, msg_data = mail.fetch(email_id, '(RFC822)')
            if status != 'OK':
                continue
            
            msg = email.message_from_bytes(msg_data[0][1])
            
            # Decode subject
            subject = decode_header(msg.get('Subject', 'No Subject'))[0][0]
            if isinstance(subject, bytes):
                subject = subject.decode('utf-8', errors='ignore')
            
            # Get sender
            sender = decode_header(msg.get('From', 'Unknown'))[0][0]
            if isinstance(sender, bytes):
                sender = sender.decode('utf-8', errors='ignore')
            
            # Get body
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                        break
            else:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
            
            emails.append({
                'message_id': email_id.decode(),
                'sender': sender,
                'subject': subject,
                'body': body[:2000]
            })
        
        mail.close()
        mail.logout()
        
        return {'success': True, 'emails': emails, 'message': f'Fetched {len(emails)} emails'}
        
    except Exception as e:
        return {'success': False, 'emails': [], 'message': f'Error: {str(e)}'}

def classify_email(subject, body):
    """Smart email classification using ML"""
    text = f"{subject} {body}"
    
    # Use advanced ML classifier if available
    if advanced_classifier.is_trained:
        category, confidence = advanced_classifier.predict(text)
        return category, int(confidence * 100)
    else:
        # Fallback to keyword-based
        text_lower = text.lower()
        if any(w in text_lower for w in ['project', 'meeting', 'deadline', 'report', 'client']):
            return 'Work', 85
        if any(w in text_lower for w in ['birthday', 'dinner', 'weekend', 'family', 'friend']):
            return 'Personal', 90
        if any(w in text_lower for w in ['sale', 'offer', 'discount', 'deal', 'coupon']):
            return 'Promotion', 80
        if any(w in text_lower for w in ['won', 'prize', 'lottery', 'winner', 'million']):
            return 'Spam', 95
        return 'Personal', 60

def get_category_color(category):
    colors = {'Work': '#2196F3', 'Personal': '#4CAF50', 'Promotion': '#FF9800', 'Spam': '#f44336', 'Social': '#9C27B0'}
    return colors.get(category, '#667eea')

# ============ REAL-TIME MONITORING ============
class EmailMonitor:
    def __init__(self, user_id, email_address, password, imap_server, callback):
        self.user_id = user_id
        self.email_address = email_address
        self.password = password
        self.imap_server = imap_server
        self.callback = callback
        self.running = False
        self.thread = None
        self.seen_messages = set()
    
    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._monitor)
        self.thread.daemon = True
        self.thread.start()
    
    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
    
    def _monitor(self):
        while self.running:
            try:
                # Fetch new emails
                result = fetch_emails_from_imap(self.email_address, self.password, self.imap_server)
                
                if result['success'] and result['emails']:
                    for email_data in result['emails']:
                        if email_data['message_id'] not in self.seen_messages:
                            self.seen_messages.add(email_data['message_id'])
                            self.callback(email_data)
                
                time.sleep(60)  # Check every minute
                
            except Exception as e:
                print(f"Monitor error for user {self.user_id}: {e}")
                time.sleep(60)

# ============ TEMPLATES ============
DASHBOARD_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Dashboard - {{ current_user.username }}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;}
        body{background:#0f0f0f;font-family:'Segoe UI',sans-serif;}
        .top-bar{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:15px 30px;display:flex;justify-content:space-between;align-items:center;}
        .nav-brand{font-size:24px;font-weight:bold;color:white;}
        .nav-links a{color:white;text-decoration:none;padding:8px 15px;background:rgba(255,255,255,0.2);border-radius:5px;margin-left:10px;}
        .container{max-width:1400px;margin:30px auto;padding:0 20px;}
        .stats-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:20px;margin-bottom:30px;}
        .stat-card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:20px;border-radius:15px;text-align:center;}
        .stat-number{font-size:36px;font-weight:bold;}
        .dashboard-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:30px;margin-bottom:30px;}
        .card{background:#16213e;border-radius:15px;padding:25px;}
        .card-title{color:#667eea;font-size:20px;margin-bottom:20px;border-bottom:2px solid #667eea;padding-bottom:10px;}
        .full-width{grid-column:span 2;}
        input,textarea,select{width:100%;padding:12px;margin:10px 0;background:#0f3460;border:1px solid #667eea;color:white;border-radius:8px;}
        button{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:12px 30px;border:none;border-radius:8px;cursor:pointer;font-weight:bold;}
        .status-badge{display:inline-block;padding:5px 15px;border-radius:20px;font-size:12px;margin-left:10px;}
        .online{background:#4CAF50;}
        .offline{background:#f44336;}
        .result{margin-top:20px;padding:15px;border-radius:8px;text-align:center;font-weight:bold;}
        .Work{background:#2196F3;color:white;}
        .Personal{background:#4CAF50;color:white;}
        .Promotion{background:#FF9800;color:white;}
        .Spam{background:#f44336;color:white;}
        table{width:100%;border-collapse:collapse;}
        th,td{padding:12px;text-align:left;border-bottom:1px solid #333;color:#ccc;}
        th{color:#667eea;}
        .category-badge{display:inline-block;padding:4px 12px;border-radius:20px;font-size:11px;}
        canvas{max-height:300px;}
        .new-email{animation:highlight 1s;}
        @keyframes highlight{from{background:#667eea;}to{background:transparent;}}
    </style>
</head>
<body>
    <div class="top-bar">
        <div class="nav-brand">📧 Email Categorizer Pro</div>
        <div class="nav-links">
            <span style="color:white;">👤 {{ current_user.username }}</span>
            <a href="{{ url_for('dashboard') }}">Dashboard</a>
            <a href="{{ url_for('email_settings') }}">📧 Email Setup</a>
            <a href="{{ url_for('logout') }}">Logout</a>
        </div>
    </div>
    
    <div class="container">
        <!-- Email Status -->
        <div class="card">
            <div class="card-title">📡 Real-time Email Status</div>
            {% if current_user.imap_email %}
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <strong>Connected to:</strong> {{ current_user.imap_email }}<br>
                        <strong>Server:</strong> {{ current_user.imap_server }}
                    </div>
                    <div>
                        <span class="status-badge {% if current_user.monitoring %}online{% else %}offline{% endif %}">
                            {% if current_user.monitoring %}● Live Monitoring ON{% else %}● Monitoring OFF{% endif %}
                        </span>
                        <a href="{{ url_for('toggle_monitoring') }}" class="nav-link" style="background:#FF9800;">
                            {% if current_user.monitoring %}Stop Monitoring{% else %}Start Monitoring{% endif %}
                        </a>
                    </div>
                </div>
            {% else %}
                <p style="color:#888;">No email configured. <a href="{{ url_for('email_settings') }}" style="color:#667eea;">Click here to set up email integration</a></p>
            {% endif %}
        </div>
        
        <!-- Statistics -->
        <div class="stats-grid">
            <div class="stat-card"><div class="stat-number">{{ stats.total }}</div><div>Total Emails</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.work }}</div><div>Work</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.personal }}</div><div>Personal</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.promotion }}</div><div>Promotion</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.spam }}</div><div>Spam</div></div>
        </div>
        
        <!-- Charts -->
        <div class="dashboard-grid">
            <div class="card">
                <div class="card-title">📊 Category Distribution</div>
                <canvas id="categoryChart"></canvas>
            </div>
            <div class="card">
                <div class="card-title">📈 Weekly Trend</div>
                <canvas id="trendChart"></canvas>
            </div>
        </div>
        
        <!-- Manual Classification -->
        <div class="dashboard-grid">
            <div class="card">
                <div class="card-title">📝 Manual Classification</div>
                <form method="POST">
                    <input type="text" name="subject" placeholder="Email Subject" required>
                    <textarea name="body" placeholder="Email Body" rows="5" required></textarea>
                    <button type="submit">Classify Email</button>
                </form>
                {% if result %}
                <div class="result {{ result.category }}">
                    <strong>Category:</strong> {{ result.category }}<br>
                    <strong>Confidence:</strong> {{ result.confidence }}%
                </div>
                {% endif %}
            </div>
            
            <div class="card">
                <div class="card-title">🚀 Quick Actions</div>
                <div style="display:flex; gap:10px; flex-wrap:wrap;">
                    <a href="{{ url_for('fetch_now') }}" class="nav-link" style="background:#4CAF50;">📥 Fetch New Emails Now</a>
                    <a href="{{ url_for('clear_emails') }}" class="nav-link" style="background:#f44336;" onclick="return confirm('Delete all emails?')">🗑️ Clear History</a>
                </div>
                <div style="margin-top:20px; padding:15px; background:#0f3460; border-radius:8px;">
                    <div class="card-title" style="font-size:14px;">💡 Tips for Email Setup</div>
                    <div style="font-size:12px; color:#888;">
                        <strong>Gmail:</strong> Enable IMAP, use App Password<br>
                        <strong>Outlook:</strong> Use regular password<br>
                        <strong>Yahoo:</strong> Enable "Allow apps that use less secure sign-in"
                    </div>
                </div>
            </div>
        </div>
        
        <!-- Email History -->
        <div class="card full-width">
            <div class="card-title">📋 Email History (Last 50)</div>
            <div style="max-height:400px; overflow-y:auto;">
                {% if emails %}
                <table>
                    <thead><tr><th>Subject</th><th>Category</th><th>Sender</th><th>Confidence</th><th>Date</th></tr></thead>
                    <tbody>
                        {% for email in emails %}
                        <tr>
                            <td>{{ email.subject[:50] }}{% if email.subject|length > 50 %}...{% endif %}</td>
                            <td><span class="category-badge" style="background: {{ get_color(email.category) }}">{{ email.category }}</span></td>
                            <td>{{ email.sender[:30] }}</td>
                            <td>{{ email.confidence }}%</td>
                            <td>{{ email.created_at.strftime('%Y-%m-%d %H:%M') }}</td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p style="color:#888; text-align:center;">No emails yet. Fetch from email or classify manually!</p>
                {% endif %}
            </div>
        </div>
    </div>
    
    <script>
        new Chart(document.getElementById('categoryChart'), {
            type: 'doughnut',
            data: { labels: ['Work','Personal','Promotion','Spam'], datasets: [{ data: [{{ stats.work }},{{ stats.personal }},{{ stats.promotion }},{{ stats.spam }}], backgroundColor: ['#2196F3','#4CAF50','#FF9800','#f44336'], borderWidth: 0 }] },
            options: { responsive: true, plugins: { legend: { position: 'bottom', labels: { color: 'white' } } } }
        });
        new Chart(document.getElementById('trendChart'), {
            type: 'line',
            data: { labels: {{ trend_labels|safe }}, datasets: [{ label: 'Emails', data: {{ trend_data|safe }}, borderColor: '#667eea', backgroundColor: 'rgba(102,126,234,0.1)', tension: 0.4, fill: true }] },
            options: { responsive: true, plugins: { legend: { labels: { color: 'white' } } }, scales: { y: { ticks: { color: 'white' } }, x: { ticks: { color: 'white' } } } }
        });
    </script>
</body>
</html>
'''

EMAIL_SETTINGS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Email Settings</title>
    <style>
        body{background:#0f0f0f;font-family:'Segoe UI',sans-serif;}
        .top-bar{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:15px 30px;}
        .nav-brand{font-size:24px;font-weight:bold;color:white;}
        .container{max-width:600px;margin:50px auto;padding:20px;}
        .card{background:#16213e;border-radius:15px;padding:30px;}
        .card-title{color:#667eea;font-size:20px;margin-bottom:20px;}
        input,select{width:100%;padding:12px;margin:10px 0;background:#0f3460;border:1px solid #667eea;color:white;border-radius:8px;}
        button{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:12px;border:none;border-radius:8px;cursor:pointer;width:100%;}
        .info{background:#0f3460;padding:15px;border-radius:8px;margin:20px 0;color:#888;font-size:14px;}
        .back{color:#667eea;text-decoration:none;display:block;text-align:center;margin-top:20px;}
    </style>
</head>
<body>
    <div class="top-bar"><div class="nav-brand">📧 Email Settings</div></div>
    <div class="container">
        <div class="card">
            <div class="card-title">🔧 Configure Email Account</div>
            <div class="info">
                <strong>Server Settings:</strong><br>
                Gmail: imap.gmail.com (use App Password)<br>
                Outlook: outlook.office365.com<br>
                Yahoo: imap.mail.yahoo.com
            </div>
            <form method="POST">
                <select name="imap_server" required>
                    <option value="imap.gmail.com">Gmail (imap.gmail.com)</option>
                    <option value="outlook.office365.com">Outlook (outlook.office365.com)</option>
                    <option value="imap.mail.yahoo.com">Yahoo (imap.mail.yahoo.com)</option>
                </select>
                <input type="email" name="email" placeholder="Your Email Address" value="{{ current_user.imap_email or '' }}" required>
                <input type="password" name="password" placeholder="Password / App Password" required>
                <button type="submit">Save & Test Connection</button>
            </form>
            <a href="{{ url_for('dashboard') }}" class="back">← Back to Dashboard</a>
        </div>
    </div>
</body>
</html>
'''

# ============ ROUTES ============
@app.route('/')
def index():
    return redirect(url_for('login')) if not current_user.is_authenticated else redirect(url_for('dashboard'))

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    result = None
    if request.method == 'POST':
        subject = request.form.get('subject', '')
        body = request.form.get('body', '')
        category, confidence = classify_email(subject, body)
        email = Email(user_id=current_user.id, sender='manual@input', subject=subject, body=body, category=category, confidence=confidence)
        db.session.add(email)
        db.session.commit()
        result = {'category': category, 'confidence': confidence}
    
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(50).all()
    all_emails = Email.query.filter_by(user_id=current_user.id).all()
    stats = {'total': len(all_emails), 'work': sum(1 for e in all_emails if e.category == 'Work'), 'personal': sum(1 for e in all_emails if e.category == 'Personal'), 'promotion': sum(1 for e in all_emails if e.category == 'Promotion'), 'spam': sum(1 for e in all_emails if e.category == 'Spam')}
    
    trend_labels, trend_data = [], []
    for i in range(6, -1, -1):
        date = datetime.now() - timedelta(days=i)
        trend_labels.append(date.strftime('%a'))
        trend_data.append(sum(1 for e in all_emails if e.created_at.date() == date.date()))
    
    return render_template_string(DASHBOARD_TEMPLATE, result=result, emails=emails, stats=stats, trend_labels=trend_labels, trend_data=trend_data, get_color=get_category_color)

@app.route('/email-settings', methods=['GET', 'POST'])
@login_required
def email_settings():
    if request.method == 'POST':
        current_user.imap_server = request.form.get('imap_server')
        current_user.imap_email = request.form.get('email')
        current_user.imap_password = request.form.get('password')
        
        # Test connection
        test_result = fetch_emails_from_imap(current_user.imap_email, current_user.imap_password, current_user.imap_server)
        
        if test_result['success']:
            db.session.commit()
            flash('Email settings saved and connection successful!', 'success')
        else:
            flash(f'Connection failed: {test_result["message"]}. Settings saved but monitoring may not work.', 'warning')
            db.session.commit()
        
        return redirect(url_for('dashboard'))
    
    return render_template_string(EMAIL_SETTINGS_TEMPLATE)

@app.route('/fetch-now')
@login_required
def fetch_now():
    if not current_user.imap_email:
        flash('Please configure email settings first!', 'error')
        return redirect(url_for('email_settings'))
    
    result = fetch_emails_from_imap(current_user.imap_email, current_user.imap_password, current_user.imap_server)
    
    if result['success']:
        new_count = 0
        for email_data in result['emails']:
            existing = Email.query.filter_by(user_id=current_user.id, message_id=email_data['message_id']).first()
            if not existing:
                category, confidence = classify_email(email_data['subject'], email_data['body'])
                new_email = Email(
                    user_id=current_user.id,
                    message_id=email_data['message_id'],
                    sender=email_data['sender'],
                    subject=email_data['subject'],
                    body=email_data['body'],
                    category=category,
                    confidence=confidence
                )
                db.session.add(new_email)
                new_count += 1
        db.session.commit()
        flash(f'Fetched {new_count} new emails!', 'success')
    else:
        flash(result['message'], 'error')
    
    return redirect(url_for('dashboard'))

@app.route('/toggle-monitoring')
@login_required
def toggle_monitoring():
    global email_monitors
    
    if not current_user.imap_email:
        flash('Please configure email settings first!', 'error')
        return redirect(url_for('email_settings'))
    
    if current_user.monitoring:
        # Stop monitoring
        if current_user.id in email_monitors:
            email_monitors[current_user.id].stop()
            del email_monitors[current_user.id]
        current_user.monitoring = False
        flash('Email monitoring stopped', 'info')
    else:
        # Start monitoring
        def on_new_email(email_data):
            with app.app_context():
                existing = Email.query.filter_by(user_id=current_user.id, message_id=email_data['message_id']).first()
                if not existing:
                    category, confidence = classify_email(email_data['subject'], email_data['body'])
                    new_email = Email(
                        user_id=current_user.id,
                        message_id=email_data['message_id'],
                        sender=email_data['sender'],
                        subject=email_data['subject'],
                        body=email_data['body'],
                        category=category,
                        confidence=confidence
                    )
                    db.session.add(new_email)
                    db.session.commit()
                    print(f"New email received: {email_data['subject']}")
        
        monitor = EmailMonitor(current_user.id, current_user.imap_email, current_user.imap_password, current_user.imap_server, on_new_email)
        monitor.start()
        email_monitors[current_user.id] = monitor
        current_user.monitoring = True
        flash('Real-time monitoring started! New emails will appear automatically.', 'success')
    
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/clear-emails')
@login_required
def clear_emails():
    Email.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash('All emails cleared!', 'info')
    return redirect(url_for('dashboard'))

# ============ AUTH ROUTES ============
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head><title>Login</title>
    <style>
        body{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);font-family:'Segoe UI',sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;}
        .box{background:white;padding:40px;border-radius:15px;width:350px;}
        h1{text-align:center;}
        input{width:100%;padding:12px;margin:10px 0;border:1px solid #ddd;border-radius:8px;}
        button{width:100%;padding:12px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;border:none;border-radius:8px;cursor:pointer;}
        .link{text-align:center;margin-top:20px;}
        a{color:#667eea;}
    </style>
    </head>
    <body>
    <div class="box"><h1>📧 Login</h1>
    <form method="POST"><input name="username" placeholder="Username"><input type="password" name="password" placeholder="Password"><button type="submit">Login</button></form>
    <div class="link"><a href="{{ url_for('register') }}">Create Account</a></div>
    </div>
    </body>
    </html>
    ''')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        if User.query.filter_by(username=request.form['username']).first():
            flash('Username exists')
            return redirect(url_for('register'))
        user = User(username=request.form['username'], email=request.form['email'])
        user.set_password(request.form['password'])
        db.session.add(user)
        db.session.commit()
        flash('Registration successful!')
        return redirect(url_for('login'))
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head><title>Register</title>
    <style>
        body{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);font-family:'Segoe UI',sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;}
        .box{background:white;padding:40px;border-radius:15px;width:350px;}
        h1{text-align:center;}
        input{width:100%;padding:12px;margin:10px 0;border:1px solid #ddd;border-radius:8px;}
        button{width:100%;padding:12px;background:#4CAF50;color:white;border:none;border-radius:8px;cursor:pointer;}
        .link{text-align:center;margin-top:20px;}
        a{color:#4CAF50;}
    </style>
    </head>
    <body>
    <div class="box"><h1>📧 Register</h1>
    <form method="POST"><input name="username" placeholder="Username"><input name="email" placeholder="Email"><input type="password" name="password" placeholder="Password"><button type="submit">Register</button></form>
    <div class="link"><a href="{{ url_for('login') }}">Back to Login</a></div>
    </div>
    </body>
    </html>
    ''')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    print("=" * 50)
    print("📧 REAL-TIME EMAIL INTEGRATION")
    print("🌐 http://localhost:5000")
    print("✅ Features: Real-time monitoring, Auto-fetch, Live updates")
    print("=" * 50)
    app.run(debug=True, port=5000)