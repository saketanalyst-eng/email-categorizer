from flask import Flask, render_template_string, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'

# Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///multi_user.db'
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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Email(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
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

# ============ COMPLETELY DIFFERENT UI ============
# Dark theme login page
LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Multi-User System - Login</title>
    <style>
        body {
            background: #1a1a2e;
            font-family: 'Courier New', monospace;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
        }
        .login-box {
            background: #16213e;
            padding: 50px;
            border-radius: 5px;
            border-left: 5px solid #e94560;
            width: 350px;
            box-shadow: 10px 10px 20px rgba(0,0,0,0.5);
        }
        h1 {
            color: #e94560;
            text-align: center;
            font-size: 24px;
            margin-bottom: 10px;
        }
        .badge {
            background: #e94560;
            color: white;
            text-align: center;
            padding: 5px;
            font-size: 12px;
            margin-bottom: 30px;
        }
        input {
            width: 100%;
            padding: 12px;
            margin: 10px 0;
            background: #0f3460;
            border: 1px solid #e94560;
            color: white;
            font-family: monospace;
        }
        button {
            width: 100%;
            padding: 12px;
            background: #e94560;
            color: white;
            border: none;
            cursor: pointer;
            font-family: monospace;
            font-weight: bold;
            margin-top: 20px;
        }
        .link {
            text-align: center;
            margin-top: 20px;
        }
        .link a {
            color: #e94560;
            text-decoration: none;
        }
        .message {
            text-align: center;
            margin-top: 10px;
            color: #ff6b6b;
        }
    </style>
</head>
<body>
    <div class="login-box">
        <h1>[MULTI-USER MODE]</h1>
        <div class="badge">🔐 SECURE LOGIN SYSTEM 🔐</div>
        <form method="POST">
            <input type="text" name="username" placeholder="USERNAME" required>
            <input type="password" name="password" placeholder="PASSWORD" required>
            <button type="submit">>> LOGIN <<</button>
        </form>
        <div class="link">
            <a href="{{ url_for('register') }}">[ REGISTER NEW ACCOUNT ]</a>
        </div>
        {% with messages = get_flashed_messages() %}
            {% if messages %}
                <div class="message">{{ messages[0] }}</div>
            {% endif %}
        {% endwith %}
    </div>
</body>
</html>
'''

# Dark theme register page
REGISTER_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Multi-User System - Register</title>
    <style>
        body {
            background: #1a1a2e;
            font-family: 'Courier New', monospace;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
        }
        .register-box {
            background: #16213e;
            padding: 50px;
            border-radius: 5px;
            border-left: 5px solid #4CAF50;
            width: 350px;
        }
        h1 {
            color: #4CAF50;
            text-align: center;
            font-size: 24px;
        }
        .badge {
            background: #4CAF50;
            color: white;
            text-align: center;
            padding: 5px;
            font-size: 12px;
            margin-bottom: 30px;
        }
        input {
            width: 100%;
            padding: 12px;
            margin: 10px 0;
            background: #0f3460;
            border: 1px solid #4CAF50;
            color: white;
            font-family: monospace;
        }
        button {
            width: 100%;
            padding: 12px;
            background: #4CAF50;
            color: white;
            border: none;
            cursor: pointer;
            font-family: monospace;
            font-weight: bold;
            margin-top: 20px;
        }
        .link {
            text-align: center;
            margin-top: 20px;
        }
        .link a {
            color: #4CAF50;
            text-decoration: none;
        }
    </style>
</head>
<body>
    <div class="register-box">
        <h1>[CREATE ACCOUNT]</h1>
        <div class="badge">👥 MULTI-USER REGISTRATION 👥</div>
        <form method="POST">
            <input type="text" name="username" placeholder="USERNAME" required>
            <input type="email" name="email" placeholder="EMAIL" required>
            <input type="password" name="password" placeholder="PASSWORD" required>
            <button type="submit">>> REGISTER <<</button>
        </form>
        <div class="link">
            <a href="{{ url_for('login') }}">[ BACK TO LOGIN ]</a>
        </div>
    </div>
</body>
</html>
'''

# Dark theme dashboard with user isolation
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
        .user-section {
            background: #16213e;
            padding: 10px 20px;
            border-radius: 5px;
        }
        .user-name {
            color: #e94560;
            font-weight: bold;
        }
        .user-email {
            color: #888;
            font-size: 12px;
        }
        .logout-btn {
            background: #e94560;
            color: white;
            padding: 8px 20px;
            text-decoration: none;
            margin-left: 20px;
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
            border-bottom: 1px solid #333;
            padding-bottom: 10px;
        }
        .private-tag {
            background: #e94560;
            color: white;
            display: inline-block;
            padding: 3px 10px;
            font-size: 10px;
            margin-bottom: 15px;
        }
        input, textarea {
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
            padding: 10px 25px;
            border: none;
            cursor: pointer;
            font-family: monospace;
            font-weight: bold;
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            text-align: center;
            font-weight: bold;
        }
        .Work { background: #2196F3; color: white; }
        .Personal { background: #4CAF50; color: white; }
        .Promotion { background: #FF9800; color: black; }
        .Spam { background: #f44336; color: white; }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 15px;
        }
        .stat {
            background: #0f3460;
            padding: 15px;
            text-align: center;
        }
        .stat-num {
            font-size: 32px;
            font-weight: bold;
            color: #e94560;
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
        th {
            color: #e94560;
        }
        .category-tag {
            padding: 3px 10px;
            border-radius: 3px;
            font-size: 11px;
        }
    </style>
</head>
<body>
    <div class="top-bar">
        <div class="user-section">
            <span class="user-name">👤 {{ current_user.username }}</span><br>
            <span class="user-email">📧 {{ current_user.email }}</span>
        </div>
        <div>
            <span style="color:#888;">[USER ID: {{ current_user.id }}]</span>
            <a href="{{ url_for('logout') }}" class="logout-btn">>> LOGOUT <<</a>
        </div>
    </div>
    
    <div class="container">
        <div class="card">
            <div class="private-tag">🔒 PRIVATE - ONLY VISIBLE TO {{ current_user.username.upper() }}</div>
            <div class="card-title">>> CLASSIFY NEW EMAIL <<</div>
            <form method="POST">
                <input type="text" name="subject" placeholder="[SUBJECT]" required>
                <textarea name="body" placeholder="[BODY]" rows="6" required></textarea>
                <button type="submit">>> CLASSIFY <<</button>
            </form>
            
            {% if result %}
            <div class="result {{ result.category }}">
                <div>CATEGORY: {{ result.category }}</div>
                <div>CONFIDENCE: {{ result.confidence }}%</div>
                <div>{{ result.message }}</div>
            </div>
            {% endif %}
        </div>
        
        <div class="card">
            <div class="private-tag">📊 {{ current_user.username.upper() }}'S STATISTICS</div>
            <div class="card-title">>> PERFORMANCE METRICS <<</div>
            <div class="stats-grid">
                <div class="stat"><div class="stat-num">{{ stats.total }}</div><div>TOTAL</div></div>
                <div class="stat"><div class="stat-num">{{ stats.work }}</div><div>WORK</div></div>
                <div class="stat"><div class="stat-num">{{ stats.personal }}</div><div>PERSONAL</div></div>
                <div class="stat"><div class="stat-num">{{ stats.promotion }}</div><div>PROMOTION</div></div>
                <div class="stat"><div class="stat-num">{{ stats.spam }}</div><div>SPAM</div></div>
            </div>
        </div>
        
        <div class="card">
            <div class="private-tag">📋 {{ current_user.username.upper() }}'S EMAIL HISTORY</div>
            <div class="card-title">>> RECENT CLASSIFICATIONS <<</div>
            {% if emails %}
            <table>
                <tr><th>SUBJECT</th><th>CATEGORY</th><th>CONF</th><th>DATE</th></tr>
                {% for email in emails %}
                <tr>
                    <td>{{ email.subject[:40] }}</td>
                    <td><span class="category-tag" style="background: {{ get_color(email.category) }}">{{ email.category }}</span></td>
                    <td>{{ email.confidence }}%</td>
                    <td>{{ email.created_at.strftime('%Y-%m-%d %H:%M') }}</td>
                </tr>
                {% endfor %}
            </table>
            {% else %}
            <p style="color:#888;">[NO EMAILS CLASSIFIED YET]</p>
            {% endif %}
        </div>
    </div>
</body>
</html>
'''

def classify_email(subject, body):
    text = f"{subject} {body}".lower()
    keywords = {
        'Work': ['project', 'meeting', 'deadline', 'report', 'client'],
        'Personal': ['birthday', 'dinner', 'weekend', 'family', 'friend'],
        'Promotion': ['sale', 'offer', 'discount', 'deal', 'free'],
        'Spam': ['won', 'prize', 'lottery', 'winner', 'million'],
        'Social': ['facebook', 'twitter', 'instagram', 'follow']
    }
    scores = {cat: sum(1 for w in words if w in text) for cat, words in keywords.items()}
    category = max(scores, key=scores.get)
    total = sum(scores.values())
    confidence = min(95, int((scores[category] / total) * 80 + 20)) if total > 0 else 50
    return category, confidence, f"Filed under {category}"

def get_color(cat):
    return {'Work':'#2196F3','Personal':'#4CAF50','Promotion':'#FF9800','Spam':'#f44336','Social':'#9C27B0'}.get(cat,'#666')

app.jinja_env.globals.update(get_color=get_color)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template_string(LOGIN_TEMPLATE)

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        if User.query.filter_by(username=request.form['username']).first():
            flash('Username exists')
            return redirect(url_for('register'))
        user = User(username=request.form['username'], email=request.form['email'])
        user.set_password(request.form['password'])
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please login.')
        return redirect(url_for('login'))
    return render_template_string(REGISTER_TEMPLATE)

@app.route('/dashboard', methods=['GET','POST'])
@login_required
def dashboard():
    if request.method == 'POST':
        cat, conf, msg = classify_email(request.form['subject'], request.form['body'])
        db.session.add(Email(user_id=current_user.id, subject=request.form['subject'], body=request.form['body'], category=cat, confidence=conf))
        db.session.commit()
        result = {'category': cat, 'confidence': conf, 'message': msg}
    else:
        result = None
    
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(30).all()
    user_emails = Email.query.filter_by(user_id=current_user.id).all()
    stats = {
        'total': len(user_emails),
        'work': sum(1 for e in user_emails if e.category == 'Work'),
        'personal': sum(1 for e in user_emails if e.category == 'Personal'),
        'promotion': sum(1 for e in user_emails if e.category == 'Promotion'),
        'spam': sum(1 for e in user_emails if e.category == 'Spam')
    }
    return render_template_string(DASHBOARD_TEMPLATE, result=result, emails=emails, stats=stats)

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    print("=" * 50)
    print("🔥 MULTI-USER MODE ACTIVATED")
    print("📱 http://localhost:5001")
    print("👥 Each user has PRIVATE data")
    print("=" * 50)
    app.run(debug=True, port=5001)