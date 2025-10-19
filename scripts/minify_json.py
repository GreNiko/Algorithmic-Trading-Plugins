#!/usr/bin/env python3
import argparse
import gzip
import json
import os
from pathlib import Path


def get_file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def minify_json_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with src.open('r', encoding='utf-8') as f:
        data = json.load(f)
    with dest.open('w', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'), ensure_ascii=False)


def gzip_file(src: Path, dest_gz: Path) -> None:
    with src.open('rb') as f_in:
        with gzip.open(dest_gz, 'wb', compresslevel=9) as f_out:
            while True:
                chunk = f_in.read(1024 * 1024)
                if not chunk:
                    break
                f_out.write(chunk)


def process_directory(root: Path, create_gzip: bool) -> list[dict]:
    results = []
    for src in root.rglob('*.json'):
        # Skip already minified files
        if src.name.endswith('.min.json'):
            continue
        rel = src.relative_to(root)
        dest = src.with_suffix('')
        dest = dest.with_name(src.stem + '.min.json')
        minify_json_file(src, dest)
        sizes = {
            'file': str(src),
            'min_file': str(dest),
            'orig_bytes': get_file_size(src),
            'min_bytes': get_file_size(dest),
            'orig_gz_bytes': None,
            'min_gz_bytes': None,
        }
        if create_gzip:
            orig_gz = src.with_suffix(src.suffix + '.gz')
            min_gz = dest.with_suffix(dest.suffix + '.gz')
            gzip_file(src, orig_gz)
            gzip_file(dest, min_gz)
            sizes['orig_gz_bytes'] = get_file_size(orig_gz)
            sizes['min_gz_bytes'] = get_file_size(min_gz)
        results.append(sizes)
    return results


def format_bytes(num: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if num < 1024.0:
            return f"{num:.1f}{unit}"
        num /= 1024.0
    return f"{num:.1f}TB"


def summarize(results: list[dict]) -> dict:
    summary = {
        'files': len(results),
        'orig_total': 0,
        'min_total': 0,
        'orig_gz_total': 0,
        'min_gz_total': 0,
    }
    for r in results:
        summary['orig_total'] += r['orig_bytes'] or 0
        summary['min_total'] += r['min_bytes'] or 0
        if r['orig_gz_bytes'] is not None:
            summary['orig_gz_total'] += r['orig_gz_bytes'] or 0
        if r['min_gz_bytes'] is not None:
            summary['min_gz_total'] += r['min_gz_bytes'] or 0
    return summary


def main():
    parser = argparse.ArgumentParser(description='Minify JSON files in directories')
    parser.add_argument('paths', nargs='+', help='Directories to scan for JSON files')
    parser.add_argument('--gzip', action='store_true', help='Also create .gz copies')
    parser.add_argument('--report', default='json-size-report.json', help='Output report path')
    args = parser.parse_args()

    all_results = []
    for p in args.paths:
        root = Path(p)
        if not root.exists():
            continue
        all_results.extend(process_directory(root, create_gzip=args.gzip))

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    out = {
        'files': all_results,
        'summary': summarize(all_results),
    }
    with report_path.open('w', encoding='utf-8') as f:
        json.dump(out, f, indent=2)

    s = out['summary']
    print('Processed', s['files'], 'files')
    print('Original total:', format_bytes(s['orig_total']))
    print('Minified total:', format_bytes(s['min_total']))
    if s['orig_gz_total'] and s['min_gz_total']:
        print('Original gz total:', format_bytes(s['orig_gz_total']))
        print('Minified gz total:', format_bytes(s['min_gz_total']))


if __name__ == '__main__':
    main()
