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

logger.add(
    sys.stdout,
    level="INFO",
    format="<green>{time:HH:mm:ss}</green> | "
           "<level>{level}</level> | "
           "{message}"
)