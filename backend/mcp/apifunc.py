#!/usr/bin/env python3
"""
FastAPI MCP Client - Core Source Code

This file shows the essential FastAPI implementation for the MCP client service.
Focused on the key components without the full MCP client implementation.
"""
import base64
import zlib
import gzip
import lzma
from pathlib import Path
from pydantic import BaseModel, Field
import asyncio
import aiohttp
import json
import time
import logging
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import uuid
from enum import Enum
from dataclasses import dataclass

# Configure logging
logger = logging.getLogger(__name__)

# ================================
# PYDANTIC MODELS (Request/Response)
# ================================


class StreamingProtocol(Enum):
    """Different streaming protocols supported."""

    JSON_LINES = "jsonlines"  # NDJSON format
    CHUNKED_JSON = "chunked"  # JSON chunks with length prefixes
    STANDARD_HTTP = "standard"  # Regular HTTP response


@dataclass
class StreamConfig:
    """Configuration for streaming responses."""

    protocol: StreamingProtocol = StreamingProtocol.STANDARD_HTTP
    chunk_size: int = 8192
    buffer_size: int = 1024 * 1024  # 1MB buffer
    timeout: int = 300
    enable_compression: bool = True


class MCPClientConfig(BaseModel):
    """Configuration for MCP client."""

    server_url: str = Field(
        default="http://163.50.34.41:31102/api", description="MCP server URL"
    )
    config_path: str = Field(
        default="conf/mcpkey.json", description="Path to API key configuration"
    )
    client_name: str = Field(default="FastAPI MCP Client", description="Client name")
    client_version: str = Field(default="1.0.0", description="Client version")


class CreateClientRequest(BaseModel):
    """Request to create a new MCP client."""

    client_id: Optional[str] = Field(
        default=None, description="Client ID (auto-generated if not provided)"
    )
    server_url: str = Field(
        default="http://163.50.34.41:31102/api", description="MCP server URL"
    )
    config_path: str = Field(
        default="conf/mcpkey.json", description="Path to API key configuration"
    )


class InitializeClientRequest(BaseModel):
    """Request to initialize MCP client."""

    client_name: str = Field(default="FastAPI MCP Client", description="Client name")
    client_version: str = Field(default="1.0.0", description="Client version")


class QueryRequest(BaseModel):
    """Database query request."""

    table: str = Field(description="Table name to query")
    columns: Union[str, List[str]] = Field(default="*", description="Columns to select")
    conditions: Optional[Dict[str, Any]] = Field(
        default=None, description="WHERE conditions"
    )
    order_by: Optional[Union[str, List[str]]] = Field(
        default=None, description="ORDER BY clause"
    )
    limit: int = Field(default=1000, ge=1, le=50000, description="Row limit")
    compression: str = Field(default="auto", description="Compression type")
    stream: bool = Field(default=False, description="Enable streaming response")


class BulkQueryRequest(BaseModel):
    """Bulk database query request."""

    table: str = Field(description="Table name to query")
    columns: Union[str, List[str]] = Field(default="*", description="Columns to select")
    conditions: Optional[Dict[str, Any]] = Field(
        default=None, description="WHERE conditions"
    )
    order_by: Optional[Union[str, List[str]]] = Field(
        default=None, description="ORDER BY clause"
    )
    batch_size: int = Field(default=2000, ge=500, le=10000, description="Batch size")
    compression: str = Field(default="auto", description="Compression type")


class ClientResponse(BaseModel):
    """Response for client operations."""

    client_id: str
    status: str
    message: Optional[str] = None


class QueryResponse(BaseModel):
    """Response for query operations."""

    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class BulkQueryResponse(BaseModel):
    """Response for bulk query operations."""

    status: str
    total_batches: int
    total_rows: int
    batches: List[Dict[str, Any]]
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str
    timestamp: str
    active_clients: int
    version: str = "1.0.0"


