#!/usr/bin/env python3
"""
Log Rotate Helper - A simple utility to manage and rotate log files.
Supports size-based rotation, compression, and retention policies.
"""

import argparse
import gzip
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path


def get_file_size(filepath):
    """Return file size in bytes, or 0 if file doesn't exist."""
    try:
        return os.path.getsize(filepath)
    except OSError:
        return 0


def compress_file(source_path, dest_path):
    """Compress a file using gzip and return the new path."""
    try:
        with open(source_path, 'rb') as f_in:
            with gzip.open(dest_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        os.remove(source_path)
        return dest_path
    except (IOError, OSError) as e:
        print(f"Error compressing {source_path}: {e}", file=sys.stderr)
        return None


def rotate_log(log_path, max_backups=5, compress=True):
    """
    Rotate a single log file.
    
    Shifts existing backups (.1, .2, etc.) and creates a new backup from current log.
    If compress is True, older backups are gzipped.
    """
    log_path = Path(log_path)
    
    if not log_path.exists():
        print(f"Log file not found: {log_path}")
        return False
    
    for i in range(max_backups, 0, -1):
        old_backup = log_path.parent / f"{log_path.name}.{i}"
        old_backup_gz = log_path.parent / f"{log_path.name}.{i}.gz"
        new_backup = log_path.parent / f"{log_path.name}.{i + 1}"
        new_backup_gz = log_path.parent / f"{log_path.name}.{i + 1}.gz"
        
        if old_backup_gz.exists():
            if i == max_backups:
                os.remove(old_backup_gz)
            else:
                old_backup_gz.rename(new_backup_gz)
        elif old_backup.exists():
            if i == max_backups:
                os.remove(old_backup)
            else:
                if compress:
                    compressed = compress_file(str(old_backup), str(new_backup_gz))
                    if compressed:
                        pass
                else:
                    old_backup.rename(new_backup)
    
    first_backup = log_path.parent / f"{log_path.name}.1"
    first_backup_gz = log_path.parent / f"{log_path.name}.1.gz"
    
    if first_backup_gz.exists():
        os.remove(first_backup_gz)
    elif first_backup.exists():
        os.remove(first_backup)
    
    try:
        shutil.copy2(str(log_path), str(first_backup))
        
        if compress:
            compressed_path = str(first_backup) + ".gz"
            compress_file(str(first_backup), compressed_path)
        
        with open(log_path, 'w') as f:
            f.write("")
        
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] Rotated: {log_path}")
        return True
    except (IOError, OSError) as e:
        print(f"Error rotating {log_path}: {e}", file=sys.stderr)
        return False


def rotate_by_size(log_path, max_size_mb, max_backups=5, compress=True):
    """
    Rotate log file if it exceeds the specified size threshold.
    
    Args:
        log_path: Path to the log file
        max_size_mb: Maximum size in megabytes before rotation
        max_backups: Number of backup files to retain
        compress: Whether to compress old backups
    
    Returns:
        True if rotation occurred, False otherwise
    """
    log_path = Path(log_path)
    
    if not log_path.exists():
        return False
    
    current_size_mb = get_file_size(log_path) / (1024 * 1024)
    
    if current_size_mb >= max_size_mb:
        print(f"File size ({current_size_mb:.2f} MB) exceeds threshold ({max_size_mb} MB)")
        return rotate_log(log_path, max_backups, compress)
    
    return False


def cleanup_old_backups(log_path, max_backups):
    """Remove backup files beyond the retention limit."""
    log_path = Path(log_path)
    parent_dir = log_path.parent
    base_name = log_path.name
    
    removed_count = 0
    
    for i in range(max_backups + 1, max_backups + 100):
        backup = parent_dir / f"{base_name}.{i}"
        backup_gz = parent_dir / f"{base_name}.{i}.gz"
        
        if backup.exists():
            os.remove(backup)
            removed_count += 1
        elif backup_gz.exists():
            os.remove(backup_gz)
            removed_count += 1
        else:
            break
    
    if removed_count > 0:
        print(f"Cleaned up {removed_count} old backup(s) for {log_path}")
    
    return removed_count


def list_log_files(directory, pattern="*.log"):
    """Find all log files matching the pattern in a directory."""
    dir_path = Path(directory)
    
    if not dir_path.exists():
        print(f"Directory not found: {directory}")
        return []
    
    log_files = list(dir_path.glob(pattern))
    return sorted(log_files)


