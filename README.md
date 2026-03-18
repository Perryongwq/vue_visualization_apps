# Vue + FastAPI SPA Template

A full-stack Single Page Application (SPA) template using **Vue 3** (frontend) and **FastAPI** (backend) with SSO authentication, Redis sessions, Oracle database, and role-based access control.

---

## Architecture Overview

```
Browser (Vue 3 SPA)
  └── Vite dev server :5173
       └── /api/* proxy → FastAPI :8000
            ├── SSO (163.50.34.41:8080)
            ├── Redis (session storage)
            ├── Oracle DB (via MCP API)
            └── AMQP (logging)
```

The frontend is a SPA — the browser loads `index.html` once and Vue handles all navigation without full page reloads. The backend returns **JSON only** (no HTML rendering).

---

## Folder Structure

```
vue_template/
├── frontend/                   # Vue 3 + Vite SPA
│   ├── public/
│   │   └── slogan_m_red_2.png  # Logo (served directly, not bundled)
│   └── src/
│       ├── main.js             # App entry — mounts Vue, Pinia, Router
│       ├── App.vue             # Shell — just <RouterView />
│       ├── style.css           # Tailwind + DaisyUI imports
│       ├── api/
│       │   └── index.js        # Axios instance with /api base URL
│       ├── stores/
│       │   └── auth.js         # Pinia store — holds user session data
│       ├── router/
│       │   └── index.js        # Vue Router + navigation guard
│       ├── components/
│       │   ├── AppLayout.vue   # Layout shell: topbar, sidebar, slot
│       │   └── SideMenu.vue    # Sidebar nav links from backend data
│       └── views/
│           ├── SamplePage1View.vue
│           ├── SamplePage2View.vue
│           ├── LogoutView.vue
│           └── ErrorView.vue
│
└── backend/                    # FastAPI backend
    ├── app.py                  # App entry, CORS, logout, root SSO redirect
    ├── routers/
    │   ├── sample_page_1.py    # SSO callback + page 1 data endpoint
    │   └── sample_page_2.py    # SSO callback + page 2 data endpoint
    ├── conf/
    │   ├── maincfg.json        # Main config (SSO, Redis, screen IDs, keys)
    │   ├── dbcfg.json          # Oracle DB connection
    │   ├── sql.json            # SQL statements
    │   └── sidemenu.json       # Side menu structure
    ├── auth/                   # Authorization helpers
    ├── commons/                # Shared utilities (config, auth helpers)
    ├── db/                     # Oracle DB access
    ├── mcp/                    # MCP API client
    └── redis_cache2.py         # Redis dual-pool cache
```

---

## Authentication Flow

```
1. User visits /  (backend)
      ↓
2. Backend redirects to SSO proxy with callback URL
      ↓
3. SSO authenticates user, returns JWE token to /sample_page_1/callback
      ↓
4. Backend decrypts JWE → extracts username, payroll, deptcode
      ↓
5. Backend creates Redis session (TTL 3600s), sets httpOnly cookie
      ↓
6. Browser redirected to Vue frontend (http://localhost:5173/)
      ↓
7. Vue Router guard fires → calls backend page endpoint
      ↓
8. Backend validates cookie → checks role → returns user data + sidemenu
      ↓
9. Vue renders the page with user data from Pinia store
```

**Session storage:** Redis only. Cookie holds a random token, not user data.  
**Payroll is never in a URL.**

---

## Running for Development

### Backend
```bash
cd backend
python app.py
# Runs on http://localhost:8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# Runs on http://localhost:5173
# /api/* requests are proxied to http://localhost:8000
```

Open `http://localhost:8000` in browser — SSO will redirect you through login and back to the Vue app.

---

## Creating a New Page

### Step 1 — Copy a backend router

```bash
# Copy sample_page_1.py → my_new_page.py
cp backend/routers/sample_page_1.py backend/routers/my_new_page.py
```

