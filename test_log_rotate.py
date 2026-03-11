#!/usr/bin/env python3
"""Unit tests for log_rotate.py"""

import gzip
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import log_rotate


class TestGetFileSize(unittest.TestCase):
    """Tests for get_file_size function."""

    def test_existing_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"test content")
            temp_path = f.name
        try:
            size = log_rotate.get_file_size(temp_path)
            self.assertEqual(size, 12)
        finally:
            os.unlink(temp_path)

    def test_nonexistent_file(self):
        size = log_rotate.get_file_size("/nonexistent/path/file.log")
        self.assertEqual(size, 0)

    def test_empty_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            temp_path = f.name
        try:
            size = log_rotate.get_file_size(temp_path)
            self.assertEqual(size, 0)
        finally:
            os.unlink(temp_path)


class TestCompressFile(unittest.TestCase):
    """Tests for compress_file function."""

    def test_compress_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            source = Path(tmpdir) / "source.log"
            dest = Path(tmpdir) / "source.log.gz"
            source.write_text("test content for compression")

            result = log_rotate.compress_file(str(source), str(dest))

            self.assertEqual(result, str(dest))
            self.assertFalse(source.exists())
            self.assertTrue(dest.exists())

            with gzip.open(dest, "rt") as f:
                content = f.read()
            self.assertEqual(content, "test content for compression")

    def test_compress_nonexistent_source(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "dest.gz"
            result = log_rotate.compress_file("/nonexistent/file.log", str(dest))
            self.assertIsNone(result)


class TestRotateLog(unittest.TestCase):
    """Tests for rotate_log function."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.log_path = Path(self.tmpdir) / "test.log"
        self.log_path.write_text("current log content")

    def tearDown(self):
        for f in Path(self.tmpdir).glob("*"):
            if f.is_file():
                f.unlink()
        os.rmdir(self.tmpdir)

    def test_rotate_basic(self):
        result = log_rotate.rotate_log(str(self.log_path), max_backups=3, compress=False)

        self.assertTrue(result)
        self.assertTrue((Path(self.tmpdir) / "test.log.1").exists())
        self.assertEqual(self.log_path.read_text(), "")

    def test_rotate_with_compression(self):
        result = log_rotate.rotate_log(str(self.log_path), max_backups=3, compress=True)

        self.assertTrue(result)
        backup_gz = Path(self.tmpdir) / "test.log.1.gz"
        self.assertTrue(backup_gz.exists())
        self.assertFalse((Path(self.tmpdir) / "test.log.1").exists())

        with gzip.open(backup_gz, "rt") as f:
            content = f.read()
        self.assertEqual(content, "current log content")

    def test_rotate_nonexistent_file(self):
        nonexistent = Path(self.tmpdir) / "nonexistent.log"
        result = log_rotate.rotate_log(str(nonexistent))
        self.assertFalse(result)

    def test_rotate_shifts_existing_backups(self):
        backup1 = Path(self.tmpdir) / "test.log.1"
        backup2 = Path(self.tmpdir) / "test.log.2"
        backup1.write_text("backup 1")
        backup2.write_text("backup 2")

        log_rotate.rotate_log(str(self.log_path), max_backups=5, compress=False)

        self.assertTrue((Path(self.tmpdir) / "test.log.1").exists())
        self.assertTrue((Path(self.tmpdir) / "test.log.2").exists())
        self.assertTrue((Path(self.tmpdir) / "test.log.3").exists())

    def test_rotate_removes_oldest_backup(self):
        for i in range(1, 4):
            (Path(self.tmpdir) / f"test.log.{i}").write_text(f"backup {i}")

        log_rotate.rotate_log(str(self.log_path), max_backups=3, compress=False)

        self.assertTrue((Path(self.tmpdir) / "test.log.1").exists())
        self.assertTrue((Path(self.tmpdir) / "test.log.2").exists())
        self.assertTrue((Path(self.tmpdir) / "test.log.3").exists())
        self.assertFalse((Path(self.tmpdir) / "test.log.4").exists())


class TestRotateBySize(unittest.TestCase):
    """Tests for rotate_by_size function."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.log_path = Path(self.tmpdir) / "test.log"

    def tearDown(self):
        for f in Path(self.tmpdir).glob("*"):
            if f.is_file():
                f.unlink()
        os.rmdir(self.tmpdir)

    def test_rotate_when_exceeds_threshold(self):
        content = "x" * (10 * 1024 * 1024)
        self.log_path.write_text(content)

        result = log_rotate.rotate_by_size(str(self.log_path), max_size_mb=5)

        self.assertTrue(result)
        self.assertTrue((Path(self.tmpdir) / "test.log.1.gz").exists())

    def test_no_rotate_when_under_threshold(self):
        self.log_path.write_text("small content")

        result = log_rotate.rotate_by_size(str(self.log_path), max_size_mb=5)

        self.assertFalse(result)
        self.assertFalse((Path(self.tmpdir) / "test.log.1.gz").exists())

    def test_rotate_nonexistent_file(self):
        nonexistent = Path(self.tmpdir) / "nonexistent.log"
        result = log_rotate.rotate_by_size(str(nonexistent), max_size_mb=5)
        self.assertFalse(result)

    def test_rotate_at_exact_threshold(self):
        content = "x" * (10 * 1024 * 1024)
        self.log_path.write_text(content)

        result = log_rotate.rotate_by_size(str(self.log_path), max_size_mb=10)

        self.assertTrue(result)


class TestCleanupOldBackups(unittest.TestCase):
    """Tests for cleanup_old_backups function."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.log_path = Path(self.tmpdir) / "test.log"
        self.log_path.write_text("current")

    def tearDown(self):
        for f in Path(self.tmpdir).glob("*"):
            if f.is_file():
                f.unlink()
        os.rmdir(self.tmpdir)

    def test_cleanup_removes_excess_backups(self):
        for i in range(1, 10):
            (Path(self.tmpdir) / f"test.log.{i}").write_text(f"backup {i}")

        removed = log_rotate.cleanup_old_backups(str(self.log_path), max_backups=5)

        self.assertEqual(removed, 4)
        for i in range(1, 6):
            self.assertTrue((Path(self.tmpdir) / f"test.log.{i}").exists())
        for i in range(6, 10):
            self.assertFalse((Path(self.tmpdir) / f"test.log.{i}").exists())

    def test_cleanup_handles_compressed_backups(self):
        for i in range(1, 10):
            (Path(self.tmpdir) / f"test.log.{i}.gz").write_bytes(b"compressed")

        removed = log_rotate.cleanup_old_backups(str(self.log_path), max_backups=5)

        self.assertEqual(removed, 4)

    def test_cleanup_no_excess_backups(self):
        for i in range(1, 4):
            (Path(self.tmpdir) / f"test.log.{i}").write_text(f"backup {i}")

        removed = log_rotate.cleanup_old_backups(str(self.log_path), max_backups=5)

        self.assertEqual(removed, 0)


class TestListLogFiles(unittest.TestCase):
    """Tests for list_log_files function."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        (Path(self.tmpdir) / "app.log").write_text("log1")
        (Path(self.tmpdir) / "error.log").write_text("log2")
        (Path(self.tmpdir) / "debug.txt").write_text("txt")

    def tearDown(self):
        for f in Path(self.tmpdir).glob("*"):
            if f.is_file():
                f.unlink()
        os.rmdir(self.tmpdir)

    def test_list_default_pattern(self):
        files = log_rotate.list_log_files(self.tmpdir)

        self.assertEqual(len(files), 2)
        names = [f.name for f in files]
        self.assertIn("app.log", names)
        self.assertIn("error.log", names)
        self.assertNotIn("debug.txt", names)

    def test_list_custom_pattern(self):
        files = log_rotate.list_log_files(self.tmpdir, pattern="*.txt")

        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].name, "debug.txt")

    def test_list_nonexistent_directory(self):
        files = log_rotate.list_log_files("/nonexistent/directory")
        self.assertEqual(files, [])


class TestShowLogStatus(unittest.TestCase):
    """Tests for show_log_status function."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.log_path = Path(self.tmpdir) / "test.log"
        self.log_path.write_text("test content")

    def tearDown(self):
        for f in Path(self.tmpdir).glob("*"):
            if f.is_file():
                f.unlink()
        os.rmdir(self.tmpdir)

    def test_status_basic_info(self):
        status = log_rotate.show_log_status(str(self.log_path))

        self.assertIsNotNone(status)
        self.assertEqual(status["path"], str(self.log_path))
        self.assertEqual(status["size_bytes"], 12)
        self.assertEqual(status["backups"], 0)

    def test_status_nonexistent_file(self):
        status = log_rotate.show_log_status("/nonexistent/file.log")
        self.assertIsNone(status)

    def test_status_with_backups(self):
        (Path(self.tmpdir) / "test.log.1").write_text("backup1")
        (Path(self.tmpdir) / "test.log.2.gz").write_bytes(b"compressed")

        status = log_rotate.show_log_status(str(self.log_path))

        self.assertEqual(status["backups"], 2)
        self.assertEqual(status["compressed"], 1)


if __name__ == "__main__":
    unittest.main()
