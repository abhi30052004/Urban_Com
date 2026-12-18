# HomeKind — home-services marketplace

Independent Kolkata-focused sample inspired by the type of customer booking workflow used in home-services marketplaces. Original HomeKind branding, design and generated service photography; no proprietary Urban Company assets.

## Included
- React + Vite responsive catalog, eight service categories, location selection, search, promotions, detail dialog, cart and checkout.
- Date/time selection, address, mobile number, pay-on-visit, booking confirmation, booking history, rescheduling, cancellations and completed-service reviews.
- Admin dashboard with service add/edit/hide, booking assignment and status updates.
- Professional view with assigned jobs, start and complete actions.
- FastAPI REST API, SQLAlchemy, Alembic, Neon-compatible PostgreSQL connection, password hashing using Argon2, JWT authentication and role/record ownership checks.
- Server-calculated booking totals and fixed ₹49 booking fee. Prices, ratings, availability, images and sample service descriptions are illustrative, not actual Urban Company data.

## Try the standalone frontend

Requires Node.js 20+.
```bash
npm ci
npm run dev
```
Open the displayed local URL. The browser-only sample uses localStorage. Sign in using a fictional email (no password in demo), book a service, inspect My bookings, and use the footer to enter the sample admin/professional portal. Assign a booking to `professional@homekind.demo` and set status to Assigned; the professional portal can start and complete it. Switch back to the same fictional customer email to leave a review. Do not enter real customer addresses or phone numbers in the demo.

## Connect FastAPI to Neon

1. Create your own Neon project and database. Copy the PostgreSQL connection string from the Neon Console. Never commit the URL or passwords.
2. In the project root, open a terminal:
```bash
cd backend
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
3. Copy `backend/.env.example` to `backend/.env`. Set `DATABASE_URL` to your Neon connection string (with sslmode=require), set `JWT_SECRET` to a new random string at least 32 characters, and optionally set secure distinct ADMIN_PASSWORD and PROFESSIONAL_PASSWORD values (minimum 12 characters). Set emails and allowed CORS origins as needed. Generate a secret locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
4. In the backend directory:
```bash
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```
API: http://localhost:8000/api/health. Swagger docs: http://localhost:8000/docs. Set `DATABASE_URL=sqlite:///./homekind.db` only for local/offline testing.

5. In a second terminal, from the project root, copy `.env.example` to `.env.local`, ensuring `VITE_USE_API=true`.
```bash
npm ci
npm run dev
```
The Vite development proxy sends /api to FastAPI. Register a real test customer from the interface; sign in with the staff emails/passwords configured in backend/.env. Staff view links appear in the account menu. Admin must assign by the professional's email and set status Assigned.

## Deployment
ChatGPT Site is the standalone static React demo. It cannot host the Python FastAPI server or connect directly to Neon. Deploy backend on a Python-capable host, configure DATABASE_URL/JWT_SECRET/staff secrets and CORS_ORIGINS, run migrations and seed (once), and set frontend build-time `VITE_API_URL=https://your-api-host/api` before running npm run build. Host the resulting dist folder. Never expose DATABASE_URL or JWT_SECRET in Vite variables. Production should use HTTPS; this sample stores the bearer token in browser localStorage for simplicity.

## Verify
```bash
npm run build
cd backend
python -m pytest -q
```
Tests use isolated SQLite databases (no Neon credentials needed). The suite verifies booking totals, registration/login, owner permissions, admin access, assignment, status transitions, rescheduling/cancel, review uniqueness and catalog edits.

## Architecture
```
React (src/)  -->  FastAPI (backend/app/)
                       |-- JWT + RBAC
                       |-- SQLAlchemy + Alembic
                       +-- Neon PostgreSQL
```
Database tables: users, services, bookings. Booking items are immutable JSON price snapshots; a review is stored on its booking.

## Scope & limitations
This is a functional sample, not feature-for-feature production parity with Urban Company. Hosted preview has sample data and no real service fulfilment, payment collection or production authentication. Real FastAPI mode supports secure password registration, seeded staff, persistent DB and customer/professional/admin access rules; a Neon instance must be configured and tested by the operator. Staff schedule conflict prevention covers matching slots only. Real-time tracking, OTP, payments/refunds, GIS availability, automated dispatch, provider onboarding/KYC/payouts, notifications, tax invoicing, password recovery, production security/rate-limiting and support require further integration. The sample uses one assigned professional per booking, even when the bag contains multiple services. Prices/review totals and service-area coverage are sample values.

## GitHub, Render and Vercel deployment

The repository is public; do not commit secrets. Use the free plans for a sample deployment.

**Render backend (Git-linked web service):**
- Root directory: repository root (the seed catalog lives in public/).
- Runtime: Python; build: `pip install -r backend/requirements.txt`.
- Start: `sh backend/start.sh`, health check: `/api/health`.
- Environment: `DATABASE_URL` = Neon PostgreSQL connection string, `JWT_SECRET` = random secret (32+ characters), `CORS_ORIGINS` = exact Vercel frontend origin (comma-separated if more than one).
- Optional: set `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `PROFESSIONAL_EMAIL`, `PROFESSIONAL_PASSWORD` in Render before deploying. Staff accounts are seeded only when their passwords are explicitly set. Use unique strong passwords.
- The hosted start script deliberately refuses SQLite, and runs migration and catalog seeding before binding the HTTP port. If DATABASE_URL is not configured, the deployment cannot become live.

**Vercel frontend:** Import the repository on main as Vite; root directory repository root; set `VITE_API_URL` to the confirmed Render HTTPS URL followed by `/api` for Production. Redeploy after changing this build-time variable. Without it the frontend is an explicitly labeled browser-only sample.
