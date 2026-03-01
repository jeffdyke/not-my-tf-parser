"""
Core helpers for reading, filtering, and converting OpenTofu trace log records.
"""

import json
import re
import sys

try:
    import xmltodict
except ImportError:
    xmltodict = None

XML_PATTERN = re.compile(r"^\s*<[?a-zA-Z]")

# ---------------------------------------------------------------------------
# Command registry
# ---------------------------------------------------------------------------

COMMANDS = {}


def command(name, help_text):
    """Decorator to register a command function."""
    def decorator(func):
        func.help_text = help_text
        COMMANDS[name] = func
        return func
    return decorator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def looks_like_xml(s):
    return isinstance(s, str) and len(s) > 5 and XML_PATTERN.match(s)


def convert_xml_values(obj):
    if isinstance(obj, dict):
        return {k: convert_xml_values(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_xml_values(item) for item in obj]
    elif looks_like_xml(obj):
        if xmltodict is None:
            return obj
        try:
            return xmltodict.parse(obj)
        except Exception:
            return obj
    return obj


def read_records(source):
    """Yield parsed JSON records from a file-like object or path string."""
    if isinstance(source, str):
        fh = open(source, "r")
    else:
        fh = source

    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue

    if isinstance(source, str):
        fh.close()


def matches_filters(record, filters):
    """Return True if record matches all field=regex filter pairs."""
    for field, pattern in filters:
        value = record.get(field, "")
        if not isinstance(value, str):
            value = json.dumps(value)
        if not pattern.search(value):
            return False
    return True


def parse_filters(filter_strs):
    """Parse 'field=regex' strings into (field, compiled_regex) tuples."""
    filters = []
    for f in filter_strs:
        if "=" not in f:
            print(f"Warning: ignoring malformed filter '{f}' (expected field=regex)", file=sys.stderr)
            continue
        field, pattern = f.split("=", 1)
        filters.append((field, re.compile(pattern)))
    return filters


def resolve_source(args):
    """Return the log file path or stdin from parsed args."""
    if hasattr(args, "logfile") and args.logfile:
        return args.logfile
    if not sys.stdin.isatty():
        return sys.stdin
    print("Error: no log file specified and stdin is a terminal.", file=sys.stderr)
    sys.exit(1)
