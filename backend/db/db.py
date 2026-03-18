import calendar
import logging
import pandas as pd
import sys
import json
from datetime import datetime
from util.utilfunc import utilfunc
import oracledb
from fastapi import APIRouter, Request, Form, Depends

logger = logging.getLogger(__name__)
format = "%Y/%m/%d %H:%M:%S"


class dbfunc:

    def __init__(self, config: dict, ic: dict):
        global dbcfg
        # self.read_dbcfg()
        try:
            self.dbcfg = config
            self.appID = config["APP_NAME"]
            oracledb.init_oracle_client()

        except Exception as er:
            logger.warning("Error:" + str(er))
            sys.exit(f"Error: ${er}")
        logger.warning(f"dbfunc class initialize  : {datetime.now()}")

    def __del__(self):
        logger.warning(f"dbfunc class destruct at : {datetime.now()}")

    def error_log(self, funcname, msg):
        logger.error(f"{datetime.now()} {funcname} error: {msg}")
        logger.warning(f"{datetime.now()} {funcname} error: {msg}")
        util = utilfunc(self.appID, funcname)
        util.send_critical(msg)
