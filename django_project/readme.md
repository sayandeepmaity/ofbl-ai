# OFBL AI — Local Backing Services

Start Qdrant and MongoDB using the root `docker-compose.yml` (`name: ofbl-ai`):

```bash
docker compose up -d
```

Or run Qdrant standalone with a local volume:

```bash
docker run -d \
  --name qdrant_server \
  --restart unless-stopped \
  -p 6333:6333 \
  -v suniba-ai_qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```