# ================================
# MOCK MCP CLIENT (Simplified)
# ================================
class CompressionHelper:
    """
    Client-side decompression utility for standardized MCP server responses.
    Handles all compression algorithms: gzip, zlib, lzma, and uncompressed data.
    """

    @staticmethod
    def is_compressed_response(response_data: Dict[str, Any]) -> bool:
        """
        Check if the response contains compressed data.

        Args:
            response_data: The standardized response from MCP server

        Returns:
            True if data is compressed, False otherwise
        """
        try:
            metadata = response_data.get("metadata", {})
            compression = metadata.get("compression", {})
            return compression.get("enabled", False)
        except (KeyError, AttributeError):
            return False

    @staticmethod
    def get_compression_info(response_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract compression metadata from standardized response.

        Args:
            response_data: The standardized response from MCP server

        Returns:
            Dictionary with compression information
        """
        try:
            metadata = response_data.get("metadata", {})
            compression = metadata.get("compression", {})

            return {
                "enabled": compression.get("enabled", False),
                "algorithm": compression.get("algorithm", "none"),
                "original_size": compression.get("original_size", 0),
                "compressed_size": compression.get("compressed_size", 0),
                "compression_ratio": compression.get("compression_ratio", 0.0),
                "compression_time": compression.get("compression_time", 0.0),
                "encoding": compression.get("encoding", "none"),
                "size_reduction_bytes": compression.get("size_reduction_bytes", 0),
            }
        except (KeyError, AttributeError):
            return {"enabled": False, "algorithm": "none"}

    @staticmethod
    def decompress_response(
        response_data: Dict[str, Any],
        validate_size: bool = True,
        max_decompressed_size: int = 100 * 1024 * 1024,
    ) -> Dict[str, Any]:
        """
        Decompress a standardized MCP server response.

        Args:
            response_data: The standardized response from MCP server
            validate_size: Whether to validate decompressed size against metadata
            max_decompressed_size: Maximum allowed decompressed size (100MB default)

        Returns:
            Decompressed data or original data if not compressed

        Raises:
            ValueError: If decompression fails or data is invalid
            RuntimeError: If decompressed size exceeds limits
        """
        start_time = time.time()

        try:
            # Check if data is compressed
            if not CompressionHelper.is_compressed_response(response_data):
                logger.debug("Response is not compressed, returning data as-is")
                return response_data.get("data", {})

            # Get compression metadata
            compression_info = CompressionHelper.get_compression_info(response_data)
            algorithm = compression_info["algorithm"]
            encoding = compression_info["encoding"]
            expected_size = compression_info["original_size"]

            logger.info(
                f"Decompressing data using {algorithm} algorithm, expected size: {expected_size:,} bytes"
            )

            # Get compressed data
            compressed_data = response_data.get("data")
            if not compressed_data:
                raise ValueError("No compressed data found in response")

            # Decode from base64 if needed
            if encoding == "base64":
                try:
                    decoded_data = base64.b64decode(compressed_data)
                except Exception as e:
                    raise ValueError(f"Failed to decode base64 data: {e}")
            else:
                decoded_data = (
                    compressed_data.encode("utf-8")
                    if isinstance(compressed_data, str)
                    else compressed_data
                )

            # Decompress based on algorithm
            decompressed_data = None

            if algorithm == "gzip":
                decompressed_data = gzip.decompress(decoded_data)
            elif algorithm == "zlib":
                decompressed_data = zlib.decompress(decoded_data)
            elif algorithm == "lzma":
                decompressed_data = lzma.decompress(decoded_data)
            else:
                raise ValueError(f"Unsupported compression algorithm: {algorithm}")

            # Validate decompressed size
            actual_size = len(decompressed_data)

            if actual_size > max_decompressed_size:
                raise RuntimeError(
                    f"Decompressed size ({actual_size:,} bytes) exceeds maximum allowed ({max_decompressed_size:,} bytes)"
                )

            if validate_size and expected_size > 0 and actual_size != expected_size:
                logger.warning(
                    f"Decompressed size mismatch: expected {expected_size:,}, got {actual_size:,}"
                )

            # Parse JSON
            try:
                result = json.loads(decompressed_data.decode("utf-8"))
                response_data["data"] = result
            except json.JSONDecodeError as e:
                raise ValueError(f"Failed to parse decompressed JSON: {e}")

            decompression_time = time.time() - start_time
            logger.info(
                f"Successfully decompressed {actual_size:,} bytes using {algorithm} in {decompression_time:.4f}s"
            )

            return response_data

        except Exception as e:
            logger.error(f"Decompression failed: {e}")
            raise ValueError(f"Decompression failed: {str(e)}")


class MCPClient:
    """MCP client"""

    def __init__(
        self,
        server_url: str,
        config_path: str = "conf/mcpkey.json",
        stream_config: StreamConfig = None,
    ):
        self.server_url = server_url
        self.config_path = config_path
        self.initialized = False
        self.stream_config = stream_config or StreamConfig()
        self.session: Optional[aiohttp.ClientSession] = None
        self.api_token = None
        self.server_info = {"name": "Mock MCP Server", "version": "1.0.0"}
        self.capabilities = {
            "streaming": {"supported": True},
            "compression": {"supported": True},
            "sorting": {"supported": True},
        }

    async def __aenter__(self):

        connector = aiohttp.TCPConnector(
            limit=100,
            limit_per_host=10,
            enable_cleanup_closed=True,
            keepalive_timeout=30,
        )

        timeout = aiohttp.ClientTimeout(
            total=self.stream_config.timeout,
            connect=30,
            sock_read=None,  # No read timeout for streaming
            sock_connect=30,
        )

        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                "User-Agent": "MCP-Enhanced-Streamable-Client/1.1",
                "Connection": "keep-alive",
            },
        )

        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
        pass

    def load_api_key(self) -> bool:
        """Load API key from configuration file."""
        try:
            config_path = Path(self.config_path)
            if not config_path.exists():
                logger.error(f"Configuration file '{self.config_path}' not found")
                return False

            with open(config_path, "r") as jsonfile:
                config = json.load(jsonfile)
                self.api_token = config.get("mcp_tokens")

                if not self.api_token:
                    logger.error("No 'mcp_tokens' field found in configuration file")
                    return False

                logger.debug("API key loaded successfully")
                return True

        except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to load API key: {e}")
            return False

    async def initialize(
        self,
        client_name: str = "Enhanced Streamable HTTP MCP Client",
        client_version: str = "1.1.0",
    ) -> bool:
        """Initialize MCP connection."""
        logger.info("Initializing MCP connection via HTTP...")

        try:
            response = await self.send_request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "clientInfo": {"name": client_name, "version": client_version},
                    "capabilities": {
                        "streaming": {
                            "supported": True,
                            "protocols": ["jsonlines", "chunked", "standard"],
                        }
                    },
                },
            )

            if "result" in response:
                result = response["result"]
                self.server_info = result.get("serverInfo", {})
                self.capabilities = result.get("capabilities", {})

                logger.info(
                    f"Connected to: {self.server_info.get('name', 'Unknown')} "
                    f"v{self.server_info.get('version', 'Unknown')}"
                )

                # Log compression capabilities
                compression_caps = self.capabilities.get("experimental", {}).get(
                    "compression", {}
                )
                if compression_caps.get("supported"):
                    logger.info(
                        f"Compression available: {compression_caps.get('types', [])}"
                    )

                # Log streaming capabilities
                streaming_caps = self.capabilities.get("streaming", {})
                if streaming_caps.get("supported"):
                    logger.info(
                        f"Server streaming support: {streaming_caps.get('protocols', [])}"
                    )

                # Log sorting capabilities
                sorting_caps = self.capabilities.get("sorting", {})
                if sorting_caps.get("supported"):
                    logger.info(
                        f"ORDER BY support: {sorting_caps.get('directions', [])} directions, "
                        f"Multiple columns: {sorting_caps.get('multiple_columns', False)}"
                    )

                self._initialized = True
                return True
            else:
                logger.error(f"Initialization failed: {response}")
                return False

        except Exception as e:
            logger.error(f"Initialization error: {e}")
            return False

    async def query_database(self, **kwargs) -> Dict[str, Any]:

        if not self._initialized:
            raise RuntimeError("Client not initialized. Call initialize() first.")

        # print(f"Querying database with parameters: {kwargs}")
        table = kwargs.get("table")
        limit = kwargs.get("limit", 1000)
        stream_response = kwargs.get("stream_response", False)
        order_by = kwargs.get("order_by", None)
        columns = kwargs.get("columns", "*")
        compression = kwargs.get("compression", "auto")
        conditions = kwargs.get("conditions", None)
        order_info = f" (ORDER BY: {order_by})" if order_by else None

        query_params = {
            "table": table,
            "columns": columns,
            "compression": compression,
            "limit": limit,
        }

        if conditions:
            query_params["conditions"] = conditions

        if order_by:
            query_params["order_by"] = order_by

        if stream_response:
            query_params["stream"] = True

        logger.info(
            f"Querying {table} (limit: {limit}, stream: {stream_response}){order_info}"
        )
        # print(f"Querying {table} (limit: {limit}, stream: {stream_response}){order_info}")

        # print(query_params)

        result = await self.send_request(
            "tools/call", {"name": "query_database", "arguments": query_params}
        )

        # Process standard response
        if "result" in result:
            query_result = result["result"].get("query_result", {})

            # print("demo: here is the query returned before decompression")
            # print(query_result)

            # Decompress if needed
            if (
                isinstance(query_result, dict)
                and query_result["metadata"]["compression"]["enabled"]
            ):
                decompressed_data = CompressionHelper.decompress_response(query_result)
                # print("demo: decompression occurs")
            else:
                # print("demo: decompression did not occur")
                decompressed_data = query_result

            # print("demo: here is the query returned after decompression")
            # print(decompressed_data)

            if isinstance(decompressed_data, dict):
                logger.info(
                    f"Query completed: {decompressed_data.get('row_count', 0)} rows{order_info}"
                )
            else:
                logger.info(f"Query completed: {decompressed_data} rows{order_info}")

            return decompressed_data
        else:
            logger.error(f"Query failed: {result}")
            return None

    async def dynamic_db_query(self, query, **kwargs) -> Dict[str, Any]:

        if not self._initialized:
            raise RuntimeError("Client not initialized. Call initialize() first.")

        logger.info(f"Querying database with parameters: {kwargs}")
        table = kwargs.get("table")
        limit = kwargs.get("limit", None)
        stream_response = kwargs.get("stream_response", False)
        order_by = kwargs.get("order_by", None)
        columns = kwargs.get("columns", "*")

        compression = kwargs.get("compression", "auto")
        conditions = kwargs.get("conditions", None)
        order_info = f" (ORDER BY: {order_by})" if order_by else None

        aggregate_functions = kwargs.get("aggregate_functions", {})
        string_functions = kwargs.get("string_functions", {})
        distinct = kwargs.get("distinct", False)
        count_only = kwargs.get("count_only", False)
        group_by = kwargs.get("group_by")

        query_params = {
            "table": table,
            "columns": columns,
            "compression": compression,
            "limit": limit,
        }
        if aggregate_functions:
            query_params["aggregate_functions"] = aggregate_functions
        if string_functions:
            query_params["string_functions"] = string_functions
        if distinct:
            query_params["distinct"] = distinct
        if count_only:
            query_params["count_only"] = count_only
        if group_by:
            query_params["group_by"] = group_by

        if conditions:
            query_params["conditions"] = conditions

        if order_by:
            query_params["order_by"] = order_by

        if stream_response:
            query_params["stream"] = True

        logger.info(
            f"Querying {table} (limit: {limit}, stream: {stream_response}){order_info}"
        )

        logger.info(query_params)

        result = await self.send_request(
            "tools/call", {"name": query, "arguments": query_params}
        )

        # Process standard response
        if "result" in result:
            query_result = result["result"].get("query_result", {})

            # print("demo: here is the query returned before decompression")
            # print(query_result)

            # Decompress if needed
            if (
                isinstance(query_result, dict)
                and query_result["metadata"]["compression"]["enabled"]
            ):
                decompressed_data = CompressionHelper.decompress_response(query_result)
                # print("demo: decompression occurs")
            else:
                # print("demo: decompression did not occur")
                decompressed_data = query_result

            # print("demo: here is the query returned after decompression")
            # print(decompressed_data)

            if isinstance(decompressed_data, dict):
                logger.info(
                    f"Query completed: {decompressed_data.get('row_count', 0)} rows{order_info}"
                )
            else:
                logger.info(f"Query completed: {decompressed_data} rows{order_info}")

            return decompressed_data
        else:
            logger.error(f"Query failed: {result}")
            return None

    async def send_request(self, method: str, params: Dict = None) -> Dict[str, Any]:
        """
        Send HTTP request to MCP server (non-streaming only).

        Args:
            method: JSON-RPC method name
            params: Method parameters

        Returns:
            Dict response from server
        """
        if not self.session:
            raise RuntimeError(
                "Client not initialized. Use 'async with' context manager."
            )

        if not self.api_token:
            raise RuntimeError("API key not loaded. Call load_api_key() first.")

        request_id = str(int(time.time() * 1000))

        message = {"jsonrpc": "2.0", "id": request_id, "method": method}

        if params:
            message["params"] = params

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_token}",
        }

        logger.debug(f"Sending {method} request")

        try:
            return await self._handle_standard_request(message, headers)
        except Exception as e:
            logger.error(f"Request failed: {e}")
            raise

    async def _handle_standard_request(
        self, message: dict, headers: dict
    ) -> Dict[str, Any]:
        """Handle standard (non-streaming) HTTP request."""
        async with self.session.post(
            self.server_url, data=json.dumps(message), headers=headers
        ) as response:

            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"HTTP {response.status}: {error_text}")

            result = await response.json()

            if "error" in result:
                logger.error(f"Server error: {result['error']}")
                raise Exception(f"Server error: {result['error']['message']}")

            return result


# ================================
# FASTAPI APPLICATION
# ================================

# ================================
# USAGE EXAMPLES
# ================================

"""
Quick Start:

1. Run the server:
   python fastapi_mcp_client_core.py

2. Open API docs:
   http://localhost:8000/docs

3. Test with curl:
   # Create client
   curl -X POST "http://localhost:8000/client/create" \
        -H "Content-Type: application/json" \
        -d '{"client_id": "test_client"}'

   # Initialize client
   curl -X POST "http://localhost:8000/client/client_e00147b5/initialize" \
        -H "Content-Type: application/json" \
        -d '{"client_name": "Test Client"}'

   # Execute query
   curl -X POST "http://localhost:8000/client/client_e00147b5/query" \
        -H "Content-Type: application/json" \
        -d '{
          "table": "users", 
          "order_by": "created_at DESC",
          "limit": 10
        }'

Key Features:
- Automatic API documentation (Swagger UI)
- Type validation with Pydantic
- Async/await support
- CORS enabled
- Request logging
- Error handling
- Streaming responses
- ORDER BY support
- Bulk operations
"""
