# =========================================================================
# Dockerfile for Acumeet Bot Docker Test
# Uses your existing worker image as base (no Docker Hub pull needed)
# =========================================================================
FROM acumeetregistry.azurecr.io/acumeet-app:v206-worker

USER root

WORKDIR /app

# Install playwright and playwright-stealth (the new deps we need)
RUN pip install playwright playwright-stealth && \
    rm -rf ~/.cache/pip

# Copy our working bot code over the top
COPY app/ ./app/
COPY docker_start.sh .
RUN chmod +x /app/docker_start.sh

# Create directories
RUN mkdir -p /app/screenshots /app/ChromeBotProfile && \
    chown -R 1001:1001 /app/screenshots /app/ChromeBotProfile

USER appuser

EXPOSE 8000

CMD ["/app/docker_start.sh"]
