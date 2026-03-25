"""
Payment processing workflow orchestration
"""
import logging
from datetime import datetime, timezone
from src.config import Config
from src.payment_agent import PaymentAgent
from src.sheets_db import SheetsDB
from src.whatsapp_handler import WhatsAppHandler

logger = logging.getLogger(__name__)


class PaymentProcessor:
    """Orchestrates the payment submission and approval workflow"""

    def __init__(self):
        """Initialize processor with required components"""
        self.agent = PaymentAgent()
        self.db = SheetsDB()
        self.whatsapp = WhatsAppHandler()

        # Store for tracking incomplete submissions by user
        self.incomplete_submissions = {}

    @staticmethod
    def _sanitize_message(message: str) -> str:
        """Truncate and strip control characters from user input before passing to LLM."""
        if not message:
            return ""
        # Truncate to configured max length
        message = message[:Config.MAX_MESSAGE_LENGTH]
        # Strip null bytes and other control characters (keep newlines/tabs for readability)
        message = ''.join(ch for ch in message if ch >= ' ' or ch in '\n\t')
        return message.strip()

    def process_incoming_message(self, sender_phone: str, sender_name: str, message: str) -> str:
        """
        Main entry point for processing incoming messages

        Args:
            sender_phone: Sender's WhatsApp number
            sender_name: Sender's display name
            message: Message content

        Returns:
            str: Response message to send back
        """
        # Sanitize input before any processing
        message = self._sanitize_message(message)

        # Check if message is from approver
        if self.agent.is_from_approver(sender_phone):
            return self._process_approver_message(sender_phone, message)
        else:
            return self._process_payment_submission(sender_phone, sender_name, message)

    def _process_payment_submission(self, sender_phone: str, sender_name: str, message: str) -> str:
        """
        Process payment submission from a resident

        Args:
            sender_phone: Sender's WhatsApp number
            sender_name: Sender's display name
            message: Message content

        Returns:
            str: Response message
        """
        # Check if user has incomplete submission
        if sender_phone in self.incomplete_submissions:
            # Combine previous message with new message for context
            previous_data = self.incomplete_submissions[sender_phone]
            combined_message = f"{previous_data.get('original_message', '')} {message}"
            extracted_data = self.agent.extract_payment_info(combined_message, sender_name, sender_phone)
        else:
            extracted_data = self.agent.extract_payment_info(message, sender_name, sender_phone)

        # Check if all required fields are present
        if extracted_data.get('is_complete', False):
            # Remove from incomplete submissions if exists
            if sender_phone in self.incomplete_submissions:
                del self.incomplete_submissions[sender_phone]

            # Add timestamp
            extracted_data['timestamp'] = datetime.now(timezone.utc).isoformat()

            # Save to database
            try:
                payment_id = self.db.add_pending_payment(extracted_data)
                extracted_data['payment_id'] = payment_id

                # Notify approver
                notification_message = self.whatsapp.format_payment_notification(extracted_data)
                self.whatsapp.send_to_approver(notification_message)

                # Return confirmation to user
                return self.agent.generate_confirmation_message(extracted_data)

            except Exception as e:
                return f"Sorry, there was an error processing your payment. Please try again later. Error: {str(e)}"

        else:
            # Store incomplete submission
            self.incomplete_submissions[sender_phone] = {
                'data': extracted_data,
                'original_message': message,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }

            # Ask for missing fields
            missing_fields = extracted_data.get('missing_fields', [])
            return self.agent.generate_missing_fields_message(missing_fields)

    def _process_approver_message(self, approver_phone: str, message: str) -> str:
        """
        Process approval/rejection/hold commands from approver

        Args:
            approver_phone: Approver's WhatsApp number
            message: Command message

        Returns:
            str: Response message
        """
        # Parse the command
        command = self.agent.parse_approval_command(message)

        if not command.get('is_valid', False):
            return """
Invalid command format. Please use:
• APPROVE <payment_id>
• REJECT <payment_id> [reason]
• HOLD <payment_id> [reason]

Example: APPROVE ABC123
            """.strip()

        action = command['action']
        payment_id = command['payment_id']
        notes = command['notes']

        # Get payment details
        payment = self.db.get_payment_by_id(payment_id, 'pending')

        if not payment:
            return f"Payment {payment_id} not found in pending payments."

        # Update payment status
        success = self.db.update_payment_status(
            payment_id=payment_id,
            status=action,
            approver_notes=notes,
            approved_by=approver_phone
        )

        if not success:
            return f"Failed to update payment {payment_id}. Please try again."

        # Notify the payer
        payer_phone = payment.get('payer_phone', '')
        if payer_phone:
            notification = self.whatsapp.format_payment_confirmation(payment, action, notes)
            self.whatsapp.send_message(payer_phone, notification)

        # Return confirmation to approver
        action_past = {
            'approve': 'approved',
            'reject': 'rejected',
            'hold': 'put on hold'
        }

        return f"✅ Payment {payment_id} has been {action_past.get(action, action)}. Notification sent to payer."

    def get_pending_summary(self) -> str:
        """
        Get a summary of all pending payments

        Returns:
            str: Formatted summary
        """
        pending_payments = self.db.get_all_pending_payments()

        if not pending_payments:
            return "No pending payments."

        summary = "📋 PENDING PAYMENTS:\n\n"
        for payment in pending_payments:
            summary += f"ID: {payment.get('payment_id', 'N/A')}\n"
            summary += f"From: {payment.get('payer_name', 'N/A')}\n"
            summary += f"Amount: {Config.CURRENCY_SYMBOL} {payment.get('amount', 'N/A')}\n"
            summary += f"Purpose: {payment.get('purpose', 'N/A')}\n"
            summary += f"Status: {payment.get('status', 'N/A')}\n"
            summary += "-" * 30 + "\n"

        return summary.strip()
