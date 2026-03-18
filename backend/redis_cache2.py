from redis import Redis, RedisError, ConnectionPool
from datetime import datetime, timedelta
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from enum import Enum

APP_ID =''
class RedisStatus(Enum):
    """Redis operation status codes."""
    SUCCESS = "SUCCESS"
    REDIS_UNAVAILABLE = "REDIS_UNAVAILABLE"
    INVALID_INPUT = "INVALID_INPUT"
    SERIALIZATION_ERROR = "SERIALIZATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    CONNECTION_ERROR = "CONNECTION_ERROR"


class RedisCache2:
    def __init__(self, config_path: str = "conf/maincfg.json", appid: str = ''):
        """
        Initialize Redis cache with separate read/write connections.
        
        Args:
            config_path: Path to configuration JSON file
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            json.JSONDecodeError: If config file is invalid JSON
            RedisError: If Redis connection fails
        """
        APP_ID = appid
        try:
            config_path = Path(config_path)
            with config_path.open() as config_file:
                config_dict = json.load(config_file)
                
            # Validate required config keys
            required_keys = ['REDISHOST', 'REDISPASS', 'REDISEXPIRE']
            missing_keys = [key for key in required_keys if key not in config_dict]
            if missing_keys:
                raise ValueError(f"Missing required config keys: {missing_keys}")
                
        except FileNotFoundError:
            logging.error(f"Config file not found: {config_path}")
            raise
        except json.JSONDecodeError as e:
            logging.error(f"Invalid JSON in config file: {e}")
            raise
            
        # Use default ports if not specified in config
        write_port = config_dict.get('REDIS_WRITE_PORT', 6379)
        read_port = config_dict.get('REDIS_READ_PORT', 6380)
        
        self.redis_write = None
        self.redis_read = None
        self.write_pool = None
        self.read_pool = None
        self.write_available = False
        self.read_available = False

        # Initialize write connection with connection pooling
        try:
            self.write_pool = ConnectionPool(
                host=config_dict['REDISHOST'],
                port=write_port,
                password=config_dict['REDISPASS'],
                db=0,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5,
                max_connections=20,  # Connection pool size
                socket_keepalive=True,
                socket_keepalive_options={},
                retry_on_timeout=True
            )
            self.redis_write = Redis(connection_pool=self.write_pool)
            self.redis_write.ping()
            self.write_available = True
            logging.info(f"Redis write connection pool established on port {write_port} (max_connections=20)")

        except RedisError as e:
            logging.error(f"Failed to connect to Redis write server (port {write_port}): {e}")
            self.write_available = False
            
        # Initialize read connection with connection pooling
        try:
            self.read_pool = ConnectionPool(
                host=config_dict['REDISHOST'],
                port=read_port,
                password=config_dict['REDISPASS'],
                db=0,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5,
                max_connections=20,  # Connection pool size
                socket_keepalive=True,
                socket_keepalive_options={},
                retry_on_timeout=True
            )
            self.redis_read = Redis(connection_pool=self.read_pool)
            self.redis_read.ping()
            self.read_available = True
            logging.info(f"Redis read connection pool established on port {read_port} (max_connections=20)")

        except RedisError as e:
            logging.error(f"Failed to connect to Redis read server (port {read_port}): {e}")
            self.read_available = False
            
        self.token_prefix = "token:"
        self.session_prefix = f"{APP_ID}:"
        self.default_ttl = config_dict['REDISEXPIRE']

    def _check_redis_availability(self) -> Tuple[bool, bool]:
        """
        Check if Redis read and write servers are available.
        
        Returns:
            Tuple of (write_available, read_available)
        """
        # Check write connection
        try:
            if self.redis_write:
                self.redis_write.ping()
                self.write_available = True
        except RedisError:
            self.write_available = False
            
        # Check read connection
        try:
            if self.redis_read:
                self.redis_read.ping()
                self.read_available = True
        except RedisError:
            self.read_available = False
            
        return self.write_available, self.read_available

    def _serialize_data(self, data: Dict[str, Any]) -> Tuple[RedisStatus, Optional[str]]:
        """
        Safely serialize data to JSON string.
        
        Args:
            data: Dictionary to serialize
            
        Returns:
            Tuple of (status, serialized_data)
        """
        try:
            if isinstance(data, str):
                return RedisStatus.SUCCESS, data
            return RedisStatus.SUCCESS, json.dumps(data)
        except (TypeError, ValueError) as e:
            logging.error(f"Serialization error: {e}")
            return RedisStatus.SERIALIZATION_ERROR, None

    def _deserialize_data(self, data: Any) -> Tuple[RedisStatus, Optional[Dict[str, Any]]]:
        """
        Safely deserialize data from various formats.
        
        Args:
            data: Data to deserialize (str, bytes, or dict)
            
        Returns:
            Tuple of (status, deserialized_data)
        """
        if not data:
            return RedisStatus.NOT_FOUND, None
            
        try:
            if isinstance(data, dict):
                return RedisStatus.SUCCESS, data
            elif isinstance(data, (str, bytes)):
                return RedisStatus.SUCCESS, json.loads(data)
            else:
                logging.error(f"Unexpected data type: {type(data)}")
                return RedisStatus.SERIALIZATION_ERROR, None
        except json.JSONDecodeError as e:
            logging.error(f"Deserialization error: {e}")
            return RedisStatus.SERIALIZATION_ERROR, None

    def store_token(self, token: str, user_data: Dict[str, Any]) -> Tuple[RedisStatus, Optional[str]]:
        """
        Store token data in Redis (writes to master - port 6379).
        
        Args:
            token: The token string
            user_data: Dictionary containing user data
            
        Returns:
            Tuple of (status, error_message)
        """
        if not token or not isinstance(user_data, dict):
            return RedisStatus.INVALID_INPUT, "Invalid token or user_data provided"
            
        # Check write server availability
        write_available, _ = self._check_redis_availability()
        if not write_available:
            return RedisStatus.REDIS_UNAVAILABLE, "Redis write server unavailable"
            
        # Serialize data
        status, serialized_data = self._serialize_data(user_data)
        if status != RedisStatus.SUCCESS:
            return status, "Failed to serialize user data"
            
        try:
            key = f"{self.token_prefix}{token}"
            self.redis_write.setex(key, self.default_ttl, serialized_data)
            logging.debug(f"Token {token} stored successfully on write connection")
            return RedisStatus.SUCCESS, None
        except RedisError as e:
            logging.error(f"Failed to store token {token}: {e}")
            return RedisStatus.CONNECTION_ERROR, str(e)

    def get_token_data(self, token: str) -> Tuple[RedisStatus, Optional[Dict[str, Any]], Optional[str]]:
        """
        Retrieve token data from Redis (reads from replica - port 6380).
        
        Args:
            token: The token string
            
        Returns:
            Tuple of (status, data, error_message)
        """
        if not token:
            return RedisStatus.INVALID_INPUT, None, "Invalid token provided"
            
        # Check read server availability
        _, read_available = self._check_redis_availability()
        
        key = f"{self.token_prefix}{token}"
        
        # Try read connection first
        if read_available:
            try:
                data = self.redis_read.get(key)
                status, result = self._deserialize_data(data)
                if status == RedisStatus.SUCCESS:
                    logging.debug(f"Token {token} read from read connection")
                    return status, result, None
                elif status == RedisStatus.NOT_FOUND:
                    return status, None, "Token not found"
                else:
                    return status, None, "Failed to deserialize token data"
            except RedisError as e:
                logging.error(f"Read connection failed for token {token}: {e}")
                
        # Fallback to write connection
        write_available, _ = self._check_redis_availability()
        if write_available:
            try:
                data = self.redis_write.get(key)
                status, result = self._deserialize_data(data)
                if status == RedisStatus.SUCCESS:
                    logging.debug(f"Token {token} read from write connection (fallback)")
                    return status, result, None
                elif status == RedisStatus.NOT_FOUND:
                    return status, None, "Token not found"
                else:
                    return status, None, "Failed to deserialize token data"
            except RedisError as e:
                logging.error(f"Write connection fallback failed for token {token}: {e}")
                
        return RedisStatus.REDIS_UNAVAILABLE, None, "Both Redis servers unavailable"

    def store_session(self, payroll: str, session_data: Dict[str, Any]) -> Tuple[RedisStatus, Optional[str]]:
        """
        Store session data in Redis (writes to master - port 6379).
        
        Args:
            payroll: The payroll identifier
            session_data: Dictionary containing session data
            
        Returns:
            Tuple of (status, error_message)
        """
        if not payroll or not isinstance(session_data, dict):
            return RedisStatus.INVALID_INPUT, "Invalid payroll or session_data provided"
            
        # Check write server availability
        write_available, _ = self._check_redis_availability()
        if not write_available:
            return RedisStatus.REDIS_UNAVAILABLE, "Redis write server unavailable"
            
        # Serialize data
        status, serialized_data = self._serialize_data(session_data)
        if status != RedisStatus.SUCCESS:
            return status, "Failed to serialize session data"
            
        try:
            key = f"{self.session_prefix}{payroll}"
            self.redis_write.setex(key, self.default_ttl, serialized_data)
            logging.debug(f"Session for {payroll} stored successfully on write connection")
            return RedisStatus.SUCCESS, None
        except RedisError as e:
            logging.error(f"Failed to store session for {payroll}: {e}")
            return RedisStatus.CONNECTION_ERROR, str(e)

    def get_session(self, payroll: str) -> Tuple[RedisStatus, Optional[Dict[str, Any]], Optional[str]]:
        """
        Retrieve session data from Redis (reads from replica - port 6380).
        
        Args:
            payroll: The payroll identifier
            
        Returns:
            Tuple of (status, data, error_message)
        """
        if not payroll:
            return RedisStatus.INVALID_INPUT, None, "Invalid payroll provided"
            
        # Check read server availability
        _, read_available = self._check_redis_availability()
        
        key = f"{self.session_prefix}{payroll}"
        
        # Try read connection first
        if read_available:
            try:
                data = self.redis_read.get(key)
                status, result = self._deserialize_data(data)
                if status == RedisStatus.SUCCESS:
                    logging.debug(f"Session for {payroll} read from read connection")
                    return status, result, None
                elif status == RedisStatus.NOT_FOUND:
                    return status, None, "Session not found"
                else:
                    return status, None, "Failed to deserialize session data"
            except RedisError as e:
                logging.error(f"Read connection failed for session {payroll}: {e}")
                
        # Fallback to write connection
        write_available, _ = self._check_redis_availability()
        if write_available:
            try:
                data = self.redis_write.get(key)
                status, result = self._deserialize_data(data)
                if status == RedisStatus.SUCCESS:
                    logging.debug(f"Session for {payroll} read from write connection (fallback)")
                    return status, result, None
                elif status == RedisStatus.NOT_FOUND:
                    return status, None, "Session not found"
                else:
                    return status, None, "Failed to deserialize session data"
            except RedisError as e:
                logging.error(f"Write connection fallback failed for session {payroll}: {e}")
                
        return RedisStatus.REDIS_UNAVAILABLE, None, "Both Redis servers unavailable"

    def delete_token(self, token: str) -> Tuple[RedisStatus, Optional[str]]:
        """Delete a token from Redis (writes to master - port 6379)."""
        if not token:
            return RedisStatus.INVALID_INPUT, "Invalid token provided"
            
        write_available, _ = self._check_redis_availability()
        if not write_available:
            return RedisStatus.REDIS_UNAVAILABLE, "Redis write server unavailable"
            
        try:
            key = f"{self.token_prefix}{token}"
            deleted = bool(self.redis_write.delete(key))
            if deleted:
                logging.debug(f"Token {token} deleted from write connection")
                return RedisStatus.SUCCESS, None
            else:
                return RedisStatus.NOT_FOUND, "Token not found"
        except RedisError as e:
            logging.error(f"Failed to delete token {token}: {e}")
            return RedisStatus.CONNECTION_ERROR, str(e)

    def delete_session(self, payroll: str) -> Tuple[RedisStatus, Optional[str]]:
        """Delete a session from Redis (writes to master - port 6379)."""
        if not payroll:
            return RedisStatus.INVALID_INPUT, "Invalid payroll provided"
            
        write_available, _ = self._check_redis_availability()
        if not write_available:
            return RedisStatus.REDIS_UNAVAILABLE, "Redis write server unavailable"
            
        try:
            key = f"{self.session_prefix}{payroll}"
            deleted = bool(self.redis_write.delete(key))
            if deleted:
                logging.debug(f"Session for {payroll} deleted from write connection")
                return RedisStatus.SUCCESS, None
            else:
                return RedisStatus.NOT_FOUND, "Session not found"
        except RedisError as e:
            logging.error(f"Failed to delete session for {payroll}: {e}")
            return RedisStatus.CONNECTION_ERROR, str(e)

    def get_connection_info(self) -> Dict[str, Any]:
        """Get Redis connection information for both read and write connections."""
        write_available, read_available = self._check_redis_availability()
        
        info = {
            'write_connection': {'connected': write_available, 'port': 6379},
            'read_connection': {'connected': read_available, 'port': 6380}
        }
        
        if write_available:
            try:
                write_info = self.redis_write.info()
                info['write_connection'].update({
                    'redis_version': write_info.get('redis_version'),
                    'used_memory_human': write_info.get('used_memory_human'),
                    'connected_clients': write_info.get('connected_clients'),
                    'role': write_info.get('role', 'unknown')
                })
            except RedisError:
                pass
                
        if read_available:
            try:
                read_info = self.redis_read.info()
                info['read_connection'].update({
                    'redis_version': read_info.get('redis_version'),
                    'used_memory_human': read_info.get('used_memory_human'),
                    'connected_clients': read_info.get('connected_clients'),
                    'role': read_info.get('role', 'unknown')
                })
            except RedisError:
                pass
                
        return info

    def health_check(self) -> Tuple[RedisStatus, Dict[str, Any]]:
        """
        Comprehensive health check for Redis connections.
        
        Returns:
            Tuple of (overall_status, detailed_info)
        """
        write_available, read_available = self._check_redis_availability()
        
        health_info = {
            'write_server': {
                'available': write_available,
                'port': 6379,
                'last_check': datetime.now().isoformat()
            },
            'read_server': {
                'available': read_available,
                'port': 6380,
                'last_check': datetime.now().isoformat()
            },
            'overall_status': 'healthy' if (write_available and read_available) else 'degraded' if write_available else 'critical'
        }
        
        if write_available and read_available:
            return RedisStatus.SUCCESS, health_info
        elif write_available:
            return RedisStatus.CONNECTION_ERROR, health_info  # Read degraded
        else:
            return RedisStatus.REDIS_UNAVAILABLE, health_info  # Critical failure

    def close(self) -> None:
        """
        Gracefully close all Redis connections and clean up connection pools.
        Should be called during application shutdown.
        """
        try:
            if self.redis_write:
                self.redis_write.close()
                logging.info("Redis write connection closed")
        except Exception as e:
            logging.error(f"Error closing Redis write connection: {e}")

        try:
            if self.redis_read:
                self.redis_read.close()
                logging.info("Redis read connection closed")
        except Exception as e:
            logging.error(f"Error closing Redis read connection: {e}")

        try:
            if self.write_pool:
                self.write_pool.disconnect()
                logging.info("Redis write connection pool disconnected")
        except Exception as e:
            logging.error(f"Error disconnecting Redis write pool: {e}")

        try:
            if self.read_pool:
                self.read_pool.disconnect()
                logging.info("Redis read connection pool disconnected")
        except Exception as e:
            logging.error(f"Error disconnecting Redis read pool: {e}")

        self.write_available = False
        self.read_available = False

    def __del__(self):
        """Destructor to ensure connections are closed."""
        self.close()

    def get_pool_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the connection pools.

        Returns:
            Dictionary containing pool statistics for both read and write pools
        """
        stats = {
            'write_pool': {},
            'read_pool': {}
        }

        try:
            if self.write_pool:
                stats['write_pool'] = {
                    'max_connections': self.write_pool.max_connections,
                    'created_connections': len(self.write_pool._created_connections) if hasattr(self.write_pool, '_created_connections') else 'N/A',
                    'available_connections': len(self.write_pool._available_connections) if hasattr(self.write_pool, '_available_connections') else 'N/A',
                    'in_use_connections': len(self.write_pool._in_use_connections) if hasattr(self.write_pool, '_in_use_connections') else 'N/A'
                }
        except Exception as e:
            logging.error(f"Error getting write pool stats: {e}")

        try:
            if self.read_pool:
                stats['read_pool'] = {
                    'max_connections': self.read_pool.max_connections,
                    'created_connections': len(self.read_pool._created_connections) if hasattr(self.read_pool, '_created_connections') else 'N/A',
                    'available_connections': len(self.read_pool._available_connections) if hasattr(self.read_pool, '_available_connections') else 'N/A',
                    'in_use_connections': len(self.read_pool._in_use_connections) if hasattr(self.read_pool, '_in_use_connections') else 'N/A'
                }
        except Exception as e:
            logging.error(f"Error getting read pool stats: {e}")

        return stats