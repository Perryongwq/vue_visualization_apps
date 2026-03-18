# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Application

**Development:**
```bash
python app.py
```
Runs on http://0.0.0.0:8000 with auto-reload enabled.

**Docker:**
```bash
docker build -t gr_ewos_instruction .
docker run -p 8000:8000 gr_ewos_instruction
```

Note: Docker build pulls external dependencies from GitLab (amqp_logging2, utilfunc, Oracle client) automatically via CI/CD.

## Architecture Overview

This is a FastAPI web application for EWOS (Electronic Work Order System) instruction management with SSO authentication.

### SSO Authentication Flow

1. User hits `/` → Redirects to SSO proxy (163.50.34.41:8080)
2. SSO encrypts user credentials with JWE and redirects to `/sample_page_1/callback` with Authorization token
3. App decrypts JWT token (using JWEKEY from config), extracts: username, payroll, deptcode, expiration
4. App generates cryptographically secure `session_token` (32 random bytes)
5. Session data stored in Redis with key `session:{session_token}`, TTL 3600s
6. HTTP-only cookie `session_token` set (samesite=lax, secure=False for dev)
7. Protected pages validate session cookie on every request

**IMPORTANT**: Payroll is NEVER in URLs. All session data comes from secure cookies validated against Redis.

### Authorization System

Three-level validation on protected pages:
1. **User Role** - From user access rights table via MCP API
2. **Screen Access** - From screen access rights table
3. **Process Code & Department** - Additional validation layers

Authorization data is fetched from Oracle database via MCP API and cached in Redis with keys:
- `{APP_ID}_OVERALLCODEKEY` - Overall access codes
- `{APP_ID}_SCREENKEY` - Screen access rights
- `{APP_ID}_USERKEY` - User access rights

Cache TTL: 3600 seconds (configurable via REDISEXPIRE in maincfg.json)

### Session Management

**Cookie-based sessions** (NOT URL-based):
- Session token stored in HTTP-only cookie (prevents XSS)
- Session data in Redis: `{payroll, username, deptcode, token, cached_at}`
- All protected routes check `request.cookies.get("session_token")`
- Invalid/missing session → Redirect to SSO

**Pattern for protected routes:**
```python
session_token = request.cookies.get("session_token")
if not session_token:
    return RedirectResponse(url=config.get("ENDPOINT", ""), status_code=302)

cache_key = f"session:{session_token}"
status, session_data, error = cache.get_session(cache_key)

if status != RedisStatus.SUCCESS:
    return RedirectResponse(url=config.get("ENDPOINT", ""), status_code=302)

payroll = session_data.get("payroll", "")
# Continue with authorization checks...
```

## Configuration Files (conf/)

- **maincfg.json** - Main config: SSO, Redis, MCP API, screen IDs, JWEKEY, auth tokens
- **maincfg.json-production** - Production variant (same structure, different values)
- **dbcfg.json** - Oracle database connection (host, port, username, password, service name)
- **sql.json** - Parameterized SQL statements using Oracle named params (`:1`, `:2`, etc.)
- **sidemenu.json** - Side menu structure dynamically filtered by user role
- **mcp_setting.json** - MCP client configuration
- **pikacfg.json** - RabbitMQ/Pika configuration for AMQP messaging
- **apikey.json**, **mcpkey.json** - API keys for external services

**Critical Config Keys:**
- `JWEKEY`: Used for JWE token decryption (16-byte hex string)
- `AUTHTOKENS`: Array of tokens randomly selected for SSO redirect
- `APP_ID`: Prefix for Redis cache keys (e.g., "GR_EWOS_INSTRUCTION")
- `SAMPLE_PAGE_1_SCREEN`, `SAMPLE_PAGE_2_SCREEN`: Screen IDs for authorization

## Thread-Safe Config Access

**ALWAYS use dependency injection:**
```python
from commons.config_utilities import get_config, get_ic

@router.get("/endpoint")
async def endpoint(request: Request, config: dict = Depends(get_config), ic: dict = Depends(get_ic)):
    # Use config safely
```

DO NOT access `_config` directly - it's protected by RLock for thread safety.

## Router Pattern

Each page has two routes:
1. **SSO callback**: `@router.get("/callback")` - Handles SSO redirect, creates session
2. **Main page**: `@router.api_route("/", methods=["GET", "POST"])` - Validates session, renders page

**Router registration in app.py:**
```python
app.include_router(sample_page_1.router, prefix="/sample_page_1", tags=["sample_page_1"])
app.include_router(sample_page_2.router, prefix="/sample_page_2", tags=["sample_page_2"])
```

URLs: `/sample_page_1`, `/sample_page_1/callback`, `/sample_page_2`, `/sample_page_2/callback`, `/logout`

## Redis Cache

**Dual connection pools** (read/write separation):
- Write port: 6379
- Read port: 6380
- Max connections per pool: 20

**Usage:**
```python
cache = await app_context.get_cache(config)
status, error = cache.store_session(key, data)
status, data, error = cache.get_session(key)
status, error = cache.delete_session(key)
```

**Return status enum:** `RedisStatus.SUCCESS`, `REDIS_UNAVAILABLE`, `INVALID_INPUT`, `SERIALIZATION_ERROR`, `NOT_FOUND`, `CONNECTION_ERROR`

## MCP API Client

