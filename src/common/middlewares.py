import time
import loguru
from fastapi import Request
from starlette.responses import JSONResponse


async def forward_head(request: Request, call_next):
    if request.method == "HEAD":
        return JSONResponse(content={'msg': "ok"}, status_code=200)
    response = await call_next(request)

    return response


async def log_request_info(request: Request, call_next):
    start_time = time.time()
    x_forwarded_for = request.headers.get("X_Forwarded_For")
    if x_forwarded_for:
        client_ip = x_forwarded_for.split(",")
    else:
        client_ip = request.client.host

    request_method = request.method
    request_path = request.url.path
    user_agent = request.headers.get("user-agent")
    referer = request.headers.get("Referer")
    try:
        response = await call_next(request)
        return response
    finally:
        cost_time = (time.time() - start_time)
        loguru.logger.info(f"""
            "host": {client_ip},
            "method": {request_method},
            "path": {request_path},
            "user-agent": {user_agent},
            "referer": {referer},
            "time": {cost_time}
        """)

