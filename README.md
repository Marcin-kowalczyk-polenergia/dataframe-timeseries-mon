# dataframe-timeseries-mon

Extract an ordered list of hourly readings from a pandas DataFrame, even when
the rows arrive out of order or the window crosses midnight. A monitoring job
can also record missing hours, take a snapshot of the input and render a text
or HTML status report.

## Installation

```sh
python -m pip install dataframe-timeseries-mon
```

With conda-forge, use `conda install -c conda-forge dataframe-timeseries-mon`.
Import the package as `dataframe_timeseries_mon` in Python.

This version requires Python 3.11 or newer. Version 1.0.2 supports Python 3.9
and 3.10. This release requires pandas 2.0 or later on PyPI and conda-forge.
If you need pandas 1.5, the last PyPI release supporting it is 1.0.3.
The conda-forge build of 1.0.3 already required pandas 2.0.

## Extract four hours across midnight

The input has readings for hours 0, 2 and 23. Ask for the four hours starting
at 23 and the missing 01:00 reading keeps its place in the result.

```python
import pandas as pd
from dataframe_timeseries_mon import df_to_ordered_window

readings = pd.DataFrame({
    "hour": [0, 2, 23],
    "power_kw": [10, 14, 8],
})
window = df_to_ordered_window(
    readings, hour_col="hour", value_col="power_kw",
    start_hour=23, num_hours=4, output="float", diag_enable=False,
)
print(window)  # [8.0, 10.0, nan, 14.0]
```

`diag_enable=False` is useful when you only need the list. Diagnostics are on
by default and expect a 24-row input. The output window is separately capped
at **six hours** by default. To request all 24, pass `num_hours=24` and
`OVERRIDE_TO_6HR=False`.

| To choose | Parameters |
| --- | --- |
| Which values to read | `value_col` accepts a column name or a zero-based column position. |
| Where the hours come from | Supply `hour_col` for explicit labels. With no hour column, the default recognizes a datetime index or a unique integer index in range. Set `use_index_as_hour=True` to choose the index explicitly. For row positions, pass `use_index_as_hour=False` and set `base_hour` to the hour of the first row. |
| How the window wraps | `start_hour` wraps modulo `period` (default 24). `fill_missing` supplies the value for an absent hour before output conversion. |
| How values are converted | `output="auto"` preserves booleans, recognizes yes/no and true/false strings, and treats numeric 0/1 as booleans when the entire non-null column is binary. Use `"float"` for numeric output or `"raw"` for original values. |
| What to do on conversion failure | `invalid="nan"` is the default. Choose `"keep"` to retain the input or `"raise"` to propagate the error. |

## Turn a missing hour into a monitoring signal

With the same `readings` DataFrame, enable hour coverage checks and give the
diagnostic a stable name. Here we expect a partial input, so we disable the
24-row check. The missing hour still triggers the diagnostic.

```python
import os
import dataframe_timeseries_mon as dtm

dtm.df_to_ordered_window(
    readings, hour_col="hour", value_col="power_kw", start_hour=23, num_hours=4,
    diag_expected_rows=None, diag_strict_hours_coverage=True,
    diag_namespace="METER", diag_name="POWER", portfolio_env_var=None,
    diag_dump_df_on_alarm=False,
)
print(os.environ["PBM_TRAP_METER_POWER_DFWIN"])   # ALRM
print(os.environ["PBM_CACHE_PCPOL_OZE_OVERALL"])  # CAUT
```

The first key describes this call. Its `_D` companion contains diagnostic
detail. Supplying both `diag_namespace` and `diag_name` lets later calls update
the same diagnostic. By default the name is generated per call. The second
key is the portfolio status consumed by monitoring. By
default the bridge writes a caution for both `(PCPOL, OZE)` and `(PCAGR, OZE)`.
Use `alert_bridge_enable=False` to keep diagnostics local to their own keys.
For a strict timestamp axis, pass `diag_time_col` with the timestamp column.
The default hourly check starts at midnight and checks order, duplicates and gaps.
Both `"h"` and the older `"H"` are accepted in `diag_time_freq`.

For routing, `alert_bridge_targets` adds explicit portfolio/kind pairs.
`alert_bridge_pfs` and `alert_bridge_kinds` add all combinations of their
values. To use only one standard pair such as `("PCPOL", "OZE")`, supply it
as a one-element list and set both `alert_bridge_include_default_fanout=False`
and `alert_bridge_include_env_pf=False`. Empty or unrecognized routes fall
back to the standard portfolios unless explicitly allowed.

