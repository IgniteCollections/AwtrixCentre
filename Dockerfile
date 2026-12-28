FROM python:3.12-alpine
LABEL org.opencontainers.image.source="https://github.com/IgniteCollections/AwtrixCentre" \
      org.opencontainers.image.version="0.5.0" \
      org.opencontainers.image.description="Local AWTRIX 2 dashboard, Home Assistant and shared catalogs"
WORKDIR /app
COPY centre.py ./
COPY marketplace/ marketplace/
COPY web/ web/
VOLUME ["/data"]
EXPOSE 7082
CMD ["python","-IBu","/app/centre.py"]
