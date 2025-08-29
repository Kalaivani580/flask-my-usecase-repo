# app.py
import os
from datetime import datetime
from flask import Flask, render_template, request
from dotenv import load_dotenv
import gspread
from google.oauth2 import service_account

# ----------------------
# Load environment variables
# ----------------------
load_dotenv()
SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
GSHEET_ID = os.getenv("GSHEET_ID")   # use spreadsheet ID instead of name
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

# ----------------------
# Google Sheet Helpers
# ----------------------
def get_sheet():
    """Return a gspread worksheet (sheet1) or None if not configured."""
    if not SERVICE_ACCOUNT_FILE or not GSHEET_ID:
        return None
    try:
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
        )
        gc = gspread.authorize(creds)
        sh = gc.open_by_key(GSHEET_ID)   # ✅ open by ID
        return sh.sheet1
    except Exception as e:
        print("Google Sheets load error:", e)
        return None

def save_lead_to_sheet(lead: dict) -> bool:
    ws = get_sheet()
    if not ws:
        return False
    row = [
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        lead.get("name", ""),
        lead.get("phone", ""),
        lead.get("location", ""),
        lead.get("sqft", ""),
        lead.get("requirements", ""),
    ]
    try:
        ws.append_row(row)
        return True
    except Exception as e:
        print("Failed to append to sheet:", e)
        return False


# ----------------------
# Flask App
# ----------------------
from everest_team_runner import run_team_sync

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev_fallback_secret")

# ----------------------
# Routes
# ----------------------
@app.get("/")
def index():
    return render_template("index.html",
                           quick_estimate=None,
                           lead_success=None,
                           quote_reply=None)

@app.post("/estimate")
def estimate():
    location = request.form.get("est_location", "").strip()
    size = request.form.get("est_size", "0")
    budget = request.form.get("est_budget", "0")

    try:
        size_val = int(float(size))
    except Exception:
        size_val = 0

    estimate_val = size_val * 2000 if size_val > 0 else None

    ctx = {
        "quick_estimate": {
            "location": location,
            "size": size_val,
            "budget": budget,
            "estimate": estimate_val,
        },
        "lead_success": None,
        "quote_reply": None,
    }
    return render_template("index.html", **ctx)

@app.post("/lead")
def lead():
    lead = {
        "name": request.form.get("lead_name", "").strip(),
        "phone": request.form.get("lead_phone", "").strip(),
        "location": request.form.get("lead_location", "").strip(),
        "sqft": request.form.get("lead_sqft", "").strip(),
        "requirements": request.form.get("lead_requirements", "").strip(),
    }

    saved = save_lead_to_sheet(lead)
    ctx = {
        "quick_estimate": None,
        "lead_success": True if saved else False,
        "quote_reply": None,
    }
    return render_template("index.html", **ctx)

@app.post("/quote")
def quote():
    city = request.form.get("city", "Salem").strip()
    sqft = request.form.get("sqft_detail", "1200")
    floors = request.form.get("floors", "Single")
    bedrooms = request.form.get("bedrooms", "3")
    finish = request.form.get("finish", "standard")
    plot = request.form.get("plot", "24x50 ft")
    special = request.form.get("special", "").strip()
    contact = request.form.get("contact", "").strip()

    task = (
        f"Client message: Build a {sqft} sq.ft {floors} home in {city}. "
        f"{bedrooms} BHK, {finish} finish, plot {plot}. "
        f"Special: {special or 'None'}. "
        f"Contact: {contact or 'NA'}."
    )

    try:
        reply = run_team_sync(task)
    except Exception as e:
        reply = f"[Error running team] {e}"
        print("run_team_sync error:", e)

    ctx = {
        "quick_estimate": None,
        "lead_success": None,
        "quote_reply": reply,
    }
    return render_template("index.html", **ctx)

if __name__ == "__main__":
    app.run(debug=True)
