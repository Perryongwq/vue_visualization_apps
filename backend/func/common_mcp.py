from datetime import datetime
import logging
from mcp.apifunc import MCPClient
from util.utilfunc import utilfunc

logger = logging.getLogger(__name__)


def error_log(ic, config, funcname, msg):
    util = utilfunc(config["APP_NAME"], funcname)
    detailerror = util.amqp_message(msg)
    print(f"Error in {funcname}: {detailerror}")
    logger.error(f"{datetime.now()} {funcname} error: {detailerror}")
    ic(f"{datetime.now()} {funcname} error: {msg}")
    util.send_critical(msg)


async def caller_func(
    ic,
    config,
    table_name,
    columns="*",
    distinct=False,
    condition=None,
    order_by=None,
    limit=None,
    aggregate_functions=None,
    string_functions=None,
    count_only=False,
    group_by=None,
    mcp_server="eprass19c",
):
    """
    Function to get data from the database with extended query options.
    """
    funcname = "caller_func"
    logger.info(f"{datetime.now()} {funcname} started")

    try:
        if mcp_server == "eprass":
            query = "realtimedb_query"
            mcp_server = config["MCP_SERVER_EPRASS"]
        elif mcp_server == "eprass19c":
            query = "realtimedb_query"
            mcp_server = config["MCP_SERVER_EPRASS_19C"]
        elif mcp_server == "prass":
            query = "prassdb_query"
            mcp_server = config["MCP_SERVER_PRASS"]
        elif mcp_server == "pmss":
            query = "pmssdb_query"
            mcp_server = config["MCP_SERVER_PMSS"]
        elif mcp_server == "testenv":
            query = "prassdb_query"
            mcp_server = config["MCP_SERVER_TESTENV"]

        client = MCPClient(server_url=mcp_server, config_path=config["APIKEY_PATH"])

        async with client:
            # Load API key
            if not client.load_api_key():
                logger.info("Failed to load API key")
                return

            # Initialize client
            if not await client.initialize(
                config["APP_NAME"], config["CLIENT_VERSION"]
            ):
                logger.info("Failed to initialize client")
                return

            # Build query arguments
            query_args = {
                "columns": str(columns),
                "table": str(table_name),
                "distinct": distinct,
                "order_by": order_by if order_by else None,
                "conditions": condition if condition else None,
                "limit": limit,
            }
            if aggregate_functions:
                query_args["aggregate_functions"] = aggregate_functions
            if string_functions:
                query_args["string_functions"] = string_functions
            if count_only:
                query_args["count_only"] = count_only
            if group_by:
                query_args["group_by"] = group_by

            # Example query
            try:

                result = await client.dynamic_db_query(query, **query_args)

                if result:
                    logger.info(f"\nQuery result: {result.get('row_count', 0)} rows")
                    return result
                else:
                    logger.info("Query failed")
                    return None

            except Exception as e:
                logger.error(f"Query error in caller_func : {e}")

    except Exception as e:
        ic(f"caller_func : {e}")
        error_log(ic, config, funcname, str(e))
        return None


# authorization functions - to get user access/screen access/app setting from db


async def getScreenAccessRight(ic, config, appid):
    """
    Function to get getScreenAccessRight from the database.
    """
    funcname = "getScreenAccessRight"
    result = None

    try:
        columns = "RTO0006,IDN0001,RTO0017, RTO0018, RID0014, MSC14036, NOC0008"
        table = "eprass.rsp0004_v2"
        conditions = {"rto0006": appid}
        order_by = None

        result = await caller_func(
            ic,
            config,
            table_name=table,
            columns=columns,
            condition=conditions,
            order_by=order_by,
        )

        return result
    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return None


async def getAllUserAccessRight(ic, config, appid):
    """
    Function to get getAllUserAccessRight from the database.
    """
    funcname = "getAllUserAccessRight"
    result = None

    try:
        columns = (
            "cdc0145, rid0010, rid0011, RTO0006, RTO0017, rid0012, noc0008, idn0001"
        )
        table = "eprass.rsp0003_v2"
        conditions = {"rto0006": appid}
        order_by = None

        result = await caller_func(
            ic,
            config,
            table_name=table,
            columns=columns,
            condition=conditions,
            order_by=order_by,
        )

        return result
    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return None


async def getallaccesscode(ic, config, appid):
    """
    Function to get getallaccesscode from the database.
    """
    funcname = "getallaccesscode"
    result = None

    try:
        columns = "rto0006, RTO0011_01, RTO0011_02, MSC14036, RTO0011_03"
        table = "eprass.rsp0009"
        conditions = {"rto0006": appid}
        order_by = None

        result = await caller_func(
            ic,
            config,
            table_name=table,
            columns=columns,
            condition=conditions,
            order_by=order_by,
        )

        return result
    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return None


async def getemailconfigbyappid(ic, config, appid):
    """
    Function to get getemailconfigbyappid from the database.
    """
    funcname = "getemailconfigbyappid"
    result = None

    try:

        table = "eprass.rsp0013"
        conditions = {"rto0006": appid}
        limit = None

        result = await caller_func(
            ic, config, table_name=table, condition=conditions, limit=limit
        )

        return result
    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return None
