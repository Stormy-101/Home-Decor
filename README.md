# Verdant Decor - House Decor Storefront

Verdant Decor is a home decor storefront built with React, TypeScript, Django REST Framework and PostgreSQL. It includes customer accounts, catalogue management, checkout, order management and M-Pesa STK Push payments through Safaricom Daraja.

## Project structure

```text
house-decor/
├── backend/
│   ├── config/             # Django settings, URLs, ASGI and WSGI
│   ├── accounts/           # Account app foundation
│   ├── products/           # Product app foundation
│   ├── categories/         # Category app foundation
│   ├── inventory/          # Inventory app foundation
│   ├── cart/               # Cart app foundation
│   ├── orders/             # Orders app foundation
│   ├── payments/           # Daraja STK Push, callbacks and payment attempt history
│   ├── .env.example
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable storefront components
│   │   ├── layouts/        # Shared navigation and footer
│   │   ├── pages/          # Home, catalogue, account and seller views
│   │   ├── features/       # Sample catalogue data
│   │   ├── services/       # Central Axios client
│   │   ├── hooks/
│   │   ├── types/
│   │   ├── assets/
│   │   └── App.tsx         # Routes
│   ├── package.json
│   └── .env.example
├── .gitignore
└── README.md
```

## Requirements

- Python 3.12 or newer (the setup was prepared with Python 3.13)
- Node.js 20.19+ or 22.12+ and npm
- PostgreSQL 14+ (or a compatible current PostgreSQL server)

## Backend setup

From the repository root in PowerShell:

```powershell
py -3 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend/.env` and set a strong random `DJANGO_SECRET_KEY` and the PostgreSQL connection values. Create the database and role to match those values, for example using `psql` as a PostgreSQL administrator:

```sql
ALTER ROLE postgres WITH LOGIN PASSWORD 'replace-this-password';
CREATE DATABASE house_decor OWNER postgres;
```

If your local PostgreSQL already has a role, use that role and password in `backend/.env` instead. Do not commit `.env` files. Start the API:

```powershell
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Admin is at <http://127.0.0.1:8000/admin/>. The test API endpoint is `GET http://127.0.0.1:8000/api/health/` and returns `{"status":"ok","service":"house-decor-api"}`. DRF uses Simple JWT authentication by default for protected views. Obtain an access/refresh pair at `POST /api/token/` with the standard Django username/password JSON fields, then refresh it at `POST /api/token/refresh/`. The test endpoint is intentionally public.

Static assets are served under `/static/`; uploaded media is configured at `/media/`. For production, configure the web server/CDN to serve collected static and media files.

## Frontend setup

In a second terminal from the repository root:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Vite serves the storefront at <http://localhost:5173>. Set `VITE_API_BASE_URL` in `frontend/.env` if the backend API uses another address. Axios is centralized in `src/services/api.ts`; it reads an `access_token` from local storage and adds a Bearer token when present. Customer login and registration store JWT access and refresh tokens in local storage.

Useful frontend commands:

```powershell
npm run dev       # Development server
npm run build     # TypeScript check and production build
npm run preview   # Preview built frontend
```

Tailwind CSS v4 is integrated using `@tailwindcss/vite` and imported in `src/index.css`. The storefront uses illustrative remote image URLs and in-memory sample product data only; these are not database records.

## Environment variables

