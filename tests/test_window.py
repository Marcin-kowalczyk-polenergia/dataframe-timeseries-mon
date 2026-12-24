import pandas as pd
from dataframe_timeseries_mon import df_to_ordered_window_API


def test_window_wraps_at_midnight():
    frame = pd.DataFrame({"hour": range(24), "value": range(100, 124)})
    result = df_to_ordered_window_API(
        df=frame, hour_col="hour", value_col="value", start_hour=23, num_hours=3,
        diag_enable=False,
    )
    assert result == [123, 100, 101]
