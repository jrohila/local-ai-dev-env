FROM nvidia/cuda:12.8.1-runtime-ubuntu24.04

ENV DEBIAN_FRONTEND=noninteractive \
    HOME=/root \
    PATH="/root/.lmstudio/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    jq \
    libatomic1 \
    libgomp1 \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Install LM Studio headless daemon (llmster) and CLI (lms)
RUN curl -fsSL https://lmstudio.ai/install.sh | bash \
    && mkdir -p /root/.lmstudio/models \
    && lms --version

# Install Python requests & lmstudio SDK for structured model loading (--n-cpu-moe / numCpuExpertLayersRatio)
RUN pip3 install --no-cache-dir --break-system-packages requests lmstudio

COPY load_model.py /usr/local/bin/load_model.py
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/load_model.py /usr/local/bin/entrypoint.sh \
    && chmod +x /usr/local/bin/load_model.py /usr/local/bin/entrypoint.sh

EXPOSE 1234

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
