#!/usr/bin/env python3
"""
Client-side decompression utilities for MCP Server standardized response format.
Supports Python, JavaScript, and provides examples for other languages.
"""

import json
import base64
import gzip
import zlib
import lzma
import time
import logging
from typing import Dict, Any, Optional, Union
import requests
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MCPClientDecompressor:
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
                "size_reduction_bytes": compression.get("size_reduction_bytes", 0)
            }
        except (KeyError, AttributeError):
            return {"enabled": False, "algorithm": "none"}
    
    @staticmethod
    def decompress_response(response_data: Dict[str, Any], 
                          validate_size: bool = True,
                          max_decompressed_size: int = 100 * 1024 * 1024) -> Dict[str, Any]:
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
            if not MCPClientDecompressor.is_compressed_response(response_data):
                logger.debug("Response is not compressed, returning data as-is")
                return response_data.get("data", {})
            
            # Get compression metadata
            compression_info = MCPClientDecompressor.get_compression_info(response_data)
            algorithm = compression_info["algorithm"]
            encoding = compression_info["encoding"]
            expected_size = compression_info["original_size"]
            
            logger.info(f"Decompressing data using {algorithm} algorithm, expected size: {expected_size:,} bytes")
            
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
                decoded_data = compressed_data.encode('utf-8') if isinstance(compressed_data, str) else compressed_data
            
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
                raise RuntimeError(f"Decompressed size ({actual_size:,} bytes) exceeds maximum allowed ({max_decompressed_size:,} bytes)")
            
            if validate_size and expected_size > 0 and actual_size != expected_size:
                logger.warning(f"Decompressed size mismatch: expected {expected_size:,}, got {actual_size:,}")
            
            # Parse JSON
            try:
                result = json.loads(decompressed_data.decode('utf-8'))
            except json.JSONDecodeError as e:
                raise ValueError(f"Failed to parse decompressed JSON: {e}")
            
            decompression_time = time.time() - start_time
            logger.info(f"Successfully decompressed {actual_size:,} bytes using {algorithm} in {decompression_time:.4f}s")
            
            return result
            
        except Exception as e:
            logger.error(f"Decompression failed: {e}")
            raise ValueError(f"Decompression failed: {str(e)}")

