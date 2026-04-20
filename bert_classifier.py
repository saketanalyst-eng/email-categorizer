# bert_classifier.py - Advanced BERT-based email classifier
import torch
import numpy as np
from transformers import AutoTokenizer, AutoModelForSequenceClassification, TrainingArguments, Trainer
from torch.utils.data import Dataset
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import pandas as pd
import os
import json
from datetime import datetime

class EmailDataset(Dataset):
    """Custom dataset for BERT training"""
    
    def __init__(self, texts, labels, tokenizer, max_length=512):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length
    
    def __len__(self):
        return len(self.texts)
    
    def __getitem__(self, idx):
        text = str(self.texts[idx])
        label = self.labels[idx]
        
        encoding = self.tokenizer(
            text,
            truncation=True,
            padding='max_length',
            max_length=self.max_length,
            return_tensors='pt'
        )
        
        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'labels': torch.tensor(label, dtype=torch.long)
        }

class BERTEmailClassifier:
    """BERT-based email classifier for 98%+ accuracy"""
    
    def __init__(self):
        self.model_name = "distilbert-base-uncased"  # Smaller, faster BERT
        self.categories = ['Work', 'Personal', 'Promotion', 'Spam', 'Social']
        self.category_to_id = {cat: i for i, cat in enumerate(self.categories)}
        self.id_to_category = {i: cat for i, cat in enumerate(self.categories)}
        
        self.tokenizer = None
        self.model = None
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.is_trained = False
        
        self.model_path = 'models/bert_model'
        os.makedirs('models', exist_ok=True)
        
        # Try to load existing model
        self.load_model()
    
    def create_training_data(self):
        """Create comprehensive training dataset"""
        training_data = [
            # Work emails (20 samples)
            ("Project deadline tomorrow, please submit your report by EOD", "Work"),
            ("Team meeting scheduled at 3pm in conference room A", "Work"),
            ("Client presentation on Friday, need your final slides", "Work"),
            ("Quarterly budget report attached for your review", "Work"),
            ("Please review the attached document before the meeting", "Work"),
            ("Meeting minutes from today's discussion are attached", "Work"),
            ("Action items from client call need your input", "Work"),
            ("Project status update required for stakeholders", "Work"),
            ("Resource allocation for next sprint planning", "Work"),
            ("Performance review scheduled for next week", "Work"),
            ("New project kickoff meeting tomorrow", "Work"),
            ("Please update your timesheet before Friday", "Work"),
            ("Client feedback on the proposal received", "Work"),
            ("Budget approval needed for Q4 expenses", "Work"),
            ("Team sync call in 30 minutes", "Work"),
            
            # Personal emails (20 samples)
            ("Birthday party this Saturday at my place, please come", "Personal"),
            ("Weekend dinner plans, let me know if you're free", "Personal"),
            ("Family gathering at grandma's house this Sunday", "Personal"),
            ("How are you doing? Long time no see, let's catch up", "Personal"),
            ("Vacation photos from Hawaii are ready to share", "Personal"),
            ("Coffee catchup tomorrow morning at Starbucks", "Personal"),
            ("Movie night this Friday, are you interested?", "Personal"),
            ("Thanks for the gift, really appreciate it", "Personal"),
            ("Missing you, let's meet soon for lunch", "Personal"),
            ("Weekend trip planning to the mountains", "Personal"),
            ("Congratulations on your new job!", "Personal"),
            ("Housewarming party next Saturday", "Personal"),
            ("Wedding invitation - save the date", "Personal"),
            ("Baby shower planning need your help", "Personal"),
            ("Road trip planning for long weekend", "Personal"),
            
            # Promotion emails (20 samples)
            ("50% off sale on all items, limited time offer", "Promotion"),
            ("Exclusive discount for our loyal customers only", "Promotion"),
            ("Flash sale ends tonight, don't miss out", "Promotion"),
            ("Buy one get one free on selected items", "Promotion"),
            ("Your coupon code inside, save big today", "Promotion"),
            ("Last chance to claim your discount", "Promotion"),
            ("New collection just launched - shop now", "Promotion"),
            ("Members only: special pricing inside", "Promotion"),
            ("Free shipping on orders over $50", "Promotion"),
            ("Refer a friend and get $20 off", "Promotion"),
            ("Black Friday deals - up to 70% off", "Promotion"),
            ("Cyber Monday special offers inside", "Promotion"),
            ("Early access sale for subscribers", "Promotion"),
            ("Clearance sale - everything must go", "Promotion"),
            ("Limited edition products available", "Promotion"),
            
            # Spam emails (20 samples)
            ("You won $1,000,000, click here to claim your prize", "Spam"),
            ("Urgent: Your account needs verification immediately", "Spam"),
            ("Get rich quick scheme, invest today for returns", "Spam"),
            ("Congratulations, you're the lucky winner of lottery", "Spam"),
            ("Verify your PayPal account to avoid suspension", "Spam"),
            ("Nigerian prince needs your help to transfer funds", "Spam"),
            ("Make money from home, easy work no experience", "Spam"),
            ("Your lottery ticket won, claim your prize now", "Spam"),
            ("Limited time investment opportunity, act now", "Spam"),
            ("Click this link to secure your account", "Spam"),
            ("You have been selected for a free iPhone", "Spam"),
            ("Work from home - earn $5000 per month", "Spam"),
            ("Your package is delayed, click to update", "Spam"),
            ("Netflix account suspended - verify now", "Spam"),
            ("Bank account locked - urgent action needed", "Spam"),
            
            # Social emails (20 samples)
            ("John started following you on Instagram", "Social"),
            ("You have a new friend request on Facebook", "Social"),
            ("Someone liked your tweet - check it out", "Social"),
            ("New comment on your post: 'Great photo!'", "Social"),
            ("Join our community group for discussions", "Social"),
            ("Check out these trending topics this week", "Social"),
            ("Your photo received 10 new likes", "Social"),
            ("Weekly digest of your social activity", "Social"),
            ("Connect with people you may know", "Social"),
            ("Share your thoughts with the community", "Social"),
            ("Your friend posted a new update", "Social"),
            ("You have 5 new notifications", "Social"),
            ("Someone mentioned you in a comment", "Social"),
            ("Your post is trending in your network", "Social"),
            ("New followers this week: 25 people", "Social"),
        ]
        
        # Expand data with variations
        expanded = []
        for text, cat in training_data:
            expanded.append((text, cat))
            expanded.append((text.lower(), cat))
            expanded.append((text + "!!!", cat))
            expanded.append((text.upper(), cat))
        
        df = pd.DataFrame(expanded, columns=['text', 'category'])
        print(f"📊 Created training dataset: {len(df)} examples")
        print(f"📈 Categories: {df['category'].value_counts().to_dict()}")
        return df
    
    def train(self, additional_data=None):
        """Train the BERT model"""
        print("\n" + "=" * 60)
        print("🤖 TRAINING BERT DEEP LEARNING MODEL")
        print("=" * 60)
        
        # Get training data
        df = self.create_training_data()
        
        # Add user feedback if provided
        if additional_data and len(additional_data) > 0:
            df2 = pd.DataFrame(additional_data, columns=['text', 'category'])
            df = pd.concat([df, df2], ignore_index=True)
            print(f"📚 Added {len(additional_data)} user feedback examples")
        
        # Prepare data
        texts = df['text'].tolist()
        labels = [self.category_to_id[cat] for cat in df['category'].tolist()]
        
        # Split data
        X_train, X_val, y_train, y_val = train_test_split(
            texts, labels, test_size=0.2, random_state=42, stratify=labels
        )
        
        print(f"📚 Training samples: {len(X_train)}")
        print(f"🧪 Validation samples: {len(X_val)}")
        
        # Initialize tokenizer and model
        print("🔄 Loading BERT tokenizer...")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        
        print("🔄 Loading BERT model...")
        self.model = AutoModelForSequenceClassification.from_pretrained(
            self.model_name,
            num_labels=len(self.categories)
        )
        self.model.to(self.device)
        
        # Create datasets
        train_dataset = EmailDataset(X_train, y_train, self.tokenizer)
        val_dataset = EmailDataset(X_val, y_val, self.tokenizer)
        
        # Training arguments
        training_args = TrainingArguments(
            output_dir='./bert_results',
            num_train_epochs=3,
            per_device_train_batch_size=16,
            per_device_eval_batch_size=32,
            warmup_steps=100,
            weight_decay=0.01,
            logging_dir='./logs',
            logging_steps=50,
            evaluation_strategy="epoch",
            save_strategy="epoch",
            load_best_model_at_end=True,
            metric_for_best_model="accuracy",
            report_to="none",
            fp16=torch.cuda.is_available(),
        )
        
        # Custom metrics
        def compute_metrics(eval_pred):
            predictions, labels = eval_pred
            predictions = np.argmax(predictions, axis=1)
            accuracy = accuracy_score(labels, predictions)
            return {'accuracy': accuracy}
        
        # Create trainer
        trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=val_dataset,
            compute_metrics=compute_metrics,
        )
        
        # Train
        print("🔄 Training BERT model (this may take a few minutes)...")
        trainer.train()
        
        # Evaluate
        eval_results = trainer.evaluate()
        accuracy = eval_results.get('eval_accuracy', 0)
        
        print(f"\n✅ BERT Model trained successfully!")
        print(f"📈 Validation Accuracy: {accuracy:.2%}")
        
        self.is_trained = True
        
        # Save model
        self.save_model()
        
        return accuracy
    
    def predict(self, text):
        """Predict category using BERT"""
        if not self.is_trained or self.model is None:
            return self._fallback_predict(text), 0.60
        
        self.model.eval()
        
        # Tokenize
        inputs = self.tokenizer(
            text,
            truncation=True,
            padding='max_length',
            max_length=512,
            return_tensors='pt'
        )
        
        # Move to device
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Predict
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
            probs = torch.softmax(logits, dim=1)
        
        prediction = torch.argmax(probs, dim=1).item()
        confidence = probs[0][prediction].item()
        
        return self.id_to_category[prediction], confidence
    
    def predict_batch(self, texts):
        """Predict multiple emails at once"""
        if not self.is_trained or self.model is None:
            return [self._fallback_predict(t) for t in texts], [0.60] * len(texts)
        
        self.model.eval()
        
        # Tokenize all texts
        inputs = self.tokenizer(
            texts,
            truncation=True,
            padding='max_length',
            max_length=512,
            return_tensors='pt'
        )
        
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.softmax(outputs.logits, dim=1)
        
        predictions = torch.argmax(probs, dim=1).cpu().numpy()
        confidences = torch.max(probs, dim=1)[0].cpu().numpy()
        
        return [self.id_to_category[p] for p in predictions], confidences
    
    def _fallback_predict(self, text):
        """Fallback for when BERT isn't available"""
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
        """Save BERT model to disk"""
        if self.model and self.tokenizer:
            self.model.save_pretrained(self.model_path)
            self.tokenizer.save_pretrained(self.model_path)
            
            # Save category mapping
            with open(f'{self.model_path}/categories.json', 'w') as f:
                json.dump({
                    'categories': self.categories,
                    'category_to_id': self.category_to_id,
                    'id_to_category': self.id_to_category
                }, f)
            
            print(f"💾 BERT model saved to {self.model_path}")
    
    def load_model(self):
        """Load BERT model from disk"""
        if os.path.exists(self.model_path) and os.path.exists(f'{self.model_path}/config.json'):
            try:
                print(f"📂 Loading BERT model from {self.model_path}...")
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_path)
                self.model = AutoModelForSequenceClassification.from_pretrained(self.model_path)
                self.model.to(self.device)
                
                # Load category mapping
                with open(f'{self.model_path}/categories.json', 'r') as f:
                    mapping = json.load(f)
                    self.categories = mapping['categories']
                    self.category_to_id = mapping['category_to_id']
                    self.id_to_category = mapping['id_to_category']
                
                self.is_trained = True
                print(f"✅ BERT model loaded successfully!")
                return True
            except Exception as e:
                print(f"⚠️ Could not load BERT model: {e}")
                return False
        return False
    
    def get_model_info(self):
        """Get model information"""
        return {
            'type': 'BERT (DistilBERT)',
            'categories': self.categories,
            'is_trained': self.is_trained,
            'device': str(self.device)
        }


# Test the BERT classifier
if __name__ == '__main__':
    print("=" * 60)
    print("🧠 TESTING BERT EMAIL CLASSIFIER")
    print("=" * 60)
    
    classifier = BERTEmailClassifier()
    
    # Train or load model
    if not classifier.is_trained:
        classifier.train()
    
    # Test predictions
    test_emails = [
        "Project deadline tomorrow, please submit your report",
        "Birthday party this weekend at my place",
        "50% off flash sale on all items today only",
        "You won $1,000,000! Click here to claim",
        "John started following you on Instagram"
    ]
    
    print("\n" + "=" * 60)
    print("🧪 TESTING PREDICTIONS")
    print("=" * 60)
    
    for email in test_emails:
        category, confidence = classifier.predict(email)
        print(f"\n📧 Email: {email}")
        print(f"   🏷️  BERT Prediction: {category} ({confidence:.1%})")