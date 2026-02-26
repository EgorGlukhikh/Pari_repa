from redis import Redis
from rq import Queue
from rq.job import Job

from app.config import get_settings
from app.schemas import CrawlJobIn
from app.tasks import crawl_source_task, refresh_listing_task, verify_listing_call_task


settings = get_settings()


def get_redis() -> Redis:
    return Redis.from_url(settings.redis_url)


def get_queue(name: str | None = None) -> Queue:
    return Queue(name or settings.rq_queue, connection=get_redis())


def enqueue_crawl(payload: CrawlJobIn) -> Job:
    queue = get_queue()
    return queue.enqueue(
        crawl_source_task,
        kwargs={
            "source": payload.source,
            "seed_url": payload.seed_url,
            "geo": payload.geo,
            "limit": payload.limit,
        },
    )


def enqueue_refresh(listing_id: int) -> Job:
    queue = get_queue()
    return queue.enqueue(refresh_listing_task, kwargs={"listing_id": listing_id})


def enqueue_verify(listing_id: int) -> Job:
    queue = get_queue()
    return queue.enqueue(verify_listing_call_task, kwargs={"listing_id": listing_id})

