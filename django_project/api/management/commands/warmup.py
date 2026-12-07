import time

import redis
from django.conf import settings
from django.core.management.base import BaseCommand

redis_client = redis.from_url(settings.REDIS_APP_URL, decode_responses=True)


class Command(BaseCommand):
    help = "Run warmup flow to avoid cold-start latency"

    def handle(self, *args, **options):
        try:
            # Try to acquire lock using SETNX with 30 second TTL
            if not redis_client.set("warmup_lock", "1", nx=True, ex=30):
                self.stdout.write(
                    self.style.WARNING("Warmup already running, skipping")
                )
                return

            try:
                from api.views import chat

                self.stdout.write("Starting full warmup flow...")
                warmup_user = "WARMUP_USER_000"
                warmup_messages = [
                    "restart",
                    "2",  # language selection
                    "2",  # menu selection
                    "tell me about subhadra scheme",  # triggers RAG query
                ]

                for msg in warmup_messages:
                    self.stdout.write(f"Warmup message: {msg}")
                    chat(warmup_user, "Warmup", msg)

                self.stdout.write(self.style.SUCCESS("Full warmup flow complete"))
                # Record successful warmup time
                redis_client.set("warmup_last_run", str(time.time()))
            finally:
                redis_client.delete("warmup_lock")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Warmup failed: {e}"))
            raise
