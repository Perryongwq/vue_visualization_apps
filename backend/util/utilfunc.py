from amqp_logger2 import amqp_logger2
import logging, json
from datetime import datetime
from functools import lru_cache
import requests, gzip, io, sys, os, json
import pandas as pd
import asyncio
import aiohttp

logger = logging.getLogger(__name__)
format = "%Y/%m/%d %H:%M:%S"


class utilfunc:
    ApplicationID = ""
    func_name = ""

    def __init__(self, applicationid, func_name):
        self.ApplicationID = applicationid
        self.func_name = func_name
        print(f"util func class initialize {datetime.now()}")

    def __del__(self):
        print(f"util func class destroyed {datetime.now()}")

    def amqp_message(self, errmsg):
        exc_type, exc_obj, exc_tb = sys.exc_info()

        if exc_tb is not None:
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            line_no = exc_tb.tb_lineno
        else:
            fname = "None"
            line_no = "None"

        cdatetime = datetime.now().strftime(format)
        errmsg = f"{cdatetime} : {exc_type} : {fname} : Line {line_no} : {errmsg}"
        MQmessage = json.dumps(
            {
                "programs": self.ApplicationID,
                "functions": self.func_name,
                "errors": errmsg,
            }
        )

        return MQmessage

    def app_start(self):
        # MQmessage = self.amqp_message('Program Start')
        amqplogger = amqp_logger2(self.ApplicationID)
        amqplogger.send_events(self.amqp_message("Program Start"))

    def app_exit(self):
        # MQmessage = self.amqp_message('Program exit gracefully')
        amqplogger = amqp_logger2(self.ApplicationID)
        amqplogger.send_events(self.amqp_message("Program exit gracefully"))

    def send_critical(self, errmsg):
        amqplogger = amqp_logger2(self.ApplicationID)
        amqplogger.send_critical(self.amqp_message(errmsg))

    def get_remote_dfgz(self, url):
        headers = {"Accept-Encoding": "gzip"}
        df = pd.DataFrame()

        response = requests.get(url, stream=True, headers=headers)
        if response.status_code == 200:
            with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as gz:
                df = pd.read_parquet(gz)
            # print(df)

        return df

    def get_remote_df(self, url):
        headers = {"Accept-Encoding": "gzip"}

        df = pd.DataFrame()
        try:

            response = requests.get(url)
            response.raise_for_status()  # Raises an HTTPError for bad responses

            # print(f'remoteurl : {url} : {response.status_code}')
            if response.status_code == 200:
                parquet_buffer = io.BytesIO(response.content)
                df = pd.read_parquet(parquet_buffer)
        except requests.RequestException as e:
            self.send_critical(e)

        return df

    def get_remote_df_apikey(self, url, apikey):
        headers = {"x-api-key": apikey}

        df = pd.DataFrame()
        try:

            response = requests.get(url, headers=headers)
            response.raise_for_status()  # Raises an HTTPError for bad responses

            # print(f'remoteurl : {url} : {response.status_code}')
            if response.status_code == 200:
                parquet_buffer = io.BytesIO(response.content)
                df = pd.read_parquet(parquet_buffer)
        except requests.RequestException as e:
            self.send_critical(e)
            print(e)

        return df

    def get_remote_df_post(self, url, data, fastapikey):
        headers = {"Accept-Encoding": "gzip"}

        df = pd.DataFrame()
        try:

            response = requests.post(
                url,
                data=data,
                headers={"Content-Type": "application/json", "x-api-key": fastapikey},
            )
            response.raise_for_status()  # Raises an HTTPError for bad responses

            if response.status_code == 200:
                parquet_buffer = io.BytesIO(response.content)
                df = pd.read_parquet(parquet_buffer)
        except requests.RequestException as e:
            self.send_critical(e)

        return df

    # ========== ASYNC NON-BLOCKING VERSIONS ==========

    async def get_remote_df_async(self, url, timeout=30):
        """
        Async version of get_remote_df - non-blocking HTTP request.

        Args:
            url: URL to fetch parquet data from
            timeout: Request timeout in seconds (default: 30)

        Returns:
            pandas DataFrame
        """
        df = pd.DataFrame()
        try:
            timeout_obj = aiohttp.ClientTimeout(total=timeout)
            async with aiohttp.ClientSession(timeout=timeout_obj) as session:
                async with session.get(url) as response:
                    response.raise_for_status()

                    if response.status == 200:
                        content = await response.read()
                        # Offload CPU-intensive parquet parsing to thread pool
                        df = await asyncio.to_thread(
                            pd.read_parquet,
                            io.BytesIO(content)
                        )
                        logger.info(f"Async fetched data from {url}, shape: {df.shape}")
        except asyncio.TimeoutError:
            error_msg = f"Timeout fetching data from {url}"
            logger.error(error_msg)
            self.send_critical(error_msg)
        except aiohttp.ClientError as e:
            logger.error(f"HTTP error fetching {url}: {e}")
            self.send_critical(e)
        except Exception as e:
            logger.error(f"Unexpected error fetching {url}: {e}")
            self.send_critical(e)

        return df

    async def get_remote_df_apikey_async(self, url, apikey, timeout=30):
        """
        Async version of get_remote_df_apikey - non-blocking HTTP request with API key.

        Args:
            url: URL to fetch parquet data from
            apikey: API key for authentication
            timeout: Request timeout in seconds (default: 30)

        Returns:
            pandas DataFrame
        """
        df = pd.DataFrame()
        try:
            headers = {"x-api-key": apikey}
            timeout_obj = aiohttp.ClientTimeout(total=timeout)
            async with aiohttp.ClientSession(timeout=timeout_obj, headers=headers) as session:
                async with session.get(url) as response:
                    response.raise_for_status()

                    if response.status == 200:
                        content = await response.read()
                        # Offload CPU-intensive parquet parsing to thread pool
                        df = await asyncio.to_thread(
                            pd.read_parquet,
                            io.BytesIO(content)
                        )
                        logger.info(f"Async fetched data from {url}, shape: {df.shape}")
        except asyncio.TimeoutError:
            error_msg = f"Timeout fetching data from {url}"
            logger.error(error_msg)
            self.send_critical(error_msg)
        except aiohttp.ClientError as e:
            logger.error(f"HTTP error fetching {url}: {e}")
            self.send_critical(e)
        except Exception as e:
            logger.error(f"Unexpected error fetching {url}: {e}")
            self.send_critical(e)

        return df

    async def get_remote_df_post_async(self, url, data, fastapikey, timeout=30):
        """
        Async version of get_remote_df_post - non-blocking HTTP POST request.

        Args:
            url: URL to post data to
            data: Data to send in POST request
            fastapikey: API key for authentication
            timeout: Request timeout in seconds (default: 30)

        Returns:
            pandas DataFrame
        """
        df = pd.DataFrame()
        try:
            headers = {
                "Content-Type": "application/json",
                "x-api-key": fastapikey
            }
            timeout_obj = aiohttp.ClientTimeout(total=timeout)
            async with aiohttp.ClientSession(timeout=timeout_obj, headers=headers) as session:
                async with session.post(url, data=data) as response:
                    response.raise_for_status()

                    if response.status == 200:
                        content = await response.read()
                        # Offload CPU-intensive parquet parsing to thread pool
                        df = await asyncio.to_thread(
                            pd.read_parquet,
                            io.BytesIO(content)
                        )
                        logger.info(f"Async posted to {url}, response shape: {df.shape}")
        except asyncio.TimeoutError:
            error_msg = f"Timeout posting to {url}"
            logger.error(error_msg)
            self.send_critical(error_msg)
        except aiohttp.ClientError as e:
            logger.error(f"HTTP error posting to {url}: {e}")
            self.send_critical(e)
        except Exception as e:
            logger.error(f"Unexpected error posting to {url}: {e}")
            self.send_critical(e)

        return df

    async def get_remote_dfgz_async(self, url, timeout=30):
        """
        Async version of get_remote_dfgz - non-blocking HTTP request with gzip.

        Args:
            url: URL to fetch gzipped parquet data from
            timeout: Request timeout in seconds (default: 30)

        Returns:
            pandas DataFrame
        """
        df = pd.DataFrame()
        try:
            headers = {"Accept-Encoding": "gzip"}
            timeout_obj = aiohttp.ClientTimeout(total=timeout)
            async with aiohttp.ClientSession(timeout=timeout_obj, headers=headers) as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        content = await response.read()

                        # Offload CPU-intensive decompression and parsing to thread pool
                        def decompress_and_parse():
                            with gzip.GzipFile(fileobj=io.BytesIO(content)) as gz:
                                return pd.read_parquet(gz)

                        df = await asyncio.to_thread(decompress_and_parse)
                        logger.info(f"Async fetched gzipped data from {url}, shape: {df.shape}")
        except asyncio.TimeoutError:
            error_msg = f"Timeout fetching gzipped data from {url}"
            logger.error(error_msg)
            self.send_critical(error_msg)
        except aiohttp.ClientError as e:
            logger.error(f"HTTP error fetching gzipped {url}: {e}")
            self.send_critical(e)
        except Exception as e:
            logger.error(f"Unexpected error fetching gzipped {url}: {e}")
            self.send_critical(e)

        return df
