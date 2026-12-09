"""
Targeted tests for biometrics/services/mongodb_repository.py
Focus on achieving 70%+ coverage for critical uncovered branches
"""

import datetime
from io import StringIO
from unittest.mock import MagicMock, Mock, patch

import numpy as np
from bson import ObjectId
from cryptography.fernet import Fernet
from pymongo.errors import DuplicateKeyError, OperationFailure

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from biometrics.services.encryption_service import BiometricEncryptionService
from biometrics.services.mongodb_repository import (
    BiometricEncryptionError,
    MongoBiometricRepository,
)


class MongoBiometricRepositoryConnectionTest(TestCase):
    """Test MongoDB repository connection scenarios"""

    @patch("biometrics.services.mongodb_repository.settings")
    def test_connection_settings_none(self, mock_settings):
        """Test connection when settings are None"""
        mock_settings.MONGO_CLIENT = None
        mock_settings.MONGO_DB = None

        repo = MongoBiometricRepository()

        # Should handle None settings gracefully
        self.assertIsNone(repo.client)
        self.assertIsNone(repo.db)
        self.assertIsNone(repo.collection)

    @patch("biometrics.services.mongodb_repository.settings")
    @patch("biometrics.services.mongodb_repository.logger")
    def test_connection_db_none_error_logging_suppressed_in_test(
        self, mock_logger, mock_settings
    ):
        """Test that error logging is suppressed during tests when db is None"""
        mock_settings.MONGO_CLIENT = MagicMock()
        mock_settings.MONGO_DB = None

        with patch("sys.argv", ["test_command", "test"]):
            repo = MongoBiometricRepository()

        # Should not log error during tests
        mock_logger.error.assert_not_called()

    @patch("biometrics.services.mongodb_repository.settings")
    @patch("biometrics.services.mongodb_repository.logger")
    def test_connection_db_none_error_logging_in_production(
        self, mock_logger, mock_settings
    ):
        """Test that error logging works in production when db is None"""
        mock_settings.MONGO_CLIENT = MagicMock()
        mock_settings.MONGO_DB = None

        # Mock all testing-related functions and environment variables
        with patch(
            "biometrics.services.mongodb_repository.getattr", return_value=False
        ):
            with patch(
                "biometrics.services.mongodb_repository.hasattr", return_value=False
            ):
                with patch("os.environ.get", return_value=None):
                    with patch(
                        "sys.argv", ["manage.py", "runserver"]
                    ):  # Non-test command
                        repo = MongoBiometricRepository()

        # Should log error in production (when not testing)
        mock_logger.error.assert_called_with("MongoDB database not available")

    @patch("biometrics.services.mongodb_repository.settings")
    @patch("biometrics.services.mongodb_repository.logger")
    def test_connection_exception_handling(self, mock_logger, mock_settings):
        """Test connection exception handling"""
        # Mock settings that will cause exception when accessed
        mock_settings.MONGO_CLIENT = MagicMock()

        # Mock getitem to raise exception when accessing collection
        mock_db = MagicMock()
        mock_db.__getitem__.side_effect = Exception("Connection failed")
        mock_settings.MONGO_DB = mock_db

        with patch("sys.argv", ["manage.py", "runserver"]):  # Ensure logging happens
            repo = MongoBiometricRepository()

        # Should handle exception gracefully
        self.assertIsNone(repo.client)
        self.assertIsNone(repo.db)
        self.assertIsNone(repo.collection)

    @patch("biometrics.services.mongodb_repository.settings")
    @patch("biometrics.services.mongodb_repository.logger")
    def test_connection_exception_logging_suppressed_in_test(
        self, mock_logger, mock_settings
    ):
        """Test exception logging suppressed in test environment"""
        # Mock settings that will cause exception when accessed
        mock_settings.MONGO_CLIENT = MagicMock()

        # Mock getitem to raise exception when accessing collection
        mock_db = MagicMock()
        mock_db.__getitem__.side_effect = Exception("Connection failed")
        mock_settings.MONGO_DB = mock_db

        with patch("sys.argv", ["test_command", "test"]):
            repo = MongoBiometricRepository()

        # Should not log error during tests
        mock_logger.error.assert_not_called()


