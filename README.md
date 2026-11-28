# Creator CMS

A Flask-based content management workspace for website content, media assets and public YouTube channel video discovery.

## Features
- Account registration, login and logout
- User-owned content records with Draft/Published status
- Create, edit, preview and delete content
- Media upload library (PNG, JPG, JPEG, GIF, WEBP, PDF; 8 MB limit)
- Optional YouTube Data API v3 integration to list recent public uploads
- SQLite database and responsive dashboard

## Requirements
- Python 3.10+
- pip

## Run locally (Windows PowerShell)
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```
Open http://127.0.0.1:5000 and create an account.

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## Enable YouTube video listing
1. Create a project in Google Cloud Console.
2. Enable **YouTube Data API v3**.
3. Create an API key and restrict it to YouTube Data API v3.
4. Find your public channel ID.
5. Add values to `.env`:
```env
YOUTUBE_API_KEY=your_api_key
YOUTUBE_CHANNEL_ID=your_channel_id
```
6. Restart the Flask app.

The integration reads recent public uploads only. It does not upload, edit or delete YouTube videos. Those actions require OAuth authorization and additional implementation.

## Security notes before deployment
- Replace the development `SECRET_KEY` with a long random secret.
- Never commit `.env`, API keys, database files or private uploads.
- Add CSRF protection, rate limiting, stricter upload validation and production server configuration before public deployment.
- This is a learning/portfolio MVP, not a production-hardened CMS.

## Tech stack
Python, Flask, Flask-SQLAlchemy, Flask-Login, SQLite, HTML, CSS, Google YouTube Data API v3.