class MCPClient:
    """
    Example MCP client with automatic decompression support.
    """
    
    def __init__(self, base_url: str, api_token: str):
        """
        Initialize MCP client.
        
        Args:
            base_url: Base URL of MCP server (e.g., "http://localhost:8080")
            api_token: API token for authentication
        """
        self.base_url = base_url.rstrip('/')
        self.headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        }
        self.decompressor = MCPClientDecompressor()
    
    def _make_request(self, endpoint: str, data: Dict[str, Any], 
                     stream: bool = False, decompress: bool = True) -> Dict[str, Any]:
        """
        Make request to MCP server with automatic decompression.
        
        Args:
            endpoint: API endpoint (e.g., "/api", "/stream")
            data: Request payload
            stream: Whether to request streaming response
            decompress: Whether to automatically decompress response
            
        Returns:
            Response data (decompressed if applicable)
        """
        url = f"{self.base_url}{endpoint}"
        headers = self.headers.copy()
        
        if stream:
            headers["X-Stream-Response"] = "true"
            headers["Accept"] = "application/x-ndjson"
        
        try:
            response = requests.post(url, json=data, headers=headers, timeout=30)
            response.raise_for_status()
            
            if stream:
                return self._handle_streaming_response(response, decompress)
            else:
                return self._handle_standard_response(response, decompress)
                
        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise
    
    def _handle_standard_response(self, response: requests.Response, 
                                decompress: bool = True) -> Dict[str, Any]:
        """Handle standard (non-streaming) response."""
        try:
            response_data = response.json()
            
            # Check for JSON-RPC error
            if "error" in response_data:
                logger.error(f"Server error: {response_data['error']}")
                return response_data
            
            # Extract result
            result = response_data.get("result", {})
            
            # Check if result contains query_result that might be compressed
            if "query_result" in result and decompress:
                query_result = result["query_result"]
                if self.decompressor.is_compressed_response(query_result):
                    logger.info("Decompressing query result...")
                    compression_info = self.decompressor.get_compression_info(query_result)
                    logger.info(f"Compression info: {compression_info['algorithm']} - {compression_info['compression_ratio']}% reduction")
                    
                    decompressed_data = self.decompressor.decompress_response(query_result)
                    result["query_result"] = {
                        "data": decompressed_data,
                        "decompression_info": compression_info,
                        "decompressed_at": datetime.now().isoformat()
                    }
            
            # Check schema_info as well
            if "schema_info" in result and decompress:
                schema_info = result["schema_info"]
                if self.decompressor.is_compressed_response(schema_info):
                    logger.info("Decompressing schema info...")
                    compression_info = self.decompressor.get_compression_info(schema_info)
                    decompressed_data = self.decompressor.decompress_response(schema_info)
                    result["schema_info"] = {
                        "data": decompressed_data,
                        "decompression_info": compression_info,
                        "decompressed_at": datetime.now().isoformat()
                    }
            
            return response_data
            
        except Exception as e:
            logger.error(f"Failed to process response: {e}")
            raise
    
    def _handle_streaming_response(self, response: requests.Response, 
                                 decompress: bool = True) -> Dict[str, Any]:
        """Handle streaming response with decompression."""
        results = []
        
        try:
            for line in response.iter_lines(decode_unicode=True):
                if line.strip():
                    chunk_data = json.loads(line)
                    
                    # Check for error in chunk
                    if "error" in chunk_data:
                        logger.error(f"Streaming error: {chunk_data['error']}")
                        results.append(chunk_data)
                        continue
                    
                    # Extract result from chunk
                    result = chunk_data.get("result", {})
                    
                    # Decompress batch data if present
                    if "query_result" in result and decompress:
                        query_result = result["query_result"]
                        if self.decompressor.is_compressed_response(query_result):
                            compression_info = self.decompressor.get_compression_info(query_result)
                            decompressed_data = self.decompressor.decompress_response(query_result)
                            result["query_result"] = {
                                "data": decompressed_data,
                                "decompression_info": compression_info,
                                "decompressed_at": datetime.now().isoformat()
                            }
                    
                    results.append(chunk_data)
            
            return {"streaming_results": results, "total_chunks": len(results)}
            
        except Exception as e:
            logger.error(f"Failed to process streaming response: {e}")
            raise
    
    def query_database(self, table: str, columns: str = "*", 
                      conditions: Optional[Dict] = None, 
                      order_by: Optional[Union[str, list]] = None,
                      limit: int = 1000, compression: str = "auto",
                      stream: bool = False) -> Dict[str, Any]:
        """
        Query database with automatic decompression.
        
        Args:
            table: Table name
            columns: Columns to select
            conditions: WHERE conditions
            order_by: ORDER BY clause
            limit: Row limit
            compression: Compression type
            stream: Use streaming response
            
        Returns:
            Query results (decompressed)
        """
        request_data = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "query_database",
                "arguments": {
                    "table": table,
                    "columns": columns,
                    "conditions": conditions or {},
                    "order_by": order_by,
                    "limit": limit,
                    "compression": compression,
                    "stream": stream
                }
            }
        }
        
        return self._make_request("/api", request_data, stream=stream)
    
    def discover_schema(self, schema: Optional[str] = None, 
                       table_pattern: str = "%",
                       compression: str = "auto") -> Dict[str, Any]:
        """
        Discover database schema with automatic decompression.
        
        Args:
            schema: Schema name
            table_pattern: Table pattern
            compression: Compression type
            
        Returns:
            Schema information (decompressed)
        """
        request_data = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "schema_discovery",
                "arguments": {
                    "schema": schema,
                    "table_pattern": table_pattern,
                    "compression": compression
                }
            }
        }
        
        return self._make_request("/api", request_data)
    
    def bulk_query(self, table: str, columns: str = "*",
                  conditions: Optional[Dict] = None,
                  order_by: Optional[Union[str, list]] = None,
                  batch_size: int = 2000,
                  compression: str = "auto") -> Dict[str, Any]:
        """
        Execute bulk query with automatic decompression.
        
        Args:
            table: Table name
            columns: Columns to select
            conditions: WHERE conditions
            order_by: ORDER BY clause
            batch_size: Batch size
            compression: Compression type
            
        Returns:
            Bulk query results (decompressed)
        """
        request_data = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "bulk_query",
                "arguments": {
                    "table": table,
                    "columns": columns,
                    "conditions": conditions or {},
                    "order_by": order_by,
                    "batch_size": batch_size,
                    "compression": compression
                }
            }
        }
        
        return self._make_request("/stream", request_data, stream=True)

