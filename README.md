# DeepSeekOCR API Server


## Deploy 

Environments:
- [vllm-0.8.5](https://github.com/vllm-project/vllm/releases/download/v0.8.5/vllm-0.8.5+cu118-cp38-abi3-manylinux1_x86_64.whl)
- python-3.12.12

```bash
docker build -t deepseek-ocr:118-runtime-vllm0.8.5 .

## Base
docker run -d --name deepseek-ocr-server -p 8000:8000 deepseek-ocr:118-runtime-vllm0.8.5


docker run -d --name deepseek-ocr-server -p 8000:8000 \
    -e BUCKET_NAME='BUCKET' \
    -e S3_HOST='HOST' \
    -e S3_PORT='YOUR_PORT' \
    -e S3_ACCESS_KEY='YOUR_ACCESS_KEY' \
    -e S3_SECRET_KEY='YOUR_SECRET_KEY' \
    deepseek-ocr:118-runtime-vllm0.8.5
```
