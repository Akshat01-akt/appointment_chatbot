# AI4Bharat IndicConformer (Hindi listening). It needs PyTorch and a pinned onnxruntime, and its
# loader runs code from the model repo, so it lives here, apart from the API and its secrets.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# CPU-only PyTorch keeps the image smaller; the model itself runs through onnxruntime.
RUN pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir "onnxruntime==1.20.1" onnx transformers huggingface_hub numpy \
    fastapi "uvicorn[standard]"

WORKDIR /app
COPY app.py .
# The model is downloaded on first use into this volume, pinned to one exact revision (see app.py).
ENV STT_MODELS_DIR=/models HF_HOME=/models/hf
EXPOSE 8101
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8101"]
