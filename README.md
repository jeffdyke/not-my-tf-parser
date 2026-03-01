# tf-trace-parser

Parse and analyze OpenTofu/Terraform JSON trace logs (`TF_LOG=json`).

Reads newline-delimited JSON trace output, converts embedded XML values to
JSON, and provides commands for summarizing AWS API calls, Terraform RPC
operations, data source reads, slow calls, errors, and more.

## Installation

```bash
pip install -e .
```

To enable the `convert` command (XML-to-JSON conversion), install with the
`xml` extra:

```bash
pip install -e '.[xml]'
```

## Generating a trace log

Set `TF_LOG=json` and redirect stderr to a file before running `tofu plan`
or `tofu apply`:

```bash
TF_LOG=json tofu plan 2>trace-last.log
```

## Usage

```
tf-trace-parser <command> [logfile] [options]
```

Every command accepts a log file path as an argument or reads from stdin:

```bash
tf-trace-parser show_api_calls trace-last.log
cat trace-last.log | tf-trace-parser show_api_calls
```

## Commands

### show_api_calls

Summarize AWS API calls with counts, error rates, and latency.

```bash
tf-trace-parser show_api_calls trace-last.log
```

```
Method                                         Count  Errors   Avg ms   Max ms
--------------------------------------------------------------------------------
DescribeSecurityGroups                            50              151      252
DescribeAlarms                                    48              125      233
ListTagsForResource                               48               47       68
DescribeInstanceAttribute                         32              228      338
DescribeSubnets                                   16              230      287
DescribeVpcs                                      10              158      412
DescribeInstances                                  8              187      196
DescribeInstanceTypes                              8               64       67
DescribeTags                                       8              119      155
DescribeVolumes                                    8              126      156
DescribeInstanceCreditSpecifications               8               81      139
GetHostedZone                                      8              339      369
ListResourceRecordSets                             8               59       63
DescribeVpcAttribute                               6               95      115
GetInstanceUefiData                                6       2       64       68
GetCallerIdentity                                  4              180      324
DescribeImages                                     4              480      524
GetSerialConsoleAccessStatus                       2              300      300
DescribeRouteTables                                2              106      106
DescribeInternetGateways                           2              257      257

Total: 286 calls across 20 methods
```

### show_data_source_calls

Show Terraform data source reads and which AWS API calls they trigger.

```bash
tf-trace-parser show_data_source_calls trace-last.log
```

```
Data Source Type                               Reads  API Calls
------------------------------------------------------------------------------------------
aws_security_group                                24  DescribeSecurityGroups(48)
aws_subnet                                         7  DescribeSubnets(14)
cloudinit_config                                   4  -
aws_ami                                            2  GetInstanceUefiData(6), DescribeImages(4)
aws_vpc                                            1  DescribeVpcAttribute(6), DescribeVpcs(2), DescribeRouteTables(2)
aws_caller_identity                                1  GetCallerIdentity(2)
aws_subnets                                        1  DescribeSubnets(2)
aws_security_groups                                1  DescribeSecurityGroups(2)
aws_internet_gateway                               1  DescribeInternetGateways(2)

Total: 42 data source reads across 9 types
```

### show_rpc_summary

Summarize Terraform provider RPC calls (`tf_rpc` field).

```bash
tf-trace-parser show_rpc_summary trace-last.log
```

```
TF RPC                                 Count
---------------------------------------------
GetProviderSchema                       3574
GetMetadata                             1282
ReadDataSource                           534
ValidateDataSourceConfig                 487
ReadResource                             458
ValidateResourceTypeConfig               376
PlanResourceChange                       264
UpgradeResourceState                     198
PrepareProviderConfig                     73
ConfigureProvider                         27
Configure                                 13

Total: 7286 RPC calls
```

### show_slow_calls

List the slowest AWS API calls by duration.

```bash
tf-trace-parser show_slow_calls trace-last.log -n 10
```

