# app_complete.py - Complete Email Categorization System
# Features: User Auth + ML Classification + Feedback Learning + Analytics Dashboard + REST API

from flask import Flask, render_template_string, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from collections import Counter
import json
import os
import pickle
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import joblib
import plotly
import plotly.graph_objs as go

# ============ CREATE APP FIRST ============
app = Flask(__name__)

# Get secret key from environment variable (safer)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-key-do-not-use-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///complete_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# ============ INITIALIZE EXTENSIONS ============
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ============ FEEDBACK LEARNING CLASSIFIER ============
class FeedbackLearningClassifier:
    def __init__(self):
        self.vectorizer = None
        self.classifier = None
        self.categories = ['Work', 'Personal', 'Promotion', 'Spam', 'Social']
        self.model_path = 'models/feedback_model.pkl'
        self.vectorizer_path = 'models/feedback_vectorizer.pkl'
        self.feedback_path = 'models/feedback_data.pkl'
        self.is_trained = False
        os.makedirs('models', exist_ok=True)
        self.load_model()
    
    def create_base_training_data(self):
        training_data = [
            ("Project deadline tomorrow, please submit your report", "Work"),
            ("Team meeting scheduled at 3pm in conference room", "Work"),
            ("Client presentation on Friday, need your slides", "Work"),
            ("Quarterly budget report attached for review", "Work"),
            ("Birthday party this Saturday at my place", "Personal"),
            ("Weekend dinner plans, let me know if you're free", "Personal"),
            ("Family gathering at grandma's house this Sunday", "Personal"),
            ("How are you doing? Long time no see!", "Personal"),
            ("50% off sale on all items, limited time offer", "Promotion"),
            ("Exclusive discount for our loyal customers", "Promotion"),
            ("Flash sale ends tonight, don't miss out", "Promotion"),
            ("Buy one get one free on selected items", "Promotion"),
            ("You won $1,000,000, click here to claim", "Spam"),
            ("Urgent: Your account needs verification", "Spam"),
            ("Get rich quick scheme, invest today", "Spam"),
            ("Congratulations, you're the lucky winner", "Spam"),
            ("John started following you on Instagram", "Social"),
            ("You have a new friend request on Facebook", "Social"),
            ("Someone liked your tweet", "Social"),
            ("New comment on your post", "Social"),
        ]
        expanded = []
        for text, cat in training_data:
            expanded.append((text, cat))
            expanded.append((text.lower(), cat))
            expanded.append((text + "!!!", cat))
        return pd.DataFrame(expanded, columns=['text', 'category'])
    
    def load_feedback_data(self):
        if os.path.exists(self.feedback_path):
            with open(self.feedback_path, 'rb') as f:
                return pickle.load(f)
        return []
    
    def save_feedback_data(self, feedback_data):
        with open(self.feedback_path, 'wb') as f:
            pickle.dump(feedback_data, f)
    
    def add_feedback(self, email_text, predicted_category, correct_category):
        feedback_data = self.load_feedback_data()
        feedback_data.append({
            'text': email_text,
            'predicted': predicted_category,
            'correct': correct_category,
            'timestamp': datetime.now().isoformat()
        })
        self.save_feedback_data(feedback_data)
        if len(feedback_data) % 10 == 0:
            self.retrain_with_feedback()
        return len(feedback_data)
    
    def retrain_with_feedback(self):
        print("🔄 Retraining model with feedback...")
        df = self.create_base_training_data()
        feedback_data = self.load_feedback_data()
        if feedback_data:
            feedback_df = pd.DataFrame([{'text': fb['text'], 'category': fb['correct']} for fb in feedback_data])
            df = pd.concat([df, feedback_df], ignore_index=True)
        df = df.drop_duplicates(subset=['text'])
        
        X = df['text'].values
        y = df['category'].values
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        self.vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2), stop_words='english')
        X_train_features = self.vectorizer.fit_transform(X_train)
        X_test_features = self.vectorizer.transform(X_test)
        
        self.classifier = RandomForestClassifier(n_estimators=100, max_depth=20, random_state=42)
        self.classifier.fit(X_train_features, y_train)
        
        self.is_trained = True
        self.save_model()
        accuracy = accuracy_score(y_test, self.classifier.predict(X_test_features))
        print(f"✅ Model retrained! Accuracy: {accuracy:.2%}")
        return accuracy
    
    def predict(self, text):
        if not self.is_trained or self.classifier is None:
            text_lower = text.lower()
            if any(w in text_lower for w in ['project', 'meeting', 'deadline', 'report']):
                return 'Work', 0.85
            if any(w in text_lower for w in ['birthday', 'dinner', 'weekend', 'family']):
                return 'Personal', 0.90
            if any(w in text_lower for w in ['sale', 'offer', 'discount', 'deal']):
                return 'Promotion', 0.80
            if any(w in text_lower for w in ['won', 'prize', 'lottery', 'winner']):
                return 'Spam', 0.95
            return 'Personal', 0.60
        
        features = self.vectorizer.transform([text])
        prediction = self.classifier.predict(features)[0]
        probabilities = self.classifier.predict_proba(features)[0]
        confidence = max(probabilities)
        return prediction, confidence
    
    def save_model(self):
        if self.vectorizer and self.classifier:
            joblib.dump(self.vectorizer, self.vectorizer_path)
            joblib.dump(self.classifier, self.model_path)
            print("💾 Model saved")
    
    def load_model(self):
        if os.path.exists(self.model_path) and os.path.exists(self.vectorizer_path):
            try:
                self.vectorizer = joblib.load(self.vectorizer_path)
                self.classifier = joblib.load(self.model_path)
                self.is_trained = True
                print("📂 Existing model loaded")
                return True
            except Exception as e:
                print(f"⚠️ Could not load model: {e}")
                return False
        return False
    
    def get_stats(self):
        feedback_data = self.load_feedback_data()
        corrections = {}
        for fb in feedback_data:
            key = f"{fb['predicted']} → {fb['correct']}"
            corrections[key] = corrections.get(key, 0) + 1
        return {'total_feedback': len(feedback_data), 'corrections': corrections, 'is_trained': self.is_trained}

