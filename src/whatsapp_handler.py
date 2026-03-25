"""
WhatsApp message handler using Twilio API
"""
import logging
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse
from src.config import Config

logger = logging.getLogger(__name__)


class WhatsAppHandler:
    """Handles WhatsApp message sending and receiving via Twilio"""

    def __init__(self):
        """Initialize Twilio client"""
        self.client = Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)
        self.from_number = Config.TWILIO_WHATSAPP_NUMBER

    def send_message(self, to_number: str, message: str) -> bool:
        """
        Send a WhatsApp message to a user

        Args:
            to_number: Recipient's WhatsApp number (format: whatsapp:+1234567890)
            message: Message content to send

        Returns:
            bool: True if message sent successfully, False otherwise
        """
        try:
            # Ensure the number has the whatsapp: prefix
            if not to_number.startswith('whatsapp:'):
                to_number = f'whatsapp:{to_number}'

            message = self.client.messages.create(
                body=message,
                from_=self.from_number,
                to=to_number
            )

            logger.info("Message sent successfully. SID: %s", message.sid)
            return True

        except Exception as e:
            logger.error("Error sending message: %s", str(e))
            return False

    def send_to_approver(self, message: str) -> bool:
        """
        Send a message to the payment approver

        Args:
            message: Message content to send

        Returns:
            bool: True if message sent successfully, False otherwise
        """
        return self.send_message(Config.APPROVER_WHATSAPP_NUMBER, message)

    @staticmethod
    def create_response(message: str) -> str:
        """
        Create a TwiML response for webhook

        Args:
            message: Message to send back to user

        Returns:
            str: TwiML response as string
        """
        response = MessagingResponse()
        response.message(message)
        return str(response)

    def parse_incoming_message(self, request_form) -> dict:
        """
        Parse incoming WhatsApp message from webhook

        Args:
            request_form: Flask request.form object

        Returns:
            dict: Parsed message data
        """
        return {
            'from': request_form.get('From', ''),
            'to': request_form.get('To', ''),
            'body': request_form.get('Body', ''),
            'message_sid': request_form.get('MessageSid', ''),
            'profile_name': request_form.get('ProfileName', ''),
        }

    def format_payment_notification(self, payment_data: dict) -> str:
        """
        Format a payment record for notification to approver

        Args:
            payment_data: Payment details dictionary

        Returns:
            str: Formatted message
        """
        currency = Config.CURRENCY_SYMBOL
        return f"""
🔔 NEW PAYMENT SUBMISSION

ID: {payment_data['payment_id']}
From: {payment_data['payer_name']} ({payment_data['payer_phone']})
Amount: {currency} {payment_data['amount']}
Purpose: {payment_data['purpose']}
Received By: {payment_data['received_by']}
Date: {payment_data['timestamp']}

Reply with:
• APPROVE {payment_data['payment_id']} - to approve
• REJECT {payment_data['payment_id']} [reason] - to reject
• HOLD {payment_data['payment_id']} [reason] - to put on hold
        """.strip()

    def format_payment_confirmation(self, payment_data: dict, status: str, notes: str = "") -> str:
        """
        Format a payment confirmation message for the payer

        Args:
            payment_data: Payment details dictionary
            status: Payment status (approved/rejected/hold/pending)
            notes: Additional notes or reason

        Returns:
            str: Formatted message
        """
        status_emoji = {
            'approved': '✅',
            'rejected': '❌',
            'hold': '⏸️',
            'pending': '⏳'
        }

        emoji = status_emoji.get(status.lower(), '📋')

        currency = Config.CURRENCY_SYMBOL
        message = f"""
{emoji} PAYMENT {status.upper()}

Amount: {currency} {payment_data['amount']}
Purpose: {payment_data['purpose']}
Received By: {payment_data['received_by']}
        """.strip()

        if notes:
            message += f"\n\nNote: {notes}"

        return message
