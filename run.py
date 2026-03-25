"""
Enhanced runner script with helpful commands
"""
import sys
import argparse
from src.config import Config


def run_bot():
    """Start the bot server"""
    from src.main import main
    main()


def test_setup():
    """Run setup verification"""
    import test_setup
    test_setup.main()


def check_pending():
    """Show all pending payments"""
    try:
        from src.sheets_db import SheetsDB

        print("Fetching pending payments...")
        db = SheetsDB()
        payments = db.get_all_pending_payments()

        if not payments:
            print("No pending payments.")
            return

        print(f"\n📋 PENDING PAYMENTS ({len(payments)}):")
        print("=" * 80)

        for payment in payments:
            print(f"\nID: {payment.get('payment_id', 'N/A')}")
            print(f"From: {payment.get('payer_name', 'N/A')} ({payment.get('payer_phone', 'N/A')})")
            print(f"Amount: ₹{payment.get('amount', 'N/A')}")
            print(f"Purpose: {payment.get('purpose', 'N/A')}")
            print(f"Received By: {payment.get('received_by', 'N/A')}")
            print(f"Status: {payment.get('status', 'N/A')}")
            print(f"Timestamp: {payment.get('timestamp', 'N/A')}")
            print("-" * 80)

    except Exception as e:
        print(f"Error fetching pending payments: {str(e)}")


def check_finalized():
    """Show all finalized payments"""
    try:
        from src.sheets_db import SheetsDB

        print("Fetching finalized payments...")
        db = SheetsDB()
        payments = db.get_all_finalized_payments()

        if not payments:
            print("No finalized payments.")
            return

        print(f"\n✅ FINALIZED PAYMENTS ({len(payments)}):")
        print("=" * 80)

        total_amount = 0
        for payment in payments:
            amount = payment.get('amount', 0)
            try:
                amount_num = float(amount)
                total_amount += amount_num
            except (ValueError, TypeError):
                amount_num = 0

            print(f"\nID: {payment.get('payment_id', 'N/A')}")
            print(f"From: {payment.get('payer_name', 'N/A')} ({payment.get('payer_phone', 'N/A')})")
            print(f"Amount: ₹{amount}")
            print(f"Purpose: {payment.get('purpose', 'N/A')}")
            print(f"Received By: {payment.get('received_by', 'N/A')}")
            print(f"Status: {payment.get('status', 'N/A')}")
            print(f"Approved By: {payment.get('approved_by', 'N/A')}")
            print(f"Approved At: {payment.get('approved_at', 'N/A')}")
            print("-" * 80)

        print(f"\n💰 TOTAL AMOUNT: ₹{total_amount:.2f}")

    except Exception as e:
        print(f"Error fetching finalized payments: {str(e)}")


def send_test_message():
    """Send a test message to approver"""
    try:
        from src.whatsapp_handler import WhatsAppHandler

        whatsapp = WhatsAppHandler()

        test_message = """
🧪 TEST MESSAGE

This is a test message from the HOA Payment Bot.

If you receive this message, your Twilio WhatsApp integration is working correctly!

You can now start accepting payment submissions.
        """.strip()

        print("Sending test message to approver...")
        success = whatsapp.send_to_approver(test_message)

        if success:
            print("✓ Test message sent successfully!")
        else:
            print("✗ Failed to send test message. Check your Twilio configuration.")

    except Exception as e:
        print(f"Error sending test message: {str(e)}")


def show_config():
    """Display current configuration (masked)"""
    try:
        Config.validate()

        def mask_value(value):
            """Mask sensitive values"""
            if not value:
                return "NOT SET"
            if len(value) > 10:
                return value[:8] + "..." + value[-4:]
            return value[:4] + "..."

        print("\n🔧 CURRENT CONFIGURATION:")
        print("=" * 80)
        print(f"Twilio Account SID: {mask_value(Config.TWILIO_ACCOUNT_SID)}")
        print(f"Twilio Auth Token: {mask_value(Config.TWILIO_AUTH_TOKEN)}")
        print(f"Twilio WhatsApp Number: {Config.TWILIO_WHATSAPP_NUMBER}")
        print(f"Approver WhatsApp Number: {Config.APPROVER_WHATSAPP_NUMBER}")
        print(f"Gemini API Key: {mask_value(Config.GEMINI_API_KEY)}")
        print(f"Spreadsheet ID: {mask_value(Config.SPREADSHEET_ID)}")
        print(f"Credentials File: {Config.GOOGLE_SHEETS_CREDENTIALS_FILE}")
        print(f"Flask Port: {Config.FLASK_PORT}")
        print("=" * 80)

    except Exception as e:
        print(f"Configuration error: {str(e)}")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="WhatsApp HOA Payment Bot - Management CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py start          # Start the bot server
  python run.py test           # Verify setup configuration
  python run.py pending        # List all pending payments
  python run.py finalized      # List all finalized payments
  python run.py send-test      # Send test message to approver
  python run.py config         # Show current configuration
        """
    )

    parser.add_argument(
        'command',
        choices=['start', 'test', 'pending', 'finalized', 'send-test', 'config'],
        help='Command to execute'
    )

    args = parser.parse_args()

    commands = {
        'start': run_bot,
        'test': test_setup,
        'pending': check_pending,
        'finalized': check_finalized,
        'send-test': send_test_message,
        'config': show_config,
    }

    try:
        commands[args.command]()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\nError: {str(e)}")
        sys.exit(1)


if __name__ == '__main__':
    main()
