# Weather & News Email Agent

A Python application that fetches current weather, retrieves 2 Indian and 2 international news headlines via GNews, formats a factual HTML and plain-text briefing using Groq AI, and sends **one email per execution** via Gmail SMTP.

## Features

- **Weather Retrieval**: Resolves city/country coordinates via Open-Meteo Geocoding and fetches current weather (temperature, feels-like, conditions, humidity, wind speed) via Open-Meteo Forecast API.
- **News Retrieval**: Fetches 2 Indian (`country=in`, `lang=en`) and 2 international (`category=world`, `lang=en`) headlines via GNews API v4 with deduplication and rate-limit spacing.
- **Groq AI Formatting**: Uses the configured `GROQ_MODEL` to organize the retrieved weather and news into clean HTML and plain-text email bodies without adding unrequested advice.
- **Gmail SMTP Delivery**: Sends a single multipart email per run via `smtp.gmail.com:587` (STARTTLS) with automatic fallback to port `465` (`SMTP_SSL`).
- **Centralized Configuration**: Non-secret settings live in `config.yaml`; secrets live in `.env` (gitignored).

## Project Structure

```text
weather_email_agent/
├── run.py                  # Application entry point
├── config.yaml             # Weather, news, email, and execution settings
├── requirements.txt        # Python dependencies
├── .env                    # Local secrets (gitignored)
├── .env.example            # Placeholder environment template
├── .gitignore              # Git exclusion rules
├── src/
│   ├── config.py           # .env & config.yaml loading and validation
│   ├── main.py             # One-shot execution workflow
│   ├── services/
│   │   ├── location_service.py
│   │   ├── weather_service.py
│   │   ├── news_service.py
│   │   ├── ai_service.py
│   │   └── email_service.py
│   └── utils/
│       ├── logger.py
│       ├── security.py     # Secret redaction & keyring helpers
│       ├── validators.py
│       └── weather_codes.py
└── tests/                  # Automated pytest suite
```

## Setup

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure `.env`**:
   Copy `.env.example` to `.env` and set:
   - `GNEWS_API_KEY`
   - `GROQ_API_KEY`
   - `GROQ_MODEL`
   - `GMAIL_APP_PASSWORD` (16-character Google App Password; spaces are normalized automatically)
4. **Configure `config.yaml`**:
   Set `weather.city`, `weather.country`, `email.sender`, `email.receivers`, and `execution.send_on_run`.

## Running the Application

```powershell
.venv\Scripts\python.exe run.py
```

## Running Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

## GitHub Actions Automation

The workflow at `.github/workflows/weather-agent.yml` runs the agent automatically every day and supports manual runs.

- **Daily Schedule**: `30 1 * * *` (01:30 UTC = **07:00 AM IST**).
- **Manual Trigger**: `workflow_dispatch` (run anytime from the **Actions** tab).

### Required Repository Secrets

In your GitHub repository, go to **Settings → Secrets and variables → Actions → New repository secret** and add:

- `GNEWS_API_KEY`
- `GROQ_API_KEY`
- `GROQ_MODEL` (e.g., `openai/gpt-oss-120b`)
- `GMAIL_APP_PASSWORD` (16-character Google App Password)

### Enabling & Running Manually

1. Push the repository (`.env` is gitignored and must never be committed).
2. Open the **Actions** tab in GitHub and enable workflows if prompted.
3. Select **Weather & News Email Agent** → **Run workflow** to trigger a manual run.
4. Click any workflow run → **run-weather-agent** to inspect step logs.

## Troubleshooting

- **Invalid Gmail App Password format**: Ensure `GMAIL_APP_PASSWORD` in `.env` is a 16-character Google App Password (spaces are stripped automatically).
- **SMTP connection closed**: Verify outbound traffic on ports `587` (STARTTLS) and `465` (SSL) is permitted by your network/firewall.
- **GNews 429 Too Many Requests**: The free tier allows 1 request/second; `NewsService` includes a 1.2s delay between Indian and international requests.
