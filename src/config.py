"""
Configuration management for the WhatsApp HOA Payment Bot
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

_DEFAULT_SECRET_KEY = 'dev-secret-key-change-in-production'


class Config:
    """Application configuration"""

    # Twilio Configuration
    TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
    TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
    TWILIO_WHATSAPP_NUMBER = os.getenv('TWILIO_WHATSAPP_NUMBER', 'whatsapp:+14155238886')
    APPROVER_WHATSAPP_NUMBER = os.getenv('APPROVER_WHATSAPP_NUMBER')

    # Google Gemini Configuration
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')

    # Google Sheets Configuration
    GOOGLE_SHEETS_CREDENTIALS_FILE = os.getenv('GOOGLE_SHEETS_CREDENTIALS_FILE', 'credentials.json')
    GOOGLE_SHEETS_CREDENTIALS_JSON = os.getenv('GOOGLE_SHEETS_CREDENTIALS_JSON')
    SPREADSHEET_ID = os.getenv('SPREADSHEET_ID')

    # Sheet Names
    PENDING_SHEET_NAME = "Pending Payments"
    FINALIZED_SHEET_NAME = "Finalized Payments"
    SESSIONS_SHEET_NAME = "Sessions"

    # Flask Configuration
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')
    FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY', _DEFAULT_SECRET_KEY)
    FLASK_PORT = int(os.getenv('FLASK_PORT', 5000))

    # Webhook Configuration (needed when behind a reverse proxy)
    WEBHOOK_BASE_URL = os.getenv('WEBHOOK_BASE_URL', '')

    # Currency and display
    CURRENCY_SYMBOL = os.getenv('CURRENCY_SYMBOL', 'PKR')

    # Input limits
    MAX_MESSAGE_LENGTH = int(os.getenv('MAX_MESSAGE_LENGTH', 500))

    # Session management
    SESSION_TIMEOUT_MINUTES = int(os.getenv('SESSION_TIMEOUT_MINUTES', 30))

    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

    # Error monitoring (optional)
    SENTRY_DSN = os.getenv('SENTRY_DSN', '')

    @staticmethod
    def validate():
        """Validate that all required configuration is present"""
        required_vars = {
            'TWILIO_ACCOUNT_SID': Config.TWILIO_ACCOUNT_SID,
            'TWILIO_AUTH_TOKEN': Config.TWILIO_AUTH_TOKEN,
            'APPROVER_WHATSAPP_NUMBER': Config.APPROVER_WHATSAPP_NUMBER,
            'GEMINI_API_KEY': Config.GEMINI_API_KEY,
            'SPREADSHEET_ID': Config.SPREADSHEET_ID,
        }

        missing = [key for key, value in required_vars.items() if not value]

        if missing:
            raise ValueError(f"Missing required configuration: {', '.join(missing)}")

        if Config.FLASK_ENV == 'production' and Config.FLASK_SECRET_KEY == _DEFAULT_SECRET_KEY:
            raise ValueError(
                "FLASK_SECRET_KEY must be changed from the default value in production. "
                "Set a strong secret key in your environment variables."
            )

        return True
