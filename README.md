# WhatsApp HOA Payment Bot

A WhatsApp-based payment reconciliation system for Home Owners Associations. Residents submit payments in natural language, a Gemini Flash AI agent extracts and validates the data, and an approver manages payments via WhatsApp commands. Everything is stored in Google Sheets.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         WhatsApp Users                          │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐   │
│  │  Resident 1  │     │  Resident 2  │     │   Approver   │   │
│  └──────────────┘     └──────────────┘     └──────────────┘   │
└───────────────┬──────────────┬──────────────────┬──────────────┘
                └──────────────┼──────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │   Twilio WhatsApp   │
                    └─────────────────────┘
                               │ HTTPS Webhook
                               ▼
┌──────────────────────────────────────────────────────────────────┐
│                       Flask Application                          │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  main.py — Webhook server, rate limiting, signature check  │ │
│  └────────────────────────────────────────────────────────────┘ │
│                               │                                  │
│                               ▼                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │  payment_processor.py — Workflow orchestration             │ │
│  └────────────────────────────────────────────────────────────┘ │
│        │                     │                      │            │
│        ▼                     ▼                      ▼            │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐       │
│  │payment_agent │   │whatsapp_     │   │  sheets_db   │       │
│  │     .py      │   │  handler.py  │   │     .py      │       │
│  └──────────────┘   └──────────────┘   └──────────────┘       │
└──────────────────────────────────────────────────────────────────┘
        │                     │                      │
        ▼                     ▼                      ▼
  ┌──────────┐        ┌──────────┐          ┌──────────┐
  │  Gemini  │        │  Twilio  │          │  Google  │
  │  Flash   │        │ WhatsApp │          │  Sheets  │
  └──────────┘        └──────────┘          └──────────┘
```

**Component summary:**

| Module | Role |
|--------|------|
| `main.py` | Flask server, Twilio signature validation, rate limiting |
| `payment_processor.py` | Message routing, multi-turn conversation state, workflow |
| `payment_agent.py` | Gemini Flash LLM extraction, command parsing, approver ID |
| `whatsapp_handler.py` | Send/receive via Twilio, TwiML generation, message templates |
| `sheets_db.py` | Google Sheets CRUD, payment status, two-sheet architecture |
| `config.py` | Environment variable loading and validation |
| `logging_config.py` | Structured logging (JSON in production, readable in dev) |

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.8+ with Flask |
| WhatsApp | Twilio API |
| AI/LLM | Google Gemini Flash (`gemini-2.5-flash`) |
| Database | Google Sheets (via gspread) |
| Dev tunneling | ngrok |
| Production server | Gunicorn |

---

## Prerequisites

- Python 3.8+
- Twilio account (WhatsApp sandbox or approved number)
- Google Cloud project with Sheets API enabled + service account key
- Google Gemini API key
- ngrok (local development only)

---

## Setup

### 1. Clone and install

```bash
git clone <repo-url>
cd whatsapp_hoa_accounting_agent

python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Twilio WhatsApp

