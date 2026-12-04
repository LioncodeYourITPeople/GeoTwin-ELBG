# VuLens (NEVULA) inference server. The published registry image is private,
# so this builds the public model repo. Torch stays on CPU.
# The pinned torch wheel is amd64-only, so the image is built for that arch.
FROM --platform=linux/amd64 python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/vulens

COPY requirements.txt /opt/vulens/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /opt/vulens/requirements.txt

# Upstream `make model_release` lifts main.py next to the nevula package.
COPY nevula /opt/vulens/nevula
RUN mv /opt/vulens/nevula/main.py /opt/vulens/main.py

ENV PORT=8080
EXPOSE 8080

CMD ["python", "main.py", "--model_name", "vulens"]