Custom client for internal MCP (Model Collaboration Protocol) API:
```python
from mcp.apifunc import MCPClient

async with MCPClient(server_url=mcp_server, config_path=config["APIKEY_PATH"]) as client:
    if not client.load_api_key():
        return None
    if not await client.initialize(config["APP_NAME"], config["CLIENT_VERSION"]):
        return None
    result = await client.dynamic_db_query(query_type, **query_args)
```

Handles streaming responses with decompression (client_decompression.py).

## Database Access

**Oracle Database** via oracledb driver:
- Instant client 19.25 required (auto-installed in Docker)
- Connection via dbcfg.json
- SQL statements in sql.json with named parameters

**Pattern:**
```python
from db.db import dbfunc

db = dbfunc(config, ic)
# Use db methods
```

## Template Rendering

**Jinja2 templates** in `templates/` directory:
```python
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")

return templates.TemplateResponse("sample_page_1/sample_page_1.html", {
    "request": request,  # REQUIRED
    "fileserverurl": config["CDN_SERVER"],
    "payroll": payroll,
    "username": username,
    "token": token,
    "sidemenu": sidemenu,
    "year": datetime.now().year
})
```

**Template structure:**
- `sample_page_1/sample_page_1.html` - Main dashboard
- `sample_page_2/sample_page_2.html` - Secondary page
- `error401.html`, `error403.html`, `unauthorized.html` - Error pages
- `logout.html` - Logout confirmation

## Creating New Pages

1. **Copy existing router** (e.g., `sample_page_1.py` → `new_page.py`):
   - Update `router = APIRouter(tags=["new_page"])`
   - Update function names and route names
   - Update config key references (e.g., `NEW_PAGE_SCREEN`)
   - Update template path

2. **Copy template folder** (e.g., `sample_page_1/` → `new_page/`)
   - Update page titles and headers
   - Customize form fields

3. **Register in app.py**:
   ```python
   from routers import new_page
   app.include_router(new_page.router, prefix="/new_page", tags=["new_page"])
   ```

4. **Add to config**:
   - Add `"NEW_PAGE_SCREEN": "100005"` to maincfg.json
   - Add menu item to sidemenu.json if needed

## Error Handling & Logging

**AMQP-based logging** via utilfunc:
```python
from util.utilfunc import utilfunc

util = utilfunc(app_name, function_name)
util.send_critical(error_message)  # Send to AMQP queue
util.amqp_message(message)
```

**Icecream debug output** (enabled via config):
```python
from commons.config_utilities import get_ic

ic = get_ic()
ic(variable)  # Prints with context
```

Can be disabled: `ic.disable()` or set `"ICECREAMMODE": "FALSE"` in config.

## External Dependencies (Cloned During Build)

These are NOT in version control but pulled via GitLab CI:
- `mesapps/common_library/python/amqp_logging2.git` - AMQP logging framework
- `mesapps/common_library/python/utilfunc` - Utility functions
- `mesapps/common_library/binary/oracle_client/oracle19_25.git` - Oracle instant client
- `mesapps/amqpconnection.git` - RabbitMQ wrapper
- `system_scripts/semversion` - Version incrementing script

**Build process** (`.gitlab-ci.yml`):
1. Clone dependencies
2. Copy into project
3. Build Docker image
4. Push to registry (163.50.34.38:5002/mesapps/common/gr_ewos_instruction)

## Side Menu & Role-Based Access

**Dynamic menu** from sidemenu.json filtered by user role:
- Role ≤ 11: Show only first menu item (limited access)
- Role > 11: Show all menu items (full access)

Menu items link to route names (not URLs with payroll).

## Security Notes

1. **Secrets in config files** - JWEKEY, REDISPASS, AUTHTOKENS are in maincfg.json (NOT in env vars)
2. **HTTP-only cookies** - Prevent XSS attacks
3. **No payroll in URLs** - All session data from secure cookies
4. **SameSite=lax** - CSRF protection while allowing SSO redirects
5. **Token encryption** - JWE with A256GCM (AES-256-GCM)
6. **Session expiration** - 3600s TTL in Redis
7. **secure=False in development** - Change to `secure=True` in production for HTTPS-only cookies

## Common Patterns

**Authorization validation:**
```python
role = auth.getuserrole(payroll, config["APP_ID"], config["PROCESSCODE"])
screenaccess = auth.getcurrenscreenaccess(config["APP_ID"], config["SCREEN_ID"], config["PROCESSCODE"])
proceed2 = auth.validateprocesscode(config["APP_ID"], config["SCREEN_ID"], config["PROCESSCODE"])
departcodeproceed = auth.validateuserdepart(config["APP_ID"], config["SCREEN_ID"], deptcode, config["PROCESSCODE"])

if str(role) == "" or int(role) < int(screenaccess) or not proceed2 or not departcodeproceed:
    return render_error_template("error401.html", request, config)
```

**Logout pattern:**
```python
session_token = request.cookies.get("session_token")
cache_key = f"session:{session_token}"
cache.delete_session(cache_key)

response = templates.TemplateResponse("logout.html", context)
response.delete_cookie(key="session_token")
return response
```

## Project-Specific Notes

- **No test framework configured** - Relies on manual testing
- **No linting setup** - No flake8, black, or pre-commit hooks
- **Oracle-specific** - Uses Oracle database with named parameters (`:1`, `:2` syntax)
- **Internal network** - SSO proxy, MCP API, Redis all on 163.50.34.x network
- **Version management** - Automated via semversion script in CI/CD
- **Changelog** - Auto-updated in Changeslog.md on version bump
