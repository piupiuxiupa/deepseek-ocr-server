from contextlib import asynccontextmanager

import aiomysql
import loguru
from ..config import settings
from fastapi import FastAPI
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend

host = settings.doris_db_host
username = settings.doris_db_username
password = settings.doris_db_passwd
port = settings.doris_db_port

db_pool: aiomysql.create_pool


@asynccontextmanager
async def init_pool(app: FastAPI):
    FastAPICache.init(InMemoryBackend(), prefix="fastapi-cache")
    loguru.logger.info("Create fastapi cache ...")
    global db_pool
    db_pool = await aiomysql.create_pool(
        host=host,
        port=int(port),
        user=username,
        password=password,
        minsize=1,
        maxsize=10,
        pool_recycle=3600
    )
    loguru.logger.info("Create database pool ...")
    yield
    await FastAPICache.clear()
    loguru.logger.info("Clear cache data ...")
    db_pool.close()
    await db_pool.wait_closed()
    loguru.logger.info("Closed the database ...")


async def get_db(is_dict=True, is_update=False):
    format_ = aiomysql.DictCursor
    try:
        async with db_pool.acquire() as conn:
            conn_ = conn.cursor(format_)
            if not is_dict:
                conn_ = conn.cursor()
            async with conn_ as cur:
                yield cur
                if is_update:
                    await conn.commit()
    except Exception as e:
        await conn.rollback()
        raise e


async def execute_sql(sql, params=None, batch=False, is_dict=True):
    gen = get_db(is_dict)
    cursor = await anext(gen)
    try:
        if params is None or params == []:
            await cursor.execute(sql)
        if params:
            await cursor.execute(sql, params)

        if batch:
            loguru.logger.info("Execute select sql fetch all...")
            # print(cursor.mogrify(sql))
            result = await cursor.fetchall()
        else:
            result = await cursor.fetchone()
            loguru.logger.info("Execute select sql fetch one...")
        return result
    except Exception as e:
        loguru.logger.error(f"""
            Database error:
                {e}
        """)
        return e
    finally:
        await gen.aclose()


async def execute_update_sql(sql, params, is_dict=False, is_update=True):
    gen = get_db(is_dict, is_update)
    cursor = await anext(gen)
    try:

        if params:
            await cursor.execute(sql, params)

        rowcount = cursor.rowcount
        if rowcount > 0:
            loguru.logger.info(f"Update successfully !!!! rowcount = {rowcount}")
            return True
        else:
            loguru.logger.info("Update failed ...")
            return False
    except Exception as e:
        loguru.logger.error(f"""
            Database error:
                {e}
        """)
        return e
    finally:
        await gen.aclose()


def combine(mapping: dict, key_tuple: tuple | None = None) -> tuple[str, list]:
    """
    :param mapping: {"SHOW_NAME": (value, "str")}
    :param key_tuple:
    :return:
    """
    if not key_tuple:
        key_tuple = tuple(mapping.keys())
    params = []
    iterator = iter(key_tuple)
    sql = ""
    for key in iterator:
        value, instance = mapping[key]

        loguru.logger.debug(f"value = {value} "
                            f"instance = {instance}")
        if not value:
            continue

        if instance == "str":
            sql += f"AND {key} LIKE %s "
            # query_count_sql = f"and DATA_SOURCE like %s "
            params.append(f"%{value}%")

        if instance == "multi":
            value_lst = value.split(",")
            if len(value_lst) >= 2:
                left = "AND ( "
                right = " )"
                sql += left + " OR ".join([f"{key} = %s"] * len(value_lst)) + right
                params.extend(value_lst)
            else:
                sql += f"AND {key} = %s"
                params.append(value_lst)
            # query_count_sql += f"and CODE REGEXP %s "
            loguru.logger.debug(f"multi = {sql}")

        if instance == "regexp":
            value_lst = value.replace(",", "|")
            sql += f"AND {key} REGEXP %s "
            # query_count_sql += f"and CODE REGEXP %s "
            loguru.logger.debug(f"regexp = {sql}")
            params.append(value_lst)

        if instance == "not_regexp":
            value_lst = value.replace(",", "|")
            sql += f"AND {key} NOT REGEXP %s "
            # query_count_sql += f"and CODE REGEXP %s "
            params.append(value_lst)

        if instance == "in":
            value_lst = value.split(",")
            placeholders = ", ".join(["%s"] * len(value_lst))
            sql += f"and {key} in ({placeholders}) "
            # query_count_sql = f"and DATA_SOURCE like %s "
            params.extend(value_lst)

        if instance == "int":
            sql += f"AND {key} = %s "
            # query_count_sql = f"and DATA_SOURCE like %s "
            params.append(value)

        if instance == "gap":
            if not any(value):
                continue
            if len(value) == 2:
                start, end = value
                if start:
                    sql += f"AND {key} >= %s "
                    params.append(start)
                if end:
                    sql += f"AND {key} <= %s "
                    params.append(end)

        if instance == "time":
            if not any(value):
                continue
            if len(value) == 2:
                start, end = value
                if start:
                    sql += f"AND {key} >= %s "
                    params.append(start)
                if end:
                    sql += f"AND {key} <= %s "
                    params.append(end)

    loguru.logger.debug(f"sql = {sql}")

    return sql, params


def update_combine(mapping: dict):
    """
    :param mapping: {"SHOW_NAME": (value, "str")}
    :return:
    """
    params = []
    # iterator = iter(key_tuple)
    update_sql = ""
    for key, value in mapping.items():
        if value is None:
            continue
        set_ = f"{key} = %s, "
        update_sql += set_
        params.append(value)
    update_sql = update_sql[::-1].replace(",", "", 1)[::-1]
    return update_sql, params


def order(page_num: int, page_size: int, by_obj: str) -> str:
    offset = (page_num - 1) * page_size
    _order = f" order by {by_obj} limit {page_size} offset {offset}"
    return _order
