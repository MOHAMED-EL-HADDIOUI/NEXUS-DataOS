from __future__ import annotations

import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter('{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}'))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
