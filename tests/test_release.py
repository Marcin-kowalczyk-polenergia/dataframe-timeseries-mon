import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import distribution
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
import pytest
import PBM_SUPPORT_DF_WINDOW as core
import alerting_subsystem
import dataframe_timeseries_mon as dtm

pytestmark = [pytest.mark.filterwarnings("error::FutureWarning"),
              pytest.mark.filterwarnings("error::DeprecationWarning")]


def frame():
    return pd.DataFrame({"time": pd.date_range("2026-01-01", periods=24, freq="h"),
                         "power": range(100, 124)})


@pytest.mark.parametrize("options", [{}, {"diag_time_freq": "H"}, {"diag_time_freq": "h"}])
def test_public_diagnostics(options):
    log = Mock()
    with patch.dict(os.environ):
        result = dtm.df_to_ordered_window(frame(), value_col="power", start_hour=2,
            num_hours=3, diag_time_col="time", alert_bridge_enable=False,
            diag_dump_df_on_alarm=False, logger=log, **options)
    assert result == [102, 103, 104]
    assert "[DF_PRE] status=OK" in str(log.warning.call_args_list)
    log.error.assert_not_called()


@pytest.mark.parametrize("freq", [None, "H", "h", "15min"])
def test_valid_axis(freq):
    df = frame()
    if freq == "15min":
        df["time"] = pd.date_range("2026-01-01", periods=24, freq=freq)
    kwargs = {} if freq is None else {"freq": freq}
    assert core._time_axis_status(df, "time", **kwargs) == (True, "TIME_OK")


@pytest.mark.parametrize("case", ["EMPTY_DF", "ROWCOUNT", "MISSING_COLUMN", "BAD_TIMESTAMP_PARSE",
                                  "DUPLICATE_TIMESTAMPS", "NOT_SORTED", "GAP_OR_SHIFT"])
def test_reject_bad_axis(case):
    df = frame()
    if case == "EMPTY_DF":
        df = df.iloc[:0]
    elif case == "ROWCOUNT":
        df = df.iloc[:-1]
    elif case == "MISSING_COLUMN":
        del df["time"]
    elif case == "BAD_TIMESTAMP_PARSE":
        df["time"] = df.time.astype(str)
        df.loc[5, "time"] = "invalid"
    elif case == "DUPLICATE_TIMESTAMPS":
        df.loc[5, "time"] = df.loc[4, "time"]
    elif case == "NOT_SORTED":
        df = df.iloc[::-1]
    else:
        df.loc[23, "time"] = datetime(2026, 1, 2)
    ok, detail = core._time_axis_status(df, "time")
    assert not ok and detail.startswith("TIME_" + case)


def test_utc_name(monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is timezone.utc
            return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)
    monkeypatch.setattr(core, "datetime", Clock)
    name = core._fresh_diag_name(None, value_col="power", hour_col=None)
    assert re.search(r"_20260102T030405Z_[0-9A-F]{4}$", name)


def test_distribution():
    dist = distribution("dataframe-timeseries-mon")
    assert Path(dist.locate_file("dataframe_timeseries_mon/__init__.py")).resolve() == Path(dtm.__file__).resolve()
    assert dtm.df_window.raw is core
    assert dtm.alerting.raw is alerting_subsystem
    assert dtm.df_to_ordered_window is core.df_to_ordered_window_API


def test_unpacked_imports():
    src = Path(__file__).resolve().parents[1] / "src"
    subprocess.run([sys.executable, "-I", "-c", """
import sys
from pathlib import Path
src = Path(sys.argv[1])
sys.path.insert(0, str(src))
import dataframe_timeseries_mon as dtm
for module in (dtm, dtm.alerting.raw, dtm.df_window.raw):
    assert src in Path(module.__file__).resolve().parents
""", str(src)], check=True)
