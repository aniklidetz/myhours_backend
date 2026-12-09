"""
Management command to encrypt existing unencrypted face embeddings in MongoDB.

Usage:
    python manage.py migrate_biometric_encryption --dry-run
    python manage.py migrate_biometric_encryption
"""

from django.core.management.base import BaseCommand, CommandError

from biometrics.services.encryption_service import BiometricEncryptionService
from biometrics.services.mongodb_repository import MongoBiometricRepository
from core.logging_utils import safe_id


class Command(BaseCommand):
    help = "Encrypt existing plaintext biometric embeddings in MongoDB (GDPR Art. 9)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Inspect documents without modifying MongoDB",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]

        try:
            encryption_service = BiometricEncryptionService()
        except ValueError as e:
            raise CommandError(str(e)) from e

        repo = MongoBiometricRepository()
        if repo.collection is None:
            raise CommandError("MongoDB collection is not available")

        total = 0
        already_encrypted = 0
        migrated = 0
        skipped_empty = 0

        for doc in repo.collection.find({}):
            total += 1
            doc_id = doc.get("_id")
            emp_id = doc.get("employee_id")
            raw = doc.get("embeddings")

            if isinstance(raw, str):
                already_encrypted += 1
                continue

            if not raw:
                skipped_empty += 1
                continue

            if not isinstance(raw, list):
                raise CommandError(
                    f"Unexpected embeddings type {type(raw).__name__} for employee {safe_id(emp_id)}"
                )

            normalized = repo._normalize_embeddings_for_encryption(raw)
            encrypted = encryption_service.encrypt_embeddings(normalized)
            # Round-trip verification before writing
            decrypted = encryption_service.decrypt_embeddings(encrypted)
            if len(decrypted) != len(normalized):
                raise CommandError(
                    f"Round-trip verification failed for employee {safe_id(emp_id)}"
                )

            if not dry_run:
                repo.collection.update_one(
                    {"_id": doc_id},
                    {
                        "$set": {
                            "embeddings": encrypted,
                            "embeddings_count": len(normalized),
                            "is_encrypted": True,
                            "encryption_version": encryption_service.ENCRYPTION_VERSION,
                        }
                    },
                )
            migrated += 1

        mode = "DRY RUN" if dry_run else "APPLIED"
        self.stdout.write(
            self.style.SUCCESS(
                f"[{mode}] Checked {total} documents: "
                f"{migrated} encrypted, {already_encrypted} already encrypted, "
                f"{skipped_empty} empty."
            )
        )
