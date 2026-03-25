"""
Google Sheets database layer for payment records
"""
import json
import logging
import secrets
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timezone
from typing import List, Dict, Optional
from src.config import Config

logger = logging.getLogger(__name__)


class SheetsDB:
    """Manages payment records in Google Sheets"""

    # Define the schema for payment records
    HEADERS = [
        'payment_id',
        'timestamp',
        'payer_phone',
        'payer_name',
        'amount',
        'purpose',
        'received_by',
        'status',
        'approver_notes',
        'approved_by',
        'approved_at'
    ]

    def __init__(self):
        """Initialize Google Sheets connection"""
        self.gc = None
        self.spreadsheet = None
        self.pending_sheet = None
        self.finalized_sheet = None
        self._connect()

    def _connect(self):
        """Establish connection to Google Sheets"""
        try:
            # Define the scope
            scope = [
                'https://spreadsheets.google.com/feeds',
                'https://www.googleapis.com/auth/drive'
            ]

            # Support credentials as JSON string (for cloud deployments) or file path
            if Config.GOOGLE_SHEETS_CREDENTIALS_JSON:
                creds_info = json.loads(Config.GOOGLE_SHEETS_CREDENTIALS_JSON)
                creds = Credentials.from_service_account_info(creds_info, scopes=scope)
            else:
                creds = Credentials.from_service_account_file(
                    Config.GOOGLE_SHEETS_CREDENTIALS_FILE,
                    scopes=scope
                )

            self.gc = gspread.authorize(creds)
            self.spreadsheet = self.gc.open_by_key(Config.SPREADSHEET_ID)

            # Get or create sheets
            self.pending_sheet = self._get_or_create_sheet(Config.PENDING_SHEET_NAME)
            self.finalized_sheet = self._get_or_create_sheet(Config.FINALIZED_SHEET_NAME)

            logger.info("Successfully connected to Google Sheets")

        except Exception as e:
            logger.error("Error connecting to Google Sheets: %s", str(e))
            raise

    def _get_or_create_sheet(self, sheet_name: str):
        """Get existing sheet or create new one with headers"""
        try:
            sheet = self.spreadsheet.worksheet(sheet_name)
            # Check if headers exist
            if not sheet.row_values(1):
                sheet.append_row(self.HEADERS)
        except gspread.WorksheetNotFound:
            sheet = self.spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=len(self.HEADERS))
            sheet.append_row(self.HEADERS)

        return sheet

    def add_pending_payment(self, payment_data: Dict) -> str:
        """
        Add a new payment to pending sheet

        Args:
            payment_data: Dictionary with payment details

        Returns:
            str: Generated payment ID
        """
        try:
            # Generate cryptographically secure payment ID
            payment_id = secrets.token_hex(4).upper()

            # Prepare row data
            row = [
                payment_id,
                payment_data.get('timestamp', datetime.now(timezone.utc).isoformat()),
                payment_data.get('payer_phone', ''),
                payment_data.get('payer_name', ''),
                payment_data.get('amount', ''),
                payment_data.get('purpose', ''),
                payment_data.get('received_by', ''),
                'pending',
                '',  # approver_notes
                '',  # approved_by
                ''   # approved_at
            ]

            self.pending_sheet.append_row(row)
            logger.info("Payment %s added to pending sheet", payment_id)
            return payment_id

        except Exception as e:
            logger.error("Error adding pending payment: %s", str(e))
            raise

    def get_payment_by_id(self, payment_id: str, sheet_name: str = None) -> Optional[Dict]:
        """
        Get payment details by ID

        Args:
            payment_id: Payment ID to search for
            sheet_name: Optional sheet name to search in (pending/finalized)

        Returns:
            Dict: Payment data or None if not found
        """
        try:
            sheets_to_search = []

            if sheet_name == 'pending':
                sheets_to_search = [self.pending_sheet]
            elif sheet_name == 'finalized':
                sheets_to_search = [self.finalized_sheet]
            else:
                sheets_to_search = [self.pending_sheet, self.finalized_sheet]

            for sheet in sheets_to_search:
                # Get all records
                records = sheet.get_all_records()

                for idx, record in enumerate(records, start=2):  # start=2 because row 1 is headers
                    if record.get('payment_id') == payment_id:
                        record['_row_number'] = idx
                        record['_sheet'] = sheet
                        return record

            return None

        except Exception as e:
            logger.error("Error getting payment by ID: %s", str(e))
            return None

    def update_payment_status(self, payment_id: str, status: str, approver_notes: str = "",
                            approved_by: str = "") -> bool:
        """
        Update payment status and move to appropriate sheet if needed

        Args:
            payment_id: Payment ID to update
            status: New status (approved/rejected/hold)
            approver_notes: Notes from approver
            approved_by: Phone number of approver

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Find payment in pending sheet
            payment = self.get_payment_by_id(payment_id, 'pending')

            if not payment:
                logger.warning("Payment %s not found in pending sheet", payment_id)
                return False

            row_number = payment['_row_number']

            # Update all status fields in a single batch_update call to reduce API quota usage
            col_status = self.HEADERS.index('status') + 1
            col_notes = self.HEADERS.index('approver_notes') + 1
            col_approved_by = self.HEADERS.index('approved_by') + 1
            col_approved_at = self.HEADERS.index('approved_at') + 1

            self.pending_sheet.batch_update([
                {'range': gspread.utils.rowcol_to_a1(row_number, col_status),
                 'values': [[status]]},
                {'range': gspread.utils.rowcol_to_a1(row_number, col_notes),
                 'values': [[approver_notes]]},
                {'range': gspread.utils.rowcol_to_a1(row_number, col_approved_by),
                 'values': [[approved_by]]},
                {'range': gspread.utils.rowcol_to_a1(row_number, col_approved_at),
                 'values': [[datetime.now(timezone.utc).isoformat()]]},
            ])

            # If approved, move to finalized sheet
            if status.lower() == 'approved':
                row_data = self.pending_sheet.row_values(row_number)
                self.finalized_sheet.append_row(row_data)
                self.pending_sheet.delete_rows(row_number)
                logger.info("Payment %s moved to finalized sheet", payment_id)

            logger.info("Payment %s status updated to %s", payment_id, status)
            return True

        except Exception as e:
            logger.error("Error updating payment status: %s", str(e))
            return False

    def get_all_pending_payments(self) -> List[Dict]:
        """Get all pending payments"""
        try:
            return self.pending_sheet.get_all_records()
        except Exception as e:
            logger.error("Error getting pending payments: %s", str(e))
            return []

    def get_all_finalized_payments(self) -> List[Dict]:
        """Get all finalized payments"""
        try:
            return self.finalized_sheet.get_all_records()
        except Exception as e:
            logger.error("Error getting finalized payments: %s", str(e))
            return []