# Initialize classifier
classifier = FeedbackLearningClassifier()
if not classifier.is_trained:
    print("🔄 Training initial model...")
    classifier.retrain_with_feedback()

# ============ DATABASE MODELS ============
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, pwd):
        self.password_hash = generate_password_hash(pwd)
    
    def check_password(self, pwd):
        return check_password_hash(self.password_hash, pwd)

class Email(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    sender = db.Column(db.String(200))
    subject = db.Column(db.String(500))
    body = db.Column(db.Text)
    predicted_category = db.Column(db.String(50))
    confidence = db.Column(db.Integer)
    actual_category = db.Column(db.String(50))
    was_correct = db.Column(db.Boolean)
    feedback_given = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    print("✅ Database tables created")

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def get_category_color(category):
    colors = {'Work': '#2196F3', 'Personal': '#4CAF50', 'Promotion': '#FF9800', 'Spam': '#f44336', 'Social': '#9C27B0'}
    return colors.get(category, '#667eea')

app.jinja_env.globals.update(get_color=get_category_color)

# ============ ANALYTICS TEMPLATE ============
ANALYTICS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Analytics Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;}
        body{background:#0f0f0f;font-family:'Segoe UI',sans-serif;}
        .top-bar{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:15px 30px;display:flex;justify-content:space-between;}
        .nav-brand{font-size:24px;font-weight:bold;color:white;}
        .nav-links a{color:white;text-decoration:none;padding:8px 15px;background:rgba(255,255,255,0.2);border-radius:5px;margin-left:10px;}
        .container{max-width:1400px;margin:30px auto;padding:0 20px;}
        .stats-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:20px;margin-bottom:30px;}
        .stat-card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:20px;border-radius:15px;text-align:center;}
        .stat-number{font-size:36px;font-weight:bold;}
        .dashboard-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:30px;}
        .card{background:#16213e;border-radius:15px;padding:25px;margin-bottom:30px;}
        .card-title{color:#667eea;font-size:20px;margin-bottom:20px;border-bottom:2px solid #667eea;padding-bottom:10px;}
        .full-width{grid-column:span 2;}
    </style>
</head>
<body>
<div class="top-bar">
<div class="nav-brand">📊 Analytics Dashboard</div>
<div class="nav-links">
<span>👤 {{ current_user.username }}</span>
<a href="{{ url_for('dashboard') }}">Dashboard</a>
<a href="{{ url_for('analytics') }}">Analytics</a>
<a href="{{ url_for('api_docs') }}">API</a>
<a href="{{ url_for('logout') }}">Logout</a>
</div>
</div>
<div class="container">
<div class="stats-grid">
<div class="stat-card"><div class="stat-number">{{ summary.total_emails }}</div><div>Total</div></div>
<div class="stat-card"><div class="stat-number">{{ "%.1f"|format(summary.avg_confidence) }}%</div><div>Avg Confidence</div></div>
<div class="stat-card"><div class="stat-number">{{ "%.1f"|format(summary.accuracy) }}%</div><div>Accuracy</div></div>
<div class="stat-card"><div class="stat-number">{{ "%.1f"|format(summary.feedback_rate) }}%</div><div>Feedback Rate</div></div>
<div class="stat-card"><div class="stat-number">{{ summary.top_category }}</div><div>Top Category</div></div>
</div>
<div class="dashboard-grid">
<div class="card"><div class="card-title">📊 Category Distribution</div><div id="pieChart"></div></div>
<div class="card"><div class="card-title">📈 Email Volume Trend</div><div id="lineChart"></div></div>
<div class="card"><div class="card-title">🎯 Confidence Distribution</div><div id="histogramChart"></div></div>
<div class="card"><div class="card-title">📋 Category Accuracy</div><div id="barChart"></div></div>
</div>
</div>
<script>
Plotly.newPlot('pieChart', {{ charts.pie|safe }});
Plotly.newPlot('lineChart', {{ charts.line|safe }});
Plotly.newPlot('histogramChart', {{ charts.histogram|safe }});
Plotly.newPlot('barChart', {{ charts.bar|safe }});
</script>
</body>
</html>
'''

# ============ API DOCS TEMPLATE ============
API_DOCS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head><title>API Documentation</title>
<style>
body{background:#0f0f0f;font-family:'Segoe UI',sans-serif;}
.top-bar{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:15px 30px;}
.nav-brand{font-size:24px;font-weight:bold;color:white;}
.container{max-width:1000px;margin:30px auto;padding:0 20px;}
.card{background:#16213e;border-radius:15px;padding:25px;margin-bottom:20px;}
.card-title{color:#667eea;font-size:20px;margin-bottom:20px;}
.endpoint{background:#0f3460;padding:15px;border-radius:8px;margin:15px 0;font-family:monospace;}
.method{color:#4CAF50;font-weight:bold;}
.url{color:#FF9800;}
pre{background:#0f0f0f;padding:15px;border-radius:8px;overflow-x:auto;color:#ccc;}
.back-link{color:#667eea;text-decoration:none;display:inline-block;margin-top:20px;}
</style>
</head>
<body>
<div class="top-bar"><div class="nav-brand">📚 API Documentation</div></div>
<div class="container">
<div class="card"><div class="card-title">🔑 Authentication</div><p>All API endpoints require authentication. Use your session cookie after logging in.</p><p><strong>Base URL:</strong> http://localhost:5000</p></div>
<div class="card"><div class="card-title">📧 Classify Email</div><div class="endpoint"><span class="method">POST</span> <span class="url">/api/v1/classify</span></div><pre>{"subject": "Project deadline", "body": "Submit report"}</pre></div>
<div class="card"><div class="card-title">📝 Submit Feedback</div><div class="endpoint"><span class="method">POST</span> <span class="url">/api/v1/feedback</span></div><pre>{"email_id": 123, "correct_category": "Work"}</pre></div>
<div class="card"><div class="card-title">📊 Get Statistics</div><div class="endpoint"><span class="method">GET</span> <span class="url">/api/v1/stats</span></div></div>
<div class="card"><div class="card-title">📋 Get Recent Emails</div><div class="endpoint"><span class="method">GET</span> <span class="url">/api/v1/emails?limit=50</span></div></div>
<a href="{{ url_for('dashboard') }}" class="back-link">← Back to Dashboard</a>
</div>
</body>
</html>
'''

# ============ DASHBOARD TEMPLATE ============
DASHBOARD_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Email Categorizer Pro</title>
    <style>
        *{margin:0;padding:0;box-sizing:border-box;}
        body{background:#0f0f0f;font-family:'Segoe UI',sans-serif;}
        .top-bar{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:15px 30px;display:flex;justify-content:space-between;align-items:center;}
        .nav-brand{font-size:24px;font-weight:bold;color:white;}
        .nav-links a{color:white;text-decoration:none;padding:8px 15px;background:rgba(255,255,255,0.2);border-radius:5px;margin-left:10px;}
        .container{max-width:1200px;margin:30px auto;padding:0 20px;}
        .stats-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-bottom:30px;}
        .stat-card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:20px;border-radius:15px;text-align:center;}
        .stat-number{font-size:36px;font-weight:bold;}
        .card{background:#16213e;border-radius:15px;padding:25px;margin-bottom:30px;}
        .card-title{color:#667eea;font-size:20px;margin-bottom:20px;border-bottom:2px solid #667eea;padding-bottom:10px;}
        input,textarea{width:100%;padding:12px;margin:10px 0;background:#0f3460;border:1px solid #667eea;color:white;border-radius:8px;}
        button{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;padding:12px 30px;border:none;border-radius:8px;cursor:pointer;font-weight:bold;}
        .result{margin-top:20px;padding:15px;border-radius:8px;text-align:center;}
        .Work{background:#2196F3;}.Personal{background:#4CAF50;}.Promotion{background:#FF9800;}.Spam{background:#f44336;}
        table{width:100%;border-collapse:collapse;}
        th,td{padding:12px;text-align:left;border-bottom:1px solid #333;color:#ccc;}
        th{color:#667eea;}
        .category-badge{display:inline-block;padding:4px 12px;border-radius:20px;font-size:11px;}
        .feedback-btn{background:#4CAF50;padding:5px 10px;font-size:12px;margin:0;}
    </style>
</head>
<body>
    <div class="top-bar">
        <div class="nav-brand">📧 Email Categorizer Pro</div>
        <div class="nav-links">
            <span style="color:white;">👤 {{ current_user.username }}</span>
            <a href="{{ url_for('dashboard') }}">Dashboard</a>
            <a href="{{ url_for('analytics') }}">📊 Analytics</a>
            <a href="{{ url_for('api_docs') }}">API</a>
            <a href="{{ url_for('logout') }}">Logout</a>
        </div>
    </div>
    
    <div class="container">
        <div class="stats-grid">
            <div class="stat-card"><div class="stat-number">{{ stats.total }}</div><div>Total Emails</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.accuracy }}%</div><div>Accuracy</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.feedback }}</div><div>Feedback Given</div></div>
            <div class="stat-card"><div class="stat-number">{{ stats.learning }}</div><div>Learning Samples</div></div>
        </div>
        
        <div class="card">
            <div class="card-title">📝 Classify Email</div>
            <form method="POST">
                <input type="text" name="subject" placeholder="Email Subject" required>
                <textarea name="body" placeholder="Email Body" rows="5" required></textarea>
                <button type="submit">🔍 Classify</button>
            </form>
            {% if result %}
            <div class="result {{ result.category }}">
                <strong>Predicted Category:</strong> {{ result.category }}<br>
                <strong>Confidence:</strong> {{ result.confidence }}%
            </div>
            {% endif %}
        </div>
        
        <div class="card">
            <div class="card-title">📋 Email History</div>
            <div style="max-height:400px; overflow-y:auto;">
                {% if emails %}
                <table>
                    <thead><tr><th>Subject</th><th>Predicted</th><th>Actual</th><th>Correct?</th><th>Action</th></tr></thead>
                    <tbody>
                        {% for email in emails %}
                        <tr>
                            <td>{{ email.subject[:40] }}{% if email.subject|length > 40 %}...{% endif %}</td>
                            <td><span class="category-badge" style="background: {{ get_color(email.predicted_category) }}">{{ email.predicted_category }}</span></td>
                            <td>{% if email.actual_category %}{{ email.actual_category }}{% else %}—{% endif %}</td>
                            <td>{% if email.was_correct %}✅{% elif email.was_correct == False %}❌{% else %}⏳{% endif %}</td>
                            <td>
                                {% if not email.feedback_given %}
                                <button onclick="showFeedbackForm({{ email.id }}, '{{ email.predicted_category }}')" class="feedback-btn">📝 Feedback</button>
                                {% else %}
                                <span style="color:#4CAF50;">✓ Learned</span>
                                {% endif %}
                            </td>
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
                {% else %}
                <p style="color:#888; text-align:center;">No emails yet. Start classifying!</p>
                {% endif %}
            </div>
        </div>
    </div>
    
    <div id="feedbackModal" style="display:none; position:fixed; top:0; left:0; width:100%; height:100%; background:rgba(0,0,0,0.8); justify-content:center; align-items:center;">
        <div style="background:#16213e; padding:30px; border-radius:15px; width:400px;">
            <h3 style="color:#667eea;">Provide Feedback</h3>
            <p id="feedbackEmail"></p>
            <form id="feedbackForm" method="POST" action="/feedback">
                <input type="hidden" name="email_id" id="feedbackEmailId">
                <select name="correct_category" style="width:100%; padding:10px; margin:10px 0; background:#0f3460; color:white;">
                    <option value="Work">Work</option>
                    <option value="Personal">Personal</option>
                    <option value="Promotion">Promotion</option>
                    <option value="Spam">Spam</option>
                    <option value="Social">Social</option>
                </select>
                <button type="submit" style="width:100%;">Submit Feedback</button>
                <button type="button" onclick="closeModal()" style="width:100%; margin-top:10px; background:#f44336;">Cancel</button>
            </form>
        </div>
    </div>
    
    <script>
        function showFeedbackForm(emailId, predictedCategory) {
            document.getElementById('feedbackEmailId').value = emailId;
            document.getElementById('feedbackEmail').innerHTML = `Predicted: <strong>${predictedCategory}</strong><br>What is the correct category?`;
            document.getElementById('feedbackModal').style.display = 'flex';
        }
        function closeModal() { document.getElementById('feedbackModal').style.display = 'none'; }
    </script>
</body>
</html>
'''

# ============ ROUTES ============
@app.route('/', methods=['GET', 'POST'])
@login_required
def dashboard():
    result = None
    if request.method == 'POST':
        subject = request.form.get('subject', '')
        body = request.form.get('body', '')
        text = f"{subject} {body}"
        category, confidence = classifier.predict(text)
        email = Email(user_id=current_user.id, sender='manual@input', subject=subject, body=body, predicted_category=category, confidence=int(confidence * 100))
        db.session.add(email)
        db.session.commit()
        result = {'category': category, 'confidence': int(confidence * 100)}
    
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(50).all()
    all_emails = Email.query.filter_by(user_id=current_user.id).all()
    correct_count = sum(1 for e in all_emails if e.was_correct == True)
    feedback_count = sum(1 for e in all_emails if e.feedback_given)
    total_with_feedback = sum(1 for e in all_emails if e.actual_category is not None)
    stats = {'total': len(all_emails), 'accuracy': int((correct_count / total_with_feedback * 100)) if total_with_feedback > 0 else 0, 'feedback': feedback_count, 'learning': len(classifier.load_feedback_data())}
    return render_template_string(DASHBOARD_TEMPLATE, result=result, emails=emails, stats=stats)

@app.route('/analytics')
@login_required
def analytics():
    emails = Email.query.filter_by(user_id=current_user.id).all()
    if not emails:
        return render_template_string(ANALYTICS_TEMPLATE, charts={}, has_data=False, summary={})
    
    category_counts = Counter(e.predicted_category for e in emails)
    fig1 = go.Figure(data=[go.Pie(labels=list(category_counts.keys()), values=list(category_counts.values()), hole=0.4)])
    fig1.update_layout(title="Category Distribution", template="plotly_dark")
    
    dates = [e.created_at.date() for e in emails]
    date_counts = Counter(dates)
    sorted_dates = sorted(date_counts.keys())
    fig2 = go.Figure(data=[go.Scatter(x=sorted_dates, y=[date_counts[d] for d in sorted_dates], mode='lines+markers')])
    fig2.update_layout(title="Email Volume Over Time", template="plotly_dark")
    
    confidences = [e.confidence for e in emails]
    fig3 = go.Figure(data=[go.Histogram(x=confidences, nbinsx=20)])
    fig3.update_layout(title="Confidence Distribution", template="plotly_dark")
    
    correct_counts, total_counts = Counter(), Counter()
    for e in emails:
        total_counts[e.predicted_category] += 1
        if e.was_correct:
            correct_counts[e.predicted_category] += 1
    categories = list(total_counts.keys())
    accuracy_vals = [correct_counts.get(cat, 0) / total_counts.get(cat, 1) * 100 for cat in categories]
    fig4 = go.Figure(data=[go.Bar(x=categories, y=accuracy_vals)])
    fig4.update_layout(title="Category-wise Accuracy", template="plotly_dark")
    
    charts = {
        'pie': json.dumps(fig1, cls=plotly.utils.PlotlyJSONEncoder),
        'line': json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder),
        'histogram': json.dumps(fig3, cls=plotly.utils.PlotlyJSONEncoder),
        'bar': json.dumps(fig4, cls=plotly.utils.PlotlyJSONEncoder)
    }
    
    feedback_emails = [e for e in emails if e.feedback_given]
    correct_feedback = [e for e in feedback_emails if e.was_correct]
    summary = {
        'total_emails': len(emails),
        'avg_confidence': sum(e.confidence for e in emails) / len(emails),
        'accuracy': len(correct_feedback) / len(feedback_emails) * 100 if feedback_emails else 0,
        'feedback_rate': len(feedback_emails) / len(emails) * 100,
        'top_category': max(category_counts.items(), key=lambda x: x[1])[0] if category_counts else 'None'
    }
    
    return render_template_string(ANALYTICS_TEMPLATE, charts=charts, summary=summary, has_data=True)

@app.route('/api/docs')
@login_required
def api_docs():
    return render_template_string(API_DOCS_TEMPLATE)

@app.route('/api/v1/classify', methods=['POST'])
@login_required
def api_classify():
    data = request.get_json()
    if not data or 'subject' not in data or 'body' not in data:
        return jsonify({'error': 'Missing subject or body'}), 400
    text = f"{data['subject']} {data['body']}"
    category, confidence = classifier.predict(text)
    email = Email(user_id=current_user.id, sender=data.get('sender', 'api@request'), subject=data['subject'], body=data['body'], predicted_category=category, confidence=int(confidence * 100))
    db.session.add(email)
    db.session.commit()
    return jsonify({'success': True, 'email_id': email.id, 'category': category, 'confidence': int(confidence * 100)})

@app.route('/api/v1/feedback', methods=['POST'])
@login_required
def api_feedback():
    data = request.get_json()
    if not data or 'email_id' not in data or 'correct_category' not in data:
        return jsonify({'error': 'Missing email_id or correct_category'}), 400
    email = Email.query.get(data['email_id'])
    if not email or email.user_id != current_user.id:
        return jsonify({'error': 'Email not found'}), 404
    text = f"{email.subject} {email.body}"
    classifier.add_feedback(text, email.predicted_category, data['correct_category'])
    email.actual_category = data['correct_category']
    email.was_correct = (email.predicted_category == data['correct_category'])
    email.feedback_given = True
    db.session.commit()
    return jsonify({'success': True, 'message': 'Feedback recorded'})

@app.route('/api/v1/stats', methods=['GET'])
@login_required
def api_stats():
    emails = Email.query.filter_by(user_id=current_user.id).all()
    category_counts = Counter(e.predicted_category for e in emails)
    feedback_emails = [e for e in emails if e.feedback_given]
    correct_feedback = [e for e in feedback_emails if e.was_correct]
    return jsonify({
        'total_emails': len(emails),
        'category_distribution': dict(category_counts),
        'accuracy': len(correct_feedback) / len(feedback_emails) * 100 if feedback_emails else 0,
        'total_feedback': len(feedback_emails),
        'model_info': classifier.get_stats()
    })

@app.route('/api/v1/emails', methods=['GET'])
@login_required
def api_emails():
    limit = request.args.get('limit', 50, type=int)
    emails = Email.query.filter_by(user_id=current_user.id).order_by(Email.created_at.desc()).limit(limit).all()
    return jsonify({'emails': [{'id': e.id, 'subject': e.subject, 'sender': e.sender, 'predicted_category': e.predicted_category, 'confidence': e.confidence, 'was_correct': e.was_correct, 'created_at': e.created_at.isoformat()} for e in emails]})

@app.route('/feedback', methods=['POST'])
@login_required
def feedback():
    email_id = request.form.get('email_id')
    correct_category = request.form.get('correct_category')
    email = Email.query.get(email_id)
    if email and email.user_id == current_user.id:
        text = f"{email.subject} {email.body}"
        classifier.add_feedback(text, email.predicted_category, correct_category)
        email.actual_category = correct_category
        email.was_correct = (email.predicted_category == correct_category)
        email.feedback_given = True
        db.session.commit()
        flash('Thank you! The model will learn from this feedback.', 'success')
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
    <!DOCTYPE html><html><head><title>Login</title>
    <style>body{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);font-family:'Segoe UI',sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;}
    .box{background:white;padding:40px;border-radius:15px;width:350px;}
    input{width:100%;padding:12px;margin:10px 0;border:1px solid #ddd;border-radius:8px;}
    button{width:100%;padding:12px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;border:none;border-radius:8px;cursor:pointer;}
    .link{text-align:center;margin-top:20px;}a{color:#667eea;}</style>
    <body><div class="box"><h2>🔐 Login</h2>
    <form method="POST"><input name="username" placeholder="Username"><input type="password" name="password" placeholder="Password"><button type="submit">Login</button></form>
    <div class="link"><a href="{{ url_for('register') }}">Create Account</a></div></div></body></html>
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
    <style>body{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);font-family:'Segoe UI',sans-serif;display:flex;justify-content:center;align-items:center;height:100vh;}
    .box{background:white;padding:40px;border-radius:15px;width:350px;}
    input{width:100%;padding:12px;margin:10px 0;border:1px solid #ddd;border-radius:8px;}
    button{width:100%;padding:12px;background:#4CAF50;color:white;border:none;border-radius:8px;cursor:pointer;}
    .link{text-align:center;margin-top:20px;}a{color:#4CAF50;}</style>
    <body><div class="box"><h2>📝 Register</h2>
    <form method="POST"><input name="username" placeholder="Username"><input name="email" placeholder="Email"><input type="password" name="password" placeholder="Password"><button type="submit">Register</button></form>
    <div class="link"><a href="{{ url_for('login') }}">Back to Login</a></div></div></body></html>
    ''')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ============ MAIN ============
if __name__ == '__main__':
    print("=" * 50)
    print("🚀 COMPLETE Email Categorizer System")
    print("📊 Analytics: http://localhost:5000/analytics")
    print("📚 API Docs: http://localhost:5000/api/docs")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)