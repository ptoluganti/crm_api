import logging

logger = logging.getLogger(__name__)


def when_ready(server):
    logger.info("Gunicorn is ready. Server is starting.")


def on_exit(server):
    logger.info("Gunicorn is exiting. Server is stopping.")


def on_starting(server):
    logger.info("Gunicorn is starting.")


def on_reload(server):
    logger.info("Gunicorn is reloading.")


def post_fork(server, worker):
    logger.info("Gunicorn has forked a worker.")


def worker_exit(server, worker):
    logger.info("Gunicorn worker is exiting.")


def pre_fork(server, worker):
    logger.info("Gunicorn is about to fork a worker.")


def worker_abort(worker):
    logger.info("Gunicorn worker has been aborted.")
