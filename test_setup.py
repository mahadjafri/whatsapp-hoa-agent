"""
Setup verification script
Run this to verify your configuration before starting the bot
"""
import os
import sys


def check_file_exists(filepath, description):
    """Check if a file exists"""
    exists = os.path.exists(filepath)
    status = "✓" if exists else "✗"
    print(f"{status} {description}: {filepath}")
    return exists


def check_env_var(var_name, description):
    """Check if an environment variable is set"""
    from dotenv import load_dotenv
    load_dotenv()

    value = os.getenv(var_name)
    is_set = value is not None and value != "" and not value.startswith("your_")
    status = "✓" if is_set else "✗"

    if is_set:
        # Show partial value for security
        if len(value) > 10:
            display_value = value[:8] + "..." + value[-4:]
        else:
            display_value = value[:4] + "..."
        print(f"{status} {description}: {display_value}")
    else:
        print(f"{status} {description}: NOT SET")

    return is_set


def test_google_sheets():
    """Test Google Sheets connection"""
    try:
        print("\nTesting Google Sheets connection...")
        from src.sheets_db import SheetsDB

        db = SheetsDB()
        print("✓ Successfully connected to Google Sheets")
        print(f"✓ Pending sheet: {db.pending_sheet.title}")
        print(f"✓ Finalized sheet: {db.finalized_sheet.title}")
        return True
    except Exception as e:
        print(f"✗ Google Sheets connection failed: {str(e)}")
        return False


def test_gemini():
    """Test Gemini API"""
    try:
        print("\nTesting Gemini API...")
        import google.generativeai as genai
        from src.config import Config

        genai.configure(api_key=Config.GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content("Say 'Hello'")
        print("✓ Gemini API is working")
        return True
    except Exception as e:
        print(f"✗ Gemini API test failed: {str(e)}")
        return False


def test_twilio():
    """Test Twilio configuration"""
    try:
        print("\nTesting Twilio configuration...")
        from twilio.rest import Client
        from src.config import Config

        client = Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)

        # Try to fetch account info
        account = client.api.accounts(Config.TWILIO_ACCOUNT_SID).fetch()
        print(f"✓ Twilio account verified: {account.friendly_name}")
        return True
    except Exception as e:
        print(f"✗ Twilio test failed: {str(e)}")
        return False


def main():
    """Run all setup checks"""
    print("=" * 60)
    print("WhatsApp HOA Payment Bot - Setup Verification")
    print("=" * 60)

    all_checks_passed = True

    # Check files
    print("\n📁 Checking Required Files:")
    print("-" * 60)
    all_checks_passed &= check_file_exists("requirements.txt", "Requirements file")
    all_checks_passed &= check_file_exists(".env", "Environment file")
    all_checks_passed &= check_file_exists("credentials.json", "Google credentials")

    # Check environment variables
    print("\n🔧 Checking Environment Variables:")
    print("-" * 60)
    all_checks_passed &= check_env_var("TWILIO_ACCOUNT_SID", "Twilio Account SID")
    all_checks_passed &= check_env_var("TWILIO_AUTH_TOKEN", "Twilio Auth Token")
    all_checks_passed &= check_env_var("APPROVER_WHATSAPP_NUMBER", "Approver WhatsApp")
    all_checks_passed &= check_env_var("GEMINI_API_KEY", "Gemini API Key")
    all_checks_passed &= check_env_var("SPREADSHEET_ID", "Google Spreadsheet ID")

    # Test connections
    print("\n🔌 Testing API Connections:")
    print("-" * 60)
    all_checks_passed &= test_gemini()
    all_checks_passed &= test_twilio()
    all_checks_passed &= test_google_sheets()

    # Final summary
    print("\n" + "=" * 60)
    if all_checks_passed:
        print("✓ All checks passed! You're ready to run the bot.")
        print("\nNext steps:")
        print("1. Start ngrok: ngrok http 5000")
        print("2. Configure Twilio webhook with your ngrok URL")
        print("3. Run the bot: python src/main.py")
    else:
        print("✗ Some checks failed. Please fix the issues above.")
        print("\nRefer to QUICKSTART.md for setup instructions.")
    print("=" * 60)

    return 0 if all_checks_passed else 1


if __name__ == "__main__":
    sys.exit(main())