Edit `my_new_page.py`:
```python
# 1. Change the router tag
router = APIRouter(tags=["my_new_page"])

# 2. Change the screen ID to your page's screen ID from the DB
screenaccess = auth.getcurrenscreenaccess(
    config["APP_ID"],
    config["MY_NEW_PAGE_SCREEN"],   # ← your screen ID key
    config["PROCESSCODE"],
)

# 3. Change the route name
@router.api_route("/", methods=["GET", "POST"], name="my_new_page")
async def my_new_page(...):
```

### Step 2 — Register in `app.py`

```python
from routers import my_new_page

app.include_router(
    my_new_page.router,
    prefix="/my_new_page",
    tags=["my_new_page"],
)
```

### Step 3 — Add screen ID to `conf/maincfg.json`

```json
"MY_NEW_PAGE_SCREEN": "100005"
```

### Step 4 — Add to `conf/sidemenu.json`

```json
{
  "page1": { "title": "Sample Page 1", "screen": "sample_page_1", "icon": "dashboard" },
  "page2": { "title": "Sample Page 2", "screen": "sample_page_2", "icon": "article" },
  "newpage": { "title": "My New Page",  "screen": "my_new_page",  "icon": "add_circle" }
}
```

Icon names come from [Material Icons](https://fonts.google.com/icons).

### Step 5 — Add a Vue route

```js
// frontend/src/router/index.js
{
  path: '/my_new_page',
  component: () => import('../views/MyNewPageView.vue'),
  meta: { page: 'my_new_page' },   // must match backend prefix
},
```

### Step 6 — Create the Vue view

```vue
<!-- frontend/src/views/MyNewPageView.vue -->
<script setup>
import { useAuthStore } from '../stores/auth'
import AppLayout from '../components/AppLayout.vue'

const auth = useAuthStore()
// auth.user is already populated by the router guard before this renders
</script>

<template>
  <AppLayout title="My New Page">
    <div v-if="auth.user">
      <!-- your page content here -->
      <p>Hello {{ auth.user.username }}</p>
    </div>
    <div v-else class="flex justify-center items-center h-48">
      <span class="loading loading-spinner loading-lg text-primary"></span>
    </div>
  </AppLayout>
</template>
```

---

## Key Concepts

### Router Guard (auth check happens here — not in views)

Every route with `meta: { page: '...' }` is protected. The guard runs before the page loads:

```js
// router/index.js
router.beforeEach(async (to) => {
  if (!to.meta.page) return true          // logout/error: skip check

  const result = await auth.fetchUser(to.meta.page)

  if (!result.ok) {
    if (result.reason === 'forbidden') return '/error?code=403'
    window.location.href = '/api/'        // redirect to SSO
    return false
  }

  return true                             // allow navigation
})
```

Routes without `meta.page` (`/logout`, `/error`) are **public** — no auth check.

### Pinia Store (shared session data)

```js
// stores/auth.js
const user = ref(null)   // null = not loaded yet

// auth.user is available in ALL components:
auth.user.username
auth.user.payroll
auth.user.sidemenu
auth.user.deptcode
```

`auth.user` is in-memory only — resets on browser refresh and is re-fetched from the backend on every page load via the router guard.

### AppLayout (slot-based layout)

Every page view wraps its content in `<AppLayout>`:

```vue
<AppLayout title="Page Title">
  <!-- your content goes here → rendered inside <slot /> -->
</AppLayout>
```

`AppLayout` provides: sticky topbar with live clock, dark sidebar with logo + username + logout dropdown, and footer. The `title` prop sets the page title in the topbar.

### Axios API (frontend → backend)

```js
// api/index.js
// Base URL is /api — Vite proxies this to http://localhost:8000 in dev
// withCredentials: true — sends the session cookie with every request
```

All API calls automatically include the session cookie. No need to pass auth tokens manually.

---

## Configuration Reference (`conf/maincfg.json`)

| Key | Description |
|---|---|
| `SSO_PROXY` | SSO login URL prefix |
| `JWEKEY` | 16-byte hex key for JWE token decryption |
| `AUTHTOKENS` | Array of auth tokens (one randomly selected per SSO redirect) |
| `APP_ID` | Prefix for Redis cache keys |
| `PROCESSCODE` | Process code for authorization checks |
| `FRONTEND_URL` | Vue dev server URL (used for CORS and SSO callback) |
| `AZURE_TENANT_ID` | Microsoft tenant ID for OAuth2 logout |
| `REDISHOST` | Redis server hostname |
| `REDIS_WRITE_PORT` | Redis write port (default 6379) |
| `REDIS_READ_PORT` | Redis read port (default 6380) |
| `REDISPASS` | Redis password |
| `REDISEXPIRE` | Session TTL in seconds (default 3600) |
| `LOT_INSTRUCTION_REGISTER_SCREEN` | Screen ID for sample_page_1 access check |
| `sidemenu` | Loaded from `sidemenu.json` at startup |

---

## Role-Based Access

Authorization is checked **in the backend** on every API call. The frontend only reacts to what the backend returns.

```python
# In each router:
role = auth.getuserrole(payroll, APP_ID, PROCESSCODE)
screenaccess = auth.getcurrenscreenaccess(APP_ID, SCREEN_ID, PROCESSCODE)
proceed2 = auth.validateprocesscode(APP_ID, SCREEN_ID, PROCESSCODE)
departcodeproceed = auth.validateuserdepart(APP_ID, SCREEN_ID, deptcode, PROCESSCODE)

if str(role) == "" or int(role) < int(screenaccess) or not proceed2 or not departcodeproceed:
    return JSONResponse({"error": "unauthorized"}, status_code=401)
```

**Sidemenu is filtered by role** in the backend — the frontend renders whatever it receives:
```python
if int(role) <= 11:
    sidemenu = { first_item_only }   # restricted users see limited menu
else:
    sidemenu = config["sidemenu"]    # full menu
```

> **Note:** The `<= 11` threshold is a placeholder. Replace with the correct role value for your app, or configure separate screen IDs per page in the database.

---

## Logout Flow

```
User clicks Logout (AppLayout dropdown)
  └── router.push('/logout')
       └── LogoutView mounts
            └── window.location.href = '/api/logout'
                 └── Backend deletes Redis session + clears cookie
                      └── Redirects to Microsoft OAuth2 logout
                           └── User chooses account to sign out
                                └── Microsoft redirects back to FRONTEND_URL
```

This is a **full browser navigation** (not AJAX) because it must leave the SPA to reach the external SSO/Microsoft logout URL.

---

## Production Checklist

- [ ] Set `secure=True` on `set_cookie()` calls (requires HTTPS)
- [ ] Uncomment `ic.disable()` in `app.py` to turn off debug output
- [ ] Set `FRONTEND_URL` to the production domain in `maincfg.json`
- [ ] Configure a reverse proxy (nginx) to serve the Vue build and proxy `/api` to FastAPI
- [ ] Run `npm run build` in `frontend/` — deploy the `dist/` folder
- [ ] Replace placeholder screen IDs with real values from the database
- [ ] Update `APP_ID`, `PROCESSCODE`, and `APP_NAME` in `maincfg.json`
- [ ] Update footer copyright name in `AppLayout.vue`

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend framework | Vue 3 (Composition API, `<script setup>`) |
| Frontend build | Vite |
| UI components | DaisyUI (Tailwind CSS v4) |
| State management | Pinia |
| Routing | Vue Router 4 |
| HTTP client | Axios |
| Backend framework | FastAPI |
| Session storage | Redis (dual read/write pools) |
| Database | Oracle (via oracledb + MCP API) |
| Auth | SSO via JWE + Microsoft OAuth2 |
| Icons | Material Icons |
| Font | Roboto |
