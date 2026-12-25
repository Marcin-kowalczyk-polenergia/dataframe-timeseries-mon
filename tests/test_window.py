import pandas as pd
from dataframe_timeseries_mon import df_to_ordered_window_API


def test_window_wraps_at_midnight():
    frame = pd.DataFrame({"hour": range(24), "value": range(100, 124)})
    result = df_to_ordered_window_API(
        df=frame, hour_col="hour", value_col="value", start_hour=23, num_hours=3,
        diag_enable=False,
    )
    assert result == [123, 100, 101]


def test_window_aligns_unordered_hours_and_fills_only_the_gap():
    frame = pd.DataFrame({"hour": [10, 7, 8], "value": [110, 107, 108]})
    result = df_to_ordered_window_API(
        df=frame, hour_col="hour", value_col="value", start_hour=8, num_hours=3,
        fill_missing=-1, diag_enable=False,
    )
    assert result == [108, -1, 110]
