import json
import time

from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError

from django.conf import settings


class Command(BaseCommand):
    help = "Create the MinIO/S3 bucket and allow public reads of uploaded images."

    def handle(self, *args, **options):
        if "storages" not in settings.STORAGES["default"]["BACKEND"]:
            return

        from botocore.exceptions import BotoCoreError, ClientError

        client = default_storage.connection.meta.client
        bucket = default_storage.bucket_name
        policy = {
            "Version": "2012-10-17",
            "Statement": [{
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{bucket}/*"],
            }],
        }
        for attempt in range(30):
            try:
                existing = [b["Name"] for b in client.list_buckets()["Buckets"]]
                if bucket not in existing:
                    client.create_bucket(Bucket=bucket)
                client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
                self.stdout.write("Storage ready.")
                return
            except (BotoCoreError, ClientError) as exc:
                self.stdout.write(f"Waiting for storage ({attempt + 1}/30): {exc}")
                time.sleep(2)
        raise CommandError("Could not reach MinIO/S3.")
