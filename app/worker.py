from rq import Connection, Queue, Worker

from app.config import get_settings
from app.queueing import get_redis


def run_worker() -> None:
    settings = get_settings()
    redis_conn = get_redis()
    queues = [Queue(settings.rq_queue, connection=redis_conn)]
    with Connection(redis_conn):
        worker = Worker(queues)
        worker.work(with_scheduler=False)


if __name__ == "__main__":
    run_worker()

