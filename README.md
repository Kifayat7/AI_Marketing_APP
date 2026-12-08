# AI Marketing Hub  (Phase 1 + 2 + multi-user SaaS layer)

A multi-client marketing management app built with Python + Streamlit + SQLite. Free, runs locally.

## What this version does (multi-user SaaS)
- **Owner (Super Admin):** only kifayathussain0909@gmail.com (set `OWNER_EMAIL`). It cannot be assigned through signup.
- **Public pages:** Login, Create Account, Subscription Plans, About, Contact & Support.
- **Registration:** name, business, email, phone, password (bcrypt) -> verification email (24h single-use link) -> choose plan -> pay -> upload proof -> owner approves -> private workspace.
- **Owner pages:** Platform Overview (stats, charts, notifications), Payment Management (view receipts, approve/reject with notes and reasons), Users & Subscriptions (suspend/reject/restore, expiry dates, audit log), Plans & Fees, Support Tickets.
- **Account states:** Email Verification Pending, Email Verified, Payment Pending / Admin Approval Pending, Active, Rejected, Suspended, Subscription Expired. Only **Active** reaches the marketing hub; everyone else sees only the page for their state.
- **Data isolation:** every query is scoped to the agency (`services/scope.py`); one agency never sees another's clients or receipts.
- **Emails:** registration, verification, payment instructions, payment received, approved, rejected, expiry reminders, suspension, ticket replies.
- **Contact & Support:** WhatsApp (+923163495636), email, tickets with unique IDs (TKT-...), statuses Open / In Progress / Resolved / Closed, email to the user when the owner replies. Contact boxes appear on login, register, payment and dashboard pages.

## What a subscribed user can do
1. **Client Management** - add the businesses they serve (limits come from their plan).
2. **Social Media Accounts** - connect each client's Facebook Page, Instagram Professional account and LinkedIn with the official login (or an access token). Test, disconnect, remove. Tokens are encrypted.
3. **AI Content Generator** - headline, caption, hashtags, CTA and posting strategy, written by free local AI (Ollama) using the client's brand details. Edit, regenerate, save as draft, send to Content Studio, export.
4. **Media Library** - per-client pictures/videos with folders and search.
5. **Content Studio** - write once, customise per platform, preview with character counts and rule checks, then Save draft / Schedule / Publish now. Edit, duplicate, delete drafts.
6. **Content Calendar** - month, week, day and upcoming views; filter by client, platform, campaign; reschedule, move to drafts, delete.
7. **Social Media Publishing** - queue, history with the platform's real error messages, retry, run-due-now.
8. **Campaigns** - objectives, dates, budget, platforms, linked posts and counts.
9. **Analytics & Reports** - engagement, reach, clicks by client/platform/campaign/month, CSV and PDF export. Real (api), manual and demo numbers are kept separate.
10. **My Subscription**, **Settings** (team members, password, demo data), **Contact & Support**.

Not built yet: **Email Marketing** and **Customer Management** pages (placeholders).

## Connect social accounts (what the OWNER must do once)
Users cannot connect accounts until the platform's developer apps exist. These need your own accounts and approvals; I cannot do this for you.
- **Redirect URL** to register in both apps: your `APP_URL` plus a slash, e.g. `http://localhost:8501/` locally or `https://your-app.streamlit.app/` online.
- **Meta (Facebook + Instagram):** create an app at developers.facebook.com, add *Facebook Login for Business / Facebook Login*, put `META_APP_ID` and `META_APP_SECRET` in `.env`. Permissions used: pages_show_list, pages_manage_posts, pages_read_engagement, read_insights, instagram_basic, instagram_content_publish, instagram_manage_insights. **Until Meta approves these permissions (App Review + business verification), only people listed under the app's Roles (admins, developers, testers) can connect.** That is fine for testing with your own pages.
- **LinkedIn:** create an app at developers.linkedin.com, add the products *Share on LinkedIn* and *Sign In with LinkedIn using OpenID Connect*, set `LINKEDIN_CLIENT_ID` / `LINKEDIN_CLIENT_SECRET`. This posts to the member's personal profile. Company pages need LinkedIn's Community Management API approval; then enter the company page ID in the advanced form.
- **Quick test without approvals:** use *Advanced: connect with an access token* (Graph API Explorer token for a Page you administer) or the labelled **DEMO** account.
- After the platform sends the user back, they must log in once more (the browser session is lost during the redirect); the accounts are already saved.

