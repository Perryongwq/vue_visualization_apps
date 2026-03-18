import json
import logging
import pandas as pd
from auth.auth import thisauthorization
from commons.config_utilities import get_config, get_ic
from redis_cache2 import RedisCache2, RedisStatus

logger = logging.getLogger(__name__)

class AppContext:
    """Application context manager for thread-safe resource access"""
    
    def __init__(self):
        self._cache = None
        self._lock = None
        self._initialized = False
    
    async def get_cache(self, config=None):
        """Get thread-safe cache instance"""
        if not self._initialized and self._cache is None:
            try:
                config = config or get_config()
                self._cache = RedisCache2(
                    config_path="conf/maincfg.json", appid=config["APP_ID"]
                )
                self._initialized = True
                logger.info("Redis cache connected successfully")
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                self._cache = None
        return self._cache
    
    async def shutdown(self):
        """Shutdown the app context"""
        logger.info("Shutting down app context...")
        if self._cache:
            try:
                # Close Redis connections and clean up connection pools
                self._cache.close()
                logger.info("Redis cache closed successfully")
            except Exception as e:
                logger.error(f"Error during cache shutdown: {e}")
        self._cache = None
        self._initialized = False

# Global app context instance
app_context = AppContext()

async def fetch_and_cache_data(cache, config, redis_key, auth_method, description):
    """Generic function to fetch and cache authorization data"""
    try:
        if not cache:
            logger.error(f"No cache available for {description}")
            return pd.DataFrame()

        cache_key = f"{config['APP_ID']}_{redis_key}"

        # Updated method call for RedisCache2
        status, session_data, error_msg = cache.get_session(cache_key)

        if status != RedisStatus.SUCCESS:
            # Cache miss or error - fetch new data
            ic = get_ic()
            auth = thisauthorization(config, ic)
            result = await getattr(auth, auth_method)()

            if (
                result
                and "data" in result
                and "columns" in result["data"]
                and "rows" in result["data"]
            ):
                df = pd.DataFrame(
                    result["data"]["rows"], columns=result["data"]["columns"]
                )
                df.columns = df.columns.str.lower()
                data = df.to_json(orient="records", index=False)

                # Store using RedisCache2 method
                store_status, store_error = cache.store_session(
                    cache_key, {"data": data}
                )

                if store_status == RedisStatus.SUCCESS:
                    logger.info(f"Updated {description} successfully")
                else:
                    logger.error(f"Failed to update {description}: {store_error}")

        # Get the cached data
        status, cached_data, error_msg = cache.get_session(cache_key)
        if status == RedisStatus.SUCCESS and cached_data:
            return pd.DataFrame(json.loads(cached_data.get("data", "[]")))
        else:
            return pd.DataFrame()

    except Exception as e:
        logger.error(f"Error in {description}: {e}")
        return pd.DataFrame()


async def getoverallcode(config, ic):
    """Get overall code data with thread-safe cache access"""
    cache = await app_context.get_cache(config)
    return await fetch_and_cache_data(
        cache,
        config,
        config["REDIS_OVERALLCODE"],
        "getallaccesscode",
        "overall code data",
    )


async def getuseraccess(config, ic):
    """Get user access data with thread-safe cache access"""
    cache = await app_context.get_cache(config)
    return await fetch_and_cache_data(
        cache,
        config,
        config["REDIS_USERRIGHTKEY"],
        "getAllUserAccessRight",
        "user access right cache",
    )


async def getscreenaccess(config, ic):
    """Get screen access data with thread-safe cache access"""
    cache = await app_context.get_cache(config)
    return await fetch_and_cache_data(
        cache,
        config,
        config["REDIS_SCREENRIGHTKEY"],
        "getAllScreenAccessRight",
        "screen access right cache",
    ) 