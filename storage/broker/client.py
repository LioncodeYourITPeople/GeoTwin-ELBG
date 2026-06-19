import httpx

from broker.config import ScorpioSettings, build_json_ld_link_header, get_broker_settings


def create_http_client(settings: ScorpioSettings | None = None) -> httpx.AsyncClient:
    cfg = settings or get_broker_settings()
    headers: dict[str, str] = {"Accept": "application/ld+json"}
    if cfg.json_ld_context:
        headers.update(build_json_ld_link_header(cfg.json_ld_context))
    return httpx.AsyncClient(
        base_url=cfg.api_base_url,
        timeout=cfg.scorpio_timeout,
        headers=headers,
    )
