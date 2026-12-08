import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logging(base_dir=None, level=logging.INFO):
    """Initialisiert das zentrale VibeSpool-Logging mit rotierender Logdatei (vibespool.log)."""
    root_logger = logging.getLogger("vibespool")
    if getattr(root_logger, "_vibespool_configured", False):
        return root_logger

    root_logger.setLevel(level)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")

    # Datei-Handler (max. 1 MB, 3 Backups)
    if base_dir:
        try:
            os.makedirs(base_dir, exist_ok=True)
            log_path = os.path.join(base_dir, "vibespool.log")
            file_handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
        except OSError:
            pass

    if not root_logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    root_logger._vibespool_configured = True
    return root_logger
