"""
shared/es_client.py
Singleton Elasticsearch client — imported by every agent's tools module.
Reads ELASTICSEARCH_URL and ELASTICSEARCH_API_KEY from environment.
"""

import os
from typing import Optional
from elasticsearch import Elasticsearch
from dotenv import load_dotenv

load_dotenv()

_es: Optional[Elasticsearch] = None


def get_es() -> Elasticsearch:
    """Return (or create) a singleton Elasticsearch client."""
    global _es
    if _es is None:
        url = os.environ.get("ELASTICSEARCH_URL", "")
        api_key = os.environ.get("ELASTICSEARCH_API_KEY", "")
        if not url or not api_key:
            raise EnvironmentError(
                "ELASTICSEARCH_URL and ELASTICSEARCH_API_KEY must be set in .env"
            )
        _es = Elasticsearch(url, api_key=api_key, request_timeout=30)
    return _es
