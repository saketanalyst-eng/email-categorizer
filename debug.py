import imaplib

# Replace with your Outlook credentials
EMAIL = "psaket755@outlook.com"  # Your Outlook email
PASSWORD = "@Saket@123"  # Your regular Outlook password

print("Testing Outlook connection...")
print(f"Email: {EMAIL}")

try:
    # Connect to Outlook server
    mail = imaplib.IMAP4_SSL("outlook.office365.com", 993)
    mail.login(EMAIL, PASSWORD)
    print("✅ SUCCESS! Connected to Outlook!")
    mail.logout()
except Exception as e:
    print(f"❌ Failed: {e}")