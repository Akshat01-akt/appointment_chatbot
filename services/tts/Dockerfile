# AI4Bharat Indic-TTS needs an old Python and PyTorch, so it runs here, apart from the API.
FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential git libsndfile1 ffmpeg enchant-2 \
    && rm -rf /var/lib/apt/lists/*

# PyPI wheels work on both Intel and ARM machines. On an Intel/GPU server pass
# --index-url https://download.pytorch.org/whl/cpu (smaller) or a CUDA index instead.
RUN pip install --no-cache-dir torch==2.0.1 torchaudio==2.0.2

# The Indic-TTS fork of Coqui TTS, pinned to the commit the checkpoints were released with.
ARG TTS_FORK_REF=42155940b5d0c4c78a554af04472925ddd326887
RUN git clone https://github.com/gokulkarthik/TTS /opt/TTS \
    && cd /opt/TTS && git checkout "$TTS_FORK_REF" \
    && pip install --no-cache-dir "numpy==1.21.6" "cython==0.29.28" \
    && pip install --no-cache-dir -e . \
    && pip install --no-cache-dir fastapi "uvicorn[standard]" \
    && pip install --no-cache-dir "soundfile==0.12.1" "numpy==1.23.5" "numba==0.56.4"
# The fork pins numpy 1.21, but PyTorch 2.0.1 needs 1.23 to hand audio back (numba moves with it);
# soundfile is held back because newer releases need an even newer numpy.

WORKDIR /app
COPY app.py .
# The checkpoint configs name their files as models/v1/<language>/..., relative to the working directory.
RUN mkdir -p /app/models && ln -s /models /app/models/v1
ENV TTS_MODELS_DIR=/models
EXPOSE 8100
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8100"]
