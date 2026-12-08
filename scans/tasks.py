from celery import shared_task


@shared_task
def ping():
    """Smoke test for the worker: celery -A config call apps.scans.tasks.ping"""
    return "pong"