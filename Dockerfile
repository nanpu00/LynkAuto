FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LYNK_DATA_DIR=/data TZ=Asia/Shanghai
WORKDIR /app
RUN (apk info -e tzdata || apk add --no-cache tzdata) \
    && test -s /etc/ssl/certs/ca-certificates.crt \
    && mkdir /data && chown 1000:1000 /data
COPY app_main.py container_main.py ./
COPY lynkauto/__init__.py lynkauto/core.py lynkauto/schedule.py ./lynkauto/
COPY lynkauto/services/*.py ./lynkauto/services/
USER 1000:1000
VOLUME ["/data"]
ENTRYPOINT ["python", "/app/container_main.py"]
CMD ["serve"]
