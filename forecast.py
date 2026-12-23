"""14-day demand forecast: smoothed level × weekday pattern.

Fitted on the most recent 8 weeks, scored on 6 held-out fortnights against
the naïve baseline of repeating last week.
"""
import numpy as np
import pandas as pd

HORIZON = 14   # days ahead
WINDOW = 56    # days of history behind each forecast
ALPHA = 0.15   # how quickly the level follows new sales
TESTS = 6      # past fortnights used to score the model


def _fit_predict(sales, weekday, future_weekday):
    sales, weekday = sales[-WINDOW:], weekday[-WINDOW:]
    pattern = np.array([sales[weekday == d].mean() for d in range(7)]) / sales.mean()
    deseasonalised = sales / pattern[weekday]
    level = deseasonalised[:14].mean()
    for val in deseasonalised[14:]:
        level += ALPHA * (val - level)
    return level * pattern[future_weekday]


def forecast(series):
    """Return (table, model_miss, naïve_miss) from a daily-sales series.

    table: DataFrame with date, forecast, low, high.  The band covers 80% of
    the actual/predicted ratios from testing.  Misses are |actual − predicted|
    summed, divided by total units sold.
    """
    series = series.asfreq("D").fillna(0)
    sales = series.to_numpy(float)
    weekday = series.index.day_of_week.to_numpy()

    ratios = []
    model_miss = naive_miss = units = 0
    for k in range(TESTS, 0, -1):
        cut = len(sales) - k * HORIZON
        actual = sales[cut:cut + HORIZON]
        predicted = _fit_predict(sales[:cut], weekday[:cut], weekday[cut:cut + HORIZON])
        naive = np.tile(sales[cut - 7:cut], HORIZON // 7)
        ratios.extend(actual / predicted)
        model_miss += abs(actual - predicted).sum()
        naive_miss += abs(actual - naive).sum()
        units += actual.sum()

    days = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=HORIZON)
    predicted = _fit_predict(sales, weekday, days.day_of_week.to_numpy())
    low, high = np.quantile(ratios, [0.1, 0.9])
    table = pd.DataFrame({"date": days, "forecast": predicted, "low": predicted * low, "high": predicted * high})
    return table, model_miss / units, naive_miss / units
