"""
CLI entry point for tf-trace-parser.
"""

import argparse
import sys

from .core import COMMANDS


def build_parser():
    parser = argparse.ArgumentParser(
        description="OpenTofu trace log parser and analyzer.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  %(prog)s convert trace-last.log
  %(prog)s show_api_calls trace-last.log
  %(prog)s show_api_calls trace-last.log --filter 'rpc.method=^Describe'
  %(prog)s filter trace-last.log --filter 'tf_rpc=ReadDataSource' '@level=debug'
  %(prog)s show_data_source_calls trace-last.log
  %(prog)s show_slow_calls trace-last.log --limit 20
  %(prog)s show_errors trace-last.log
        """,
    )
    parser.add_argument("command", choices=list(COMMANDS.keys()),
                        help="Command to run")
    parser.add_argument("logfile", nargs="?", default=None,
                        help="Path to trace log file (or use stdin)")
    parser.add_argument("--filter", "-f", nargs="*", default=[],
                        help="Filter records: field=regex (multiple allowed)")
    parser.add_argument("--indent", type=int, default=None,
                        help="JSON output indentation (default: compact)")
    parser.add_argument("--limit", "-n", type=int, default=25,
                        help="Limit output rows (for show_slow_calls, default: 25)")
    return parser


def main():
    # Backward compatibility: no args or first arg is a file -> convert mode
    if len(sys.argv) == 1 and not sys.stdin.isatty():
        sys.argv.insert(1, "convert")
    elif len(sys.argv) >= 2 and sys.argv[1] not in COMMANDS and sys.argv[1] not in ("-h", "--help"):
        sys.argv.insert(1, "convert")

    parser = build_parser()
    args = parser.parse_args()

    cmd_func = COMMANDS[args.command]
    cmd_func(args)


if __name__ == "__main__":
    main()
