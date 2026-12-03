"""python -m app: serve on ABI_HOST:ABI_PORT (default 127.0.0.1:8020)."""
import logging
import os

import uvicorn

from app.server import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
uvicorn.run(create_app(), host=os.environ.get("ABI_HOST", "127.0.0.1"), port=int(os.environ.get("ABI_PORT", "8020")),
            proxy_headers=False, log_level="warning")
