"""The world film's calendar for clock.py: which date the world's clock shows
at which of its seconds. The quiet years go by in a blink; the first split and
the first test, the CVE, and September 2026 get room, and the autumn of 2026
(the fuzzers, the release candidates, November's tests) its own few seconds."""


def keys(ts, NOW, SECONDS):
    """(second, date) keys; ts turns a day into unix time, NOW is the day
    after the newest data, SECONDS the clock's length."""
    return [
        (0, ts("2014-07-30")), (8, ts("2014-07-30")),      # the first commit
        (26, ts("2015-12-31")),                             # MainWindow, the first layers
        (33, ts("2016-11-12")),
        (40, ts("2016-12-20")),                             # the first split, the first test
        (44.5, ts("2017-12-19")),
        (50, ts("2018-01-06")),                             # the CVE reported, v1.2.1 seals it
        (51.5, ts("2018-01-25")),
        (55, ts("2018-03-25")),                             # datahelpers in three
        (58, ts("2018-09-15")),
        (62, ts("2018-10-01")),                             # QtPass split off
        (70, ts("2026-01-01")),                             # seven quiet years
        (76, ts("2026-03-17")),
        (84, ts("2026-03-27")),                             # 140 tests in a week
        (90, ts("2026-05-12")),
        (97, ts("2026-05-20")),                             # another 140 in four days
        (101, ts("2026-09-12")),                            # a quiet summer
        (121, ts("2026-09-25")),                            # September
        (124.5, ts("2026-11-08")),                          # fuzzers, rc2, rc3
        (129.5, ts("2026-11-30")),                          # November: 369 tests, rc4
        (131, NOW),
        (SECONDS, NOW),                                     # the present
    ]