`backend/.env` (copy from `backend/.env.example`):

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Private Django signing key; generate a unique random value |
| `DJANGO_DEBUG` | Enables Django debug mode locally (`True` for development) |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed host names |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins allowed by CORS |
| `POSTGRES_DB` | PostgreSQL database name |
| `POSTGRES_USER` | PostgreSQL role |
| `POSTGRES_PASSWORD` | PostgreSQL role password |
| `POSTGRES_HOST` | PostgreSQL host |
| `POSTGRES_PORT` | PostgreSQL port |
| `MPESA_CONSUMER_KEY` | Daraja sandbox or production consumer key |
| `MPESA_CONSUMER_SECRET` | Daraja consumer secret; backend only |
| `MPESA_BUSINESS_SHORTCODE` | Safaricom business shortcode |
| `MPESA_PASSKEY` | Lipa na M-PESA Online passkey; backend only |
| `MPESA_CALLBACK_URL` | Public HTTPS base callback URL ending in `/api/payments/daraja/callback` |
| `MPESA_CALLBACK_TOKEN` | Long random URL-safe callback path secret |
| `MPESA_ENVIRONMENT` | `sandbox` or `production` (defaults to `sandbox`) |
| `MPESA_HTTP_TIMEOUT` | Daraja request timeout in seconds (defaults to `15`) |
| `OPENAI_API_KEY` | OpenAI API key used only by the Django backend |
| `DECOR_AI_MODEL` | OpenAI model name (defaults to `gpt-4o-mini`) |
| `DECOR_AI_TIMEOUT` | OpenAI request timeout in seconds (defaults to `25`) |

`frontend/.env` (copy from `frontend/.env.example`):

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | API base URL used by the Axios client |

## Dependencies

Backend: Django, Django REST Framework, Simple JWT, django-cors-headers, psycopg 3, python-dotenv and the official OpenAI Python SDK. Frontend: React, TypeScript, Vite, Tailwind CSS v4, React Router, Axios and Lucide React.

### Decor AI

Decor AI is a signed-in customer chat available from the storefront launcher. It stores conversations and messages in PostgreSQL and exposes only active catalogue search, product detail, and category lookup functions to the model. Product prices and availability are read from current database records. The OpenAI key stays in `backend/.env`; it is never a Vite variable. Set `OPENAI_API_KEY`, optionally adjust `DECOR_AI_MODEL` and `DECOR_AI_TIMEOUT`, then run `python manage.py migrate` from `backend` before starting the API.

| Endpoint | Purpose |
| --- | --- |
| `GET/POST /api/assistant/conversations/` | List the signed-in customer's conversations or start one |
| `GET /api/assistant/conversations/{uuid}/` | Retrieve an owned conversation with message history |
| `POST /api/assistant/conversations/{uuid}/messages/` | Send `{ "content": "..." }` and receive the assistant reply |

All Decor AI endpoints require a JWT. Users can access only their own conversations. Include a stable UUID `client_message_id` with each message and reuse it when retrying that message; this prevents duplicate user or assistant messages. Rate limits return a friendly retry message, and the server does not automatically repeat provider calls.

## Product management

The product catalogue is stored in PostgreSQL. Public catalogue reads are available at `GET /api/products/` and `GET /api/categories/`; detail routes use the product or category ID. Product and category create, update and delete routes require a JWT for a Django staff user. Obtain the token from `POST /api/token/` with an administrator's username and password.

Product writes accept JSON or multipart form data. Multipart requests use repeated `uploads` fields for image files and a JSON-encoded `variants` field containing colour, SKU, `stock_quantity` and `is_available`. Products include price in KES, category, description, featured/active flags, timestamps, images and variants. Categories can be managed through the Django Admin or category API.

The frontend dashboard is available at `/admin/products`. Store a staff user's JWT access token as `access_token` in browser local storage to use its management actions. Create categories in Django Admin first if the catalogue has none. Uploaded product images are stored under `backend/media/products/`; serve that media path through Django in development and your web server/CDN in production.

Cart, customer accounts, checkout and order management are implemented. M-Pesa STK Push is available through Safaricom Daraja; no other payment provider is integrated.

### Customer accounts and ordering

Customer endpoints use JWT authentication except registration and public delivery-zone reads:

| Endpoint | Purpose |
| --- | --- |
| `POST /api/accounts/register/` | Create an account and receive JWT access/refresh tokens |
| `POST /api/token/` | Sign in with `{ "username": "email@example.com", "password": "…" }` |
| `GET/PATCH /api/accounts/me/` | Read or update the signed-in customer's name and phone |
| `GET/POST /api/addresses/`, `GET/PATCH/DELETE /api/addresses/{id}/` | Manage the signed-in customer's saved addresses |
| `GET /api/cart/` | Read the persisted cart and current-price subtotal |
| `POST /api/cart/items/` | Add `{ "variant_id": 1, "quantity": 1 }` after stock checks |
| `PATCH/DELETE /api/cart/items/{id}/` | Change or remove a cart line owned by the signed-in customer |
| `POST /api/orders/checkout/` | Place an order from `{ "address_id": 1, "payment_method": "cash_on_delivery" }` |
| `POST /api/payments/orders/{id}/stk-push/` | Start an owned M-Pesa order's STK Push with `{ "phone_number": "0712345678" }` |
| `GET/POST /api/payments/orders/{id}/status/` | Read the payment attempt history or ask Daraja to verify the latest attempt |
| `POST /api/payments/daraja/callback/{token}/` | Receive Daraja's callback; the token is added to the configured callback base URL by Django |
| `GET /api/orders/`, `GET /api/orders/{id}/` | View only the signed-in customer's order history |
| `GET /api/delivery-zones/` | Read configured active delivery fees |
| `GET /api/admin/orders/` | Staff order queue; supports `search`, `fulfilment_status` and `payment_status` filters |
| `GET /api/admin/orders/{id}/` | Staff order details |
| `PATCH /api/admin/orders/{id}/fulfilment/` | Staff status update with `{ "fulfilment_status": "processing" }` |

Staff manage delivery zones and fees through Django Admin or the write-protected delivery-zone API. Create an exact county/town zone where needed, or a county-wide zone with a blank town. Checkout uses an exact active town fee first and then the county-wide fee; it refuses locations without a configured zone. Cart and checkout totals are calculated from product records on the server. Checkout reserves inventory transactionally by decrementing stock; cancelling an order through the staff fulfilment endpoint restores it once.

### M-Pesa Daraja setup

