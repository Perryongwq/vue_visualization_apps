# Copilot Instructions — Vue + FastAPI SPA Template

This is a full-stack **Single Page Application (SPA)** template. The **Vue 3 frontend** handles all UI. The **FastAPI backend** is a pure JSON API — it renders no HTML.

---

## Project Structure

```
vue_template/
├── frontend/          # Vue 3 + Vite SPA
└── backend/           # FastAPI JSON API
```

---

## Frontend (Vue 3)

### Stack
- **Vue 3** with `<script setup>` Composition API
- **Vite** for build tooling
- **DaisyUI v5** + **Tailwind CSS v4** for UI components
- **Pinia** for state management (NOT Vuex)
- **Vue Router 4** for client-side routing
- **Axios** for HTTP requests

### Key Files
- `src/main.js` — app entry, mounts Vue + Pinia + Router
- `src/App.vue` — shell only, contains just `<RouterView />`
- `src/router/index.js` — routes with navigation guard
- `src/stores/auth.js` — Pinia store holding user session data
- `src/api/index.js` — axios instance, base URL `/api`, `withCredentials: true`
- `src/components/AppLayout.vue` — layout shell: topbar + sidebar + `<slot />`
- `src/components/SideMenu.vue` — renders sidemenu from `auth.user.sidemenu`

### Routing Pattern

Every protected route has `meta: { page: 'route_name' }`:
```js
{ path: '/my_page', component: () => import('../views/MyPageView.vue'), meta: { page: 'my_page' } }
```

Routes without `meta.page` (`/logout`, `/error`) are public — no auth check.

The navigation guard in `router/index.js` calls `auth.fetchUser(to.meta.page)` before every protected route. Views do NOT contain auth logic.

### View Pattern

All views follow this structure — no auth logic inside the view:
```vue
<script setup>
import { useAuthStore } from '../stores/auth'
import AppLayout from '../components/AppLayout.vue'

const auth = useAuthStore()
// auth.user is already populated by the router guard before this component renders
</script>

<template>
  <AppLayout title="Page Title">
    <div v-if="auth.user">
      <!-- page content -->
    </div>
    <div v-else class="flex justify-center items-center h-48">
      <span class="loading loading-spinner loading-lg text-primary"></span>
    </div>
  </AppLayout>
</template>
```

### Pinia Store (`stores/auth.js`)

- `auth.user` — holds `{ payroll, username, deptcode, token, sidemenu, year }` from backend
- `auth.user` is `null` until `fetchUser()` resolves
- In-memory only — resets on browser refresh, re-fetched on every route via guard
- `fetchUser(page)` returns `{ ok: true }` or `{ ok: false, reason: 'forbidden' | 'unauthenticated' }`

### AppLayout Slot

Wrap page content in `<AppLayout title="...">` — content renders inside `<slot />`:
```vue
<AppLayout title="My Page">
  <!-- everything here goes into the main content area -->
</AppLayout>
```

### Axios API

Base URL is `/api`. Vite proxies `/api/*` → `http://localhost:8000/*` in dev.
Always use `withCredentials: true` (already set in `api/index.js`) to send the session cookie.

```js
import api from '../api'
const response = await api.get('/my_page/')
```

### Tailwind / DaisyUI

- Import style: `@import "tailwindcss"` + `@plugin "daisyui"` in `style.css`
- Use `@tailwindcss/vite` plugin (NOT `tailwind.config.js`)
- DaisyUI components: `btn`, `card`, `menu`, `drawer`, `dropdown`, `loading`, `fieldset`

### Logout

Logout must be a **full browser navigation**, not AJAX:
```js
window.location.href = '/api/logout'
```
The backend clears the Redis session and cookie, then redirects to Microsoft OAuth2 logout.

---

## Backend (FastAPI)

### Stack
- **FastAPI** — returns JSON only, no HTML rendering
- **Redis** — session storage (dual read/write pools)
- **Oracle DB** — via oracledb driver + MCP API
- **SSO** — JWE token decryption via `python-jose`

### Key Files
- `app.py` — FastAPI app, CORS, root SSO redirect, logout endpoint
- `routers/sample_page_1.py` — SSO callback + page 1 data endpoint
- `routers/sample_page_2.py` — SSO callback + page 2 data endpoint
- `conf/maincfg.json` — all configuration (SSO, Redis, screen IDs, keys)
- `conf/sidemenu.json` — sidebar menu structure
- `commons/config_utilities.py` — thread-safe config access
- `commons/auth_helpers.py` — `app_context`, `getoverallcode`, `getuseraccess`, `getscreenaccess`
- `redis_cache2.py` — Redis cache class

### Config Access — ALWAYS use dependency injection

```python
from commons.config_utilities import get_config, get_ic

@router.get("/endpoint")
async def endpoint(request: Request, config: dict = Depends(get_config), ic = Depends(get_ic)):
    # use config safely
```

Never access `_config` directly — it is protected by RLock.

### Router Pattern

Each page has exactly two routes:

**1. SSO Callback** — decrypts JWE, creates Redis session, sets cookie, redirects to Vue:
```python
@router.get("/callback")
async def iamback(request: Request, Authorization: str = None):
```

**2. Page Data Endpoint** — validates session, checks role, returns JSON:
```python
@router.api_route("/", methods=["GET", "POST"], response_class=JSONResponse, name="my_page")
async def my_page(request: Request, config: dict = Depends(get_config), ic = Depends(get_ic)):
```

