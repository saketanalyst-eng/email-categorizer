# feedback_classifier.py - ML Classifier that learns from user feedback
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import joblib
import os
from datetime import datetime
import pickle

class FeedbackLearningClassifier:
    """ML Classifier that improves from user feedback"""
    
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
        """Create initial training dataset"""
        training_data = [
            # Work emails
            ("Project deadline tomorrow, please submit your report", "Work"),
            ("Team meeting scheduled at 3pm in conference room", "Work"),
            ("Client presentation on Friday, need your slides", "Work"),
            ("Quarterly budget report attached for review", "Work"),
            ("Please review the attached document before EOD", "Work"),
            ("Meeting minutes from today's discussion", "Work"),
            
            # Personal emails
            ("Birthday party this Saturday at my place", "Personal"),
            ("Weekend dinner plans, let me know if you're free", "Personal"),
            ("Family gathering at grandma's house", "Personal"),
            ("How are you doing? Long time no see!", "Personal"),
            ("Vacation photos from Hawaii are ready", "Personal"),
            ("Coffee catchup tomorrow morning?", "Personal"),
            
            # Promotion emails
            ("50% off sale on all items, limited time offer", "Promotion"),
            ("Exclusive discount for our loyal customers", "Promotion"),
            ("Flash sale ends tonight, don't miss out", "Promotion"),
            ("Buy one get one free on selected items", "Promotion"),
            ("Your coupon code inside, save big today", "Promotion"),
            ("Last chance to claim your discount", "Promotion"),
            
            # Spam emails
            ("You won $1,000,000, click here to claim", "Spam"),
            ("Urgent: Your account needs verification", "Spam"),
            ("Get rich quick scheme, invest today", "Spam"),
            ("Congratulations, you're the lucky winner", "Spam"),
            ("Verify your PayPal account immediately", "Spam"),
            ("Nigerian prince needs your help", "Spam"),
            
            # Social emails
            ("John started following you on Instagram", "Social"),
            ("You have a new friend request on Facebook", "Social"),
            ("Someone liked your tweet", "Social"),
            ("New comment on your post", "Social"),
            ("Join our community group", "Social"),
            ("Check out these trending topics", "Social"),
        ]
        
        # Expand data with variations
        expanded = []
        for text, cat in training_data:
            expanded.append((text, cat))
            expanded.append((text.lower(), cat))
            expanded.append((text + "!!!", cat))
        
        df = pd.DataFrame(expanded, columns=['text', 'category'])
        print(f"📊 Base training data: {len(df)} examples")
        return df
    
    def load_feedback_data(self):
        """Load user feedback data"""
        if os.path.exists(self.feedback_path):
            with open(self.feedback_path, 'rb') as f:
                return pickle.load(f)
        return []
    
    def save_feedback_data(self, feedback_data):
        """Save user feedback data"""
        with open(self.feedback_path, 'wb') as f:
            pickle.dump(feedback_data, f)
    
    def add_feedback(self, email_text, predicted_category, correct_category):
        """Add user feedback for learning"""
        feedback_data = self.load_feedback_data()
        
        feedback_data.append({
            'text': email_text,
            'predicted': predicted_category,
            'correct': correct_category,
            'timestamp': datetime.now().isoformat()
        })
        
        self.save_feedback_data(feedback_data)
        print(f"📝 Feedback recorded. Total: {len(feedback_data)} samples")
        
        # Retrain if we have enough new feedback (every 10 corrections)
        if len(feedback_data) % 10 == 0:
            print("🔄 Enough feedback collected! Retraining model...")
            self.retrain_with_feedback()
        
        return len(feedback_data)
    
    def retrain_with_feedback(self):
        """Retrain model incorporating user feedback"""
        print("\n" + "=" * 50)
        print("🔄 RETRAINING MODEL WITH USER FEEDBACK")
        print("=" * 50)
        
        # Get base training data
        df = self.create_base_training_data()
        
        # Add feedback data
        feedback_data = self.load_feedback_data()
        if feedback_data:
            feedback_df = pd.DataFrame([
                {'text': fb['text'], 'category': fb['correct']} 
                for fb in feedback_data
            ])
            df = pd.concat([df, feedback_df], ignore_index=True)
            print(f"📚 Added {len(feedback_data)} feedback samples")
        
        # Remove duplicates
        df = df.drop_duplicates(subset=['text'])
        print(f"📊 Total training samples: {len(df)}")
        
        # Split data
        X = df['text'].values
        y = df['category'].values
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        # Train new model
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),
            stop_words='english'
        )
        
        X_train_features = self.vectorizer.fit_transform(X_train)
        X_test_features = self.vectorizer.transform(X_test)
        
        self.classifier = RandomForestClassifier(
            n_estimators=100,
            max_depth=20,
            random_state=42,
            n_jobs=-1
        )
        
        self.classifier.fit(X_train_features, y_train)
        
        # Evaluate
        y_pred = self.classifier.predict(X_test_features)
        accuracy = accuracy_score(y_test, y_pred)
        
        print(f"✅ Model retrained! New accuracy: {accuracy:.2%}")
        
        self.is_trained = True
        self.save_model()
        
        return accuracy
    
    def predict(self, text):
        """Predict category for email"""
        if not self.is_trained or self.classifier is None:
            return self._fallback_predict(text), 0.60
        
        features = self.vectorizer.transform([text])
        prediction = self.classifier.predict(features)[0]
        probabilities = self.classifier.predict_proba(features)[0]
        confidence = max(probabilities)
        
        return prediction, confidence
    
    def _fallback_predict(self, text):
        """Fallback prediction"""
        text_lower = text.lower()
        if any(w in text_lower for w in ['project', 'meeting', 'deadline', 'report']):
            return 'Work'
        if any(w in text_lower for w in ['birthday', 'dinner', 'weekend', 'family']):
            return 'Personal'
        if any(w in text_lower for w in ['sale', 'offer', 'discount', 'deal']):
            return 'Promotion'
        if any(w in text_lower for w in ['won', 'prize', 'lottery', 'winner']):
            return 'Spam'
        return 'Personal'
    
    def save_model(self):
        """Save model to disk"""
        if self.vectorizer and self.classifier:
            joblib.dump(self.vectorizer, self.vectorizer_path)
            joblib.dump(self.classifier, self.model_path)
            print(f"💾 Model saved")
    
    def load_model(self):
        """Load model from disk"""
        if os.path.exists(self.model_path) and os.path.exists(self.vectorizer_path):
            try:
                self.vectorizer = joblib.load(self.vectorizer_path)
                self.classifier = joblib.load(self.model_path)
                self.is_trained = True
                print(f"📂 Loaded existing model")
                return True
            except:
                return False
        return False
    
    def get_stats(self):
        """Get model statistics"""
        feedback_data = self.load_feedback_data()
        
        # Calculate feedback stats
        corrections = {}
        for fb in feedback_data:
            key = f"{fb['predicted']} → {fb['correct']}"
            corrections[key] = corrections.get(key, 0) + 1
        
        return {
            'total_feedback': len(feedback_data),
            'corrections': corrections,
            'is_trained': self.is_trained
        }


