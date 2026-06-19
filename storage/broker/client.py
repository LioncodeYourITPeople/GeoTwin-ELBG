import httpx

from broker.config import ScorpioSettings, get_broker_settings


def create_http_client(settings: ScorpioSettings | None = None) -> httpx.AsyncClient:
    cfg = settings or get_broker_settings()
    return httpx.AsyncClient(
        base_url=cfg.api_base_url,
        timeout=cfg.scorpio_timeout,
        headers={"Accept": "application/ld+json"},
    )
