from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from storages.backends.s3 import S3Storage


class Command(BaseCommand):

    help = "Copy existing media files to cloud storage."

    def handle(self, *args, **options):

        source = Path(settings.MEDIA_ROOT)

        if not source.is_dir():

            raise CommandError(
                "Media directory does not exist."
            )

        storage_options = dict(
            settings.S3_STORAGE_OPTIONS
        )

        required_options = [
            "bucket_name",
            "access_key",
            "secret_key",
            "endpoint_url",
        ]

        for key in required_options:

            if not storage_options.get(key):

                raise CommandError(
                    f"Missing storage configuration: {key}"
                )

        storage_options["file_overwrite"] = True

        cloud = S3Storage(**storage_options)

        uploaded = 0

        skipped = 0

        for path in source.rglob("*"):

            if not path.is_file() or path.is_symlink():
                continue

            name = path.relative_to(
                source
            ).as_posix()

            expected_size = path.stat().st_size

            if cloud.exists(name):

                if cloud.size(name) != expected_size:

                    raise CommandError(
                        f"Existing file conflict: {name}"
                    )

                self.stdout.write(
                    f"Skipped: {name}"
                )

                skipped += 1

                continue

            with path.open("rb") as opened:

                saved_name = cloud.save(
                    name,
                    File(opened)
                )

            if saved_name != name:

                raise CommandError(
                    f"Unexpected storage path: {saved_name}"
                )

            if cloud.size(name) != expected_size:

                raise CommandError(
                    f"File size mismatch: {name}"
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Uploaded: {name}"
                )
            )

            uploaded += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Completed. Uploaded: {uploaded}, "
                f"Skipped: {skipped}"
            )
        )