"""
Flask application for WhatsApp HOA Payment Bot
Main webhook server for handling incoming WhatsApp messages
"""
import logging
from flask import Flask, request, abort
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from twilio.request_validator import RequestValidator
from src.config import Config
from src.logging_config import setup_logging
from src.payment_processor import PaymentProcessor
from src.whatsapp_handler import WhatsAppHandler

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = Config.FLASK_SECRET_KEY

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per day", "60 per hour"],
    storage_uri="memory://",
)

# Initialize components
processor = None
whatsapp = None
twilio_validator = None


def initialize_app():
    """Initialize application components"""
    global processor, whatsapp, twilio_validator

    try:
        # Validate configuration
        Config.validate()
        logger.info("Configuration validated successfully")

        # Initialize Twilio request validator
        twilio_validator = RequestValidator(Config.TWILIO_AUTH_TOKEN)

        # Initialize components
        processor = PaymentProcessor()
        whatsapp = WhatsAppHandler()

        logger.info("Application initialized successfully")
        return True

    except Exception as e:
        logger.error(f"Error initializing application: {str(e)}")
        return False


def _validate_twilio_request() -> bool:
    """
    Validate that the incoming request is genuinely from Twilio.
    Uses the X-Twilio-Signature header and the request URL/form data.
    """
    signature = request.headers.get('X-Twilio-Signature', '')

    # Build the URL — use WEBHOOK_BASE_URL if set (needed behind proxies/ngrok/Cloud Run)
    if Config.WEBHOOK_BASE_URL:
        url = Config.WEBHOOK_BASE_URL.rstrip('/') + '/webhook'
    else:
        url = request.url

    return twilio_validator.validate(url, request.form, signature)


@app.route('/')
def home():
    """Health check endpoint"""
    return {
        'status': 'running',
        'service': 'WhatsApp HOA Payment Bot',
        'version': '1.0.0'
    }


@app.route('/webhook', methods=['POST'])
@limiter.limit("30 per minute")
def webhook():
    """
    Twilio WhatsApp webhook endpoint
    Receives incoming messages and processes them
    """
    # Validate request is from Twilio
    if not _validate_twilio_request():
        logger.warning("Rejected request with invalid Twilio signature from %s", request.remote_addr)
        abort(403)

    try:
        # Parse incoming message
        incoming_msg = whatsapp.parse_incoming_message(request.form)

        sender_phone = incoming_msg['from']
        sender_name = incoming_msg['profile_name']
        message_body = incoming_msg['body']

        logger.info("Received message from %s (%s)", sender_name, sender_phone)

        # Process the message
        response_message = processor.process_incoming_message(
            sender_phone=sender_phone,
            sender_name=sender_name,
            message=message_body
        )

        # Return TwiML response
        return whatsapp.create_response(response_message)

    except Exception as e:
        logger.error("Error processing webhook: %s", str(e))
        error_message = "Sorry, there was an error processing your message. Please try again later."
        return whatsapp.create_response(error_message)


@app.route('/status', methods=['GET'])
@limiter.limit("60 per minute")
def status():
    """
    Get system status and pending payments summary
    Useful for monitoring and debugging
    """
    try:
        pending_count = len(processor.db.get_all_pending_payments())
        finalized_count = len(processor.db.get_all_finalized_payments())

        return {
            'status': 'operational',
            'pending_payments': pending_count,
            'finalized_payments': finalized_count
        }

    except Exception as e:
        return {
            'status': 'error',
            'error': str(e)
        }, 500


@app.route('/health', methods=['GET'])
@limiter.exempt
def health():
    """Simple health check"""
    return {'status': 'healthy'}, 200


def main():
    """Main entry point"""
    setup_logging()

    logger.info("=" * 50)
    logger.info("WhatsApp HOA Payment Bot")
    logger.info("=" * 50)

    # Initialize application
    if not initialize_app():
        logger.error("Failed to initialize application. Exiting.")
        return

    # Start Flask server
    logger.info("Starting Flask server on port %s...", Config.FLASK_PORT)
    logger.info("Webhook URL: http://localhost:%s/webhook", Config.FLASK_PORT)

    app.run(
        host='0.0.0.0',
        port=Config.FLASK_PORT,
        debug=(Config.FLASK_ENV == 'development')
    )


if __name__ == '__main__':
    main()
