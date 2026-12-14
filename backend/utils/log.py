"""Standardized logging helper using Python's logging module."""
import logging
import json
import sys
from datetime import datetime
from typing import Any

class Log:
    # ANSI Colors
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

    _logger = None

    @classmethod
    def configure(cls):
        """Configures the root logger and silences third-party noise."""
        if cls._logger:
            return

        # Create a custom formatter
        class CustomFormatter(logging.Formatter):
            # Format: [TIME] [LEVEL] Message
            def format(self, record):
                timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
                level_color = ""
                if record.levelno == logging.INFO:
                    level_color = Log.BLUE
                elif record.levelno == logging.WARNING:
                    level_color = Log.YELLOW
                elif record.levelno == logging.ERROR:
                    level_color = Log.RED
                elif record.levelno == logging.DEBUG:
                    level_color = Log.CYAN
                
                level_name = f"{level_color}[{record.levelname}]{Log.ENDC}"
                
                # Retrieve the message
                msg = super().format(record)
                
                return f"{Log.BLUE}[{timestamp}]{Log.ENDC} {level_name} {msg}"

        # Configure root logger
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(CustomFormatter())
        
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        root_logger.handlers = [handler]

        # Silence noisy libraries
        logging.getLogger("neo4j").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING) # duplicate access logs

        cls._logger = logging.getLogger("nexus")

    @staticmethod
    def _get_logger():
        if not Log._logger:
            Log.configure()
        return Log._logger

    @staticmethod
    def _with_fields(msg: str, **kwargs: Any) -> str:
        extra = " ".join(f"{k}={v}" for k, v in kwargs.items())
        return f"{msg} {extra}" if extra else msg

    @staticmethod
    def info(msg: str, **kwargs): 
        """Log info message. Supports structured kwargs which are appended."""
        Log._get_logger().info(Log._with_fields(msg, **kwargs))
    
    @staticmethod
    def success(msg: str): 
        Log._get_logger().info(f"{Log.GREEN}[SUCCESS]{Log.ENDC} {msg}")
    
    @staticmethod
    def warn(msg: str, **kwargs): 
        Log._get_logger().warning(Log._with_fields(msg, **kwargs))
    
    @staticmethod
    def error(msg: str, **kwargs): 
        Log._get_logger().error(Log._with_fields(msg, **kwargs))
    
    @staticmethod
    def agent(msg: str): 
        Log._get_logger().info(f"{Log.CYAN}{Log.BOLD}[AGENT]{Log.ENDC} {msg}")
    
    @staticmethod
    def reasoning(msg: str): 
        Log._get_logger().info(f"{Log.YELLOW}➔ REASONING:{Log.ENDC} {Log.YELLOW}{msg}{Log.ENDC}")

    @staticmethod
    def divider(symbol="="):
        Log._get_logger().info(f"{Log.BLUE}{symbol * 60}{Log.ENDC}")

    @staticmethod
    def stage(name):
        Log._get_logger().info(f"{Log.HEADER}{Log.BOLD}>>> {name.upper()} <<<{Log.ENDC}")

    @staticmethod
    def debug(msg: str, **kwargs):
        Log._get_logger().debug(Log._with_fields(msg, **kwargs))

    @staticmethod
    def event(name: str, **fields):
        """Logs a structured event as JSON."""
        payload = {
            "ts": datetime.now().isoformat(),
            "event": name,
            **{k: v for k, v in fields.items() if v is not None},
        }
        Log._get_logger().info(json.dumps(payload, ensure_ascii=True))