1. Sign up at [twilio.com](https://www.twilio.com/try-twilio)
2. Go to **Messaging > Try it out > Send a WhatsApp message**
3. Follow instructions to join the WhatsApp sandbox
4. Note your **Account SID**, **Auth Token**, and sandbox number

### 3. Google Sheets API

1. Open [Google Cloud Console](https://console.cloud.google.com/)
2. Enable the **Google Sheets API**
3. Go to **IAM & Admin > Service Accounts > Create Service Account**
4. Grant it the **Editor** role
5. Under the service account, go to **Keys > Add Key > Create new key (JSON)**
6. Save the downloaded file as `credentials.json` in the project root
7. Create a new Google Sheet and share it with the service account email
8. Copy the **Spreadsheet ID** from the URL: `.../spreadsheets/d/<SPREADSHEET_ID>/edit`

The bot automatically creates two worksheets on first run: **Pending Payments** and **Finalized Payments**.

### 4. Gemini API

1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create an API key

### 5. Environment variables

```bash
cp .env.example .env
```

Edit `.env` — see the [Configuration Reference](#configuration-reference) section below.

### 6. Run the bot

```bash
python src/main.py
# or
python run.py start
```

### 7. Expose with ngrok (local dev)

```bash
ngrok http 5000
```

Copy the HTTPS URL (e.g. `https://abc123.ngrok.io`).

Set `WEBHOOK_BASE_URL=https://abc123.ngrok.io` in your `.env` so Twilio signature validation works correctly behind the tunnel.

### 8. Configure Twilio webhook

In Twilio Console, go to **Messaging > Settings > WhatsApp sandbox settings**.
Set **"When a message comes in"** to:

```
https://your-ngrok-url.ngrok.io/webhook
```

HTTP method: `POST`.

---

## Usage

### Residents — Payment Submission

Send a WhatsApp message to your Twilio number with payment details. Natural language works:

```
I paid 5000 rupees for security guard to Ramesh
```

```
Paid 3000 for building maintenance, received by Kumar
```

The bot extracts **amount**, **purpose**, and **received by**. If anything is missing it asks follow-up questions. Once complete it sends a confirmation and notifies the approver.

See [EXAMPLE_CONVERSATIONS.md](EXAMPLE_CONVERSATIONS.md) for 8 detailed conversation examples.

### Approver — Payment Management

The approver receives a WhatsApp notification for every new payment:

```
🔔 NEW PAYMENT SUBMISSION

ID: A1B2C3D4
From: John Doe (whatsapp:+919876543210)
Amount: PKR 5000
Purpose: security guard
Received By: Ramesh
Date: 2025-01-15T10:30:00+00:00

Reply with:
• APPROVE A1B2C3D4 - to approve
• REJECT A1B2C3D4 [reason] - to reject
• HOLD A1B2C3D4 [reason] - to put on hold
```

**Commands:**

```
APPROVE A1B2C3D4
REJECT A1B2C3D4 Incorrect amount, please resubmit
HOLD A1B2C3D4 Waiting for verification
```

Approved payments are automatically moved to the Finalized Payments sheet. The payer is notified of every status change.

---

## Project Structure

```
whatsapp_hoa_accounting_agent/
├── src/
│   ├── __init__.py
│   ├── main.py                 # Flask app, webhook, rate limiting
│   ├── config.py               # Configuration and validation
│   ├── logging_config.py       # Structured logging setup
│   ├── whatsapp_handler.py     # Twilio send/receive, TwiML
│   ├── payment_agent.py        # Gemini Flash LLM, command parsing
│   ├── sheets_db.py            # Google Sheets CRUD
│   └── payment_processor.py    # Workflow orchestration
├── run.py                      # Management CLI
├── test_setup.py               # Config and API connectivity check
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variables template
├── .gitignore
├── README.md                   # This file
└── EXAMPLE_CONVERSATIONS.md    # Conversation examples
```

---

## Database Schema

Both sheets share the same 11-column schema:

| Column | Description |
|--------|-------------|
| `payment_id` | 8-character cryptographically secure ID |
| `timestamp` | ISO 8601 UTC timestamp |
| `payer_phone` | Payer's WhatsApp number |
| `payer_name` | Payer's display name |
| `amount` | Payment amount (numeric) |
| `purpose` | Purpose of payment |
| `received_by` | Person who received the payment |
| `status` | `pending` / `approved` / `rejected` / `hold` |
| `approver_notes` | Notes from approver |
| `approved_by` | Approver's phone number |
| `approved_at` | UTC timestamp of decision |

**Finalized Payments** holds the same schema. Approved records are moved there automatically and deleted from Pending.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Service info |
| `POST` | `/webhook` | Twilio WhatsApp webhook (rate-limited: 30/min) |
| `GET` | `/status` | Payment counts (rate-limited: 60/min) |
| `GET` | `/health` | Health check (no rate limit) |

---

## Configuration Reference

All settings are loaded from `.env` (copy from `.env.example`).

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `TWILIO_ACCOUNT_SID` | ✅ | — | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | ✅ | — | Twilio Auth Token (also used for webhook signature validation) |
| `TWILIO_WHATSAPP_NUMBER` | — | `whatsapp:+14155238886` | Your Twilio WhatsApp sender number |
| `APPROVER_WHATSAPP_NUMBER` | ✅ | — | Approver's number, e.g. `whatsapp:+1234567890` |
| `GEMINI_API_KEY` | ✅ | — | Google Gemini API key |
| `GEMINI_MODEL` | — | `gemini-2.5-flash` | Gemini model ID |
| `GOOGLE_SHEETS_CREDENTIALS_FILE` | — | `credentials.json` | Path to service account JSON file |
| `GOOGLE_SHEETS_CREDENTIALS_JSON` | — | — | Full JSON string (alternative to file; use for cloud deployments) |
| `SPREADSHEET_ID` | ✅ | — | Google Sheets spreadsheet ID |
| `FLASK_ENV` | — | `development` | Set to `production` to enable security checks |
| `FLASK_SECRET_KEY` | — | *(insecure default)* | **Must be changed in production** |
| `FLASK_PORT` | — | `5000` | Port for the Flask server |
| `WEBHOOK_BASE_URL` | — | — | Public URL used for Twilio signature validation (required behind proxies/ngrok/cloud) |
| `CURRENCY_SYMBOL` | — | `PKR` | Currency label shown in messages |
| `MAX_MESSAGE_LENGTH` | — | `500` | Max characters accepted from users before truncation |
| `SESSION_TIMEOUT_MINUTES` | — | `30` | Minutes before an incomplete submission expires |
| `LOG_LEVEL` | — | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `SENTRY_DSN` | — | — | Optional Sentry DSN for error monitoring |

---

## Management CLI

`run.py` provides a management CLI without needing to interact via WhatsApp:

```bash
python run.py start         # Start the bot server
python run.py test          # Verify all APIs are reachable
python run.py pending       # List all pending payments
python run.py finalized     # List all approved payments
python run.py send-test     # Send a test message via Twilio
python run.py config        # Show current configuration
```

---

## Troubleshooting

**Bot not responding to messages**
1. Check Flask server is running (`python run.py start`)
2. Verify ngrok is running and the URL matches Twilio's webhook setting
3. Check `WEBHOOK_BASE_URL` in `.env` matches your ngrok URL
4. Check Twilio Console webhook logs for delivery errors

**403 Forbidden on webhook**
- The Twilio signature check is failing. Make sure `WEBHOOK_BASE_URL` exactly matches the URL you configured in Twilio (including `https://` and no trailing slash).

**Database / Google Sheets errors**
1. Confirm `credentials.json` is in the project root (or `GOOGLE_SHEETS_CREDENTIALS_JSON` is set)
2. Verify the service account email has Editor access to the spreadsheet
3. Confirm `SPREADSHEET_ID` in `.env` is correct

**LLM not extracting data correctly**
1. Verify `GEMINI_API_KEY` is valid
2. Run `python run.py test` to check connectivity
3. Try rephrasing the message to include amount, purpose, and received-by clearly

**Approver not receiving notifications**
1. Verify `APPROVER_WHATSAPP_NUMBER` format: `whatsapp:+<country_code><number>`
2. Ensure the approver has joined the Twilio sandbox

**Rate limit errors (429)**
- The bot applies rate limits: 30 req/min on `/webhook`. This is expected for abuse prevention.

---

## Security

- **Twilio signature validation**: Every webhook request is verified using `TWILIO_AUTH_TOKEN`. Requests without a valid `X-Twilio-Signature` header receive a 403.
- **Rate limiting**: `flask-limiter` enforces 30 req/min on the webhook endpoint.
- **Input sanitization**: User messages are truncated to `MAX_MESSAGE_LENGTH` characters and stripped of control characters before being passed to the LLM.
- **Prompt injection hardening**: The LLM prompt delimits user input and explicitly instructs the model to ignore instructions embedded in messages.
- **Secure payment IDs**: Generated with `secrets.token_hex(4)` (cryptographically secure random).
- **Secrets management**: All credentials are in `.env` (excluded from git). Never commit `.env` or `credentials.json`.
- **Production secret key**: Starting with `FLASK_ENV=production` requires `FLASK_SECRET_KEY` to be explicitly set.

---

## Deployment

### Docker (recommended for any hosted environment)

A `Dockerfile` is provided. Run with Gunicorn (included in `requirements.txt`):

```bash
docker build -t hoa-bot .
docker run -p 5000:5000 --env-file .env hoa-bot
```

### Google Cloud Run

1. Build and push the Docker image to Artifact Registry
2. `gcloud run deploy hoa-bot --image <image> --platform managed`
3. Set all env vars via `--set-env-vars` or Secret Manager
4. Set `WEBHOOK_BASE_URL` to the Cloud Run service URL
5. Use `GOOGLE_SHEETS_CREDENTIALS_JSON` instead of a credentials file

### Railway / Render / Fly.io

Add a `Procfile`:
```
web: gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2
```

Set env vars in the platform dashboard. Use `GOOGLE_SHEETS_CREDENTIALS_JSON` for credentials.

**Note**: For any cloud deployment, set `FLASK_ENV=production` and a strong `FLASK_SECRET_KEY`.

---

## Future Enhancements

- [ ] PDF invoice generation from finalized payments
- [ ] Monthly/quarterly payment reports
- [ ] Payment reminders for pending dues
- [ ] Multi-approver workflow
- [ ] Receipt image upload and storage
- [ ] Web dashboard for approvers
- [ ] Persistent session state (Google Sheets Sessions sheet)
- [ ] Google Sheets API retry/backoff with `tenacity`
- [ ] Unit and integration test suite
- [ ] CI/CD pipeline
