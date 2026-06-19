from typing import Any

import boto3
from botocore.client import Config

from files.config import GarageSettings, get_garage_settings


def create_s3_client(settings: GarageSettings | None = None) -> Any:
    cfg = settings or get_garage_settings()
    return boto3.client(
        "s3",
        endpoint_url=cfg.garage_s3_endpoint,
        aws_access_key_id=cfg.garage_access_key,
        aws_secret_access_key=cfg.garage_secret_key,
        region_name=cfg.garage_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