### Authorization Pattern

Every page endpoint follows this exact check sequence:
```python
# 1. Check session cookie
session_token = request.cookies.get("session_token")
if not session_token:
    return JSONResponse({"error": "not authenticated"}, status_code=401)

# 2. Get session from Redis
cache_key = f"session:{session_token}"
status, session_data, error = cache.get_session(cache_key)
if status != RedisStatus.SUCCESS or not session_data:
    return JSONResponse({"error": "session expired"}, status_code=401)

# 3. Load auth data
overallcode = await getoverallcode(config, ic)
userright   = await getuseraccess(config, ic)
screendata  = await getscreenaccess(config, ic)
auth = thisauthorization(config, ic, overallcode, screendata, userright)

# 4. Check role + screen + process + department
role               = auth.getuserrole(payroll, config["APP_ID"], config["PROCESSCODE"])
screenaccess       = auth.getcurrenscreenaccess(config["APP_ID"], config["MY_PAGE_SCREEN"], config["PROCESSCODE"])
proceed2           = auth.validateprocesscode(config["APP_ID"], config["MY_PAGE_SCREEN"], config["PROCESSCODE"])
departcodeproceed  = auth.validateuserdepart(config["APP_ID"], config["MY_PAGE_SCREEN"], deptcode, config["PROCESSCODE"])

if str(role) == "" or int(role) < int(screenaccess) or not proceed2 or not departcodeproceed:
    return JSONResponse({"error": "unauthorized"}, status_code=401)
```

Use **401** for unauthenticated (no/expired session) and **403** for forbidden (has session but insufficient role). The frontend router guard handles both differently.

### Sidemenu Filtering by Role

```python
# Restricted users see only the first menu item
if int(role) <= 11:
    sidemenu = {}
    full_sidemenu = config["sidemenu"]
    if full_sidemenu:
        first_key = next(iter(full_sidemenu))
        sidemenu[first_key] = full_sidemenu[first_key]
else:
    sidemenu = config["sidemenu"]
```

Replace `11` with the correct role threshold for your app.

### JSON Response Shape

Every page endpoint returns this shape — frontend depends on it:
```python
return JSONResponse({
    "payroll":  payroll,
    "username": username,
    "deptcode": deptcode,
    "token":    token,
    "sidemenu": sidemenu,
    "year":     datetime.now().year,
})
```

Add extra fields for your page data after `year`.

### Session Cookie

```python
response.set_cookie(
    key="session_token",
    value=session_token,
    httponly=True,
    secure=False,   # Change to True in production (HTTPS)
    samesite="lax",
    max_age=3600,
)
```

When deleting the cookie on logout, include the same attributes:
```python
response.delete_cookie(key="session_token", httponly=True, samesite="lax")
```

### CORS

Scoped to `FRONTEND_URL` from config. Never use `"*"` — credentials require an explicit origin.

```python
app.add_middleware(CORSMiddleware,
    allow_origins=[config.get("FRONTEND_URL", "http://localhost:5173")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## Adding a New Page — Checklist

### Backend
1. Copy `routers/sample_page_1.py` → `routers/my_new_page.py`
2. Change `router = APIRouter(tags=["my_new_page"])`
3. Change screen ID key: `config["MY_NEW_PAGE_SCREEN"]`
4. Change route name: `name="my_new_page"`
5. Register in `app.py`: `app.include_router(my_new_page.router, prefix="/my_new_page")`
6. Add to `conf/maincfg.json`: `"MY_NEW_PAGE_SCREEN": "100005"`
7. Add to `conf/sidemenu.json`: `{ "title": "...", "screen": "my_new_page", "icon": "..." }`

### Frontend
1. Add route in `router/index.js` with `meta: { page: 'my_new_page' }`
2. Create `views/MyNewPageView.vue` using the view pattern above

---

## Configuration Keys (`conf/maincfg.json`)

| Key | Purpose |
|---|---|
| `SSO_PROXY` | SSO login URL |
| `JWEKEY` | 16-byte hex key for JWE decryption |
| `AUTHTOKENS` | Array of auth tokens for SSO redirect |
| `APP_ID` | Redis cache key prefix |
| `PROCESSCODE` | Process code for auth checks |
| `FRONTEND_URL` | Vue app URL (CORS + SSO callback redirect) |
| `AZURE_TENANT_ID` | Microsoft tenant for OAuth2 logout |
| `REDISHOST` / `REDIS_WRITE_PORT` / `REDIS_READ_PORT` / `REDISPASS` | Redis connection |
| `REDISEXPIRE` | Session TTL in seconds |
| `*_SCREEN` keys | Screen IDs per page for role-based access |

---

## Security Rules

- **Payroll is never in a URL** — always from Redis session via cookie
- **httpOnly cookie** — never accessible from JavaScript
- **Backend controls all access** — frontend only reacts to API responses
- **401 vs 403**: 401 = no session → redirect to SSO. 403 = has session, no access → error page
- **Logout uses full browser navigation** — `window.location.href`, never AJAX

---

## What Does NOT Exist in This Project

- No Jinja2 templates — backend renders no HTML
- No static file serving from backend — all assets in `frontend/public/` or `frontend/src/assets/`
- No localStorage / sessionStorage — Pinia store is in-memory only
- No Vuex — use Pinia only
- No `tailwind.config.js` — Tailwind v4 configured via `@tailwindcss/vite` plugin