## Take a snapshot and render a report

This standalone example records a healthy reading for one portfolio and
checks the same portfolio and data kind. A missing cache is itself a caution
when `include_caut=True`, so choose the groups your job actually populates.

```python
import pandas as pd
import dataframe_timeseries_mon as dtm

sample = pd.DataFrame({"position": [12.5]})
dtm.external_reset(iter_tag="meter-run")
with dtm.external_passthru(stage="meter"):
    message, overall = dtm.snapshot_cache_log(
        pf="PCPOL", kind="OZE", df=sample,
        col_specs=[("position", ("position",))],
        status="OK", desc="Meter reading received", log_always=False,
    )

groups = {"pfs": ("PCPOL",), "kinds": ("OZE",)}
print(overall, dtm.any_alarm(**groups))  # OK False in a fresh process
report = dtm.build_post_text_from_cache(**groups, as_html=False)
```

`external_reset` starts the iteration and clears helper alarms by default.
An exception inside `external_passthru` records the stage and propagates to
the caller. `alarm_passthru` is the legacy backstop. `snapshot_cache_log`
returns the formatted message and overall status. Built-in column
specifications include `COL_SPECS_OZE` and `COL_SPECS_RB`.

Use `as_html=True, html_doc=True` for a complete HTML report. The CLI can
read the same state if it inherits the environment of the process that wrote
it. A new shell has its own environment.

```sh
python -m dataframe_timeseries_mon.cli --text
python -m dataframe_timeseries_mon.cli --html --html-doc
```

## Monitoring variables

| Environment variable | Purpose |
| --- | --- |
| `PBM_TRAP_{PF}_{KIND}` and its `_D` key | Input status and description for a portfolio and data kind. `PBM_TRAP_PORTFOLIO` supplies optional portfolio context. |
| `PBM_CACHE_{PF}_{KIND}_*` | Last computed status (`OVERALL`), time (`TS`), trap state (`TRAP`), description (`DESC`) and data (`DATA`). |
| `PBM_LAST_{PF}_{KIND}_*` and `PBM_HELPER_LAST_{PF}_{KIND}_*` | Snapshot or helper-alarm text (`TEXT`) and timestamp (`TS`). |
| `PBM_EXTERNAL_*` | Iteration (`ITER`), state (`STATE`), last exception or recovery text (`LAST_TEXT`) and timestamp (`LAST_TS`). Legacy `PBM_DRIVEBY_*` keys mirror the external channel. |
| `PBM_DATA_TIME_MODE` | `omit` (default) omits time columns from snapshots, `hm` renders hours and minutes, and other values keep their string representation. |
| `PBM_POST_FORMAT` and `PBM_POST_HTML_DOC` | Default report format and document wrapping. Set them to `text` and `0` for plain output, or pass explicit options to the API or CLI. |

## Existing scripts and unpacked installations

`df_to_ordered_window` and `df_to_ordered_window_API` refer to the same
function. The original top-level modules still ship alongside the wrapper.

```python
from PBM_SUPPORT_DF_WINDOW import df_to_ordered_window_API
import alerting_subsystem
```

When running directly from an unpacked source archive, put its `src/`
directory on the import path and install pandas in that environment. Keep
both top-level modules and the `dataframe_timeseries_mon/` directory together.

## Project links

[PyPI](https://pypi.org/project/dataframe-timeseries-mon/) ·
[Source](https://github.com/Marcin-kowalczyk-polenergia/dataframe-timeseries-mon) ·
[Issues](https://github.com/Marcin-kowalczyk-polenergia/dataframe-timeseries-mon/issues) ·
[Changelog](https://github.com/Marcin-kowalczyk-polenergia/dataframe-timeseries-mon/blob/main/CHANGELOG.md) ·
[MIT license](https://github.com/Marcin-kowalczyk-polenergia/dataframe-timeseries-mon/blob/main/LICENSE)

Report Python or CLI issues upstream. For conda recipe and build changes, see
the [conda-forge feedstock](https://github.com/conda-forge/dataframe-timeseries-mon-feedstock).

For maintainers, Release Please collects changes on `main`. The release workflow
tests installed distributions and publishes the tagged artifacts to PyPI with
Trusted Publishing. In **Test and release → Run workflow**, leave the tag empty
for a test run or select `main` and enter an existing release tag to retry publication.