# JavaScript client decompression code (as a string for reference)
JAVASCRIPT_DECOMPRESSOR = """
/**
 * JavaScript client-side decompression utilities for MCP Server.
 * Requires pako library for gzip/zlib and lzma-js for LZMA.
 */

class MCPClientDecompressor {
    /**
     * Check if response contains compressed data
     */
    static isCompressedResponse(responseData) {
        try {
            const metadata = responseData.metadata || {};
            const compression = metadata.compression || {};
            return compression.enabled || false;
        } catch (e) {
            return false;
        }
    }
    
    /**
     * Get compression information from response
     */
    static getCompressionInfo(responseData) {
        try {
            const metadata = responseData.metadata || {};
            const compression = metadata.compression || {};
            
            return {
                enabled: compression.enabled || false,
                algorithm: compression.algorithm || 'none',
                originalSize: compression.original_size || 0,
                compressedSize: compression.compressed_size || 0,
                compressionRatio: compression.compression_ratio || 0.0,
                compressionTime: compression.compression_time || 0.0,
                encoding: compression.encoding || 'none',
                sizeReductionBytes: compression.size_reduction_bytes || 0
            };
        } catch (e) {
            return { enabled: false, algorithm: 'none' };
        }
    }
    
    /**
     * Decompress standardized MCP response
     * Requires: pako (for gzip/zlib) and lzma-js (for LZMA)
     */
    static async decompressResponse(responseData, validateSize = true) {
        const startTime = performance.now();
        
        try {
            // Check if compressed
            if (!this.isCompressedResponse(responseData)) {
                console.log('Response is not compressed, returning data as-is');
                return responseData.data || {};
            }
            
            // Get compression info
            const compressionInfo = this.getCompressionInfo(responseData);
            const algorithm = compressionInfo.algorithm;
            const encoding = compressionInfo.encoding;
            const expectedSize = compressionInfo.originalSize;
            
            console.log(`Decompressing data using ${algorithm}, expected size: ${expectedSize.toLocaleString()} bytes`);
            
            // Get compressed data
            const compressedData = responseData.data;
            if (!compressedData) {
                throw new Error('No compressed data found in response');
            }
            
            // Decode from base64 if needed
            let decodedData;
            if (encoding === 'base64') {
                // Convert base64 to Uint8Array
                const binaryString = atob(compressedData);
                decodedData = new Uint8Array(binaryString.length);
                for (let i = 0; i < binaryString.length; i++) {
                    decodedData[i] = binaryString.charCodeAt(i);
                }
            } else {
                decodedData = new TextEncoder().encode(compressedData);
            }
            
            // Decompress based on algorithm
            let decompressedData;
            
            if (algorithm === 'gzip') {
                // Requires pako library
                decompressedData = pako.inflate(decodedData);
            } else if (algorithm === 'zlib') {
                // Requires pako library
                decompressedData = pako.inflateRaw(decodedData);
            } else if (algorithm === 'lzma') {
                // Requires lzma-js library
                decompressedData = LZMA.decompress(Array.from(decodedData));
                decompressedData = new Uint8Array(decompressedData);
            } else {
                throw new Error(`Unsupported compression algorithm: ${algorithm}`);
            }
            
            // Validate size
            const actualSize = decompressedData.length;
            if (validateSize && expectedSize > 0 && actualSize !== expectedSize) {
                console.warn(`Decompressed size mismatch: expected ${expectedSize.toLocaleString()}, got ${actualSize.toLocaleString()}`);
            }
            
            // Convert to string and parse JSON
            const jsonString = new TextDecoder().decode(decompressedData);
            const result = JSON.parse(jsonString);
            
            const decompressionTime = performance.now() - startTime;
            console.log(`Successfully decompressed ${actualSize.toLocaleString()} bytes using ${algorithm} in ${decompressionTime.toFixed(2)}ms`);
            
            return result;
            
        } catch (error) {
            console.error('Decompression failed:', error);
            throw new Error(`Decompression failed: ${error.message}`);
        }
    }
}

/**
 * Example usage in JavaScript
 */
async function exampleUsage() {
    // Fetch data from MCP server
    const response = await fetch('/api', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer your-token-here'
        },
        body: JSON.stringify({
            jsonrpc: '2.0',
            id: 1,
            method: 'tools/call',
            params: {
                name: 'query_database',
                arguments: {
                    table: 'your_table',
                    compression: 'auto'
                }
            }
        })
    });
    
    const jsonResponse = await response.json();
    const result = jsonResponse.result;
    
    // Check if query_result is compressed
    if (result.query_result && MCPClientDecompressor.isCompressedResponse(result.query_result)) {
        console.log('Decompressing query result...');
        const compressionInfo = MCPClientDecompressor.getCompressionInfo(result.query_result);
        console.log('Compression info:', compressionInfo);
        
        const decompressedData = await MCPClientDecompressor.decompressResponse(result.query_result);
        result.query_result = {
            data: decompressedData,
            decompressionInfo: compressionInfo,
            decompressedAt: new Date().toISOString()
        };
    }
    
    return result;
}
"""

