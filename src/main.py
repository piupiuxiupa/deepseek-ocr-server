import importlib
import pathlib
import uuid

import loguru
from fastapi import FastAPI, HTTPException, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import ORJSONResponse
from starlette.requests import Request
from starlette.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.logger import logger
from common.config import settings
from common.utils.log_utils import logger_structure
from common.middlewares import log_request_info, forward_head

from common.utils.log_utils import log_recorder

server_name = settings.server_name
print(f"Current server is {server_name}")
module_path = f"app.{server_name}.routers"
routers_module = importlib.import_module(module_path)
api = routers_module.api


#
# exception_handlers = {
#     404: exception_not_found,
# }


root_path = f"{server_name}"

# tags_metadata = [
#     {
#         "name": "Company map server",
#         "description": "Get company info and address info."
#     }
# ]
logger.handlers.clear()
logger_structure()
app = FastAPI(
    title=settings.title,
    description=settings.description,
    docs_url=None,
    redoc_url=None,
    root_path=root_path,
    # openapi_tags=tags_metadata,
    dependencies=[Depends(log_recorder)],
    default_response_class=ORJSONResponse,
    # exception_handlers=exception_handlers
)

# swagger_ui_path = os.path.join(os.path.dirname(__file__), "..\\", "static", "swagger-ui")
swagger_ui_path = pathlib.Path(__file__).parent.parent / "static" / "swagger-ui"

app.middleware(("http", "https"))(log_request_info)
app.middleware(("http", "https"))(forward_head)

# path = "../static"
# if platform.system() == "Linux":
path = pathlib.Path(__file__).parent / "static"

app.mount("/static", StaticFiles(directory=path), name="static")

app.include_router(api, prefix="/api", tags=[settings.tags])


@app.exception_handler(HTTPException)
async def exception_not_found(request: Request, exc: HTTPException):
    loguru.logger.error(exc.detail)
    return JSONResponse(
        content={"code": 400, "msg": exc.detail},
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    return JSONResponse(content={"msg": f"RequestValidationError: {str(exc.errors())}"})


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    error_id = str(uuid.uuid4())
    loguru.logger.exception(f"[{error_id}] Unhandled Exception occurred: {exc}")
    loguru.logger.opt(exception=True).error(f"[{error_id}] Traceback:")
    return JSONResponse(
        content={
            "code": 500,
            "error_id": error_id,
            "msg": "Something error. Please contact developer.",
        },
        status_code=500,
    )


@app.get("/docs", include_in_schema=False)
def custom_docs():
    return get_swagger_ui_html(
        openapi_url=f"{root_path}/openapi.json",
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url=f"{root_path}/static/swagger-ui/swagger-ui-bundle.js",
        swagger_css_url=f"{root_path}/static/swagger-ui/swagger-ui.css",
        swagger_favicon_url=f"{root_path}/static/swagger-ui/favicon-32x32.png",
    )


@app.get(
    f"{root_path}",
    include_in_schema=False,
    tags=["Redirect docs"],
)
def redirect_docs(request: Request):
    if "curl" in request.headers.get("User-Agent"):
        return {"msg": "ok"}
    else:
        return RedirectResponse("/docs")


@app.head("/", include_in_schema=False)
def test_status():
    return {}


@app.get("/", include_in_schema=False)
async def redirect(request: Request):
    if "curl" in request.headers.get("User-Agent"):
        return {"msg": "ok"}
    else:
        return RedirectResponse(f"{root_path}/docs")


if __name__ == "__main__":
    #  gunicorn app.main:app -w 3 --threads 6 -b "0.0.0.0:8000" -k "uvicorn.workers.UvicornWorker"
    # uvicorn app.main:app --reload --reload-dir app
    import uvicorn

    uvicorn.run("main:app", port=8000, reload=True, log_level="debug")