## Honest limits
- **Instagram** only publishes from a **public https link** (JPEG image or MP4). There is a "Public link" field in Content Studio; upload the picture somewhere public (for example your website) and paste the link.
- **Facebook** supports text, image and video posts. **LinkedIn**: text and image (no video yet). Instagram: image and Reels.
- **Insights:** likes/comments/shares can be fetched for Facebook and Instagram; LinkedIn numbers are entered manually. Reach and impressions are manual.
- **Scheduling** runs only while the app (or `python worker.py`) is running. Streamlit Cloud apps sleep; for reliable scheduling run `worker.py` on an always-on machine (or the GitHub Action, roughly every 15 minutes, with delays).
- **Ollama AI** runs on your own computer. It is not available on Streamlit Cloud; there the app uses simple templates (clearly labelled).
- Facebook/LinkedIn API versions change. If calls start failing after a platform change, update `META_GRAPH_VERSION` / `LINKEDIN_VERSION`.

## Set up the owner and email (first time)
1. Copy `.env.example` to `.env`. For LOCAL testing keep `DEV_MODE=true`: verification links show on screen, no mail server needed.
2. For real emails: Google Account > Security > 2-Step Verification > **App passwords**, create one, then set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER=kifayathussain0909@gmail.com`, `SMTP_PASSWORD=<app password>`. Never use your normal Gmail password and never commit `.env`.
3. Start the app, press **Create Account** and register with `kifayathussain0909@gmail.com`. After you verify that email you become the owner automatically.
4. Fill `JAZZCASH_DETAILS`, `EASYPAISA_DETAILS`, `BANK_DETAILS`. Edit plans in **Plans & Fees** (the three plans are only examples).
5. Upgrading an old copy? The database upgrades itself on start. Old accounts keep working; an old Super Admin whose email is not `OWNER_EMAIL` becomes a normal Agency Admin.

## Quick start (one step)
Windows: double-click `run.bat`.  Mac/Linux: `./run.sh`.
Or, in one command (after installing Python): `pip install -r requirements.txt && streamlit run app.py`

## Install and run (manual)
1. Install Python 3.11+ (python.org; on Windows tick "Add Python to PATH").
2. In this folder:
```
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
streamlit run app.py
```
3. Open http://localhost:8501. First run asks you to create the Super Admin account.
4. Go to Dashboard and press "Load demo data" (or Settings > Demo data) to see the charts filled.

## Test it
Automatic: `python -m unittest discover tests -v` (temporary database; covers owner-only rules, token reuse, upload validation, payment approval, tenant isolation, tickets, suspension).
Manual, in DEV_MODE: (1) register an agency and click the on-screen link; (2) choose a plan and upload a small PNG/JPG/PDF: the page shows "Payment Pending"; (3) log in as owner > Payment Management > open the receipt > Approve; (4) log in as the agency: full hub + My Subscription; (5) repeat with Reject (a reason is required); (6) submit a ticket and reply as owner.

## Deploy for the public (free tier)
1. **Database:** SQLite files are wiped on Streamlit Cloud restarts. Create a free PostgreSQL (Supabase or Neon) and set `DATABASE_URL`. Receipts are stored in the database, so they persist and are never public.
2. Push to GitHub (`.env` is git-ignored). Deploy on share.streamlit.io (HTTPS included). Paste `.streamlit/secrets.toml.example` values (with `DEV_MODE = "false"`) into App > Settings > Secrets, and set `APP_URL` to your real app address so email links work.
3. **Background task:** Streamlit apps cannot run a permanent worker. Use `.github/workflows/maintenance.yml` (free, every 6 hours; add the same secrets in GitHub) or run `python worker.py` on any always-on machine. It expires subscriptions and sends reminders.
4. Free-tier limits: Gmail SMTP allows roughly 500 emails/day; Streamlit Cloud apps sleep when idle; free Postgres projects may pause when unused.
5. **Payment gateways later:** payments are one table with a status and a plan; a gateway only needs to create an approved payment, so the subscription system will not need rebuilding.

## Troubleshooting
- `streamlit is not recognized`: activate the virtual environment, or run `python -m streamlit run app.py`.
- `ModuleNotFoundError`: run `pip install -r requirements.txt` inside the activated environment.
- Forgot the Super Admin password: stop the app, delete `database/marketing_hub.db` (this erases all data), start again.
- Times look wrong: set `APP_TIMEZONE` in `.env` (e.g. `Asia/Karachi`).
- Page shows old data: press `R` in the browser or the Rerun button.

## Notes
- The folder is `app_pages/` (not `pages/`) on purpose: Streamlit auto-lists anything in `pages/` for every visitor, which would bypass our role checks.
- Scheduled posts (Phase 6) only publish while the app is running. For reliable scheduling later you need an always-on machine or a separate worker.
- Social/Email integrations need your own developer-app approval (Meta, LinkedIn, Google). Until then the app uses labelled demo mode and never fakes a successful publish.
- Database changes between phases: tables for every phase already exist, so no migration is needed now. Alembic arrives in Phase 10.
