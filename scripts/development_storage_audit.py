import argparse
import heapq
import json
import os
import stat
import time


def audit(root, limit=30):
    root = os.path.realpath(root)
    if not os.path.isdir(root):
        raise ValueError("audit root must be a directory")
    if limit < 1:
        raise ValueError("limit must be positive")
    device = os.stat(root).st_dev
    seen = set()
    directories = {}
    largest = []
    errors = []
    reservations = []
    candidates = []

    def failure(error):
        errors.append({"path": error.filename, "error": type(error).__name__})

    for parent, children, filenames in os.walk(root, followlinks=False, onerror=failure):
        try:
            parent_stat = os.stat(parent, follow_symlinks=False)
            identity = (parent_stat.st_dev, parent_stat.st_ino)
            if parent_stat.st_dev != device or identity in seen:
                children[:] = []
                continue
            seen.add(identity)
            allocated = parent_stat.st_blocks * 512
            logical = 0
            for name in children[:]:
                path = os.path.join(parent, name)
                info = os.lstat(path)
                if info.st_dev != device or stat.S_ISLNK(info.st_mode):
                    children.remove(name)
                    identity = (info.st_dev, info.st_ino)
                    if info.st_dev == device and identity not in seen:
                        seen.add(identity)
                        allocated += info.st_blocks * 512
                        logical += info.st_size
            for name in filenames:
                path = os.path.join(parent, name)
                try:
                    info = os.lstat(path)
                    identity = (info.st_dev, info.st_ino)
                    if info.st_dev != device or identity in seen:
                        continue
                    seen.add(identity)
                    blocks = info.st_blocks * 512
                    allocated += blocks
                    logical += info.st_size
                    if stat.S_ISREG(info.st_mode):
                        heapq.heappush(largest, (blocks, info.st_size, path))
                        if len(largest) > limit:
                            heapq.heappop(largest)
                        if blocks > info.st_size + 1048576:
                            reservations.append({"path": path, "allocated": blocks, "logical": info.st_size})
                except OSError as error:
                    failure(error)
            directories[parent] = [allocated, logical]
            basename = os.path.basename(parent)
            if basename in {"intermediates", "caches", "go-build", "go-cache", "gocache", "rootfs"}:
                candidates.append(parent)
        except OSError as error:
            failure(error)
            children[:] = []
    for path in sorted(directories, key=lambda value: value.count(os.sep), reverse=True):
        ancestor = os.path.dirname(path)
        if path != root and ancestor in directories:
            directories[ancestor][0] += directories[path][0]
            directories[ancestor][1] += directories[path][1]
    return {
        "root": root, "device": device, "time_utc": time.strftime("%FT%TZ", time.gmtime()),
        "allocated_bytes": directories.get(root, [0])[0],
        "directories_are_nested_not_additive": True,
        "largest_directories": sorted(((size[0], size[1], path) for path, size in directories.items()), reverse=True)[:limit],
        "largest_files": sorted(largest, reverse=True), "allocation_beyond_logical_candidates": reservations,
        "review_candidates_not_deletion_authority": [{"path": path, "allocated": directories[path][0]} for path in candidates],
        "errors": errors, "complete": not errors,
    }


def main():
    parser = argparse.ArgumentParser(description="Read-only allocated-block census; never authorizes deletion.")
    parser.add_argument("roots", nargs="+")
    parser.add_argument("--limit", type=int, default=30)
    arguments = parser.parse_args()
    print(json.dumps([audit(root, arguments.limit) for root in arguments.roots], indent=2))


if __name__ == "__main__":
    main()