```
Method                                     Duration  Status Region          Timestamp
----------------------------------------------------------------------------------------------------
DescribeImages                                524ms     200 us-east-1       2026-02-28T18:03:08.190162-05:00
DescribeImages                                436ms     200 us-east-1       2026-02-28T18:03:08.102464-05:00
DescribeVpcs                                  412ms     200 us-east-1       2026-02-28T18:03:08.076956-05:00
GetHostedZone                                 369ms     200 us-east-1       2026-02-28T18:03:12.049776-05:00
GetHostedZone                                 366ms     200 us-east-1       2026-02-28T18:03:12.050340-05:00
DescribeInstanceAttribute                     338ms     200 us-east-1       2026-02-28T18:03:10.585915-05:00
GetCallerIdentity                             324ms     200 us-east-1       2026-02-28T18:03:07.626746-05:00
GetHostedZone                                 316ms     200 us-east-1       2026-02-28T18:03:11.989158-05:00
GetHostedZone                                 305ms     200 us-east-1       2026-02-28T18:03:11.979054-05:00
GetSerialConsoleAccessStatus                  300ms     200 us-east-1       2026-02-28T18:03:07.967672-05:00
```

### show_errors

Print full JSON records for API calls that returned HTTP status >= 400.

```bash
tf-trace-parser show_errors trace-last.log
```

```json
{
  "@level": "debug",
  "@message": "HTTP Response Received",
  "http.status_code": 400,
  "rpc.method": "GetInstanceUefiData",
  "http.response.body": {
    "Response": {
      "Errors": {
        "Error": {
          "Code": "InvalidInstanceID.Malformed",
          "Message": "The instance ID 'ami-04680790a315cd58d' is malformed"
        }
      }
    }
  }
}
```

### show_resource_types

Count Terraform resource types and data source types seen in the log.

```bash
tf-trace-parser show_resource_types trace-last.log
```

```
Resource Types:
  Type                                           Count
  -----------------------------------------------------
  aws_cloudwatch_metric_alarm                      763
  aws_instance                                     192
  aws_route53_record                               149
  aws_ec2_serial_console_access                     36
  aws_ebs_volume                                     8
  aws_volume_attachment                              8
  ...

Data Source Types:
  Type                                           Count
  -----------------------------------------------------
  aws_security_group                               480
  aws_subnet                                       140
  cloudinit_config                                  116
  aws_ami                                           48
  ...
```

### filter

Output full JSON records matching one or more `field=regex` filters.

```bash
tf-trace-parser filter trace-last.log -f 'tf_rpc=ReadDataSource' '@level=debug'
```

Use `--indent 2` for pretty-printed output:

```bash
tf-trace-parser filter trace-last.log -f 'rpc.method=^Describe' --indent 2
```

### convert

Convert embedded XML values in trace records to JSON (requires `xmltodict`).

```bash
tf-trace-parser convert trace-last.log
cat trace-last.log | tf-trace-parser convert
```

## Filtering

All commands accept `--filter` / `-f` to narrow results. Filters are
`field=regex` pairs that match against top-level JSON fields. Multiple
filters are ANDed together.

```bash
# Only Describe* API calls
tf-trace-parser show_api_calls trace-last.log -f 'rpc.method=^Describe'

# Only debug-level ReadDataSource records
tf-trace-parser filter trace-last.log -f 'tf_rpc=ReadDataSource' '@level=debug'

# API calls to a specific region
tf-trace-parser show_slow_calls trace-last.log -f 'aws.region=us-east-2'
```

## Options

| Option | Short | Description |
|---|---|---|
| `--filter` | `-f` | One or more `field=regex` filters (ANDed) |
| `--indent` | | JSON indentation level (default: compact) |
| `--limit` | `-n` | Max rows for `show_slow_calls` (default: 25) |

## Requirements

- Python >= 3.9
- `xmltodict` (optional, only needed for the `convert` command)
