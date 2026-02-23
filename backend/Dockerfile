FROM docker-hub.${NEXUS_HOST}/ubuntu:22.04

RUN echo "deb ${UBUNTU_REPOSITORY_URL} jammy main restricted universe multiverse" > /etc/apt/sources.list && \
    echo "deb ${UBUNTU_REPOSITORY_URL} jammy-updates main restricted universe multiverse" >> /etc/apt/sources.list && \
    echo "deb ${UBUNTU_REPOSITORY_URL} jammy-security main restricted universe multiverse" >> /etc/apt/sources.list

RUN echo 'Acquire::GPGCheck "0";' > /etc/apt/apt.conf.d/01-no-gpg-check && \
    echo 'Acquire::https::Verify-Peer "false";' > /etc/apt/apt.conf.d/99-insecure-https

RUN apt-get clean && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    unixodbc-dev \
    gcc \
    g++ \
    make \
    libffi-dev \
    libssl-dev \
    build-essential \
    curl \
    ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
RUN curl -k -sSL -o packages-microsoft-prod.deb "https://${NEXUS_HOST}/repository/microsoft-ubuntu/config/ubuntu/22.04/packages-microsoft-prod.deb" && \
    dpkg -i packages-microsoft-prod.deb && \
    echo "deb [arch=amd64,arm64,armhf signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://${NEXUS_HOST}/repository/microsoft-ubuntu/ubuntu/22.04/prod jammy main" | tee /etc/apt/sources.list.d/microsoft-prod.list > /dev/null && \
    # Отключаем проверку GPG для этого репозитория
    echo 'Acquire::AllowInsecureRepositories "true";' > /etc/apt/apt.conf.d/90insecure && \
    echo 'Acquire::AllowDowngradeToInsecureRepositories "true";' > /etc/apt/apt.conf.d/90downgrade && \
    apt-get update && \
    # Добавляем --allow-unauthenticated для установки неподписанных пакетов
    ACCEPT_EULA=Y apt-get install -y --allow-unauthenticated msodbcsql17 && \
    rm -rf /tmp/*



ENV PATH="$PATH:/opt/mssql-tools/bin"

WORKDIR /app

COPY requirements.txt .

RUN pip install --trusted-host ${NEXUS_HOST} --index-url https://${NEXUS_HOST}/repository/pip/simple -r requirements.txt

COPY . .

EXPOSE 8000

RUN mkdir /prometheus

CMD ["sh", "-c", "gunicorn main:app --workers ${BACKEND_WORKERS} --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000"]