# Test the feedback learning
if __name__ == '__main__':
    print("=" * 60)
    print("🧠 TESTING FEEDBACK LEARNING CLASSIFIER")
    print("=" * 60)
    
    classifier = FeedbackLearningClassifier()
    
    # Initial training
    print("\n1️⃣ Training initial model...")
    classifier.retrain_with_feedback()
    
    # Test initial predictions
    test_email = "Project deadline tomorrow"
    category, confidence = classifier.predict(test_email)
    print(f"\n📧 Test: '{test_email}'")
    print(f"   Predicted: {category} ({confidence:.1%})")
    
    # Simulate user feedback (correcting a mistake)
    print("\n2️⃣ Simulating user feedback...")
    classifier.add_feedback(
        email_text="Flash sale 50% off today",
        predicted_category="Personal",  # Wrong prediction
        correct_category="Promotion"     # Correct category
    )
    
    # Test again after feedback
    print("\n3️⃣ Testing after feedback...")
    category, confidence = classifier.predict("Flash sale 50% off today")
    print(f"   New prediction: {category} ({confidence:.1%})")
    
    # Show stats
    stats = classifier.get_stats()
    print(f"\n📊 Feedback Statistics:")
    print(f"   Total feedback: {stats['total_feedback']}")
    print(f"   Corrections: {stats['corrections']}")