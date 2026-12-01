
FROM node:22-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV CI=true

# Install build and VS Code runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    python3 \
    make \
    g++ \
    ca-certificates \
    curl \
    bash \
    xvfb \
    xauth \
    libgtk-3-0 \
    libnss3 \
    libasound2 \
    libgbm1 \
    libxss1 \
    libsecret-1-0 \
    libnotify4 \
    libx11-xcb1 \
    libxkbfile1 \
    libxkbcommon0 \
    libdrm2 \
    libxshmfence1 \
    libxtst6 \
    libatk-bridge2.0-0 \
    libatspi2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Enable alternative package managers
RUN corepack enable

# Install a pinned VS Code version
ARG VSCODE_VERSION=1.95.3

RUN mkdir -p /opt/vscode \
    && curl -fSL --retry 3 \
    "https://update.code.visualstudio.com/${VSCODE_VERSION}/linux-arm64/stable" \
    -o /tmp/vscode.tar.gz \
    && tar -xzf /tmp/vscode.tar.gz \
    --strip-components=1 \
    -C /opt/vscode \
    && rm /tmp/vscode.tar.gz

ENV VSCODE_EXECUTABLE=/opt/vscode/code


# Prepare workspace and X11 socket directory
RUN mkdir -p /workspace /tmp/.X11-unix \
    && chown node:node /workspace \
    && chown root:root /tmp/.X11-unix \
    && chmod 1777 /tmp/.X11-unix

WORKDIR /workspace

USER node

CMD ["bash"]
