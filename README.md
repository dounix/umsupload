# UMS IPKG Upload Tool

This tool uploads an `.ipkg` file to IGEL UMS using OAuth2 PKCE authentication.

## Features
- Secure PKCE OAuth2 login (no password grant)
- Configurable via `~/.umsupload` YAML file, environment, or command line
- Supports per-host token caching
- SSL certificate validation enabled by default (can be disabled)
- Debug mode for troubleshooting
- Auth management: check status, login, logout
- Quiet mode for scripting
- Option to use credentials from environment variables for automation

## Usage

```sh
python3 umsupload.py --ipkg myapp.ipkg --base_url https://ums.example.com [--quiet]
```

### Options
- `--ipkg` Path to the .ipkg file to upload (required)
- `--base_url` UMS base URL (default: https://ums.example.com)
- `--client_id` OAuth2 client_id (default: webums)
- `--ssl_verify` Enable SSL certificate validation (default: enabled)
- `--debug` Enable debug output
- `--auth [status|login|logout]` Check token status, force login, or purge token
- `--quiet` Suppress upload and status messages unless there is an error
- `--credfromenv` Get username and password from environment variables UMSUPLOAD_USER and UMSUPLOAD_PASS

## Example Config File (~/.umsupload)
```yaml
base_url: https://ums.example.com
client_id: webums
ssl_verify: true
quiet: false
credfromenv: false
```

## Example Token File (~/.umstoken.example.com)
This is managed automatically. Do not edit by hand.

## Using Credentials from Environment Variables

To use credentials from environment variables (useful for CI/CD or scripting), set the following in your shell or environment:

```sh
export UMSUPLOAD_USER="your-ums-username"
export UMSUPLOAD_PASS="your-ums-password"
python3 umsupload.py --ipkg myapp.ipkg --base_url https://ums.example.com --credfromenv
```

You can also set `credfromenv: true` in your `~/.umsupload` config file to always use environment credentials.

## Using a Custom Config File Location

You can override the default config file location by setting the `UMSUPLOAD_CONFIG` environment variable:

```sh
export UMSUPLOAD_CONFIG="/path/to/your/config.yaml"
python3 umsupload.py --ipkg myapp.ipkg
```

If set, this will be used instead of `~/.umsupload`.

## Requirements
- Python 3.7+
- requests, PyYAML

## License
MIT
