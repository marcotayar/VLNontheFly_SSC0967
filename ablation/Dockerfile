FROM explora/m2-vlm:0.1.0
USER root
RUN pip install --no-cache-dir bitsandbytes==0.49.2
ENV HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 HF_HOME=/cache/huggingface
WORKDIR /workspace
ENTRYPOINT ["python", "/workspace/ablation/run.py"]
