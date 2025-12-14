FROM kr1s133/cuda:118-runtime-vllm0.8.5

ARG SERVER_NAME="deepseek_ocr"
ARG TITLE="DeepSeekOCR API Server"
ARG DESCRIPTION="Upload file to get documents and images."
ARG TAGS="DeepSeekOCR API Server routers"


RUN test "${SERVER_NAME}" || { echo "Parameter SERVER error --> ${SERVER_NAME}"; exit 1; }

ENV SERVER_NAME=${SERVER_NAME}
ENV TITLE=${TITLE}
ENV DESCRIPTION=${DESCRIPTION}
ENV TAGS=${TAGS}

# ENV TZ=Asia/Shanghai
# COPY pip.conf /root/.pip/pip.conf
COPY pyproject.toml /opt/${SERVER_NAME}/pyproject.toml
COPY .python-version /opt/${SERVER_NAME}/.python-version
COPY src/common /opt/${SERVER_NAME}/src/common
COPY src/static /opt/${SERVER_NAME}/src/static
COPY src/main.py /opt/${SERVER_NAME}/src/main.py

RUN huggingface-cli download deepseek-ai/DeepSeek-OCR \
  --local-dir /opt/${SERVER_NAME}/.models/DeepSeek-OCR \
  --local-dir-use-symlinks False

RUN cd /opt/${SERVER_NAME}/ && uv pip install --no-cache-dir --system -r pyproject.toml && \
    uv pip install --no-cache-dir --system transformers==4.46.3 \
    tokenizers==0.20.3 \
    PyMuPDF \
    img2pdf \
    einops \
    easydict \
    addict \
    Pillow \
    numpy

COPY src/app/${SERVER_NAME} /opt/${SERVER_NAME}/src/app/${SERVER_NAME}

WORKDIR /opt/${SERVER_NAME}/src
EXPOSE 8000

ENTRYPOINT ["gunicorn","main:app"]
CMD ["-w", "1", "--threads","4", "-b", "0.0.0.0:8000", "-k", "uvicorn.workers.UvicornWorker"]