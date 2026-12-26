"""Check that the public modules load from the supplied unpacked source tree."""

import sys
from importlib import import_module
from pathlib import Path

src = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(src))
package = import_module("dataframe_timeseries_mon")

for module in (package, package.alerting.raw, package.df_window.raw):
    location = Path(module.__file__).resolve()
    if not location.is_relative_to(src):
        raise SystemExit(f"{module.__name__} loaded from {location}, expected it under {src}")
