"""One switch for verbose logging and troubleshooting output.

Order of precedence:
1. LEAGUEHELPER_DEBUG environment variable (1/0, true/false, on/off, yes/no)
2. debug.json in the user-data folder: {"debug": false}
3. DEFAULT_DEBUG below - set this to False for public builds.
"""
import json
import os

DEFAULT_DEBUG = True
CONFIG_NAME = 'debug.json'
_TRUE = ('1', 'true', 'on', 'yes')
_FALSE = ('0', 'false', 'off', 'no')


def resolve(data_dir, environ=None):
    """Return (enabled, source) where source is 'env', 'config' or 'default'."""
    env = os.environ if environ is None else environ
    raw = str(env.get('LEAGUEHELPER_DEBUG') or '').strip().lower()
    if raw in _TRUE:
        return True, 'env'
    if raw in _FALSE:
        return False, 'env'
    try:
        with open(os.path.join(str(data_dir), CONFIG_NAME), 'r', encoding='utf-8-sig') as handle:
            value = json.load(handle).get('debug')
        if isinstance(value, bool):
            return value, 'config'
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_DEBUG, 'default'


def enabled(data_dir, environ=None):
    return resolve(data_dir, environ)[0]