1. Create a Daraja application in the [Safaricom Developer Portal](https://developer.safaricom.co.ke/) and obtain its sandbox consumer key, consumer secret, shortcode and Lipa na M-PESA Online passkey.
2. Copy `backend/.env.example` to `backend/.env`, fill in the Daraja values, leave `MPESA_ENVIRONMENT=sandbox`, and set a strong random `MPESA_CALLBACK_TOKEN`.
3. Expose the Django callback route through a public HTTPS tunnel or deployment. Set `MPESA_CALLBACK_URL` to the base URL ending in `/api/payments/daraja/callback`; Django appends the callback token path segment when sending STK requests.
4. Create an order with `payment_method` set to `mpesa`. The checkout page asks for a Kenyan phone number, requests the STK Push, and provides a payment-status check and retry after failure or cancellation.

Consumer credentials and the passkey are read only by Django and are never sent to React. Daraja's STK acceptance response leaves the order pending. A successful callback is checked against the saved order amount, phone and request IDs, then independently verified using Daraja's STK Query API before the order is marked paid. Callback requests use a random secret path token because the STK callback itself is not signed. Payment requests use whole-number KES amounts, as required by STK Push; fractional order totals must be adjusted before M-Pesa checkout. The project tests the sandbox request and callback flow with mocked Daraja responses; an actual sandbox transaction requires credentials and a reachable HTTPS callback URL.

The backend follows Safaricom's published [M-PESA integration guide](https://www.safaricom.co.ke/images/Downloads/Tender_Documents/EOI_Safaricom_M-PESA_Integration_V1_002.pdf) and the current [Daraja developer portal](https://developer.safaricom.co.ke/).



## Paystack hosted card checkout (KES)

Copy the example environment files locally. Keep real credentials in backend/.env or the deployment secret manager. Rotate any key previously stored in Git. Use a separate database and matching Paystack dashboard mode for each environment.

| Variable | Local test configuration |
| --- | --- |
| Backend PAYSTACK_SECRET_KEY | Fresh test secret from the dashboard. Its prefix selects test or live verification. |
| Backend PAYSTACK_WEBHOOK_SECRET_TEST | Dedicated test signing secret from the test dashboard |
| Backend PAYSTACK_WEBHOOK_SECRET_LIVE | Dedicated live signing secret, set only on the live backend |
| Backend PAYSTACK_WEBHOOK_LEGACY | Defaults to false. See migration instructions below. |
| Backend PAYSTACK_PUBLIC_KEY | Matching public key, optional for hosted checkout |
| Backend PAYSTACK_CALLBACK_URL | http://localhost:5173/payments/paystack/return |
| Backend PAYSTACK_WEBHOOK_URL | https://YOUR-TUNNEL/api/payments/paystack/webhook/ |
| Frontend VITE_API_BASE_URL | http://127.0.0.1:8000/api |

1. Configure PostgreSQL, Django secret, allowed hosts and CORS for your development origins. In backend run python manage.py migrate and python manage.py runserver. In frontend run npm ci and npm run dev. Open the shop on the exact callback origin so session storage survives the return.
2. Forward a public HTTPS tunnel to Django, allow its hostname and register the webhook URL including the trailing slash in the Paystack test dashboard. The environment variable records the URL, it does not register it.
3. Add an in-stock product, choose a configured delivery zone and select Paystack card as a guest. POST /api/orders/checkout/ reserves stock. POST /api/payments/paystack/orders/{id}/initialize/ accepts order_reference and guest email and phone_number. Django charges the stored grand total multiplied by 100. Pending attempts reuse their checkout URL.
4. Use [Paystack test payment details](https://paystack.com/docs/payments/test-payments/) for success and decline. Cancel another checkout and resume from the bag in the same tab. The return page posts the same credentials plus reference to /api/payments/paystack/orders/{id}/verify/. Check that only verified success marks the order paid and removes purchased quantities. Replay charge.success in the dashboard and confirm one processed event. Review stale unpaid reservations and cancel abandoned orders in order management to restore stock.
5. Run python manage.py test in backend with a PostgreSQL role able to create test databases. In frontend use Node 22.16 or newer and run node --experimental-strip-types --test paystack.test.mjs and npm run build. Automated tests mock Paystack.

### Webhook signing and migration

In Paystack Dashboard, choose the correct mode and open Developers > API configuration. Generate a dedicated webhook signing secret for that mode. Store the whole value including the whsec_ prefix in the matching backend environment variable. Leave the other mode unset. The server selects the mode from PAYSTACK_SECRET_KEY. Keep all secrets out of Git, Vite, browser code and logs.

Before deploying, move any existing PAYSTACK_WEBHOOK_SECRET value to PAYSTACK_WEBHOOK_SECRET_TEST or PAYSTACK_WEBHOOK_SECRET_LIVE according to its dashboard mode. The old variable is no longer read. Restart Django after changing secrets. Missing or invalid configuration returns 503.

- For signed endpoints, leave PAYSTACK_WEBHOOK_LEGACY=false. Forward Paystack-Signature and preserve the exact request bytes. Sync the server clock. Django checks the HMAC-SHA512 of the timestamp, a period and the raw body against the v1 signatures within a five-minute window. A legacy header cannot override this check.
- Only for endpoints still receiving X-Paystack-Signature alone, set PAYSTACK_WEBHOOK_LEGACY=true and leave the active signing secret unset. This checks the raw body with the matching API secret. Once dedicated signing is enabled, configure its secret and turn legacy mode off. Coordinate the change with the dashboard and check for retries during cutover.
- Invalid signatures return 401 and authenticated malformed events return 400. Successful charges still require server-side transaction verification. Duplicate processed events return 200. Temporary verification failures return 503 so delivery can retry.

See [Paystack webhook signature validation](https://paystack.com/docs/payments/webhooks/). Run python manage.py test payments.test_paystack for mocked signing and delivery tests.

### Production rollout

Deploy the migration before enabling checkout. Serve Django and the frontend over HTTPS, disable debug, configure production hosts and CORS, and route direct visits to /payments/paystack/return to the React app. Set the production API base before building Vite. Set the live API key pair and the dedicated live signing secret, remove test secrets, update the callback and webhook URLs, register the live webhook in the dashboard and restart Django. Keep test transactions isolated from live orders. Monitor webhook failures and reconcile pending transactions with the dashboard before fulfilment.
