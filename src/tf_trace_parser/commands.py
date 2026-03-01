"""
All registered commands for the trace log parser.
"""

import collections
import json
import sys

from .core import (
    command,
    convert_xml_values,
    matches_filters,
    parse_filters,
    read_records,
    resolve_source,
    xmltodict,
)


@command("convert", "Convert XML values in trace log to JSON (original behavior)")
def cmd_convert(args):
    if xmltodict is None:
        print("Error: xmltodict is required for convert. Install with: pip install tf-trace-parser[xml]", file=sys.stderr)
        sys.exit(1)

    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    for record in read_records(source):
        if filters and not matches_filters(record, filters):
            continue
        record = convert_xml_values(record)
        print(json.dumps(record, indent=None, ensure_ascii=False))


@command("filter", "Filter records by field=regex pairs, output matching JSON lines")
def cmd_filter(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []
    if not filters:
        print("Warning: no filters specified, all records will be emitted.", file=sys.stderr)

    for record in read_records(source):
        if matches_filters(record, filters):
            print(json.dumps(record, indent=args.indent, ensure_ascii=False))


@command("show_api_calls", "Show AWS API calls (rpc.method) with counts and timing")
def cmd_show_api_calls(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    calls = collections.Counter()
    durations = collections.defaultdict(list)
    errors = collections.Counter()

    for record in read_records(source):
        method = record.get("rpc.method")
        if not method:
            continue
        if filters and not matches_filters(record, filters):
            continue

        calls[method] += 1
        if "http.duration" in record:
            durations[method].append(record["http.duration"])
        status = record.get("http.status_code")
        if status and status >= 400:
            errors[method] += 1

    if not calls:
        print("No AWS API calls found.", file=sys.stderr)
        return

    print(f"{'Method':<45} {'Count':>6} {'Errors':>7} {'Avg ms':>8} {'Max ms':>8}")
    print("-" * 80)
    for method, count in calls.most_common():
        dur = durations.get(method, [])
        avg_ms = f"{sum(dur)/len(dur):.0f}" if dur else "-"
        max_ms = f"{max(dur):.0f}" if dur else "-"
        err = errors.get(method, 0)
        err_str = str(err) if err else ""
        print(f"{method:<45} {count:>6} {err_str:>7} {avg_ms:>8} {max_ms:>8}")

    print(f"\nTotal: {sum(calls.values())} calls across {len(calls)} methods")


@command("show_data_source_calls", "Show terraform data source reads with their AWS API calls")
def cmd_show_data_source_calls(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    ds_types = collections.Counter()
    req_ds = {}
    ds_api_calls = collections.defaultdict(collections.Counter)

    for record in read_records(source):
        tf_rpc = record.get("tf_rpc", "")
        ds_type = record.get("tf_data_source_type", "")
        req_id = record.get("tf_req_id", "")
        rpc_method = record.get("rpc.method", "")

        if ds_type and tf_rpc == "ReadDataSource":
            req_ds[req_id] = ds_type

        if ds_type and tf_rpc == "ReadDataSource" and record.get("@message") == "Received request":
            if filters and not matches_filters(record, filters):
                continue
            ds_types[ds_type] += 1

        if rpc_method and req_id in req_ds:
            ds_api_calls[req_ds[req_id]][rpc_method] += 1

    if not ds_types:
        print("No data source calls found.", file=sys.stderr)
        return

    print(f"{'Data Source Type':<45} {'Reads':>6}  API Calls")
    print("-" * 90)
    for ds_type, count in ds_types.most_common():
        api_summary = ", ".join(
            f"{m}({c})" for m, c in ds_api_calls[ds_type].most_common(5)
        ) if ds_api_calls[ds_type] else "-"
        print(f"{ds_type:<45} {count:>6}  {api_summary}")

    print(f"\nTotal: {sum(ds_types.values())} data source reads across {len(ds_types)} types")


@command("show_rpc_summary", "Show terraform provider RPC call summary (tf_rpc)")
def cmd_show_rpc_summary(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    rpcs = collections.Counter()

    for record in read_records(source):
        tf_rpc = record.get("tf_rpc")
        if not tf_rpc:
            continue
        if filters and not matches_filters(record, filters):
            continue
        rpcs[tf_rpc] += 1

    if not rpcs:
        print("No tf_rpc calls found.", file=sys.stderr)
        return

    print(f"{'TF RPC':<35} {'Count':>8}")
    print("-" * 45)
    for rpc, count in rpcs.most_common():
        print(f"{rpc:<35} {count:>8}")
    print(f"\nTotal: {sum(rpcs.values())} RPC calls")


@command("show_slow_calls", "Show slowest AWS API calls by duration")
def cmd_show_slow_calls(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []
    limit = args.limit

    calls = []
    for record in read_records(source):
        if "http.duration" not in record or "rpc.method" not in record:
            continue
        if filters and not matches_filters(record, filters):
            continue
        calls.append(record)

    calls.sort(key=lambda r: r.get("http.duration", 0), reverse=True)

    if not calls:
        print("No timed API calls found.", file=sys.stderr)
        return

    print(f"{'Method':<40} {'Duration':>10} {'Status':>7} {'Region':<15} {'Timestamp'}")
    print("-" * 100)
    for record in calls[:limit]:
        method = record.get("rpc.method", "?")
        dur = f"{record['http.duration']}ms"
        status = record.get("http.status_code", "")
        region = record.get("aws.region", "")
        ts = record.get("@timestamp", "")
        print(f"{method:<40} {dur:>10} {status:>7} {region:<15} {ts}")


@command("show_errors", "Show API calls that returned errors (HTTP >= 400)")
def cmd_show_errors(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    for record in read_records(source):
        status = record.get("http.status_code")
        if not status or status < 400:
            continue
        if filters and not matches_filters(record, filters):
            continue
        record = convert_xml_values(record) if xmltodict else record
        print(json.dumps(record, indent=2, ensure_ascii=False))


@command("show_resource_types", "Show resource types being planned/read with counts")
def cmd_show_resource_types(args):
    source = resolve_source(args)
    filters = parse_filters(args.filter) if args.filter else []

    resource_types = collections.Counter()
    data_source_types = collections.Counter()

    for record in read_records(source):
        if filters and not matches_filters(record, filters):
            continue
        rt = record.get("tf_resource_type", "")
        ds = record.get("tf_data_source_type", "")
        if rt:
            resource_types[rt] += 1
        if ds:
            data_source_types[ds] += 1

    if resource_types:
        print("Resource Types:")
        print(f"  {'Type':<45} {'Count':>6}")
        print("  " + "-" * 53)
        for rt, count in resource_types.most_common():
            print(f"  {rt:<45} {count:>6}")

    if data_source_types:
        if resource_types:
            print()
        print("Data Source Types:")
        print(f"  {'Type':<45} {'Count':>6}")
        print("  " + "-" * 53)
        for ds, count in data_source_types.most_common():
            print(f"  {ds:<45} {count:>6}")
