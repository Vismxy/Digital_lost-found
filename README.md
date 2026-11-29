# Digital Lost & Found

A Flask + MySQL web app where users report lost or found items, search listings, and claim items. Admins review reports, match lost and found items, and view analytics.

## Features
- Signup with email OTP verification, and login
- Report lost / found items with image upload
- Search items and track your own reports
- Similarity-based matching of lost and found items
- Claims workflow and in-app notifications
- Admin panel: manage lost/found items, claims, matching, analytics

## Tech stack
Python, Flask, MySQL (flask-mysqldb), Flask-Mail, HTML/Jinja templates

## Setup
1. Clone the repo and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create a MySQL database named `lost_found_db` with the tables `users`, `lost_items`, `found_items`, `claims` and `notifications`.
3. Copy `.env.example` to `.env` and fill in your values, or set them as environment variables (`SECRET_KEY`, `MYSQL_*`, `MAIL_*`). For Gmail, use an App Password.
4. Run:
   ```bash
   python app.py
   ```
   Then open http://127.0.0.1:5000

> Never commit real passwords. Credentials are read from environment variables.
