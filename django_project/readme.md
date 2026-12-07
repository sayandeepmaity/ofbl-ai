# Local Backing Services

Start Qdrant and MongoDB using the root `docker-compose.yml` (uses portable named Docker volumes `qdrant_storage` and `mongo_data`):

```bash
docker compose up -d
```

Or run Qdrant standalone with a local volume:

```bash
docker run -d \
  --name qdrant_server \
  --restart unless-stopped \
  -p 6333:6333 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```
