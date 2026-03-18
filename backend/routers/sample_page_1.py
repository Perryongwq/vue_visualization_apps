import json
import time
import secrets
from fastapi import APIRouter, Request, Depends
from fastapi.responses import RedirectResponse, JSONResponse
from jose import jwe
from auth.auth import thisauthorization
import logging

from commons.config_utilities import get_config, get_ic
from redis_cache2 import RedisStatus
from datetime import datetime
from commons.auth_helpers import (
    app_context,
    getoverallcode,
    getuseraccess,
    getscreenaccess,
)

logging.basicConfig(
    level=logging.DEBUG, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

router = APIRouter(tags=["sample_page_1"])


def is_expired(exptime):
    return int(float(exptime) - time.time()) < 0


def _frontend_error(config):
    return RedirectResponse(
        url=config.get("FRONTEND_URL", "http://localhost:5173") + "/error?code=401",
        status_code=302,
    )


@router.get("/callback")
async def iamback(request: Request, Authorization: str = None):
    """SSO callback — validates JWE token, creates Redis session, redirects to Vue frontend"""
    config = get_config()
    ic = get_ic()

    if Authorization is None:
        Authorization = request.query_params.get("Authorization", None)

    if Authorization is None or len(Authorization) < 10:
        return _frontend_error(config)

    try:
        payload = jwe.decrypt(Authorization, config["JWEKEY"]).decode("utf-8")
        if not payload:
            return _frontend_error(config)

        data = json.loads(payload)
        username = data["username"]
        payroll = data["payroll"]
        deptcode = data["deptcode"]
        newdeptcode = deptcode[:6]
        exptime = data["exp"]

        ic(payroll)

        if is_expired(exptime):
            return RedirectResponse(url="/", status_code=307)

        logger.debug(f"SSO callback — user: {username}, dept: {deptcode}")

        overallcode = await getoverallcode(config, ic)
        userright = await getuseraccess(config, ic)
        screenaccess = await getscreenaccess(config, ic)

        auth = thisauthorization(config, ic, overallcode, screenaccess, userright)
        newtoken = auth.generate_access_token(username, newdeptcode, payroll)
        useraccess = auth.filteruseraccess(config["APP_ID"], payroll)

        if useraccess is None or useraccess.empty or len(useraccess) == 0:
            return _frontend_error(config)

        if "noc0008" not in useraccess.columns or "rto0017" not in useraccess.columns:
            logger.error(f"Missing required columns: {useraccess.columns.tolist()}")
            return _frontend_error(config)

        session_token = secrets.token_urlsafe(32)
        cache = await app_context.get_cache(config)

        if cache:
            session_data = {
                "payroll": str(payroll),
                "username": str(username),
                "deptcode": str(newdeptcode),
                "token": str(newtoken) if newtoken else "",
                "cached_at": datetime.now().isoformat(),
            }
            cache_key = f"session:{session_token}"
            status, error = cache.store_session(cache_key, session_data)

            if status != RedisStatus.SUCCESS:
                logger.error(f"Failed to store session: {error}")
                return _frontend_error(config)

        response = RedirectResponse(
            url=config.get("FRONTEND_URL", "http://localhost:5173") + "/",
            status_code=302,
        )
        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            secure=False,  # Set True in production (HTTPS)
            samesite="lax",
            max_age=3600,
        )
        return response

    except Exception as e:
        logger.error(f"Error in SSO callback: {e}")
        return _frontend_error(config)


@router.api_route(
    "/", methods=["GET", "POST"], response_class=JSONResponse, name="sample_page_1"
)
async def sample_page_1(
    request: Request,
    config: dict = Depends(get_config),
    ic: dict = Depends(get_ic),
):
    try:
        session_token = request.cookies.get("session_token")
        if not session_token:
            return JSONResponse({"error": "not authenticated"}, status_code=401)

        cache = await app_context.get_cache(config)
        if not cache:
            return JSONResponse({"error": "service unavailable"}, status_code=503)

        cache_key = f"session:{session_token}"
        status, session_data, error = cache.get_session(cache_key)

        if status != RedisStatus.SUCCESS or not session_data:
            return JSONResponse({"error": "session expired"}, status_code=401)

        payroll = session_data.get("payroll", "")
        token = session_data.get("token", "")
        username = session_data.get("username", "")
        deptcode = session_data.get("deptcode", "")

        overallcode = await getoverallcode(config, ic)
        userright = await getuseraccess(config, ic)
        screenaccess_data = await getscreenaccess(config, ic)
        auth = thisauthorization(config, ic, overallcode, screenaccess_data, userright)

        role = auth.getuserrole(payroll, config["APP_ID"], config["PROCESSCODE"])
        screenaccess = auth.getcurrenscreenaccess(
            config["APP_ID"],
            config["LOT_INSTRUCTION_REGISTER_SCREEN"],
            config["PROCESSCODE"],
        )
        proceed2 = auth.validateprocesscode(
            config["APP_ID"],
            config["LOT_INSTRUCTION_REGISTER_SCREEN"],
            config["PROCESSCODE"],
        )
        departcodeproceed = auth.validateuserdepart(
            config["APP_ID"],
            config["LOT_INSTRUCTION_REGISTER_SCREEN"],
            deptcode,
            config["PROCESSCODE"],
        )

        if (
            str(role) == ""
            or int(role) < int(screenaccess)
            or not proceed2
            or not departcodeproceed
        ):
            return JSONResponse({"error": "unauthorized"}, status_code=401)

        if int(role) <= 11:
            sidemenu = {}
            full_sidemenu = config["sidemenu"]
            if full_sidemenu:
                first_key = next(iter(full_sidemenu))
                sidemenu[first_key] = full_sidemenu[first_key]
        else:
            sidemenu = config["sidemenu"]

        return JSONResponse(
            {
                "payroll": payroll,
                "username": username,
                "deptcode": deptcode,
                "token": token,
                "sidemenu": sidemenu,
                "year": datetime.now().year,
            }
        )

    except Exception as e:
        logger.error(f"Error in sample_page_1: {e}")
        return JSONResponse({"error": "internal server error"}, status_code=500)
