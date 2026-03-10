# log-rotate-helper

A dead-simple helper to manage and rotate log files. Nothing fancy, just does what I need without pulling in half the internet as dependencies.

## Why I wrote this

Because sometimes you just need to rotate a log file and don't want to configure rsyslog or install a bunch of packages. This is my go-to for small projects, dev environments, or when I need something quick and predictable.

## What it does

- **Size-based rotation**: Set a max size, auto-rotate when exceeded
- **Manual rotation**: Force rotate whenever you want
- **Compression**: Gzip old backups automatically (saves disk space)
- **Retention**: Keep N backups, toss the rest
- **Status checks**: See file size, backup count, last modified time

## Installation

Clone it, done:

```bash
git clone <repo-url>
cd log-rotate-helper
chmod +x log_rotate.py
```

No pip install needed. It's Python 3 stdlib only.

## Quick Start

```bash
# Check status of a log file
./log_rotate.py status /var/log/myapp.log

# Force rotate right now
./log_rotate.py rotate /var/log/myapp.log

# Rotate only if file exceeds 50MB
./log_rotate.py rotate-size /var/log/myapp.log --max-size 50

# List all logs in a directory
./log_rotate.py list /var/log --pattern "*.log"

# Clean up old backups beyond the 5 most recent
./log_rotate.py cleanup /var/log/myapp.log --max-backups 5
```

## How rotation works

When you rotate `app.log`, here's what happens:

1. `app.log.5.gz` gets deleted (if it exists)
2. `app.log.4.gz` → `app.log.5.gz`
3. `app.log.3.gz` → `app.log.4.gz`
4. ...and so on
5. Current `app.log` → `app.log.1` (then compressed to `app.log.1.gz`)
6. Fresh empty `app.log` is created

Old files get compressed with gzip. You can skip compression with `--no-compress` if you're dealing with already-compressed logs or just don't care about disk space.

## Command Reference

### rotate

Force rotate a log file immediately.

```bash
./log_rotate.py rotate /path/to/log.log [--backups N] [--no-compress]
```

Options:
- `--backups`: How many backup files to keep (default: 5)
- `--no-compress`: Don't gzip the backups

### rotate-size

Rotate only if the file exceeds a size threshold. Perfect for cron jobs.

```bash
./log_rotate.py rotate-size /path/to/log.log --max-size MB [--backups N] [--no-compress]
```

Options:
- `--max-size`: Max file size in megabytes before rotation (required)
- `--backups`: How many backup files to keep (default: 5)
- `--no-compress`: Don't gzip the backups

### status

Show info about a log file.

```bash
./log_rotate.py status /path/to/log.log
```

Shows: file size, last modified time, number of backups, how many are compressed.

### list

Find all log files in a directory.

```bash
./log_rotate.py list /path/to/dir [--pattern "*.log"]
```

Options:
- `--pattern`: Glob pattern for matching files (default: `*.log`)

### cleanup

Remove backup files beyond the retention limit.

```bash
./log_rotate.py cleanup /path/to/log.log [--max-backups N]
```

Options:
- `--max-backups`: Maximum number of backups to retain (default: 5)

## Cron Example

Add to crontab to rotate logs daily if they exceed 100MB:

```cron
0 2 * * * /path/to/log_rotate.py rotate-size /var/log/myapp.log --max-size 100 --backups 7
```

## Notes

- Backups are named `.1`, `.2`, etc. (with `.gz` if compressed)
- The original log file is truncated, not deleted
- No config files, no state files, no magic
- Exit code 0 = success, 1 = something went wrong

## License

Do what you want with it.
