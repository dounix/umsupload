# MIT License
# Copyright (c) 2026 Jim S
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

def purge_token(token_path):
    if os.path.exists(token_path):
        os.remove(token_path)
        print(f"Token file {token_path} removed.")
    else:
        print("No token file to remove.")

def check_token_status(token_path):
    if not os.path.exists(token_path):
        print("No token file found.")
        return False
    with open(token_path, 'r') as f:
        try:
            token_data = json.load(f)
        except Exception:
            print("Token file is corrupt.")
            return False
    exp = token_data.get('expires_at', 0)
    if exp > time.time() + 60:
        print("Token is valid.")
        return True
    else:
        print("Token is expired or about to expire.")
        return False

import os
import time
import json
import getpass
import requests
import secrets
import base64
import hashlib
from urllib.parse import urljoin, urlparse, parse_qs

def get_code_challenge(code_verifier):
    code_challenge = base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest()).rstrip(b'=').decode('ascii')
    return code_challenge

def get_token_pkce(token_path, host, client_id, redirect_uri, debug=False, ssl_verify=False, env_user=None, env_pass=None, quiet=False):
    # Try to load token from file
    if os.path.exists(token_path):
        with open(token_path, 'r') as f:
            token_data = json.load(f)
        # Check expiry
        if 'expires_at' in token_data and token_data['expires_at'] > time.time() + 60:
            return token_data['access_token']

    if not quiet:
        print('Login required to obtain new token.')
    if env_user is not None and env_pass is not None:
        username = env_user
        password = env_pass
        if debug:
            print('Using credentials from environment variables.')
    else:
        username = input('Username: ')
        password = getpass.getpass('Password: ')

    session = requests.Session()
    session.verify = ssl_verify

    # Step 1: Get login page to establish session
    login_url = urljoin(host, '/auth-service/login')
    r = session.get(login_url)
    if debug:
        print(f'GET {login_url} -> {r.status_code}')
        print(r.text[:500])

    # Step 2: POST login credentials as form data (not JSON)
    login_api_url = urljoin(host, '/auth-service/login')
    login_payload = {
        'username': username,
        'password': password
    }
    headers = {
        'Content-Type': 'application/x-www-form-urlencoded',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
    }
    r = session.post(login_api_url, data=login_payload, headers=headers, allow_redirects=True)
    if debug:
        print(f'POST {login_api_url} -> {r.status_code}')
        print(r.text[:1000])
    if r.status_code != 200:
        print('Login failed!')
        return None

    # Step 3: Begin PKCE OAuth2 flow
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode('ascii')
    code_challenge = get_code_challenge(code_verifier)
    authorize_url = urljoin(host, '/auth-service/oauth2/authorize')
    params = {
        'client_id': client_id,
        'response_type': 'code',
        'scope': 'openid profile offline_access',
        'redirect_uri': redirect_uri,
        'code_challenge': code_challenge,
        'code_challenge_method': 'S256'
    }
    r = session.get(authorize_url, params=params, allow_redirects=True)
    if debug:
        print(f'GET {r.url} -> {r.status_code}')
        print(r.url)
        print(r.text[:500])
    final_url = r.url
    if 'code=' not in final_url:
        print('No code in redirect URL!')
        return None
    code = parse_qs(urlparse(final_url).query)['code'][0]

    # Step 4: Exchange code for token
    token_url = urljoin(host, '/auth-service/oauth2/token')
    token_payload = {
        'grant_type': 'authorization_code',
        'client_id': client_id,
        'code': code,
        'redirect_uri': redirect_uri,
        'code_verifier': code_verifier
    }
    r = session.post(token_url, data=token_payload, headers={'Content-Type': 'application/x-www-form-urlencoded'})
    if debug:
        print(f'POST {token_url} -> {r.status_code}')
        print(r.text[:1000])
    if r.status_code != 200:
        print('Token exchange failed!')
        return None
    token_data = r.json()
    token_data['expires_at'] = time.time() + token_data.get('expires_in', 900)
    with open(token_path, 'w') as f:
        json.dump(token_data, f)
    return token_data.get('access_token')
