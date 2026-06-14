import os
import sys
from loguru import logger

# Reconfigure stdout/stderr to utf-8 to handle emojis/unicode on Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except AttributeError:
    # In case reconfigure is not available in some environments
    pass

logger.remove()

log_level = os.environ.get("LOG_LEVEL", "INFO").upper()

logger.add(
    sys.stdout,
    level=log_level,
    format="<green>{time:HH:mm:ss}</green> | "
           "<level>{level}</level> | "
           "{message}"
)