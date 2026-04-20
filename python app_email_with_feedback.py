from flask import Flask, render_template_string, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import imaplib
import email
from email.header import decode_header

app = Flask(__name__)
app.secret_key = 'your-secret-key'

# Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///email_integration.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    imap_email = db.Column(db.String(120))
    imap_password = db.Column(db.String(200))
    imap_server = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Email(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message_id = db.Column(db.String(200))
    sender = db.Column(db.String(200))
    subject = db.Column(db.String(500))
    body = db.Column(db.Text)
    category = db.Column(db.String(50))
    confidence = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def fetch_emails_from_imap(email_address, password, imap_server):
    """Fetch recent emails from IMAP server with detailed status"""
    try:
        # Connect to server
        mail = imaplib.IMAP4_SSL(imap_server)
        mail.login(email_address, password)
        mail.select('INBOX')
        
        # Search for all recent emails (last 7 days)
        status, messages = mail.search(None, 'ALL')
        if status != 'OK':
            return {'success': False, 'emails': [], 'message': 'Failed to search emails'}
        
        email_ids = messages[0].split()
        
        if not email_ids:
            return {'success': True, 'emails': [], 'message': 'No emails found in inbox'}
        
        # Get last 10 emails
        emails = []
        for email_id in email_ids[-10:]:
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
                'body': body[:500]
            })
        
        mail.close()
        mail.logout()
        
        return {'success': True, 'emails': emails, 'message': f'Successfully fetched {len(emails)} emails'}
        
    except imaplib.IMAP4.error as e:
        return {'success': False, 'emails': [], 'message': f'Login failed: Check your email/password'}
    except Exception as e:
        return {'success': False, 'emails': [], 'message': f'Error: {str(e)}'}

def classify_email(subject, body):
    text = f"{subject} {body}".lower()
    
    keywords = {
        'Work': ['project', 'meeting', 'deadline', 'report', 'client', 'budget', 'presentation'],
        'Personal': ['birthday', 'dinner', 'weekend', 'family', 'friend', 'coffee', 'lunch'],
        'Promotion': ['sale', 'offer', 'discount', 'deal', 'coupon', 'free', 'buy'],
        'Spam': ['won', 'prize', 'lottery', 'winner', 'million', 'click', 'verify'],
        'Social': ['facebook', 'twitter', 'instagram', 'linkedin', 'follow', 'like']
    }
    
    scores = {}
    for category, words in keywords.items():
        scores[category] = sum(1 for word in words if word in text)
    
    category = max(scores, key=scores.get)
    total = sum(scores.values())
    confidence = min(95, int((scores[category] / total) * 80 + 20)) if total > 0 else 50
    
    return category, confidence

