from contextlib import asynccontextmanager
import sys, secrets
import logging, signal, asyncio
import time
import urllib.parse
import threading
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from redis_cache2 import RedisStatus
from icecream import ic
from icecream import install
import uvicorn
from commons.config_utilities import get_config, get_ic
from commons.auth_helpers import app_context
from routers import (
    sample_page_1,
    sample_page_2,
    ct600,
)

# Configure detailed logging
logging.basicConfig(
    level=logging.DEBUG, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Suppress noisy third-party loggers
logging.getLogger("pika").setLevel(logging.WARNING)
logging.getLogger("pika.connection").setLevel(logging.WARNING)
logging.getLogger("pika.callback").setLevel(logging.WARNING)
logging.getLogger("pika.adapters").setLevel(logging.WARNING)


# Use thread-safe config access
config = get_config()
ic = get_ic()

#####disable for production
# ic.disable()

# Global shutdown coordination
_shutdown_event = threading.Event()
_shutdown_lock = threading.Lock()


# AppContext is now imported from commons.auth_helpers
def graceful_shutdown():
    """Graceful shutdown helper"""
    global _shutdown_event

    if _shutdown_event.is_set():
        return  # Already shutting down

    with _shutdown_lock:
        if _shutdown_event.is_set():
            return

        logger.info("Initiating graceful shutdown...")
        _shutdown_event.set()

        # Schedule shutdown coroutine
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                loop.create_task(app_context.shutdown())
            else:
                # Create new event loop for shutdown
                new_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(new_loop)
                new_loop.run_until_complete(app_context.shutdown())
                new_loop.close()
        except RuntimeError:
            # No running loop, run shutdown synchronously
            asyncio.run(app_context.shutdown())


def signal_handler(signum, frame):
    """Improved signal handler with better race condition handling"""
    logger.info(f"Received signal {signum}, initiating shutdown...")
    graceful_shutdown()
    sys.exit(0)


# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan context manager for startup and shutdown"""
    # Startup
    logger.info("Starting FastAPI application...")
    try:
        # Initialize the app context cache
        await app_context.get_cache()
        logger.info("Application startup complete")
        yield
    finally:
        # Shutdown
        logger.info("Shutting down FastAPI application...")
        await app_context.shutdown()
        logger.info("Application shutdown complete")


# Create FastAPI app with lifespan
app = FastAPI(
    title="EWOS Instruction Management Application",
    description="Manage EWOS Instructions",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
frontend_url = config.get("FRONTEND_URL", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    sample_page_1.router,
    prefix="/sample_page_1",
    tags=["sample_page_1"],
)

app.include_router(
    sample_page_2.router,
    prefix="/sample_page_2",
    tags=["sample_page_2"],
)

app.include_router(
    ct600.router,
    prefix="/ct600",
    tags=["ct600"],
)

# Serve CT600 inspection images (PNG) from backend/data/results
_ct600_static_root = "data/results"
app.mount(
    "/ct600/static/results",
    StaticFiles(directory=_ct600_static_root),
    name="ct600_results_static",
)


# Helper functions moved to commons.auth_helpers
@app.get("/")
async def root():
    """Root endpoint - SSO authentication required for all users"""
    config = get_config()  # Thread-safe config access

    # issue a tokens that randomize from an array
    # AUTHTOK = config["AUTHTOKENS"][random.randint(0, len(config["AUTHTOKENS"]) - 1)]
    # Change on 11 july 2025 by peter goh
    AUTHTOK = secrets.choice(config["AUTHTOKENS"])

    # Change below to the ip address and port number of your application here
    headerjwt = (
        config["SSO_PROXY"]
        + config["ENDPOINT"]
        + "sample_page_1/callback&Authorization="
        + AUTHTOK
    )
    logger.info(headerjwt)
    return RedirectResponse(url=headerjwt, status_code=307)


@app.get("/reset")
async def resetredis():
    """Reset Redis cache with thread-safe access"""
    try:
        if _shutdown_event.is_set():
            raise HTTPException(status_code=503, detail="Application is shutting down")

        config = get_config()
        cache = await app_context.get_cache(config)

        # Check if cache is None
        if cache is None:
            raise HTTPException(status_code=503, detail="Cache not available")

        # Updated method calls for RedisCache2
        cache_key1 = config["APP_ID"] + "_" + config["REDIS_OVERALLCODE"]
        cache_key2 = config["APP_ID"] + "_" + config["REDIS_SCREENRIGHTKEY"]
        cache_key3 = config["APP_ID"] + "_" + config["REDIS_USERRIGHTKEY"]

        status1, error1 = cache.delete_session(cache_key1)
        status2, error2 = cache.delete_session(cache_key2)
        status3, error3 = cache.delete_session(cache_key3)

        if all(
            status in [RedisStatus.SUCCESS, RedisStatus.NOT_FOUND]
            for status in [status1, status2, status3]
        ):
            return {"status": "Auth redis cache reset completed"}
        else:
            logger.error(f"Cache reset errors - {error1}, {error2}, {error3}")
            raise HTTPException(status_code=500, detail="Partial cache reset failure")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting cache: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reset cache: {str(e)}")


# START Logout Endpoint
@app.api_route(
    "/logout",
    methods=["GET", "POST"],
    name="logoutscreen",
)
async def logoutscreen(
    request: Request,
    config: dict = Depends(get_config),
):
    """Logout — clears Redis session and cookie, redirects to Microsoft OAuth2 logout"""
    try:
        session_token = request.cookies.get("session_token")
        cache = await app_context.get_cache(config)

        if cache and session_token:
            cache_key = f"session:{session_token}"
            status, error = cache.delete_session(cache_key)
            if status != RedisStatus.SUCCESS:
                logger.error(f"Failed to delete session: {error}")

        tenant_id = config.get("AZURE_TENANT_ID", "")
        post_logout_uri = urllib.parse.quote(
            config.get("FRONTEND_URL", config.get("ENDPOINT", "/")), safe=""
        )
        ms_logout_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/logout?post_logout_redirect_uri={post_logout_uri}"

        response = RedirectResponse(url=ms_logout_url, status_code=302)
        response.delete_cookie(key="session_token", httponly=True, samesite="lax")
        return response

    except Exception as e:
        logger.error(f"Error in logout: {e}")
        tenant_id = config.get("AZURE_TENANT_ID", "")
        post_logout_uri = urllib.parse.quote(
            config.get("FRONTEND_URL", config.get("ENDPOINT", "/")), safe=""
        )
        ms_logout_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/logout?post_logout_redirect_uri={post_logout_uri}"
        response = RedirectResponse(url=ms_logout_url, status_code=302)
        response.delete_cookie(key="session_token", httponly=True, samesite="lax")
        return response


# END Logout Endpoint


def is_expired(exptime):
    """Check if token is expired - no thread safety issues here"""
    exptime = float(exptime) - time.time()
    logger.info(f"How many seconds before token expire : {exptime}")

    if int(exptime) < 0:
        return True

    return False


if __name__ == "__main__":
    try:
        logger.info("Starting FastAPI application...")
        uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=False, access_log=True)
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Application error: {e}")
    finally:
        # Ensure proper cleanup
        logger.info("Performing final cleanup...")
        graceful_shutdown()
