import os
from pathlib import Path
from contextlib import asynccontextmanager
import time
from fastapi.responses import FileResponse
from typing_extensions import Doc
import zipfile
from typing import Annotated, Optional, Union
import torch
import torch.distributed as dist
import aiofiles
import anyio
import anyio.to_thread
import orjson
from loguru import logger
from fastapi import (
    APIRouter,
    Depends,
    Query,
    Body,
    HTTPException,
    UploadFile,
    File,
    FastAPI,
)
from pydantic import BaseModel
from starlette.responses import JSONResponse

import app.deepseek_ocr.deepseek_ocr_vllm.config as v_config
from .deepseek_ocr_vllm.run_dpsk_ocr_pdf import workflow as pdf_ocr
from .deepseek_ocr_vllm.run_dpsk_ocr_image import workflow as image_ocr

from .deepseek_ocr_vllm.run_dpsk_ocr_eval_batch import workflow as batch_ocr
from common.utils.s3_utils import MinioUtils


if torch.version.cuda == "11.8":
    os.environ["TRITON_PTXAS_PATH"] = "/usr/local/cuda-11.8/bin/ptxas"
os.environ["VLLM_USE_V1"] = "0"
os.environ["CUDA_VISIBLE_DEVICES"] = "0"

ANCHOR = Path("/opt/deepseek_ocr/")
UPLOAD_SAVE_PATH = ANCHOR / "upload"

OUTPUT_PATH = ANCHOR / "output"
INPUT_PATH = ANCHOR / "input"

from vllm import AsyncLLMEngine
from vllm.engine.arg_utils import AsyncEngineArgs
from vllm.model_executor.models.registry import ModelRegistry
from .deepseek_ocr_vllm.deepseek_ocr import DeepseekOCRForCausalLM


def llm_generate():
    ModelRegistry.register_model("DeepseekOCRForCausalLM", DeepseekOCRForCausalLM)
    engine_args = AsyncEngineArgs(
        model=v_config.MODEL_PATH,
        hf_overrides={"architectures": ["DeepseekOCRForCausalLM"]},
        block_size=256,
        max_model_len=8192,
        enforce_eager=False,
        trust_remote_code=True,
        max_num_seqs=v_config.MAX_CONCURRENCY,
        tensor_parallel_size=1,
        gpu_memory_utilization=0.75,
        dtype="bfloat16",
        disable_mm_preprocessor_cache=True,
    )
    engine = AsyncLLMEngine.from_engine_args(engine_args)

    return engine


def zip_file(file_path: Path) -> Path:
    """
    file_path is directory
    """

    zip_file_name = file_path.name + ".zip"
    logger.info(f"Zip file name: {zip_file_name}")

    zip_file_path = file_path / zip_file_name
    logger.info(f"Zip file path: {zip_file_path}")

    with zipfile.ZipFile(zip_file_path, "w", zipfile.ZIP_DEFLATED) as zip:
        for item in file_path.rglob("*"):
            if item.name == zip_file_name:
                continue
            arc_name = item.relative_to(file_path)
            logger.debug(f"Archive file in zip pack path: {arc_name}")
            zip.write(item, arc_name)
    return zip_file_path


class ResultResponse(BaseModel):
    code: int = 200
    status: str = "success"
    download_url: Optional[str] = None


ALLOW_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "application/pdf",
    # "application/zip",
    # "application/x-zip-compressed",
}

ALLOW_SUFFIX = {
    ".jpeg",
    ".jpg",
    ".png",
    ".pdf",
    # ".zip",
}

UPLOAD_FILE_SIZE = 100 * 1024 * 1024

ZIP_TOTAL_SIZE = 500 * 1024 * 1024

ZIP_FILE_COUNT = 100


async def verify_file_type(file: Annotated[UploadFile, File()]):
    if file.content_type not in ALLOW_TYPES:
        raise HTTPException(
            status_code=400, detail=f"Not allow type of file: {file.content_type}"
        )

    if file.size > UPLOAD_FILE_SIZE:
        raise HTTPException(
            status_code=400, detail=f"File is too large, please control size < 100M"
        )

    file_name = Path(file.filename)
    suffix = file_name.suffix
    if suffix not in ALLOW_SUFFIX:
        raise HTTPException(
            status_code=400,
            detail=f"Not allow type of file: {file_name}. Only upload file which suffix include jpeg jpg png or pdf.",
        )

    queue_count = v_config.QUEUE_TASKS
    logger.info(f"Current queue number: {queue_count}")
    if queue_count > 70:
        raise HTTPException(
            status_code=429,
            detail="The queue of inference service is full. Please wait and try again.",
        )

    return file


