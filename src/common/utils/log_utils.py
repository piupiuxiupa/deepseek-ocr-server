import pathlib
import sys
from functools import wraps
from loguru import logger
from ..config import settings


def logger_structure():
    logger.remove()
    log_format = "{time: YYYY-MM-DD HH:mm:ss} | {level} | {process} | {thread} | {name}:{function}:{line}:\n {message}"

    log_path = pathlib.Path(__file__).parent.parent.parent.parent / "logs" / settings.server_name/ f"{settings.server_name}_server.log"
    level = settings.log_level

    logger.add(log_path, level=level, format=log_format, enqueue=True, rotation="1 day",
               retention="7 days", encoding="utf-8")
    logger.add(sys.stdout, level=level, format=log_format, enqueue=True)

    return logger


def print_log(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        tag = func.__name__.upper()

        logger.info(
            "{:=^100}".format(tag))
        try:
            return await func(*args, **kwargs)
        finally:
            logger.info(
                "{:=^100}".format(tag))

    return wrapper

async def log_recorder():
    start_tag = "START"
    end_tag = "END"
    logger.info("{:=^100}".format(start_tag))

    yield

    logger.info("{:=^100}".format(end_tag))