# Dashboard with clear visual feedback
DASHBOARD_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>{{ current_user.username }}'s Dashboard</title>
    <style>
        body {
            background: #0f0f0f;
            font-family: 'Courier New', monospace;
            margin: 0;
            padding: 0;
        }
        .top-bar {
            background: #1a1a2e;
            padding: 15px 30px;
            border-bottom: 2px solid #e94560;
            display: flex;
            justify-content: space-between;
        }
        .container {
            max-width: 1200px;
            margin: 30px auto;
            padding: 0 20px;
        }
        .card {
            background: #16213e;
            padding: 25px;
            margin-bottom: 30px;
            border-left: 3px solid #e94560;
        }
        .card-title {
            color: #e94560;
            font-size: 20px;
            margin-bottom: 15px;
        }
        button {
            background: #e94560;
            color: white;
            padding: 10px 20px;
            border: none;
            cursor: pointer;
            font-family: monospace;
            margin: 5px;
        }
        .success-message {
            background: #0f3460;
            color: #4CAF50;
            padding: 15px;
            margin: 15px 0;
            border-left: 4px solid #4CAF50;
        }
        .error-message {
            background: #0f3460;
            color: #f44336;
            padding: 15px;
            margin: 15px 0;
            border-left: 4px solid #f44336;
        }
        .info-message {
            background: #0f3460;
            color: #FF9800;
            padding: 15px;
            margin: 15px 0;
            border-left: 4px solid #FF9800;
        }
        .email-list {
            max-height: 500px;
            overflow-y: auto;
        }
        .email-item {
            background: #0f3460;
            padding: 15px;
            margin: 10px 0;
            border-left: 3px solid #e94560;
        }
        .email-subject {
            color: #e94560;
            font-weight: bold;
            font-size: 16px;
        }
        .email-sender {
            color: #888;
            font-size: 12px;
            margin: 5px 0;
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        th, td {
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #333;
            color: #ccc;
        }
        th { color: #e94560; }
        .category-tag {
            padding: 3px 10px;
            border-radius: 3px;
            font-size: 11px;
        }
        .Work { background: #2196F3; }
        .Personal { background: #4CAF50; }
        .Promotion { background: #FF9800; color: black; }
        .Spam { background: #f44336; }
        .Social { background: #9C27B0; }
        .stat-num { font-size: 28px; font-weight: bold; color: #e94560; }
        .badge {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 3px;
            font-size: 11px;
            margin-left: 10px;
        }
        .badge-success { background: #4CAF50; }
        .badge-error { background: #f44336; }
        .badge-warning { background: #FF9800; }
        .status-indicator {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 10px 20px;
            border-radius: 5px;
            animation: fadeOut 5s forwards;
        }
        @keyframes fadeOut {
            0% { opacity: 1; }
            70% { opacity: 1; }
            100% { opacity: 0; visibility: hidden; }
        }
    </style>
</head>
<body>
    <div class="top-bar">
        <div>
            <span style="color: #e94560;">👤 {{ current_user.username }}</span>
            <span style="color: #888;"> | {{ current_user.email }}</span>
        </div>
        <div>
            <a href="{{ url_for('settings') }}" style="color: #e94560; margin-right: 20px;">⚙️ Settings</a>
            <a href="{{ url_for('logout') }}" style="color: #e94560;">🚪 Logout</a>
        </div>
    </div>
    
    <div class="container">
        <!-- Email Connection Status Card -->
        <div class="card">
            <div class="card-title">📡 EMAIL CONNECTION STATUS</div>
            {% if current_user.imap_email %}
                <div class="success-message">
                    ✅ Connected to: {{ current_user.imap_email }} ({{ current_user.imap_server }})
                </div>
            {% else %}
                <div class="info-message">
                    ⚠️ No email configured. Click Settings to connect Gmail/Outlook.
                </div>
            {% endif %}
        </div>
        
        <!-- Fetch Emails Card -->
        <div class="card">
            <div class="card-title">📥 FETCH REAL EMAILS</div>
            <form method="POST" action="{{ url_for('fetch_emails') }}">
                <button type="submit">🔍 Click to Fetch New Emails from your Inbox</button>
            </form>
            
            <!-- Show fetch result message -->
            {% if fetch_message %}
                {% if fetch_success %}
                    <div class="success-message">
                        ✅ {{ fetch_message }}
                    </div>
                {% else %}
                    <div class="error-message">
                        ❌ {{ fetch_message }}
                    </div>
                {% endif %}
            {% endif %}
            
            <!-- Show fetched emails -->
            {% if fetched_emails %}
                <div style="margin-top: 20px;">
                    <div class="card-title">📧 NEW EMAILS FETCHED ({{ fetched_emails|length }})</div>
                    <div class="email-list">
                        {% for email in fetched_emails %}
                        <div class="email-item">
                            <div class="email-subject">📧 {{ email.subject }}</div>
                            <div class="email-sender">From: {{ email.sender }}</div>
                            <div>Category: <span class="category-tag {{ email.category }}">{{ email.category }}</span></div>
                            <div>Confidence: {{ email.confidence }}%</div>
                        </div>
                        {% endfor %}
                    </div>
                </div>
            {% endif %}
        </div>
        
        <!-- Statistics Card -->
        <div class="card">
            <div class="card-title">📊 YOUR STATISTICS</div>
            <div style="display: grid; grid-template-columns: repeat(5, 1fr); gap: 15px; margin-bottom: 20px;">
                <div><div class="stat-num">{{ stats.total }}</div><div>TOTAL</div></div>
                <div><div class="stat-num">{{ stats.work }}</div><div>WORK</div></div>
                <div><div class="stat-num">{{ stats.personal }}</div><div>PERSONAL</div></div>
                <div><div class="stat-num">{{ stats.promotion }}</div><div>PROMOTION</div></div>
                <div><div class="stat-num">{{ stats.spam }}</div><div>SPAM</div></div>
            </div>
        </div>
        
        <!-- Email History Card -->
        <div class="card">
            <div class="card-title">📋 YOUR EMAIL HISTORY ({{ emails|length }} emails)</div>
            {% if emails %}
            <table>
                <thead>
                    <tr><th>SUBJECT</th><th>CATEGORY</th><th>SENDER</th><th>DATE</th></tr>
                </thead>
                <tbody>
                    {% for email in emails %}
                    <tr>
                        <td>{{ email.subject[:40] }}{% if email.subject|length > 40 %}...{% endif %}</td>
                        <td><span class="category-tag {{ email.category }}">{{ email.category }}</span></td>
                        <td>{{ email.sender[:30] }}{% if email.sender|length > 30 %}...{% endif %}</td>
                        <td>{{ email.created_at.strftime('%Y-%m-%d %H:%M') }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p style="color: #888;">No emails yet. Click "Fetch Emails" to get started!</p>
            {% endif %}
        </div>
    </div>
</body>
</html>
'''

SETTINGS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Email Settings</title>
    <style>
        body {
            background: #1a1a2e;
            font-family: 'Courier New', monospace;
            margin: 0;
            padding: 20px;
        }
        .container {
            max-width: 600px;
            margin: 50px auto;
            background: #16213e;
            padding: 30px;
            border-left: 4px solid #e94560;
        }
        h1 { color: #e94560; }
        input, select {
            width: 100%;
            padding: 10px;
            margin: 10px 0;
            background: #0f3460;
            border: 1px solid #e94560;
            color: white;
            font-family: monospace;
        }
        button {
            background: #e94560;
            color: white;
            padding: 10px 20px;
            border: none;
            cursor: pointer;
            font-family: monospace;
            margin-top: 20px;
        }
        .info {
            background: #0f3460;
            padding: 15px;
            margin: 20px 0;
            color: #4CAF50;
        }
        .current {
            background: #0f3460;
            padding: 15px;
            margin: 10px 0;
            color: #FF9800;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>📧 Email Integration Setup</h1>
        
        {% if current_user.imap_email %}
        <div class="current">
            ✅ Currently connected to: {{ current_user.imap_email }}<br>
            Server: {{ current_user.imap_server }}
        </div>
        {% endif %}
        
        <div class="info">
            <strong>🔧 Setup Guide:</strong><br>
            <strong>Gmail:</strong> Use imap.gmail.com + App Password<br>
            <strong>Outlook:</strong> Use outlook.office365.com + Regular password<br><br>
            <strong>How to get Gmail App Password:</strong><br>
            1. Go to Google Account → Security<br>
            2. Enable 2-Step Verification<br>
            3. Go to App Passwords → Generate for Mail
        </div>
        
        <form method="POST">
            <select name="imap_server" required>
                <option value="imap.gmail.com">Gmail (imap.gmail.com)</option>
                <option value="outlook.office365.com">Outlook (outlook.office365.com)</option>
            </select>
            <input type="email" name="email" placeholder="Your Email Address" value="{{ current_user.imap_email or '' }}" required>
            <input type="password" name="password" placeholder="Password / App Password" required>
            <button type="submit">💾 Save Settings & Test Connection</button>
        </form>
        
        <div style="margin-top: 20px;">
            <a href="{{ url_for('dashboard') }}" style="color: #e94560;">← Back to Dashboard</a>
        </div>
    </div>
</body>
</html>
'''

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        current_user.imap_server = request.form['imap_server']
        current_user.imap_email = request.form['email']
        current_user.imap_password = request.form['password']
        db.session.commit()
        
        # Test connection
        test_result = fetch_emails_from_imap(
            current_user.imap_email,
            current_user.imap_password,
            current_user.imap_server
        )
        
        if test_result['success']:
            flash(f'✅ Settings saved! Connection successful: {test_result["message"]}', 'success')
        else:
            flash(f'⚠️ Settings saved but connection failed: {test_result["message"]}', 'error')
        
        return redirect(url_for('dashboard'))
    
    return render_template_string(SETTINGS_TEMPLATE)

@app.route('/fetch_emails', methods=['POST'])
@login_required
def fetch_emails():
    if not current_user.imap_email or not current_user.imap_password:
        flash('❌ Please configure email settings first!', 'error')
        return redirect(url_for('settings'))
    
    # Fetch emails
    result = fetch_emails_from_imap(
        current_user.imap_email,
        current_user.imap_password,
        current_user.imap_server
    )
    
    classified_emails = []
    
    if result['success'] and result['emails']:
        for email_data in result['emails']:
            category, confidence = classify_email(email_data['subject'], email_data['body'])
            
            # Check if email already exists
            existing = Email.query.filter_by(
                user_id=current_user.id,
                message_id=email_data['message_id']
            ).first()
            
            if not existing:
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
                classified_emails.append({
                    'subject': email_data['subject'],
                    'sender': email_data['sender'],
                    'category': category,
                    'confidence': confidence
                })
        
        db.session.commit()
        fetch_success = True
        fetch_message = f'✅ Successfully fetched and classified {len(classified_emails)} new emails!'
    else:
        fetch_success = False
        fetch_message = result['message']
    
    # Get data for display
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(50).all()
    stats = {
        'total': Email.query.filter_by(user_id=current_user.id).count(),
        'work': Email.query.filter_by(user_id=current_user.id, category='Work').count(),
        'personal': Email.query.filter_by(user_id=current_user.id, category='Personal').count(),
        'promotion': Email.query.filter_by(user_id=current_user.id, category='Promotion').count(),
        'spam': Email.query.filter_by(user_id=current_user.id, category='Spam').count()
    }
    
    return render_template_string(
        DASHBOARD_TEMPLATE, 
        emails=emails, 
        stats=stats, 
        fetched_emails=classified_emails if classified_emails else None,
        fetch_message=fetch_message,
        fetch_success=fetch_success
    )

@app.route('/dashboard')
@login_required
def dashboard():
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(50).all()
    stats = {
        'total': Email.query.filter_by(user_id=current_user.id).count(),
        'work': Email.query.filter_by(user_id=current_user.id, category='Work').count(),
        'personal': Email.query.filter_by(user_id=current_user.id, category='Personal').count(),
        'promotion': Email.query.filter_by(user_id=current_user.id, category='Promotion').count(),
        'spam': Email.query.filter_by(user_id=current_user.id, category='Spam').count()
    }
    return render_template_string(DASHBOARD_TEMPLATE, emails=emails, stats=stats, fetched_emails=None, fetch_message=None, fetch_success=None)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template_string('''
    <!DOCTYPE html><html><head><title>Login</title>
    <style>body{background:#1a1a2e;font-family:monospace;display:flex;justify-content:center;align-items:center;height:100vh;}
    .box{background:#16213e;padding:40px;border-left:4px solid #e94560;}
    input{width:100%;padding:10px;margin:10px 0;background:#0f3460;border:1px solid #e94560;color:white;}
    button{background:#e94560;color:white;padding:10px 20px;border:none;cursor:pointer;}
    a{color:#e94560;}</style></head>
    <body><div class="box"><h2 style="color:#e94560;">LOGIN</h2>
    <form method="POST"><input type="text" name="username" placeholder="Username"><input type="password" name="password" placeholder="Password"><button type="submit">Login</button></form>
    <a href="{{ url_for('register') }}">Register</a></div></body></html>
    ''')

@app.route('/register', methods=['GET', 'POST'])
def register():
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
    <!DOCTYPE html><html><head><title>Register</title>
    <style>body{background:#1a1a2e;font-family:monospace;display:flex;justify-content:center;align-items:center;height:100vh;}
    .box{background:#16213e;padding:40px;border-left:4px solid #4CAF50;}
    input{width:100%;padding:10px;margin:10px 0;background:#0f3460;border:1px solid #4CAF50;color:white;}
    button{background:#4CAF50;color:white;padding:10px 20px;border:none;cursor:pointer;}
    a{color:#4CAF50;}</style></head>
    <body><div class="box"><h2 style="color:#4CAF50;">REGISTER</h2>
    <form method="POST"><input type="text" name="username" placeholder="Username"><input type="email" name="email" placeholder="Email"><input type="password" name="password" placeholder="Password"><button type="submit">Register</button></form>
    <a href="{{ url_for('login') }}">Back to Login</a></div></body></html>
    ''')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
def index():
    return redirect(url_for('login'))

if __name__ == '__main__':
    print("=" * 50)
    print("📧 EMAIL INTEGRATION WITH VISUAL FEEDBACK")
    print("🌐 http://localhost:5000")
    print("=" * 50)
    app.run(debug=True, port=5000)