def show_log_status(log_path):
    """Display status information for a log file."""
    log_path = Path(log_path)
    
    if not log_path.exists():
        print(f"Log file not found: {log_path}")
        return None
    
    size_bytes = get_file_size(log_path)
    size_mb = size_bytes / (1024 * 1024)
    modified = datetime.fromtimestamp(os.path.getmtime(log_path))
    
    backup_count = 0
    compressed_count = 0
    
    parent_dir = log_path.parent
    base_name = log_path.name
    
    for i in range(1, 100):
        backup = parent_dir / f"{base_name}.{i}"
        backup_gz = parent_dir / f"{base_name}.{i}.gz"
        
        if backup.exists():
            backup_count += 1
        elif backup_gz.exists():
            backup_count += 1
            compressed_count += 1
        else:
            break
    
    status = {
        'path': str(log_path),
        'size_bytes': size_bytes,
        'size_mb': size_mb,
        'modified': modified.isoformat(),
        'backups': backup_count,
        'compressed': compressed_count
    }
    
    print(f"\nLog File: {log_path}")
    print(f"  Size: {size_mb:.2f} MB ({size_bytes} bytes)")
    print(f"  Last Modified: {modified.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Backups: {backup_count} ({compressed_count} compressed)")
    
    return status


def main():
    parser = argparse.ArgumentParser(
        description="Log Rotate Helper - Manage and rotate log files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s rotate /var/log/app.log
  %(prog)s rotate-size /var/log/app.log --max-size 10
  %(prog)s status /var/log/app.log
  %(prog)s list /var/log --pattern "*.log"
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    rotate_parser = subparsers.add_parser('rotate', help='Force rotate a log file')
    rotate_parser.add_argument('log_file', help='Path to the log file')
    rotate_parser.add_argument('--backups', type=int, default=5,
                               help='Number of backups to keep (default: 5)')
    rotate_parser.add_argument('--no-compress', action='store_true',
                               help='Do not compress backups')
    
    size_parser = subparsers.add_parser('rotate-size', 
                                        help='Rotate if file exceeds size threshold')
    size_parser.add_argument('log_file', help='Path to the log file')
    size_parser.add_argument('--max-size', type=float, required=True,
                             help='Max size in MB before rotation')
    size_parser.add_argument('--backups', type=int, default=5,
                             help='Number of backups to keep (default: 5)')
    size_parser.add_argument('--no-compress', action='store_true',
                             help='Do not compress backups')
    
    status_parser = subparsers.add_parser('status', help='Show log file status')
    status_parser.add_argument('log_file', help='Path to the log file')
    
    list_parser = subparsers.add_parser('list', help='List log files in directory')
    list_parser.add_argument('directory', help='Directory to search')
    list_parser.add_argument('--pattern', default='*.log',
                             help='File pattern (default: *.log)')
    
    cleanup_parser = subparsers.add_parser('cleanup', help='Remove old backups')
    cleanup_parser.add_argument('log_file', help='Path to the log file')
    cleanup_parser.add_argument('--max-backups', type=int, default=5,
                                help='Maximum backups to retain (default: 5)')
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    
    compress = not getattr(args, 'no_compress', False)
    
    if args.command == 'rotate':
        success = rotate_log(args.log_file, args.backups, compress)
        sys.exit(0 if success else 1)
    
    elif args.command == 'rotate-size':
        rotated = rotate_by_size(args.log_file, args.max_size, args.backups, compress)
        if rotated:
            print("Rotation completed successfully")
        else:
            print("No rotation needed")
        sys.exit(0)
    
    elif args.command == 'status':
        status = show_log_status(args.log_file)
        sys.exit(0 if status else 1)
    
    elif args.command == 'list':
        log_files = list_log_files(args.directory, args.pattern)
        if log_files:
            print(f"Found {len(log_files)} log file(s):")
            for lf in log_files:
                size_mb = get_file_size(lf) / (1024 * 1024)
                print(f"  {lf} ({size_mb:.2f} MB)")
        else:
            print("No log files found")
        sys.exit(0)
    
    elif args.command == 'cleanup':
        cleanup_old_backups(args.log_file, args.max_backups)
        sys.exit(0)


if __name__ == '__main__':
    main()
