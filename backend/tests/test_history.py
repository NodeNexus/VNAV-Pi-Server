from app.services.history import RANGES, Series


def test_average_per_step():
    series = Series(length=60, step=5)
    for time, cpu, temperature in [(100, 10, None), (102, 20, 50.0), (104, 30, None), (105, 99, 51.0)]:
        series.add(time, {"cpu": cpu, "temperature": temperature})
    first, second = series.points()
    assert (first["time"], first["cpu"], first["temperature"], first["memory"]) == (100, 20.0, 50.0, None)
    assert (second["time"], second["cpu"]) == (105, 99.0)


def test_a_whole_day_fits_and_older_is_dropped():
    all_series = {name: Series(*size) for name, size in RANGES.items()}
    start = 1_800_000_000
    for second in range(0, 25 * 3600, 2):
        for series in all_series.values():
            series.add(start + second, {"cpu": second % 100})
    for name, (length, step) in RANGES.items():
        points = all_series[name].points()
        assert len(points) == length / step
        assert points[-1]["time"] - points[0]["time"] == length - step
        assert start + 25 * 3600 - points[-1]["time"] <= step


def test_the_clock_is_set_back():
    series = Series(length=60, step=5)
    series.add(1000, {"cpu": 1})
    series.add(500, {"cpu": 2})
    assert [(p["time"], p["cpu"]) for p in series.points()] == [(500, 2.0)]
