from celery import shared_task


@shared_task
def ping() -> str:
    """Used only to check that the worker is running."""
    return "pong"
