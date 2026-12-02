#!/usr/bin/env python3
"""Fetch exact server binary from official metadata; fail on unavailable targets."""
import argparse
import hashlib
import json
import pathlib
import urllib.request

VERSION = '26.3'
AGENT = 'SlimefunUnified experimental CI (https://github.com/wickidcow/SlimefunUnified/issues)'

def request(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT}), timeout=90)

def metadata(url):
    with request(url) as response:
        return json.load(response)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('platform', choices=('paper', 'purpur', 'folia'))
    parser.add_argument('destination', type=pathlib.Path)
    parser.add_argument('receipt', type=pathlib.Path)
    args = parser.parse_args()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    result = {'platform': args.platform, 'version': VERSION, 'downloaded': False}
    try:
        if args.platform == 'purpur':
            base = f'https://api.purpurmc.org/v2/purpur/{VERSION}'
            data = metadata(base + '/latest')
            build = str(data['build'])
            algorithm, expected = 'md5', data['md5']
            url = f'{base}/{build}/download'
        else:
            base = f'https://fill.papermc.io/v3/projects/{args.platform}/versions/{VERSION}/builds'
            builds = metadata(base)
            if not isinstance(builds, list):
                raise ValueError('Unexpected official build metadata')
            candidates = [b for b in builds if b.get('downloads', {}).get('server:default')]
            if not candidates:
                raise ValueError('No matching downloadable server build')
            data = max(candidates, key=lambda b: int(b['id']))
            build = str(data['id'])
            download = data['downloads']['server:default']
            algorithm, expected = 'sha256', download['checksums']['sha256']
            url = download['url']
        result.update(build=build, source_url=url, expected_checksum=expected, checksum_algorithm=algorithm)
        digest = hashlib.new(algorithm)
        with request(url) as response, args.destination.open('wb') as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
        if digest.hexdigest().lower() != expected.lower():
            raise ValueError('Server checksum mismatch')
        with args.destination.open('rb') as stream:
            result['server_sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
        result['downloaded'] = True
    except Exception as exc:
        args.destination.unlink(missing_ok=True)
        result['error'] = str(exc)
        raise
    finally:
        args.receipt.write_text(json.dumps(result, indent=2) + '\n')

if __name__ == '__main__':
    main()
