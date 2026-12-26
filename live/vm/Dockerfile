FROM ubuntu:24.04

ARG GOSS_VERSION=v0.4.9

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        openssh-server \
        postgresql-client \
        mysql-client \
        iproute2 \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL -o /usr/local/bin/goss \
        "https://github.com/goss-org/goss/releases/download/${GOSS_VERSION}/goss-linux-amd64" \
    && chmod 0755 /usr/local/bin/goss \
    && mkdir -p /var/run/sshd /home/guard/.ssh \
    && useradd --create-home --shell /bin/bash guard \
    && chown -R guard:guard /home/guard/.ssh \
    && chmod 700 /home/guard/.ssh

COPY entrypoint.sh /entrypoint.sh
RUN chmod 0755 /entrypoint.sh

EXPOSE 2222
ENTRYPOINT ["/entrypoint.sh"]
