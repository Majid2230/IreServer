FROM python:3.11-slim-trixie
RUN apt-get update && apt-get install --no-install-recommends -y mono-mcs libmono-system-web-extensions4.0-cil && rm -rf /var/lib/apt/lists/*
USER 10001
WORKDIR /tmp
