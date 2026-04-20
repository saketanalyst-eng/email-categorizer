from flask import Flask, render_template_string, request, redirect, url_for
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)

# Database setup
def init_db():
    """Create database and tables if they don't exist"""
    conn = sqlite3.connect('emails.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            body TEXT,
            category TEXT,
            confidence INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()
    print("✅ Database initialized")

# Initialize database when app starts
init_db()

# HTML Template with database features
HOME_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Email Categorizer Pro</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        
        .main-card {
            background: white;
            border-radius: 20px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }
        
        h1 {
            color: #333;
            text-align: center;
            margin-bottom: 10px;
        }
        
        .subtitle {
            text-align: center;
            color: #666;
            margin-bottom: 30px;
        }
        
        input, textarea {
            width: 100%;
            padding: 12px;
            margin: 10px 0;
            border: 1px solid #ddd;
            border-radius: 8px;
            font-size: 14px;
            font-family: inherit;
        }
        
        textarea {
            resize: vertical;
        }
        
        button {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 12px 30px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 16px;
            width: 100%;
            transition: transform 0.2s;
        }
        
        button:hover {
            transform: translateY(-2px);
        }
        
        .result {
            margin-top: 20px;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
            animation: fadeIn 0.5s;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(-10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .Work { background: linear-gradient(135deg, #2196F3, #1976D2); color: white; }
        .Personal { background: linear-gradient(135deg, #4CAF50, #388E3C); color: white; }
        .Promotion { background: linear-gradient(135deg, #FF9800, #F57C00); color: white; }
        .Social { background: linear-gradient(135deg, #9C27B0, #7B1FA2); color: white; }
        .Spam { background: linear-gradient(135deg, #f44336, #D32F2F); color: white; }
        
        .category-badge {
            display: inline-block;
            padding: 8px 20px;
            border-radius: 30px;
            font-size: 24px;
            font-weight: bold;
            margin: 10px;
        }
        
        .confidence {
            font-size: 18px;
            margin: 10px 0;
        }
        
        .history-section {
            background: white;
            border-radius: 20px;
            padding: 30px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
        }
        
        .history-section h2 {
            color: #333;
            margin-bottom: 20px;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
        }
        
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        
        th {
            background: #f5f5f5;
            font-weight: bold;
        }
        
        tr:hover {
            background: #f9f9f9;
        }
        
        .category-tag {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
        }
        
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            padding: 20px;
            border-radius: 15px;
            text-align: center;
        }
        
        .stat-number {
            font-size: 32px;
            font-weight: bold;
        }
        
        .stat-label {
            font-size: 14px;
            margin-top: 5px;
            opacity: 0.9;
        }
        
        .example-box {
            background: #f5f5f5;
            border-radius: 10px;
            padding: 20px;
            margin-top: 20px;
        }
        
        .example-box h3 {
            margin-bottom: 10px;
        }
        
        .example-item {
            display: inline-block;
            background: #e0e0e0;
            padding: 5px 10px;
            margin: 5px;
            border-radius: 5px;
            font-size: 12px;
            cursor: pointer;
            transition: background 0.2s;
        }
        
        .example-item:hover {
            background: #d0d0d0;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="main-card">
            <h1>📧 Email Categorization Pro</h1>
            <p class="subtitle">AI-Powered Email Classification with History</p>
            
            <form method="POST">
                <input type="text" name="subject" placeholder="📝 Email Subject" required>
                <textarea name="body" placeholder="📄 Email Body" rows="6" required></textarea>
                <button type="submit">🔍 Classify Email</button>
            </form>
            
            {% if result %}
            <div class="result {{ result.category }}">
                <div class="category-badge">{{ result.category }}</div>
                <div class="confidence">Confidence: <strong>{{ result.confidence }}%</strong></div>
                <p>{{ result.message }}</p>
            </div>
            {% endif %}
            
            <div class="example-box">
                <h3>📝 Quick Examples (click to try):</h3>
                <span class="example-item" onclick="fillExample('work')">💼 Work Email</span>
                <span class="example-item" onclick="fillExample('personal')">💝 Personal Email</span>
                <span class="example-item" onclick="fillExample('promotion')">🛍️ Promotion</span>
                <span class="example-item" onclick="fillExample('spam')">⚠️ Spam</span>
                <span class="example-item" onclick="fillExample('social')">📱 Social</span>
            </div>
        </div>
        
        <div class="history-section">
            <h2>📊 Your Email History</h2>
            
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-number">{{ stats.total }}</div>
                    <div class="stat-label">Total Emails</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ stats.work }}</div>
                    <div class="stat-label">Work</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ stats.personal }}</div>
                    <div class="stat-label">Personal</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ stats.promotion }}</div>
                    <div class="stat-label">Promotion</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">{{ stats.spam }}</div>
                    <div class="stat-label">Spam</div>
                </div>
            </div>
            
            {% if emails %}
            <table>
                <thead>
                    <tr>
                        <th>Subject</th>
                        <th>Category</th>
                        <th>Confidence</th>
                        <th>Date</th>
                    </tr>
                </thead>
                <tbody>
                    {% for email in emails %}
                    <tr>
                        <td>{{ email[0][:50] }}{% if email[0]|length > 50 %}...{% endif %}</td>
                        <td><span class="category-tag" style="background: {{ get_color(email[1]) }}; color: white;">{{ email[1] }}</span></td>
                        <td>{{ email[2] }}%</td>
                        <td>{{ email[3] }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p style="text-align: center; color: #999;">No emails classified yet. Try the form above!</p>
            {% endif %}
        </div>
    </div>
    
    <script>
        function fillExample(type) {
            const examples = {
                work: {
                    subject: "Project Deadline Update",
                    body: "Please review the quarterly report and submit your feedback by Friday. The client is expecting our presentation next week."
                },
                personal: {
                    subject: "Birthday Party Invitation",
                    body: "Hey! Join us this Saturday for my birthday celebration. There will be cake, music, and lots of fun! Let me know if you can make it."
                },
                promotion: {
                    subject: "🔥 Flash Sale - 50% OFF!",
                    body: "Limited time offer! Get 50% off on all items. Use code FLASH50 at checkout. Offer ends tonight!"
                },
                spam: {
                    subject: "CONGRATULATIONS! YOU WON!",
                    body: "You have been selected as the winner of $1,000,000! Click here to claim your prize immediately."
                },
                social: {
                    subject: "New follower notification",
                    body: "JohnDoe started following you on Instagram. Check out their profile and follow back!"
                }
            };
            
            const example = examples[type];
            if (example) {
                document.querySelector('input[name="subject"]').value = example.subject;
                document.querySelector('textarea[name="body"]').value = example.body;
            }
        }
    </script>
</body>
</html>
'''

def classify_email(subject, body):
    """Smart email classification"""
    text = f"{subject} {body}".lower()
    
    # Keywords for each category
    keywords = {
        'Work': ['project', 'meeting', 'deadline', 'report', 'client', 'budget', 'presentation', 'task', 'review', 'submission'],
        'Personal': ['birthday', 'dinner', 'weekend', 'family', 'friend', 'coffee', 'lunch', 'party', 'celebration', 'invitation'],
        'Promotion': ['sale', 'offer', 'discount', 'deal', 'coupon', 'promotion', 'free', 'buy', 'limited', 'exclusive'],
        'Spam': ['won', 'prize', 'lottery', 'winner', 'million', 'click here', 'verify', 'urgent', 'congratulations', 'claim'],
        'Social': ['facebook', 'twitter', 'instagram', 'linkedin', 'follow', 'like', 'share', 'comment', 'post', 'notification']
    }
    
    # Calculate scores
    scores = {}
    for category, words in keywords.items():
        scores[category] = sum(1 for word in words if word in text)
    
    # Get best category
    category = max(scores, key=scores.get)
    
    # Calculate confidence (0-100)
    total_score = sum(scores.values())
    if total_score > 0:
        confidence = min(95, int((scores[category] / total_score) * 80 + 20))
    else:
        confidence = 50
        category = 'Personal'  # Default for unknown
    
    # Messages
    messages = {
        'Work': "📋 Work email detected. Added to Work folder. Don't forget to follow up!",
        'Personal': "💝 Personal email. Filed under Personal. Stay connected!",
        'Promotion': "🛍️ Marketing promotion detected. Sent to Promotions folder.",
        'Spam': "⚠️ Suspicious content detected. Moved to Spam folder.",
        'Social': "📱 Social media notification. Added to Social folder."
    }
    
    return category, confidence, messages.get(category, "Email categorized successfully!")

def get_category_color(category):
    """Return color for category tag"""
    colors = {
        'Work': '#2196F3',
        'Personal': '#4CAF50',
        'Promotion': '#FF9800',
        'Spam': '#f44336',
        'Social': '#9C27B0'
    }
    return colors.get(category, '#666')

# Add color function to template context
app.jinja_env.globals.update(get_color=get_category_color)

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        subject = request.form.get('subject', '')
        body = request.form.get('body', '')
        
        if subject and body:
            category, confidence, message = classify_email(subject, body)
            
            # Save to database
            conn = sqlite3.connect('emails.db')
            c = conn.cursor()
            c.execute('INSERT INTO emails (subject, body, category, confidence) VALUES (?, ?, ?, ?)',
                      (subject, body, category, confidence))
            conn.commit()
            conn.close()
            
            result = {
                'category': category,
                'confidence': confidence,
                'message': message
            }
        else:
            result = None
    else:
        result = None
    
    # Get all emails from database
    conn = sqlite3.connect('emails.db')
    c = conn.cursor()
    c.execute('SELECT subject, category, confidence, datetime(created_at, "localtime") FROM emails ORDER BY created_at DESC LIMIT 50')
    emails = c.fetchall()
    conn.close()
    
    # Calculate statistics
    conn = sqlite3.connect('emails.db')
    c = conn.cursor()
    
    stats = {
        'total': 0,
        'work': 0,
        'personal': 0,
        'promotion': 0,
        'spam': 0,
        'social': 0
    }
    
    c.execute('SELECT category, COUNT(*) FROM emails GROUP BY category')
    for category, count in c.fetchall():
        stats['total'] += count
        if category.lower() == 'work':
            stats['work'] = count
        elif category.lower() == 'personal':
            stats['personal'] = count
        elif category.lower() == 'promotion':
            stats['promotion'] = count
        elif category.lower() == 'spam':
            stats['spam'] = count
        elif category.lower() == 'social':
            stats['social'] = count
    
    conn.close()
    
    return render_template_string(HOME_TEMPLATE, result=result, emails=emails, stats=stats)

if __name__ == '__main__':
    print("=" * 50)
    print("🚀 Email Categorizer Pro is running!")
    print("📱 Open http://localhost:5000 in your browser")
    print("=" * 50)
    app.run(debug=True, port=5000)