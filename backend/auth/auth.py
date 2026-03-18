import random
from fastapi import Depends
import pandas as pd
from configreader.configreader import configreader
import time
from jose import jwe
import json
import logging
from datetime import datetime
from func import common_mcp
from util.utilfunc import utilfunc

logger = logging.getLogger(__name__)
format = "%Y/%m/%d %H:%M:%S"


class thisauthorization:

    def __init__(
        self,
        config: dict,
        ic: dict,
        overallcode=pd.DataFrame(),
        screenright=pd.DataFrame(),
        userright=pd.DataFrame(),
    ):
        cdatetime = datetime.now().strftime(format)

        self.appid = config["APP_ID"]
        self.appname = config["APP_NAME"]
        self.processcode = config["PROCESSCODE"]
        self.jwtlifespan = config["JWT_LIFESPAN"]
        self.jwekey = config["JWEKEY"]
        self.algorithm = config["ALGORITHM"]
        self.encryption = config["ENCRYPTION"]
        self.ic = ic
        self.config = config

        self.overallscreenaccess = screenright
        self.overalluseraccess = userright
        self.overallcode = overallcode

        print(f"authorization class started : {cdatetime}")

    def __del__(self):
        cdatetime = datetime.now().strftime(format)
        print(f"authorization class destroyed : {cdatetime}")

    async def getallaccesscode(self):
        try:
            df = await common_mcp.getallaccesscode(self.ic, self.config, self.appid)
            return df

        except Exception as e:
            logger.info("Error Occured on getallaccesscode func: %s", e)
            print(("Error Occured on getallaccesscode func: %s", e))
            funcname = "getallaccesscode"
            util = utilfunc(self.appname, funcname)
            util.send_critical(e)
            return {}

    async def getAllScreenAccessRight(self):
        try:
            overallscreenaccess = await common_mcp.getScreenAccessRight(
                self.ic, self.config, self.appid
            )
            return overallscreenaccess

        except Exception as e:
            logger.info("Error Occured on getAllScreenAccessRight func: %s", e)
            funcname = "getAllScreenAccessRight"
            util = utilfunc(self.appname, funcname)
            util.send_critical(e)
            return {}

    async def getAllUserAccessRight(self):
        try:
            overalluseraccess = await common_mcp.getAllUserAccessRight(
                self.ic, self.config, self.appid
            )
            return overalluseraccess
        except Exception as e:
            logger.info("Error Occured on getAllUserAccessRight func: %s", e)
            funcname = "getAllUserAccessRight"
            util = utilfunc(self.appname, funcname)
            util.send_critical(e)
            return {}

    def getuserrole(self, username, App_id, processcode):
        try:
            df = pd.DataFrame()
            df = self.overalluseraccess.loc[
                (self.overalluseraccess["rto0006"] == App_id)
                & (self.overalluseraccess["cdc0145"] == username)
                & (
                    self.overalluseraccess["noc0008"].str.contains(
                        str(processcode), na=False
                    )
                )
            ]

            df = df.reset_index()
            if df.empty:
                return ""
            else:
                role = df["rid0012"][0]
                return role
        except Exception as e:
            logger.info("Error Occured on getuserrole func: %s", e)
            funcname = "getuserrole"
            util = utilfunc(self.appname, funcname)
            util.send_critical(e)

    def getcurrenscreenaccess(self, appId, screenid, processcode):
        try:
            accessRightdf = self.overallscreenaccess.copy()
            ## validate user access right
            tempDf = pd.DataFrame()
            rid0014 = "0"

            tempDf = accessRightdf.loc[
                (accessRightdf["rto0006"] == appId)
                & (accessRightdf["idn0001"] == screenid)
                & (accessRightdf["noc0008"].str.contains(str(processcode), na=False))
            ]
            tempDf = tempDf.reset_index()

            rid0014 = tempDf["rid0014"][0]
            return str(rid0014)
        except Exception as er:
            logger.info("Error Occured on getcurrenscreenaccess func: %s", er)
            funcname = "getcurrenscreenaccess"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def filteruseraccess(self, appid, payroll):
        try:

            temp = pd.DataFrame()
            temp = self.overalluseraccess.loc[
                (self.overalluseraccess["rto0006"] == appid)
                & (self.overalluseraccess["cdc0145"] == payroll)
            ]

            return temp
        except Exception as er:
            logger.info("Error Occured on filteruseraccess func: %s", er)
            funcname = "filteruseraccess"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def verifyprocesscode(self, PROCESSCODE):
        try:

            ## validate user access right
            if PROCESSCODE in self.overallcode["rto0011_01"].values:
                return True
            else:
                return False

        except Exception as er:
            logger.info("Error Occured on verifyprocesscode func: %s", er)
            funcname = "verifyprocesscode"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def validateprocesscode(self, appId, idn0001, processcode):
        try:
            accessRightdf = self.overallscreenaccess.copy()
            ## validate user access right
            tempDf = pd.DataFrame()

            tempDf = accessRightdf.loc[
                (accessRightdf["rto0006"] == appId)
                & (accessRightdf["idn0001"] == idn0001)
                & (accessRightdf["noc0008"].str.contains(str(processcode), na=False))
            ]

            if not tempDf.empty:
                return True
            else:
                return False

        except Exception as er:
            logger.info("Error Occured on validateprocesscode func: %s", er)
            funcname = "validateprocesscode"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def validateuserdepart(self, appId, idn0001, departcode, processcode):
        try:
            accessRightdf = self.overallscreenaccess.copy()
            ## validate user access right
            tempDf = pd.DataFrame()

            tempDf = accessRightdf.loc[
                (accessRightdf["rto0006"] == appId)
                & (accessRightdf["idn0001"] == idn0001)
                & (accessRightdf["noc0008"].str.contains(str(processcode), na=False))
            ]
            rid0014 = tempDf.iloc[0]["msc14036"]

            if departcode in rid0014:
                return True
            else:
                return False

        except Exception as er:
            logger.info("Error Occured on validateuserdepart func: %s", er)
            funcname = "validateuserdepart"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def generate_expired_token(self, username, department, payroll):
        try:
            payload = {
                "username": username,
                "payroll": payroll,
                "deptcode": department,
                "exp": time.time() - self.jwtlifespan,
            }

            payload = json.dumps(payload)

            access_token = jwe.encrypt(
                payload,
                self.jwekey,
                algorithm=self.algorithm,
                encryption=self.encryption,
            )

            return access_token
        except Exception as er:
            logger.info("Error Occured on generate_expired_token func: %s", er)
            funcname = "generate_access_token"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def generate_access_token(self, username, department, payroll):
        try:
            payload = {
                "username": username,
                "payroll": payroll,
                "deptcode": department,
                "exp": time.time() + 6480000,
            }

            payload = json.dumps(payload)
            access_token = jwe.encrypt(
                payload,
                self.jwekey,
                algorithm=self.algorithm,
                encryption=self.encryption,
            )

            return access_token
        except Exception as er:
            logger.info("Error Occured on generate_access_token func: %s", er)
            funcname = "generate_access_token"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def getpayloaddetails(self, token):
        username = ""
        deptcode = ""
        payroll = ""

        data = self.decode_token(token)
        username = data["username"]
        payroll = data["payroll"]
        deptcode = data["deptcode"]

        return username, deptcode, payroll

    def generate_new_token(self, token):
        username = ""
        deptcode = ""
        payroll = ""

        data = self.decode_token(token)
        username = data["username"]
        payroll = data["payroll"]
        deptcode = data["deptcode"]

        newtoken = self.generate_access_token(username, deptcode, payroll)

        return newtoken, username, deptcode, payroll

    def generate_invalid_token(self, token):
        username = ""
        deptcode = ""
        payroll = ""

        data = self.decode_token(token)
        username = data["username"]
        payroll = data["payroll"]
        deptcode = data["deptcode"]

        newtoken = self.generate_expired_token(username, deptcode, payroll)

        return newtoken, username, deptcode, payroll

    def decode_token(self, access_token):

        try:
            if "&#39;" in access_token:
                access_token = access_token.replace("&#39;", "'")
                temp = access_token[2 : len(access_token) - 1]
            elif "b'" in access_token:
                temp = access_token[2 : len(access_token) - 1]
            else:
                temp = access_token

            token = bytes(temp, "utf-8")
            payload = jwe.decrypt(token, key=self.jwekey)
            temp = payload.decode("utf-8")
            data = json.loads(temp)
            return data
        except Exception as er:
            logger.info("Error Occured on decode_token func: %s", er)
            funcname = "decode_token"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

    def verify_access_token(self, access_token):
        exptime = 0
        proceed = "True"

        try:
            payload = self.decode_token(access_token)
            logger.info(payload)

            exptime = float(payload["exp"]) - time.time()
            logger.info(f"How many seconds before token expire : {exptime}")

            if int(exptime) < 0:
                proceed = "False"

        except Exception as er:
            proceed = "False"
            funcname = "verify_access_token"
            util = utilfunc(self.appname, funcname)
            util.send_critical(er)

        finally:
            return proceed
