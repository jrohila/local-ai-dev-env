FROM codercom/code-server:latest

USER root

ENV DEBIAN_FRONTEND=noninteractive

# Core dev tools + Adoptium/NodeSource prerequisites
RUN apt-get update && apt-get install -y --no-install-recommends \
    apt-transport-https \
    build-essential \
    ca-certificates \
    curl \
    fd-find \
    git \
    gnupg \
    jq \
    openssh-client \
    python3 \
    python3-pip \
    python3-venv \
    ripgrep \
    sqlite3 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Install Eclipse Temurin 25 JDK + Maven
RUN mkdir -p /etc/apt/keyrings \
    && wget -qO - https://packages.adoptium.net/artifactory/api/gpg/key/public | gpg --dearmor -o /etc/apt/keyrings/adoptium.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/adoptium.gpg] https://packages.adoptium.net/artifactory/deb $(awk -F= '/^VERSION_CODENAME/{print $2}' /etc/os-release) main" > /etc/apt/sources.list.d/adoptium.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends temurin-25-jdk maven \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 22 LTS
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/temurin-25-jdk-amd64
ENV PATH="${JAVA_HOME}/bin:${PATH}"

COPY settings.json /etc/skel-ide/settings.json
COPY skills /etc/skel-ide/skills
COPY seed_cline.py /usr/local/bin/seed_cline.py
COPY entrypoint.sh /usr/local/bin/ide-entrypoint.sh
RUN sed -i 's/\r$//' /etc/skel-ide/settings.json /usr/local/bin/seed_cline.py /usr/local/bin/ide-entrypoint.sh \
    && find /etc/skel-ide/skills -type f -exec sed -i 's/\r$//' {} + \
    && chmod +x /usr/local/bin/seed_cline.py /usr/local/bin/ide-entrypoint.sh

USER coder
WORKDIR /home/coder/workspace

# Ensure Cline and Maven data directories exist with coder ownership for named volume initialization
RUN mkdir -p /home/coder/.cline/data /home/coder/.m2

# Pre-install Cline and Java extensions from Open VSX
RUN code-server --install-extension saoudrizwan.claude-dev \
    && code-server --install-extension redhat.java \
    && code-server --install-extension vscjava.vscode-java-debug

EXPOSE 18080

ENTRYPOINT ["/usr/local/bin/ide-entrypoint.sh"]
