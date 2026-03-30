#!/usr/bin/env python3
"""
Upload an .ipkg file to IGEL UMS this isn't exposed via the IMI api, which is silly

Defaults can be set in ~/.umsupload (YAML), overridden by command line args.
"""

import argparse
import os
import sys
import requests
import yaml
import json
import time
from token_helper import get_token_pkce

# Disable warnings, if validation is disabled.
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


defaults = {
    'base_url': '',
    'ipkg': '',
    'client_id': 'webums',
    'ssl_verify': True,
    'quiet': False,
}

# Allow override of config path via UMSUPLOAD_CONFIG environment variable
CONFIG_PATH = os.environ.get('UMSUPLOAD_CONFIG', os.path.expanduser('~/.umsupload'))

def get_token_path(url):
    import urllib.parse
    host = urllib.parse.urlparse(url).hostname or 'default'
    return os.path.expanduser(f"~/.umstoken.{host}")

def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r') as f:
            try:
                cfg = yaml.safe_load(f)
                if cfg:
                    return cfg
            except Exception as e:
                print(f"Warning: Could not parse {CONFIG_PATH}: {e}")
    return {}


def parse_args():
    parser = argparse.ArgumentParser(description='Upload an .ipkg file to IGEL UMS.')
    parser.add_argument('--base_url', help='UMS base URL (e.g. https://ums.example.com)')
    parser.add_argument('--ipkg', help='Path to .ipkg file to upload')
    parser.add_argument('--client_id', help='OAuth2 client_id')
    parser.add_argument('--ssl_verify', type=lambda x: str(x).lower() in ('1','true','yes','on'), help='Enable SSL certificate validation')
    parser.add_argument('--debug', action='store_true', help='Enable debug output')
    parser.add_argument('--auth', choices=['status', 'login', 'logout'], help='Auth actions: check status, login, or logout (purge token)')
    parser.add_argument('--quiet', type=lambda x: str(x).lower() in ('1','true','yes','on'), nargs='?', const=True, help='Suppress upload and status messages unless there is an error')
    parser.add_argument('--use-env', action='store_true', help='Get username and password from UMSUPLOAD_USER and UMSUPLOAD_PASS environment variables (fails if not set)')
    return parser.parse_args()


def decode_jwt(token):
    import base64
    import json as _json
    try:
        parts = token.split('.')
        if len(parts) < 2:
            return None
        def b64decode(s):
            s += '=' * (-len(s) % 4)
            return base64.urlsafe_b64decode(s)
        header = _json.loads(b64decode(parts[0]))
        payload = _json.loads(b64decode(parts[1]))
        return {'header': header, 'payload': payload}
    except Exception as e:
        return {'error': str(e)}

def main():
    # 1. Parse CLI args (no defaults)
    args = parse_args()

    # 2. Load config file and merge with defaults and CLI args
    config = {}
    config.update(defaults)
    config.update(load_config())
    for k, v in vars(args).items():
        if v is not None:
            config[k] = v

    # If --use-env is set, get credentials from environment and fail if not set
    use_env = config.get('use_env', False)
    env_user = os.environ.get('UMSUPLOAD_USER') if use_env else None
    env_pass = os.environ.get('UMSUPLOAD_PASS') if use_env else None
    if use_env:
        if env_user is None or env_pass is None:
            print("Error: --use-env specified but UMSUPLOAD_USER and/or UMSUPLOAD_PASS environment variables are not set.", file=sys.stderr)
            sys.exit(1)

    # 4. Always use config dict for all logic
    debug = config.get('debug', False)
    quiet = config.get('quiet', False)

    base_url = config.get('base_url', '').rstrip('/')
    upload_url = f"{base_url}/wums-app/installedapp/import"
    redirect_uri = f"{base_url}/webapp/authorize"

    # Auth management mode
    if getattr(args, 'auth', None):
        token_path = get_token_path(upload_url)
        from token_helper import purge_token, check_token_status
        action = args.auth
        if action == 'status':
            check_token_status(token_path)
        elif action == 'logout':
            purge_token(token_path)
        elif action == 'login':
            # Force login by purging and then getting a new token
            purge_token(token_path)
            get_token_pkce(token_path, base_url, config['client_id'], redirect_uri, debug=debug, ssl_verify=config.get('ssl_verify', True), env_user=env_user, env_pass=env_pass)
        return

    if not config['ipkg'] or not os.path.isfile(config['ipkg']):
        print('Error: Must specify a valid .ipkg file to upload.')
        sys.exit(1)

    # Token logic (PKCE OAuth2)
    token_path = get_token_path(upload_url)
    token = get_token_pkce(
        token_path,
        base_url,
        config['client_id'],
        redirect_uri,
        debug=debug,
        ssl_verify=config.get('ssl_verify', True),
        env_user=env_user,
        env_pass=env_pass,
        quiet=quiet
    )
    if not token:
        print('Error: Could not obtain a Bearer token.')
        sys.exit(1)

    if debug:
        print('--- Debug: Decoded Token ---')
        decoded = decode_jwt(token)
        print(json.dumps(decoded, indent=2, default=str))

    headers = {
        'Authorization': f"LBearer {token}",
        'Accept': 'application/json, text/plain, */*',
    }
    files = {
        'file': (os.path.basename(config['ipkg']), open(config['ipkg'], 'rb'), 'application/octet-stream')
    }
    if not quiet:
        print(f"Uploading {config['ipkg']} to {upload_url}...")
    resp = requests.post(upload_url, headers=headers, files=files, verify=config.get('ssl_verify', True))
    if not quiet:
        print(f"Status: {resp.status_code}")
    if debug:
        print('--- Debug: Response Headers ---')
        print(dict(resp.headers))
    if resp.status_code != 200:
        if not quiet:
            print(f"Error: Status {resp.status_code}")
        try:
            print(resp.json())
        except Exception:
            print(resp.text)
        sys.exit(1)
    else:
        try:
            print(resp.json())
        except Exception:
            if debug:
                print('--- Debug: Raw Response ---')
                print(repr(resp.content))
            print(resp.text)

if __name__ == '__main__':
    main()