def extract_zipfile(
    input_path: Annotated[Path, Doc("Zip file path.")],
    output_path: Annotated[Path, Doc("Unzip file save path.")],
):
    extract_path = output_path.resolve()
    total_size = 0
    with zipfile.ZipFile(input_path, "r") as z:
        file_list = z.infolist()

        if len(file_list) > ZIP_FILE_COUNT:
            raise ValueError("Zip file has too many files.")

        for item in file_list:
            target_path: Path = (extract_path / str(item)).resolve()
            if not str(target_path).startswith(str(extract_path)):
                raise ValueError("Path error. Please do not try to cross path.")

            total_size += item.file_size
            if total_size > ZIP_TOTAL_SIZE:
                raise ValueError(f"Unzip file total size exceed {ZIP_TOTAL_SIZE}")
        z.extractall(extract_path)


ENGINE = None


@asynccontextmanager
async def check_dir(api: FastAPI):

    global ENGINE
    ENGINE = llm_generate()

    if not UPLOAD_SAVE_PATH.exists():
        UPLOAD_SAVE_PATH.mkdir(parents=True, exist_ok=True)

    if not OUTPUT_PATH.exists():
        OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

    if not INPUT_PATH.exists():
        INPUT_PATH.mkdir(parents=True, exist_ok=True)

    yield

    logger.info("Shutdown the llm engine ...")
    ENGINE.shutdown()
    if dist.is_initialized():
        dist.destroy_process_group()


api = APIRouter(lifespan=check_dir)


@api.post(
    path="/upload_file",
    summary="Upload a file to ocr",
    response_model=None,
)
async def upload_file(
    is_local: Annotated[
        Optional[bool],
        Body(embed=True, description="Whether upload remote storage."),
    ] = False,
    file: UploadFile = Depends(verify_file_type),
):
    logger.info(f""" filename: {file.filename} size: {file.size / 1024} """)

    file_name_with_suffix = Path(file.filename)
    file_name_no_suffix = file_name_with_suffix.stem

    timestamp = str(time.time() * 1000)

    save_path = UPLOAD_SAVE_PATH / timestamp / file_name_with_suffix
    if not save_path.parent.exists():
        save_path.parent.mkdir(parents=True, exist_ok=True)
    # assert save_path.exists(),"not exists"

    logger.info(f"Save path {save_path}")

    # model_path = ANCHOR / ".models/deepseek-ai/DeepSeek-OCR"

    output_path = OUTPUT_PATH / timestamp / file_name_no_suffix
    logger.info(f"Output path {output_path}")
    if not output_path.exists():
        output_path.mkdir(parents=True, exist_ok=True)

    input_path = save_path
    # v_config.set_parameters(model_path, input_path, output_path)

    async with aiofiles.open(save_path, "wb") as buffer:
        content = await file.read()
        await buffer.write(content)

    suffix = file_name_with_suffix.suffix
    try:
        if suffix == ".pdf":
            # await anyio.to_thread.run_sync(pdf_ocr, input_path, output_path)
            await pdf_ocr(input_path, output_path)
        elif suffix in (".jpeg", ".jpg", ".png"):
            await anyio.to_thread.run_sync(image_ocr, input_path, output_path)
        elif suffix == ".zip":
            await anyio.to_thread.run_sync(extract_zipfile, input_path, output_path)
            await anyio.to_thread.run_sync(batch_ocr, input_path, output_path)
        else:
            raise HTTPException(status_code=400, detail=f"Suffix verify failed ...")
    except Exception as err:
        raise err

    file_path = await anyio.to_thread.run_sync(zip_file, output_path)

    if is_local:
        return FileResponse(
            file_path,
            filename=f"{file_name_no_suffix}.zip",
            media_type="application/zip",
        )

    obj_path = f"deepseek-ocr/{timestamp}/{file_name_no_suffix}.zip"

    logger.info("Start to upload file to minio ...")
    logger.info(f"obj_path = {obj_path}")
    minio_utils = MinioUtils()
    try:
        await anyio.to_thread.run_sync(
            minio_utils.fput_local_s3_object, obj_path, file_path
        )
        logger.info(f"Upload file {file_path} successfully !")
        logger.info(f"Generating url ...")
        minio_url = await anyio.to_thread.run_sync(
            minio_utils.get_s3_http_url, obj_path
        )
        logger.info(f"Generate url successfully !!! URL: {minio_url}")
    except Exception as err:
        raise HTTPException(status_code=400, detail="Minio upload error.")

    return ResultResponse(download_url=minio_url)
