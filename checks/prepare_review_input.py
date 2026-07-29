#!/usr/bin/env python3
"""Materialize untrusted PR blobs as inert indexed review data."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath


MAX_FILE_BYTES = 1_000_000
MAX_TOTAL_BYTES = 8_000_000


def git(*args, text=False):
    result = subprocess.run(["git", *args], capture_output=True, text=text)
    if result.returncode != 0:
        raise RuntimeError(result.stderr if text else result.stderr.decode(errors="replace"))
    return result.stdout


def changed_paths(base, head):
    raw = git("diff", "--no-renames", "--name-status", "-z", f"{base}...{head}")
    fields = raw.split(b"\0")
    records = []
    for index in range(0, len(fields) - 1, 2):
        status = fields[index].decode(errors="strict")
        path = fields[index + 1].decode(errors="strict")
        pure = PurePosixPath(path)
        if pure.is_absolute() or ".." in pure.parts:
            raise RuntimeError("diff contains an unsafe path")
        records.append((status, path))
    return records


def blob_at(commit, path):
    result = subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True)
    if result.returncode != 0:
        return None
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--merge-base", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    output = Path(args.output)
    if output.exists():
        shutil.rmtree(output)
    files_dir = output / "pr-files"
    specs_dir = output / "approved-specs"
    files_dir.mkdir(parents=True)
    specs_dir.mkdir()

    patch = git("diff", "--no-renames", "--binary", f"{args.merge_base}...{args.head}")
    if len(patch) > MAX_TOTAL_BYTES:
        raise RuntimeError("facet patch exceeds the review input size limit")
    (output / "facet.patch").write_bytes(patch)

    manifest = []
    total = len(patch)
    facet_dirs = set()
    for index, (status, path) in enumerate(changed_paths(args.merge_base, args.head), start=1):
        parts = PurePosixPath(path).parts
        if len(parts) >= 3 and parts[:2] == ("src", "facets") and path not in {
            "src/facets/Facet.sol",
            "src/facets/IFacet.sol",
        }:
            facet_dirs.add(parts[2])
        blob = None if status == "D" else blob_at(args.head, path)
        record = {"index": index, "status": status, "path": path, "snapshot": None}
        if blob is not None:
            if len(blob) > MAX_FILE_BYTES:
                raise RuntimeError(f"changed file exceeds the review input size limit: {path}")
            total += len(blob)
            if total > MAX_TOTAL_BYTES:
                raise RuntimeError("facet review inputs exceed the total size limit")
            snapshot = f"{index:04d}.txt"
            (files_dir / snapshot).write_text(
                f"Untrusted PR path: {path}\nUntrusted PR status: {status}\n\n"
                + blob.decode("utf-8", errors="replace")
            )
            record["snapshot"] = f"pr-files/{snapshot}"
        manifest.append(record)

    approved_specs = []
    for directory in sorted(facet_dirs):
        path = f"specs/{directory}.md"
        blob = blob_at(args.merge_base, path)
        if blob is None:
            raise RuntimeError(f"approved spec is absent at merge-base: {path}")
        target = specs_dir / f"{directory}.md"
        target.write_bytes(blob)
        approved_specs.append({"dir": directory, "path": path})

    metadata = {
        "base_sha": args.base,
        "head_sha": args.head,
        "merge_base": args.merge_base,
        "changed_files": manifest,
        "approved_specs": approved_specs,
    }
    (output / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Prepared {len(manifest)} changed files for {len(facet_dirs)} facet(s).")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print(f"review input error: {exc}", file=sys.stderr)
        sys.exit(1)