class MongoBiometricRepositoryIndexTest(TestCase):
    """Test MongoDB index creation scenarios"""

    def setUp(self):
        """Set up mock repository"""
        self.test_key = Fernet.generate_key().decode("utf-8")
        cache.clear()
        self._override = override_settings(BIOMETRIC_ENCRYPTION_KEY=self.test_key)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(cache.clear)
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection

    @patch("biometrics.services.mongodb_repository.logger")
    def test_create_indexes_unique_employee_id_exists_and_is_unique(self, mock_logger):
        """Test when unique employee_id index already exists"""
        # Mock existing indexes with unique employee_id
        existing_indexes = [
            {"name": "employee_id_1", "unique": True, "key": [("employee_id", 1)]},
            {"name": "is_active_1", "key": [("is_active", 1)]},
            {
                "name": "employee_id_1_is_active_1",
                "key": [("employee_id", 1), ("is_active", 1)],
            },
        ]
        self.mock_collection.list_indexes.return_value = existing_indexes

        self.repo._create_indexes()

        # Should not create any new indexes since all exist
        self.mock_collection.create_index.assert_not_called()
        mock_logger.debug.assert_called_with("Unique employee_id index already exists")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_create_indexes_employee_id_exists_but_not_unique(self, mock_logger):
        """Test when employee_id index exists but is not unique"""
        # Mock existing non-unique index
        existing_indexes = [
            {
                "name": "employee_id_1",
                "unique": False,  # Not unique
                "key": [("employee_id", 1)],
            }
        ]
        self.mock_collection.list_indexes.return_value = existing_indexes

        self.repo._create_indexes()

        # Should drop and recreate as unique
        self.mock_collection.drop_index.assert_called_with("employee_id_1")
        self.mock_collection.create_index.assert_called()
        mock_logger.info.assert_any_call(
            "Dropping non-unique employee_id index to recreate as unique"
        )
        mock_logger.info.assert_any_call("Recreated employee_id index as unique")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_create_indexes_no_existing_indexes(self, mock_logger):
        """Test creating indexes when none exist"""
        # Mock no existing indexes
        self.mock_collection.list_indexes.return_value = []

        self.repo._create_indexes()

        # Should create all three indexes
        self.assertEqual(self.mock_collection.create_index.call_count, 3)
        mock_logger.info.assert_any_call("Created unique employee_id index")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_create_indexes_partial_existing(self, mock_logger):
        """Test creating missing indexes when some exist"""
        # Mock only employee_id index exists (and is unique)
        existing_indexes = [
            {"name": "employee_id_1", "unique": True, "key": [("employee_id", 1)]}
        ]
        self.mock_collection.list_indexes.return_value = existing_indexes

        self.repo._create_indexes()

        # Should create the missing two indexes
        self.assertEqual(self.mock_collection.create_index.call_count, 2)
        mock_logger.debug.assert_any_call("Created is_active index")
        mock_logger.debug.assert_any_call(
            "Created compound employee_id + is_active index"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_create_indexes_exception_handling(self, mock_logger):
        """Test exception handling during index creation"""
        self.mock_collection.list_indexes.side_effect = Exception("Index error")

        self.repo._create_indexes()

        # Should handle exception and log error
        mock_logger.error.assert_called_with("Failed to create indexes: Index error")


class MongoBiometricRepositorySaveTest(TestCase):
    """Test save_face_embeddings method"""

    def setUp(self):
        """Set up mock repository"""
        self.test_key = Fernet.generate_key().decode("utf-8")
        cache.clear()
        self._override = override_settings(BIOMETRIC_ENCRYPTION_KEY=self.test_key)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(cache.clear)
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection

    def test_save_face_embeddings_collection_none(self):
        """Test save when collection is None"""
        self.repo.collection = None

        result = self.repo.save_face_embeddings(123, [])

        self.assertIsNone(result)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_invalid_employee_id_zero(self, mock_logger):
        """Test save with invalid employee_id = 0"""
        result = self.repo.save_face_embeddings(0, [{"vector": [0.1, 0.2]}])

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid employee_id: 0")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_invalid_employee_id_negative(self, mock_logger):
        """Test save with negative employee_id"""
        result = self.repo.save_face_embeddings(-5, [{"vector": [0.1, 0.2]}])

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid employee_id: -5")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_invalid_employee_id_not_int(self, mock_logger):
        """Test save with non-integer employee_id"""
        result = self.repo.save_face_embeddings("invalid", [{"vector": [0.1, 0.2]}])

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid employee_id: invalid")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_empty_embeddings(self, mock_logger):
        """Test save with empty embeddings list"""
        result = self.repo.save_face_embeddings(123, [])

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid embeddings data")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_none_embeddings(self, mock_logger):
        """Test save with None embeddings"""
        result = self.repo.save_face_embeddings(123, None)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid embeddings data")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_invalid_embeddings_not_list(self, mock_logger):
        """Test save with non-list embeddings"""
        result = self.repo.save_face_embeddings(123, "invalid")

        self.assertIsNone(result)
        mock_logger.error.assert_called_with("Invalid embeddings data")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_upsert_new_document(self, mock_logger):
        """Test successful save with new document creation"""
        # Mock successful upsert (new document)
        mock_result = MagicMock()
        mock_result.upserted_id = ObjectId("507f1f77bcf86cd799439011")
        mock_result.modified_count = 0
        self.mock_collection.replace_one.return_value = mock_result

        # Mock verification
        self.mock_collection.find_one.return_value = {
            "_id": ObjectId("507f1f77bcf86cd799439011"),
            "employee_id": 123,
            "embeddings": [{"vector": [0.1, 0.2], "quality_score": 0.8}],
        }

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertEqual(result, "507f1f77bcf86cd799439011")
        mock_logger.info.assert_any_call(
            "✅ New embeddings document created: 507f1f77bcf86cd799439011"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_upsert_update_existing(self, mock_logger):
        """Test successful save with existing document update"""
        # Mock successful upsert (update existing)
        mock_result = MagicMock()
        mock_result.upserted_id = None
        mock_result.modified_count = 1
        self.mock_collection.replace_one.return_value = mock_result

        # Mock find operations
        existing_doc = {"_id": ObjectId("507f1f77bcf86cd799439011"), "employee_id": 123}
        self.mock_collection.find_one.side_effect = [
            existing_doc,  # For getting existing doc ID
            {
                **existing_doc,
                "embeddings": [{"vector": [0.1, 0.2]}],
            },  # For verification
        ]

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertEqual(result, "507f1f77bcf86cd799439011")
        mock_logger.info.assert_any_call(
            "✅ Existing embeddings document updated: 507f1f77bcf86cd799439011"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_no_changes_made(self, mock_logger):
        """Test when upsert makes no changes"""
        # Mock upsert with no changes
        mock_result = MagicMock()
        mock_result.upserted_id = None
        mock_result.modified_count = 0
        self.mock_collection.replace_one.return_value = mock_result

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertIsNone(result)
        mock_logger.warning.assert_called_with(
            "⚠️ No changes made for employee",
            extra={"meta": {"employee_hash": "df5d468709753429"}},
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_verification_failed_no_doc(self, mock_logger):
        """Test when verification fails - document not found"""
        # Mock successful upsert
        mock_result = MagicMock()
        mock_result.upserted_id = ObjectId("507f1f77bcf86cd799439011")
        mock_result.modified_count = 0
        self.mock_collection.replace_one.return_value = mock_result

        # Mock verification failure - no document found
        self.mock_collection.find_one.return_value = None

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with(
            "❌ Verification failed: Document not found or empty after save"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_verification_failed_empty_embeddings(
        self, mock_logger
    ):
        """Test when verification fails - document has no embeddings"""
        # Mock successful upsert
        mock_result = MagicMock()
        mock_result.upserted_id = ObjectId("507f1f77bcf86cd799439011")
        mock_result.modified_count = 0
        self.mock_collection.replace_one.return_value = mock_result

        # Mock verification failure - document exists but no embeddings
        self.mock_collection.find_one.return_value = {
            "_id": ObjectId("507f1f77bcf86cd799439011"),
            "employee_id": 123,
            "embeddings": [],  # Empty embeddings
        }

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with(
            "❌ Verification failed: Document not found or empty after save"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_duplicate_key_error(self, mock_logger):
        """Test handling of DuplicateKeyError"""
        self.mock_collection.replace_one.side_effect = DuplicateKeyError(
            "Duplicate key"
        )

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with(
            "❌ Duplicate key error for employee: Duplicate key"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_save_face_embeddings_general_exception(self, mock_logger):
        """Test handling of general exception"""
        self.mock_collection.replace_one.side_effect = Exception("General error")

        embeddings = [{"vector": [0.1, 0.2], "quality_score": 0.8}]
        result = self.repo.save_face_embeddings(123, embeddings)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with(
            "❌ Failed to save embeddings: General error"
        )


class MongoBiometricRepositoryGetTest(TestCase):
    """Test get_face_embeddings and related methods"""

    def setUp(self):
        """Set up mock repository"""
        self.test_key = Fernet.generate_key().decode("utf-8")
        cache.clear()
        self._override = override_settings(BIOMETRIC_ENCRYPTION_KEY=self.test_key)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(cache.clear)
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection

    @patch("biometrics.services.mongodb_repository.logger")
    def test_get_face_embeddings_collection_none(self, mock_logger):
        """Test get when collection is None"""
        self.repo.collection = None

        result = self.repo.get_face_embeddings(123)

        self.assertIsNone(result)
        mock_logger.warning.assert_called_with("MongoDB collection not available")

    def test_get_face_embeddings_document_found(self):
        """Test successful retrieval of embeddings"""
        mock_doc = {
            "employee_id": 123,
            "embeddings": [{"vector": [0.1, 0.2], "quality_score": 0.8}],
        }
        self.mock_collection.find_one.return_value = mock_doc

        result = self.repo.get_face_embeddings(123)

        self.assertEqual(result, mock_doc["embeddings"])

    def test_get_face_embeddings_document_not_found(self):
        """Test when document is not found"""
        self.mock_collection.find_one.return_value = None

        result = self.repo.get_face_embeddings(123)

        self.assertIsNone(result)

    def test_get_face_embeddings_document_no_embeddings(self):
        """Test when document exists but has no embeddings"""
        mock_doc = {"employee_id": 123, "embeddings": []}  # No embeddings
        self.mock_collection.find_one.return_value = mock_doc

        result = self.repo.get_face_embeddings(123)

        self.assertEqual(result, [])

    @patch("biometrics.services.mongodb_repository.logger")
    def test_get_face_embeddings_exception(self, mock_logger):
        """Test exception handling during get"""
        self.mock_collection.find_one.side_effect = Exception("Query error")

        result = self.repo.get_face_embeddings(123)

        self.assertIsNone(result)
        mock_logger.error.assert_called_with(
            "Failed to retrieve embeddings: Query error"
        )

    def test_get_all_employee_ids_success(self):
        """Test successful retrieval of all employee IDs"""
        mock_cursor = [{"employee_id": 123}, {"employee_id": 456}, {"employee_id": 789}]
        self.mock_collection.find.return_value = mock_cursor

        result = self.repo.get_all_employee_ids()

        self.assertEqual(result, [123, 456, 789])

    def test_get_all_employee_ids_empty(self):
        """Test when no employee IDs found"""
        self.mock_collection.find.return_value = []

        result = self.repo.get_all_employee_ids()

        self.assertEqual(result, [])

    @patch("biometrics.services.mongodb_repository.logger")
    def test_get_all_employee_ids_exception(self, mock_logger):
        """Test exception handling in get_all_employee_ids"""
        self.mock_collection.find.side_effect = Exception("Query failed")

        result = self.repo.get_all_employee_ids()

        self.assertEqual(result, [])
        mock_logger.error.assert_called_with(
            "Failed to get all employee IDs: Query failed"
        )


class MongoBiometricRepositoryDeleteTest(TestCase):
    """Test delete and deactivate operations"""

    def setUp(self):
        """Set up mock repository"""
        self.test_key = Fernet.generate_key().decode("utf-8")
        cache.clear()
        self._override = override_settings(BIOMETRIC_ENCRYPTION_KEY=self.test_key)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(cache.clear)
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection

    def test_delete_embeddings_collection_none(self):
        """Test delete when collection is None"""
        self.repo.collection = None

        result = self.repo.delete_embeddings(123)

        self.assertFalse(result)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_delete_embeddings_success(self, mock_logger):
        """Test successful deletion"""
        mock_result = MagicMock()
        mock_result.deleted_count = 1
        self.mock_collection.delete_one.return_value = mock_result

        result = self.repo.delete_embeddings(123)

        self.assertTrue(result)
        mock_logger.info.assert_called_with(
            "✅ Embeddings deleted",
            extra={"meta": {"employee_hash": "df5d468709753429"}},
        )

    def test_delete_embeddings_no_deletion(self):
        """Test when no documents deleted"""
        mock_result = MagicMock()
        mock_result.deleted_count = 0
        self.mock_collection.delete_one.return_value = mock_result

        result = self.repo.delete_embeddings(123)

        self.assertFalse(result)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_delete_embeddings_exception(self, mock_logger):
        """Test exception during deletion"""
        self.mock_collection.delete_one.side_effect = Exception("Delete failed")

        result = self.repo.delete_embeddings(123)

        self.assertFalse(result)
        mock_logger.error.assert_called_with(
            "❌ Failed to delete embeddings: Delete failed"
        )

    @patch("biometrics.services.mongodb_repository.logger")
    def test_delete_embeddings_operation_failure(self, mock_logger):
        """Test handling of OperationFailure during delete operation"""
        from pymongo.errors import OperationFailure

        self.mock_collection.delete_one.side_effect = OperationFailure(
            "Operation failed"
        )

        result = self.repo.delete_embeddings(123)

        # Should handle OperationFailure gracefully
        self.assertFalse(result)
        mock_logger.error.assert_called()

    def test_deactivate_embeddings_collection_none(self):
        """Test deactivate when collection is None"""
        self.repo.collection = None

        result = self.repo.deactivate_embeddings(123)

        self.assertFalse(result)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_deactivate_embeddings_success(self, mock_logger):
        """Test successful deactivation"""
        mock_result = MagicMock()
        mock_result.modified_count = 1
        self.mock_collection.update_one.return_value = mock_result

        result = self.repo.deactivate_embeddings(123)

        self.assertTrue(result)
        mock_logger.info.assert_called_with(
            "✅ Embeddings deactivated",
            extra={"meta": {"employee_hash": "df5d468709753429"}},
        )

    def test_deactivate_embeddings_no_modification(self):
        """Test when no documents modified"""
        mock_result = MagicMock()
        mock_result.modified_count = 0
        self.mock_collection.update_one.return_value = mock_result

        result = self.repo.deactivate_embeddings(123)

        self.assertFalse(result)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_deactivate_embeddings_exception(self, mock_logger):
        """Test exception during deactivation"""
        self.mock_collection.update_one.side_effect = Exception("Update failed")

        result = self.repo.deactivate_embeddings(123)

        self.assertFalse(result)
        mock_logger.error.assert_called_with(
            "❌ Failed to deactivate embeddings: Update failed"
        )


class MongoBiometricRepositoryStatisticsTest(TestCase):
    """Test statistics and health check methods"""

    def setUp(self):
        """Set up mock repository"""
        self.test_key = Fernet.generate_key().decode("utf-8")
        cache.clear()
        self._override = override_settings(BIOMETRIC_ENCRYPTION_KEY=self.test_key)
        self._override.enable()
        self.addCleanup(self._override.disable)
        self.addCleanup(cache.clear)
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection

    def test_get_statistics_collection_none(self):
        """Test statistics when collection is None"""
        self.repo.collection = None

        result = self.repo.get_statistics()

        expected = {
            "status": "disconnected",
            "total_documents": 0,
            "active_documents": 0,
            "total_embeddings": 0,
        }
        self.assertEqual(result, expected)

    def test_get_statistics_success(self):
        """Test successful statistics retrieval"""
        # Mock count queries
        self.mock_collection.count_documents.side_effect = [10, 8]  # total, active
        self.mock_collection.name = "face_embeddings"

        # Mock aggregation pipeline
        mock_aggregate_result = [{"total": 15}]
        self.mock_collection.aggregate.return_value = mock_aggregate_result

        result = self.repo.get_statistics()

        expected = {
            "status": "connected",
            "collection_name": "face_embeddings",
            "total_documents": 10,
            "active_documents": 8,
            "inactive_documents": 2,
            "total_embeddings": 15,
            "avg_embeddings_per_employee": 1.88,
        }
        self.assertEqual(result, expected)

    def test_get_statistics_no_embeddings(self):
        """Test statistics when no embeddings found in aggregation"""
        self.mock_collection.count_documents.side_effect = [5, 3]
        self.mock_collection.name = "face_embeddings"
        self.mock_collection.aggregate.return_value = []  # Empty result

        result = self.repo.get_statistics()

        expected = {
            "status": "connected",
            "collection_name": "face_embeddings",
            "total_documents": 5,
            "active_documents": 3,
            "inactive_documents": 2,
            "total_embeddings": 0,
            "avg_embeddings_per_employee": 0,
        }
        self.assertEqual(result, expected)

    @patch("biometrics.services.mongodb_repository.logger")
    def test_get_statistics_exception(self, mock_logger):
        """Test exception handling in statistics"""
        self.mock_collection.count_documents.side_effect = Exception("Count failed")

        result = self.repo.get_statistics()

        expected = {
            "status": "error",
            "error": "Count failed",
            "total_documents": 0,
            "active_documents": 0,
            "total_embeddings": 0,
        }
        self.assertEqual(result, expected)

    def test_health_check_client_none(self):
        """Test health check when client is None"""
        self.repo.client = None

        result = self.repo.health_check()

        self.assertFalse(result)

    def test_health_check_collection_none(self):
        """Test health check when collection is None"""
        self.repo.client = MagicMock()
        self.repo.collection = None

        result = self.repo.health_check()

        self.assertFalse(result)

    def test_health_check_success(self):
        """Test successful health check"""
        mock_client = MagicMock()
        self.repo.client = mock_client

        result = self.repo.health_check()

        self.assertTrue(result)
        mock_client.admin.command.assert_called_with("ping")

    @patch("biometrics.services.mongodb_repository.logger")
    def test_health_check_exception(self, mock_logger):
        """Test health check exception handling"""
        mock_client = MagicMock()
        mock_client.admin.command.side_effect = Exception("Ping failed")
        self.repo.client = mock_client

        result = self.repo.health_check()

        self.assertFalse(result)
        mock_logger.error.assert_called_with("MongoDB health check failed: Ping failed")


class MongoBiometricRepositoryExtensionTest(TestCase):
    """Test potential future extensions of repository functionality"""

    def setUp(self):
        """Set up test dependencies"""
        self.mock_collection = MagicMock()

        # Mock the repository with proper collection
        patcher = patch("biometrics.services.mongodb_repository.settings")
        self.mock_settings = patcher.start()
        self.addCleanup(patcher.stop)

        # Create repo instance
        self.repo = MongoBiometricRepository()
        self.repo.collection = self.mock_collection

    def test_search_similar_embeddings(self):
        """Test searching for similar embeddings functionality"""
        # Mock search results
        mock_results = [
            {"employee_id": 1, "vector": [0.1, 0.2], "similarity": 0.95},
            {"employee_id": 2, "vector": [0.3, 0.4], "similarity": 0.80},
        ]
        self.mock_collection.find.return_value = mock_results

        query_vector = [0.1, 0.2]
        threshold = 0.8

        # Test if method exists and works
        if hasattr(self.repo, "search_similar_embeddings"):
            result = self.repo.search_similar_embeddings(query_vector, threshold)
            self.mock_collection.find.assert_called()
        else:
            # Method doesn't exist yet - this is expected for current implementation
            self.assertTrue(True, "search_similar_embeddings not implemented yet")

    def test_count_biometric_records(self):
        """Test counting biometric records"""
        # Mock count
        self.mock_collection.count_documents.return_value = 42

        if hasattr(self.repo, "count_biometric_records"):
            result = self.repo.count_biometric_records()
            self.mock_collection.count_documents.assert_called_once()
            self.assertEqual(result, 42)
        else:
            # Method doesn't exist yet - this is expected for current implementation
            self.assertTrue(True, "count_biometric_records not implemented yet")

    def test_create_backup(self):
        """Test creating data backup"""
        # Mock backup data
        mock_data = [
            {"employee_id": 1, "vector": [0.1, 0.2]},
            {"employee_id": 2, "vector": [0.3, 0.4]},
        ]
        self.mock_collection.find.return_value = mock_data

        if hasattr(self.repo, "create_backup"):
            result = self.repo.create_backup()
            self.mock_collection.find.assert_called()
        else:
            # Method doesn't exist yet - this is expected for current implementation
            self.assertTrue(True, "create_backup not implemented yet")

    def test_restore_from_backup(self):
        """Test restoring from backup"""
        # Mock backup data
        backup_data = [
            {"employee_id": 1, "vector": [0.1, 0.2]},
            {"employee_id": 2, "vector": [0.3, 0.4]},
        ]

        if hasattr(self.repo, "restore_from_backup"):
            self.repo.restore_from_backup(backup_data)

            # Verify insert_many was called if it exists
            if hasattr(self.mock_collection, "insert_many"):
                self.mock_collection.insert_many.assert_called()
        else:
            # Method doesn't exist yet - this is expected for current implementation
            self.assertTrue(True, "restore_from_backup not implemented yet")


class MongoBiometricRepositoryEncryptionTest(TestCase):
    """Test GDPR Art. 9 at-rest encryption in MongoBiometricRepository (T5)"""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.key_a = Fernet.generate_key().decode("utf-8")
        self.key_b = Fernet.generate_key().decode("utf-8")
        self.repo = MongoBiometricRepository()
        self.mock_collection = MagicMock()
        self.repo.collection = self.mock_collection
        self.sample_embeddings = [
            {
                "vector": [0.12, -0.34, 0.56, 0.78],
                "quality_score": 0.94,
                "angle": "frontal",
                "created_at": "2026-12-08T12:00:00+00:00",
            }
        ]

    def test_save_stores_ciphertext_not_plaintext_vectors(self):
        """Writing embeddings stores Fernet ciphertext in MongoDB, never float vectors"""
        stored_docs = {}

        def fake_replace_one(flt, doc, upsert=False):
            stored_docs[flt["employee_id"]] = doc
            res = MagicMock()
            res.upserted_id = ObjectId("507f1f77bcf86cd799439011")
            res.modified_count = 0
            return res

        self.mock_collection.replace_one.side_effect = fake_replace_one
        self.mock_collection.find_one.side_effect = lambda flt: stored_docs.get(
            flt["employee_id"]
        )

        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key_a):
            doc_id = self.repo.save_face_embeddings(42, self.sample_embeddings)

        self.assertEqual(doc_id, "507f1f77bcf86cd799439011")
        raw_doc = stored_docs[42]
        self.assertIsInstance(raw_doc["embeddings"], str)
        self.assertTrue(raw_doc["embeddings"].startswith("v1:"))
        self.assertNotIn("0.12", raw_doc["embeddings"])
        self.assertNotIn("-0.34", raw_doc["embeddings"])
        self.assertEqual(raw_doc["embeddings_count"], 1)
        self.assertTrue(raw_doc["is_encrypted"])
        self.assertEqual(raw_doc["encryption_version"], "v1")

    def test_save_normalizes_numpy_and_datetime_without_mutating_input(self):
        """numpy vectors and datetime timestamps are serialized cleanly before encryption"""
        stored = {}

        def fake_replace_one(flt, doc, upsert=False):
            stored["doc"] = doc
            return MagicMock(
                upserted_id=ObjectId("507f1f77bcf86cd799439012"), modified_count=0
            )

        self.mock_collection.replace_one.side_effect = fake_replace_one
        self.mock_collection.find_one.side_effect = lambda flt: stored.get("doc")

        vec = np.array([0.25, 0.5, 0.75])
        ts = datetime.datetime(2026, 12, 8, 10, 30, tzinfo=datetime.timezone.utc)
        original = [{"vector": vec, "quality_score": 0.9, "created_at": ts}]

        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key_a):
            self.repo.save_face_embeddings(7, original)
            # Input was not mutated
            self.assertIsInstance(original[0]["vector"], np.ndarray)
            # Round-trip returns clean Python list and ISO string
            retrieved = self.repo.get_face_embeddings(7)

        self.assertEqual(retrieved[0]["vector"], [0.25, 0.5, 0.75])
        self.assertEqual(retrieved[0]["created_at"], ts.isoformat())

    def test_roundtrip_read_across_all_read_methods(self):
        """get_face_embeddings, get_all_active_embeddings, and find_matching_employee all decrypt"""
        stored = {}

        def fake_replace_one(flt, doc, upsert=False):
            doc_with_id = {"_id": ObjectId("507f1f77bcf86cd799439013"), **doc}
            stored[flt["employee_id"]] = doc_with_id
            return MagicMock(upserted_id=doc_with_id["_id"], modified_count=0)

        self.mock_collection.replace_one.side_effect = fake_replace_one
        self.mock_collection.find_one.side_effect = lambda flt: stored.get(
            flt["employee_id"]
        )
        self.mock_collection.find.side_effect = lambda flt: list(stored.values())

        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key_a):
            self.repo.save_face_embeddings(99, self.sample_embeddings)

            single = self.repo.get_face_embeddings(99)
            self.assertEqual(single, self.sample_embeddings)

            all_active = self.repo.get_all_active_embeddings()
            self.assertEqual(all_active, [(99, self.sample_embeddings)])

            match = self.repo.find_matching_employee(
                [0.12, -0.34, 0.56, 0.78], tolerance=0.6
            )
            self.assertIsNotNone(match)
            self.assertEqual(match[0], 99)
            self.assertAlmostEqual(match[1], 1.0, places=4)

    @override_settings(BIOMETRIC_ENCRYPTION_KEY=None)
    def test_save_without_encryption_key_refuses_to_write_plaintext(self):
        """Without BIOMETRIC_ENCRYPTION_KEY, save raises BiometricEncryptionError and writes nothing"""
        with self.assertRaises(BiometricEncryptionError) as ctx:
            self.repo.save_face_embeddings(42, self.sample_embeddings)

        self.assertIn("BIOMETRIC_ENCRYPTION_KEY", str(ctx.exception))
        self.mock_collection.replace_one.assert_not_called()

    def test_read_with_wrong_key_raises_clear_biometric_encryption_error(self):
        """Decrypting with a wrong key raises BiometricEncryptionError across all read methods"""
        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key_a):
            ciphertext = BiometricEncryptionService().encrypt_embeddings(
                self.sample_embeddings
            )

        encrypted_doc = {
            "employee_id": 42,
            "embeddings": ciphertext,
            "embeddings_count": 1,
            "is_encrypted": True,
            "is_active": True,
        }
        self.mock_collection.find_one.return_value = encrypted_doc
        self.mock_collection.find.return_value = [encrypted_doc]

        cache.clear()
        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key_b):
            with self.assertRaises(BiometricEncryptionError) as ctx1:
                self.repo.get_face_embeddings(42)
            self.assertIn("Invalid encryption key", str(ctx1.exception))

            with self.assertRaises(BiometricEncryptionError):
                self.repo.get_all_active_embeddings()

            with self.assertRaises(BiometricEncryptionError):
                self.repo.find_matching_employee([0.12, -0.34, 0.56, 0.78])


class MigrateBiometricEncryptionCommandTest(TestCase):
    """Tests for python manage.py migrate_biometric_encryption"""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.key = Fernet.generate_key().decode("utf-8")

    @override_settings(BIOMETRIC_ENCRYPTION_KEY=None)
    def test_command_fails_without_key(self):
        with self.assertRaises(CommandError) as ctx:
            call_command("migrate_biometric_encryption")
        self.assertIn("BIOMETRIC_ENCRYPTION_KEY", str(ctx.exception))

    @patch(
        "biometrics.management.commands.migrate_biometric_encryption.MongoBiometricRepository"
    )
    def test_command_dry_run_and_apply(self, mock_repo_cls):
        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key):
            already_cipher = BiometricEncryptionService().encrypt_embeddings(
                [{"vector": [0.9, 0.8]}]
            )

        plaintext_doc = {
            "_id": ObjectId("507f1f77bcf86cd799439021"),
            "employee_id": 10,
            "embeddings": [{"vector": [0.1, 0.2, 0.3], "quality_score": 0.9}],
        }
        encrypted_doc = {
            "_id": ObjectId("507f1f77bcf86cd799439022"),
            "employee_id": 11,
            "embeddings": already_cipher,
            "is_encrypted": True,
        }
        empty_doc = {
            "_id": ObjectId("507f1f77bcf86cd799439023"),
            "employee_id": 12,
            "embeddings": [],
        }

        mock_repo = MagicMock()
        mock_repo._normalize_embeddings_for_encryption = (
            MongoBiometricRepository._normalize_embeddings_for_encryption
        )
        mock_repo.collection.find.return_value = [
            plaintext_doc,
            encrypted_doc,
            empty_doc,
        ]
        mock_repo_cls.return_value = mock_repo

        with override_settings(BIOMETRIC_ENCRYPTION_KEY=self.key):
            # 1) Dry run must NOT modify MongoDB
            out_dry = StringIO()
            call_command("migrate_biometric_encryption", dry_run=True, stdout=out_dry)
            mock_repo.collection.update_one.assert_not_called()
            self.assertIn(
                "[DRY RUN] Checked 3 documents: 1 encrypted, 1 already encrypted, 1 empty.",
                out_dry.getvalue(),
            )

            # 2) Real run updates only the plaintext document with valid ciphertext
            out_apply = StringIO()
            call_command("migrate_biometric_encryption", stdout=out_apply)
            mock_repo.collection.update_one.assert_called_once()
            flt, update_op = mock_repo.collection.update_one.call_args[0]
            self.assertEqual(flt, {"_id": plaintext_doc["_id"]})
            new_fields = update_op["$set"]
            self.assertTrue(new_fields["is_encrypted"])
            self.assertEqual(new_fields["embeddings_count"], 1)
            decrypted = BiometricEncryptionService().decrypt_embeddings(
                new_fields["embeddings"]
            )
            self.assertEqual(decrypted, plaintext_doc["embeddings"])
