<div align="center">
  <img src="svg/hero.svg" alt="EzPacket — modern control panel and network operations" width="100%" />

  <p>
    <img alt="Python" src="https://img.shields.io/badge/Python-3.x-171018?style=for-the-badge&logo=python&logoColor=ff697b">
    <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-171018?style=for-the-badge&logo=fastapi&logoColor=75e3f7">
    <img alt="Panel port" src="https://img.shields.io/badge/PANEL_PORT-8080-171018?style=for-the-badge&labelColor=171018&color=ed3854">
  </p>
  <p><b>Manage users, subscriptions, nodes, scanners and Telegram workflows from one control panel.</b></p>
  <p>VPS · Railway · Docker-oriented deployment · Responsive UI</p>
</div>

---

<details>
<summary><b>📚 Table of contents</b></summary>

- [Animated network map](#-animated-network-map)
- [Why EzPacket?](#-why-ezpacket)
- [Deployment](#-deployment)
- [Public endpoint & subscription flow](#-public-endpoint--subscription-flow)
- [Telegram automation](#-telegram-automation)
- [Account, expiry & delivery behavior](#-account-expiry--delivery-behavior)
- [Scanner](#-scanner)
- [Nodes & workers](#-nodes--workers)
- [Project structure](#-project-structure)
- [Runtime & API](#-runtime--api)
- [Built-in Web Proxy](#-built-in-web-proxy-inbound-telegram-web-proxy)
- [Vercel Domain relay](#vercel-domain-tls--websocket-relay)
- [Cloudflare Pages Domain](#cloudflare-pages-domain)
- [UI details](#-ui-details)
- [Security notes](#-security-notes)
- [Development](#-development)
- [مستندات فارسی](#-مستندات-فارسی)

</details>

## 🌐 Animated network map

<div align="center">
  <img src="svg/network-map.svg" alt="Animated illustrative 3D network globe with flowing routes and glowing nodes" width="100%" />
  <sub><b>Animated topology artwork.</b> Route paths are illustrative; this graphic does not display live server telemetry.</sub>
</div>

The globe gives the README a visual network overview. Its routes and node pulses are decorative animations, not a source of live traffic, server health or geolocation data.

---

## ✦ Why EzPacket?

The admin panel is available at `/adminezpacket`. The old `/spider` URL permanently redirects there for existing bookmarks. Legacy `SPIDER_*` settings and installer source URLs remain supported.

EzPacket brings the operational pieces of a proxy service into one panel: users, subscriptions, generated links, QR codes, nodes, workers, scanners, and Telegram automation.

It is designed to be useful both on a direct VPS installation and on container/deployer environments where the public hostname may not be known until runtime.

<div align="center">
  <img src="svg/features.svg" alt="EzPacket feature overview — users, subscriptions, scanner, nodes, Telegram and runtime" width="100%" />
</div>

### Core capabilities

| Area | What it provides |
|---|---|
| 👤 Users | Create/manage accounts, limits, traffic, links and per-user actions |
| 🔗 Subscriptions | Subscription pages, config links, QR codes and copy actions |
| 🛰 Nodes | Node management, health checks, refresh/sync operations |
| 🧪 Scanner | TCP / IP / SNI tooling, result lists and copy-friendly outputs |
| 🤖 Telegram Bot | Bot configuration, channel automation and sales workflows |
| 🛒 Sell Bot | Plans, receipts, manual approval and subscription delivery |
| 🟢 Expiry | Automatic expiration handling and cleanup of expired users |
| 🛠 Tools | Runtime info, workers, tunnel status and utility endpoints |

---

# 🚀 Deployment

<div align="center">
  <img src="svg/deploy.svg" alt="EzPacket deployment flow: repository, build, port and panel" width="100%" />
</div>

## Option A — One-command VPS install

Run the installer on a supported Linux VPS:

```bash
curl -fsSL https://raw.githubusercontent.com/mia22f/ezpacketpr0/main/start.sh | bash
```

The project installer is intended to handle dependency setup, application files and runtime management. The panel itself is configured to listen on **port `8080`**.

### Useful installer variables

| Variable | Default | Purpose |
|---|---|---|
| `SPIDER_APP_DIR` | `/opt/SpiderPanel` | Legacy default path retained for compatibility |
| `SPIDER_REPO` | `https://github.com/mia22f/ezpacketpr0.git` | EzPacket source repository |
| `SPIDER_BRANCH` | `main` | Branch to deploy |
| `SPIDER_INSTALLER_URL` | project `start.sh` URL | Installer source |
| `SPIDER_UV_VERSION` | `0.12.9` | uv release used by installer |
| `SPIDER_XRAY_VERSION` | `26.3.27` | Xray release used by installer |

> Keep secrets out of the repository. Prefer environment variables or protected server configuration for any sensitive deployment data.

---

## Option B — Railway

1. Fork the repository into your GitHub account.
2. Create a new Railway project from the GitHub repository.
3. Let Railway build from the included `Dockerfile` / `railway.toml` configuration.
4. Expose the application on **port `8080`**.
5. Generate a public domain.
6. Open the generated domain and continue into the panel.

### Railway notes

- The application process listens on `0.0.0.0:8080`.
- `railway.toml` uses Uvicorn with the same fixed port.
- Public-domain discovery is important for subscription URLs and user-facing links.
- Avoid hard-coding `localhost` as a public subscription hostname.

---

# 🧭 Public endpoint & subscription flow

EzPacket contains runtime/public-endpoint helpers so the panel can work in environments where the final public hostname is assigned after deployment.

Typical user-facing flows include:

```text
Panel
  ├─ /adminezpacket         → main admin panel
  ├─ /spider                → permanent redirect to /adminezpacket
  ├─ /login                 → login page
  ├─ /dashboard             → dashboard page
  ├─ /link/<uuid>           → user link view
  ├─ /p/<uuid_key>          → public subscription page
  └─ /api/sub/<uuid_key>    → subscription endpoint
```

The project also exposes QR endpoints for subscription/user configuration delivery.

---

# 🤖 Telegram automation

EzPacket includes Telegram-oriented workflows for administration, channel operations and sales.

### Channel Bot

The Channel Bot flow can create a new user, generate the subscription + QR, publish the generated content to the configured channel, and then perform the related cleanup step after successful delivery.

### Sell Bot

The customer-facing flow is intentionally simple:

```text
🟢 My Account   →   🛍 Products   →   💬 Support
```

Plans are managed independently and can carry their own name, price, inbound, traffic quota, duration and user prefix.

A typical purchase flow is:

```text
/start
   ↓
🛍 Products
   ↓
Select Plan
   ↓
Payment info
   ↓
Receipt upload
   ↓
Admin review
   ├─ ✅ Approve → Subscription + QR
   └─ ❌ Reject
```

The panel also supports forced channel membership checks, numeric Telegram admin IDs, plan management and expiration handling.

---

# 🛡 Account, expiry & delivery behavior

### Account identity

The Telegram sales flow associates a customer with a **Telegram Numeric User ID**. Existing accounts can be updated rather than blindly creating duplicates, while order activation is designed to avoid double-applying the same purchase.

### Expiration

When a user's configured expiration is reached, the expiry sweeper attempts to remove the account and clean its Telegram mapping, then reports the expiration to the user.

### Delivery safety

The project separates activation from delivery so a temporary Telegram delivery failure does not automatically mean the underlying account was duplicated or a previous account was incorrectly reported as removed.

---

# 🔎 Scanner

The scanner area includes tooling around:

- TCP / IP checks
- Cloudflare subnet data
- SNI lists and checks
- IP/SNI scan result handling
- batch ping operations
- fastest-result helpers

The mobile UI is tuned for compact, touch-friendly results so a domain or IP can be tapped and copied directly.

---

# 🌐 Nodes & workers

Node and worker tooling includes health checks, refresh/sync operations, worker setup and heartbeat/health helpers.

<div align="center">
  <img src="svg/architecture.svg" alt="EzPacket high-level architecture with animated signal paths" width="100%" />
</div>

At a high level:

```text
Web UI
  │
  ▼
FastAPI application
  ├── users / auth
  ├── subscriptions / QR
  ├── nodes / workers
  ├── scanner
  ├── Telegram bot
  └── runtime helpers
        │
        ├── Xray / proxy runtime
        └── application data
```

---

# 📁 Project structure

```text
.
├── data/
│   ├── cf_subnets.txt
│   ├── endpoint.txt
│   ├── sni-list.txt
│   ├── sni_reality.txt
│   └── sni_reality_for_scan.txt
├── static/
│   ├── index.html
│   ├── login.html
│   ├── sub.html
│   ├── img/
│   │   ├── ezpacket-logo.jpg
│   │   └── hero.png
│   └── musix/
├── svg/                    # README / project SVG artwork
│   ├── logo.svg
│   ├── hero.svg
│   ├── network-map.svg      # animated illustrative 3D globe
│   ├── features.svg
│   ├── deploy.svg
│   └── architecture.svg
├── worker/
│   └── worker.js            # source of truth (deployed to CF as _worker.js)
├── Dockerfile
├── railway.toml
├── requirements.txt
├── start.sh
├── app.py                # Python-host ASGI entry point (app:app)
├── main.py
├── twp.py                  # Telegram Web Proxy core (framing, MTProxy crypto, relay)
└── README.md
```

---

# ⚙️ Runtime & API

The backend is built with **FastAPI/Uvicorn**. The repository contains endpoints for authentication, users, subscriptions, nodes, scanners, workers, Telegram bot configuration and runtime information.

For Python application hosts, set the start command to `python app.py` or the ASGI target to `app:app`. The entry point binds to `0.0.0.0` and honors the host-provided `PORT` (default `8080`). The VPS installer below keeps the panel on port `8080`.

The Docker image exposes the panel on:

```text
0.0.0.0:8080
```

For a clean deployment, map your platform's public hostname to that application port.

---

# 🌐 Built-in `Web Proxy` inbound (Telegram Web Proxy)

EzPacket ships a **system inbound named `Web Proxy`** (protocol
`telegram-webproxy`). It is created automatically on first boot and migrated
into existing installations, so an administrator never has to build it by
hand. Assign it to a user like any other inbound and that user gets their own
`t.me/webproxy` link.

| Setting              | Value                                            |
| -------------------- | ------------------------------------------------ |
| Display name         | `Web Proxy`                                      |
| Protocol             | `telegram-webproxy`                              |
| Security             | `TLS`                                            |
| Transport            | `WebSocket (WS)`                                 |
| Public hostname      | the panel's own canonical domain                 |
| Public port          | `443`                                            |
| Internal app port    | `8080` (Railway forwards HTTPS/WSS to it)        |
| Bridge endpoint      | `https://<PANEL_HOSTNAME>/`                      |
| Session endpoint     | `https://<PANEL_HOSTNAME>/api/v1/session`        |
| WebSocket endpoint   | `wss://<PANEL_HOSTNAME>/api/v1/ws`               |

### No extra listener, no separate TLS

Railway terminates public TLS on 443 and forwards HTTPS/WebSocket traffic to
EzPacket on 8080 — the **same** application that serves the dashboard.
Uvicorn is never bound to 443, no second TLS listener is started, no unrelated
subdomain is created, and no separate Railway TCP Proxy is required.

TWP reuses that transport while keeping its own binary frame protocol, MTProxy
handshake validation, cryptographic state, TCP upstream sockets and full-duplex
relay logic. **TWP frames never travel through the VLESS WebSocket handler**;
`/api/v1/ws` is registered ahead of the VLESS catch-all path so the two cannot
be confused. In the subscription page (`sub.html`) the generated link appears
under the existing **Telegram Proxy** category, next to native MTProxy links.

### The public domain is inherited, never typed

The hostname is derived from the panel's existing `get_host()` resolution, so a
custom trusted panel domain or Railway's `RAILWAY_PUBLIC_DOMAIN` is picked up
automatically. It is **never** taken from an arbitrary incoming HTTP `Host`
header. When the trusted domain changes, the displayed hostname and every newly
generated link follow — the inbound is not recreated and user secrets are
untouched.

### Per-user secrets

Assigning the inbound mints a cryptographically random `secrets.token_hex(16)`
secret, stored separately from the user's native `telegram_secret` and keyed by
`(user_id, inbound_id)`. The link is:

```text
https://t.me/webproxy?server=<PANEL_HOSTNAME>&secret=<USER_SECRET>
```

The `server` parameter carries the bare hostname only — no scheme, no internal
port, no path, and never `:443`. Secrets are reused across ordinary restarts
and config regeneration; an explicit revocation followed by reassignment mints
a replacement. A user's secret is never exposed to anyone else and never
reused from another credential.

### Signing key

`SPIDER_TWP_SIGNING_KEY` is the recommended way to supply the HMAC signing key
used for short-lived bootstrap and session tokens. When it is absent, the panel
generates one **once** and persists it atomically (`O_EXCL`, mode `0600`) at:

```text
DATA_DIR/twp_signing.key
```

- Every replica **must share the same** signing key, otherwise a bootstrap
  issued by one replica will not verify on another. Set `SPIDER_TWP_SIGNING_KEY`
  explicitly when running more than one replica.
- The panel **needs persistent storage** so the fallback key and the persisted
  per-user secrets survive restarts. A fresh or ephemeral volume regenerates
  both and invalidates existing links.
- The signing key is never logged and never returned by any API response.
- If no stable key can be obtained, the inbound reports **`not_ready`** with an
  explanation in the authenticated admin UI instead of advertising links that
  cannot work. Every unrelated EzPacket feature keeps running.

### Status, disabling and deletion

The inbound row shows the protocol, transport, domain, public port, live status
(`enabled` / `disabled` / `not_ready`) and its assigned users. Deletion is
blocked; use enable/disable instead. Disabling stops new sessions immediately,
tears down live relays and stops advertising working links. Re-enabling restores
service without recreating anything.

---

# 🎨 UI details

EzPacket's interface is built around:

- responsive dark/light presentation
- compact touch interactions
- copy-friendly configuration actions
- collapsible sections where appropriate
- subscription pages with QR delivery
- Telegram glass-button style flows
- desktop + mobile layouts

The `svg/` directory contains standalone documentation artwork: an animated hero, illustrative 3D network globe, feature overview, deployment flow, architecture diagram and wordmark. Animations have static visual fallbacks and respect reduced-motion preferences in SVG-capable viewers. The globe is a visual illustration, not a live traffic or geolocation feed.

---

# 🔐 Security notes

- Never commit Telegram bot tokens, passwords, API keys or private deployment credentials.
- Put sensitive values into protected environment/server configuration.
- Use HTTPS for production panel access.
- Restrict administrative access to trusted operators.
- Review generated subscription links before sharing them publicly.
- `DATA_DIR/twp_signing.key` is a secret: it is written with mode `0600`, but
  keep it out of version control and out of shared backups you do not control.
- Share one `SPIDER_TWP_SIGNING_KEY` across replicas, and use persistent storage
  so the fallback key and per-user Web Proxy secrets survive restarts.

---

# 🧑‍💻 Development

For local experimentation, install the Python dependencies and run the FastAPI application with Uvicorn:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8080
```

Then open:

```text
http://127.0.0.1:8080/adminezpacket
```

For production or public subscriptions, use the real public hostname rather than `127.0.0.1` / `localhost` in user-facing links.

---

# 💬 Links

The existing repository and installer source URLs remain configured for compatibility.

---

<div align="center">
  <img src="svg/logo.svg" alt="EzPacket logo" width="360" />

  <h3>EZPACKET</h3>
  <p><i>Connect the pieces. Keep the whole panel in view.</i></p>
</div>

---

# 🇮🇷 مستندات فارسی

<div dir="rtl">

## ✦ EzPacket چیست؟

پنل مدیریت از مسیر `/adminezpacket` در دسترس است. مسیر قدیمی `/spider` برای حفظ نشانک‌های قبلی به‌صورت دائمی به آن هدایت می‌شود. تنظیمات قدیمی `SPIDER_*` و نشانی‌های Installer همچنان پشتیبانی می‌شوند.

**EzPacket** یک پنل مدیریتی برای مدیریت کاربران، اشتراک‌ها، کانفیگ‌ها، نودها، اسکنرها و اتوماسیون تلگرام است. رابط کاربری برای دسکتاپ و موبایل طراحی شده و پورت اصلی پنل روی **8080** ثابت است.

<div align="center" dir="ltr">
  <img src="svg/hero.svg" alt="EzPacket — پنل مدیریت شبکه" width="100%" />
</div>

<div align="center" dir="ltr">
  <img src="svg/network-map.svg" alt="نمای گرافیکی کروی و متحرک مسیرهای شبکه" width="100%" />
  <sub>این نقشه یک تصویرسازی متحرک است و دادهٔ ترافیک زنده نمایش نمی‌دهد.</sub>
</div>

### امکانات اصلی

| بخش | توضیحات |
|---|---|
| 👤 کاربران | ساخت و مدیریت کاربر، حجم، محدودیت، لینک و عملیات حساب |
| 🔗 اشتراک | صفحه اشتراک، لینک کانفیگ، QR Code و کپی سریع |
| 🛰 نودها | مدیریت نود، سلامت، Refresh و Sync |
| 🧪 Scanner | بررسی TCP، IP، SNI و نتایج قابل کپی |
| 🤖 Telegram Bot | مدیریت Bot، کانال و فرایندهای فروش |
| 🛒 Sell Bot | پلن، رسید، تأیید دستی و تحویل Subscription |
| 🟢 انقضا | حذف/پاک‌سازی حساب‌های منقضی و اطلاع‌رسانی |
| 🛠 ابزارها | Worker، Tunnel، Runtime و ابزارهای کمکی |

---

## 🚀 نصب روی VPS

روی VPS لینوکسی دستور زیر را اجرا کنید:

```bash
curl -fsSL https://raw.githubusercontent.com/mia22f/ezpacketpr0/main/start.sh | bash
```

پورت پنل:

```text
8080
```

### متغیرهای مفید نصب

| متغیر | مقدار پیش‌فرض | کاربرد |
|---|---|---|
| `SPIDER_APP_DIR` | `/opt/SpiderPanel` | مسیر نصب |
| `SPIDER_REPO` | `https://github.com/mia22f/ezpacketpr0.git` | مخزن پروژه |
| `SPIDER_BRANCH` | `main` | شاخه نصب |
| `SPIDER_INSTALLER_URL` | آدرس `start.sh` پروژه | منبع Installer |
| `SPIDER_UV_VERSION` | `0.12.9` | نسخه uv |
| `SPIDER_XRAY_VERSION` | `26.3.27` | نسخه Xray |

---

## 🚂 نصب روی Railway

1. Repository را در GitHub Fork کنید.
2. در Railway یک پروژه از GitHub بسازید.
3. پروژه را Deploy کنید تا `Dockerfile` و `railway.toml` استفاده شوند.
4. پورت **8080** را برای سرویس قرار دهید.
5. یک Domain عمومی بسازید.
6. با Domain ساخته‌شده وارد پنل شوید.

> برای لینک Subscription از `localhost` استفاده نکنید؛ لینک عمومی باید با Domain واقعی سرویس ساخته شود.

<div align="center" dir="ltr">
  <img src="svg/deploy.svg" alt="Deployment" width="100%" />
</div>

---

## 🤖 Telegram Bot و فروش

روند ساده کاربر:

```text
🟢 اعتبار من   ·   🛍 محصولات   ·   💬 پشتیبانی
```

جریان خرید:

```text
/start
  ↓
🛍 محصولات
  ↓
انتخاب Plan
  ↓
اطلاعات پرداخت
  ↓
ارسال رسید
  ↓
تأیید ادمین
  ├─ ✅ تأیید → Subscription + QR
  └─ ❌ رد
```

ادمین فروش با **Numeric Telegram User ID** مشخص می‌شود و مدیریت Planها و سفارش‌های معلق از داخل پنل/بات انجام می‌شود.

عضویت اجباری در کانال نیز قابل تنظیم است و پیش از ورود کاربر به بخش‌های فروش می‌تواند بررسی شود.

---

## 🟢 اعتبار و انقضا

در بخش اعتبار، اطلاعات حساب خریدار مانند شناسه عددی تلگرام، وضعیت، حجم، تاریخ انقضا و لینک Subscription قابل نمایش است.

وقتی زمان اعتبار تمام شود، سیستم expiry sweeper برای حذف حساب و پاک‌سازی mapping تلاش می‌کند و کاربر را از پایان اعتبار مطلع می‌کند.

---

## 🔎 Scanner

در بخش Scanner ابزارهای زیر قرار دارند:

- TCP / IP
- SNI
- Cloudflare subnet
- Ping batch
- Scan result handling
- نمایش نتایج با قابلیت کپی مستقیم روی موبایل

نتیجه‌های TCP در حالت موبایل فشرده شده‌اند تا IP و دامنه به‌راحتی لمس و کپی شوند.

---

## 🌐 Node / Worker

ابزارهای Node و Worker برای Health Check، Refresh، Sync، Setup و Heartbeat در پنل قرار دارند.

<div align="center" dir="ltr">
  <img src="svg/architecture.svg" alt="نمای معماری EzPacket با مسیرهای متحرک" width="100%" />
</div>

ساختار کلی:

```text
Web UI
  ↓
FastAPI
  ├─ Users / Auth
  ├─ Subscription / QR
  ├─ Nodes / Workers
  ├─ Scanner
  ├─ Telegram
  └─ Runtime helpers
```

---

## 📁 ساختار پروژه

```text
.
├── data/
├── static/
├── svg/                 # SVG های README و هویت بصری پروژه
├── worker/
├── Dockerfile
├── railway.toml
├── requirements.txt
├── start.sh
├── main.py
└── README.md
```

---

## ⚙️ اجرای محلی

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8080
```

سپس:

```text
http://127.0.0.1:8080/adminezpacket
```

برای لینک‌های عمومی و Subscription از Domain واقعی استفاده کنید، نه `localhost`.

---

## 🔐 نکات امنیتی

- Token، Password، API Key و اطلاعات حساس را داخل Git Commit نکنید.
- مقادیر حساس را در Environment یا تنظیمات محافظت‌شده نگهداری کنید.
- پنل عمومی را با HTTPS اجرا کنید.
- دسترسی ادمین را محدود نگه دارید.
- لینک Subscription را قبل از انتشار عمومی بررسی کنید.

---

## 🔗 منبع سازگاری

نشانی مخزن و Installer فعلی برای سازگاری حفظ شده‌اند.

</div>

<div align="center">
  <img src="svg/logo.svg" alt="EzPacket" width="320" />
</div>
## Store Management API v1

Store credentials are managed by the panel's authenticated admin principal: `POST /api/store/v1/credentials` issues an independently revocable credential, `GET /api/store/v1/credentials` lists that admin's metadata, `POST /api/store/v1/credentials/rotate` rotates the credential named by `credential_id`, and `DELETE /api/store/v1/credentials` revokes the named credential. This panel has one admin role and no separate owner or durable multi-admin identity; credential ownership uses a stable opaque ID for that existing admin principal, not a session token or raw secret. Older stored credential metadata is migrated to this principal on state load. The secret is returned once and persisted only as a salted PBKDF2-HMAC-SHA256 digest. Store requests use `Authorization: Bearer <credential>` only under `/api/store/v1`.

Implemented storefront routes and scopes are `GET /api/store/v1/inbounds` (`inbounds:read`), `GET /api/store/v1/users/{user_id}` (`users:read`), `POST /api/store/v1/users/probe` (`users:probe`), `POST /api/store/v1/users` (`users:create`), and `PATCH /api/store/v1/users/{user_id}` (`users:edit`). The inbound response contains only id, name, protocol and enabled. Store user create/edit operate on local panel state and bind each user to the issuing credential's opaque `manager_ref`; probe invokes that same local create service and removes its temporary user/link in cleanup. Node, Worker and Xray provisioning is not performed by these Store routes.

The Store credentials and local users remain listable/revocable after an admin session changes because they belong to the same single admin principal. Each credential still receives its own opaque `manager_ref`, which isolates the users created through that credential; rotation retains the existing manager reference. A storefront random-panel operation is not exposed: the owner must specify whether “panel” means an existing Node or another resource, along with the target selection and permitted domain/credential source. No remote panel is inferred or provisioned.
# Ultra control plane (local source configuration)

The optional central Beta connection uses a separate `ezpck_` token and does not change the legacy `spdr_` replication key or the independent `st_` Store credential. Configure the Ultra deployment with `PUBLIC_BASE_URL=https://<exact-public-ultra-origin>` and `EZPACKET_BETA_BASE_URL=https://<exact-beta-origin>`. Both values must be HTTPS origins without a path, query, fragment, credentials, or explicit port. After logging into the existing admin password, `/token` asks for a distinct token-page password (14 characters minimum), then accepts the short-lived pairing code created by the Beta owner. The complete admin panel remains at `/adminezpacket`.

Ultra persists the token-page password as PBKDF2-SHA256 and validates the `ezpck_` token using a salted PBKDF2 digest. Beta must set `ULTRA_API_TOKEN_ENCRYPTION_KEY` to a unique random Base64 value decoding to exactly 32 bytes; it encrypts the callable token with AES-GCM in D1. Do not reuse either Store encryption key or put a live value in this repository. Generate a deployment value with `openssl rand -base64 32`.

The current local control-plane endpoints are `/api/ultra/enroll` (pair/rotate), `/api/ultra/v1/inbounds`, `/api/ultra/v1/settings`, `/api/ultra/v1/users` and user read/edit, plus Beta owner routes under `/api/admin/ultra`. Apply migration `0006_ultra_control_plane.sql` before using them. Pairing codes expire after ten minutes and are single-use. The owner must create a fresh pairing code for each rotation. Local sources do not establish public DNS ownership or resolve DNS to prove a registered hostname cannot later point at a private address; use a dedicated public HTTPS hostname and network egress controls in deployment.

## پنل مرکزی Ultra

اتصال اختیاری Beta از توکن مستقل `ezpck_` استفاده می‌کند و کلید قدیمی replication با پیشوند `spdr_` یا اعتبارنامه مستقل Store با پیشوند `st_` را تغییر نمی‌دهد. در Ultra مقدارهای `PUBLIC_BASE_URL=https://<origin دقیق Ultra>` و `EZPACKET_BETA_BASE_URL=https://<origin دقیق Beta>` را تنظیم کنید. هر دو باید origin عمومی HTTPS و بدون مسیر، query، fragment، نام کاربری/گذرواژه یا پورت صریح باشند. پس از ورود با گذرواژه فعلی مدیر، صفحه `/token` گذرواژه جداگانه‌ای با حداقل ۱۴ نویسه می‌خواهد؛ صفحه کامل مدیریت همچنان از `/adminezpacket` در دسترس است.

در Beta، secret مستقل `ULTRA_API_TOKEN_ENCRYPTION_KEY` را با مقدار تصادفی Base64 که دقیقاً به ۳۲ بایت تبدیل شود تنظیم کنید؛ برای نمونه `openssl rand -base64 32`. این مقدار نباید با کلیدهای رمزگذاری Store یکی باشد یا در مخزن ثبت شود. پیش از استفاده migration شمارهٔ ۰۰۰۶ را اعمال کنید. برای هر rotation کد اتصال تازه‌ای با مهلت ده دقیقه بسازید.

در Ultra نیز کلید مستقل `ULTRA_PENDING_TOKEN_ENCRYPTION_KEY` را با مقدار تصادفی Base64 از دقیقاً ۳۲ بایت تعریف کنید (`openssl rand -base64 32`). این کلید فقط رمزمتن AES-GCM توکن pending را در state می‌سازد؛ AAD شناسهٔ instance و درخواست را مقید می‌کند. کلید باید پیش از ساخت توکن موجود باشد. اگر کلید گم یا ناسازگار شود، retry fail closed می‌شود و pending را بدون بررسی اپراتور حذف نکنید؛ اعتبار فعال قبلی حفظ می‌شود.