def example_usage():
    """
    Example usage of the MCP client with automatic decompression.
    """
    
    # Initialize client
    client = MCPClient(
        base_url="http://localhost:8080",
        api_token="your-api-token-here"
    )
    
    print("=== MCP Client Decompression Examples ===\n")
    
    try:
        # Example 1: Simple query with automatic decompression
        print("1. Simple database query with compression:")
        result = client.query_database(
            table="employees",
            columns=["id", "name", "department", "salary"],
            conditions={"department__in": ["Engineering", "Sales"]},
            order_by="salary DESC",
            limit=100,
            compression="gzip"
        )
        
        if "result" in result and "query_result" in result["result"]:
            query_result = result["result"]["query_result"]
            if "data" in query_result:
                rows = query_result["data"]["rows"]
                print(f"Retrieved {len(rows)} rows")
                if "decompression_info" in query_result:
                    info = query_result["decompression_info"]
                    print(f"Decompression: {info['algorithm']} - {info['compression_ratio']}% reduction")
        
        print()
        
        # Example 2: Schema discovery with compression
        print("2. Schema discovery with compression:")
        schema_result = client.discover_schema(
            schema="HR",
            table_pattern="EMP%",
            compression="auto"
        )
        
        if "result" in schema_result and "schema_info" in schema_result["result"]:
            schema_info = schema_result["result"]["schema_info"]
            if "data" in schema_info:
                objects = schema_info["data"]["objects"]
                print(f"Found {len(objects)} database objects")
                if "decompression_info" in schema_info:
                    info = schema_info["decompression_info"]
                    print(f"Schema decompression: {info['algorithm']} - {info['compression_ratio']}% reduction")
        
        print()
        
        # Example 3: Bulk query with streaming and compression
        print("3. Bulk query with streaming and compression:")
        bulk_result = client.bulk_query(
            table="transactions",
            columns=["transaction_id", "amount", "timestamp", "customer_id"],
            conditions={"timestamp__gte": "2024-01-01"},
            order_by="timestamp DESC",
            batch_size=5000,
            compression="lzma"
        )
        
        if "streaming_results" in bulk_result:
            total_batches = 0
            total_rows = 0
            
            for chunk in bulk_result["streaming_results"]:
                if "result" in chunk and chunk["result"].get("type") == "bulk_batch":
                    batch_data = chunk["result"]["query_result"]
                    if "data" in batch_data:
                        rows = batch_data["data"]["rows"]
                        total_rows += len(rows)
                        total_batches += 1
                        
                        if "decompression_info" in batch_data:
                            info = batch_data["decompression_info"]
                            print(f"Batch {total_batches}: {len(rows)} rows, {info['algorithm']} compression")
            
            print(f"Total: {total_batches} batches, {total_rows} rows")
        
        print()
        
        # Example 4: Manual decompression
        print("4. Manual decompression example:")
        
        # Simulate a compressed response
        test_data = {"columns": ["id", "name"], "rows": [[1, "John"], [2, "Jane"]], "row_count": 2}
        compressed_response = MCPClientDecompressor.decompress_response({
            "data": base64.b64encode(gzip.compress(json.dumps(test_data).encode())).decode(),
            "metadata": {
                "compression": {
                    "enabled": True,
                    "algorithm": "gzip",
                    "original_size": len(json.dumps(test_data)),
                    "encoding": "base64"
                }
            }
        })
        
        print(f"Manually decompressed data: {compressed_response}")
        
    except Exception as e:
        logger.error(f"Example failed: {e}")
        print(f"Error: {e}")

def save_javascript_client():
    """Save JavaScript client code to file."""
    with open("mcp_client_decompressor.js", "w") as f:
        f.write(JAVASCRIPT_DECOMPRESSOR)
    print("JavaScript client code saved to mcp_client_decompressor.js")

if __name__ == "__main__":
    # Run examples
    example_usage()
    
    # Save JavaScript version
    save_javascript_client()
    
    print("\n=== Decompression Client Ready ===")
    print("Python client: Use MCPClient class")
    print("JavaScript client: Use mcp_client_decompressor.js")
    print("Dependencies:")
    print("  Python: requests, built-in compression libs")
    print("  JavaScript: pako (gzip/zlib), lzma-js (LZMA)")
