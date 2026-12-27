"""What the annotated video's side panel shows at a given time, from made-up reports."""
from footfall.panel import panel_at

MIN_VISIT_S = 3.0


def visit(start, end, track_id=1, start_cut=False, end_cut=False):
    return {"start_s": start, "end_s": end, "length_s": round(end - start, 2), "track_id": track_id,
            "cut_off": start_cut or end_cut, "cut_off_start": start_cut, "cut_off_end": end_cut}


def event(time, direction, door="door_1", track_id=9):
    return {"door": door, "direction": direction, "time_s": time, "track_id": track_id}


def report(events=(), visits=(), average=None, duration=30.0):
    return {"duration_s": duration, "events": list(events), "visits": list(visits),
            "entries": sum(e["direction"] == "entry" for e in events),
            "exits": sum(e["direction"] == "exit" for e in events),
            "counter_visits": len(visits), "average_visit_s": average}


def at(time, made_up):
    return panel_at(made_up, time, MIN_VISIT_S)


def rows(state):
    return [(row.clock, row.text) for row in state.rows]


def test_nothing_has_happened_yet():
    state = at(0, report([event(4, "entry")], [visit(5, 15)], average=10.0))
    assert (state.entries, state.exits, state.counter_visits, state.average) == (0, 0, 0, "-")
    assert state.rows == [] and state.timers == {}


def test_an_entry_and_an_exit_count_from_the_moment_they_happen():
    made_up = report([event(4, "entry"), event(9, "exit", "door_3")])
    assert (at(3.9, made_up).entries, at(4, made_up).entries) == (0, 1)
    assert (at(8.9, made_up).exits, at(9, made_up).exits) == (0, 1)
    assert rows(at(9, made_up)) == [("0:09", "Exit at door 3"), ("0:04", "Entry at door 1")]


def test_a_time_rounded_in_the_report_still_belongs_to_its_frame():
    assert at(5.6666, report([event(5.67, "entry")])).entries == 1
    assert at(5.6333, report([event(5.67, "entry")])).entries == 0


def test_a_visit_is_timed_from_its_start_and_counted_once_it_is_long_enough():
    made_up = report(visits=[visit(5, 15, track_id=7)], average=10.0)
    assert at(4.9, made_up).timers == {}
    assert at(5, made_up).timers == {7: "0 s"} and at(5, made_up).counter_visits == 0
    assert at(7.9, made_up).timers == {7: "2 s"} and at(7.9, made_up).counter_visits == 0
    assert at(7.9, made_up).rows == []
    assert at(8, made_up).timers == {7: "3 s"} and at(8, made_up).counter_visits == 1
    assert rows(at(8, made_up)) == [("0:05", "Counter visit started")]


def test_a_visit_joins_the_average_when_it_ends():
    made_up = report(visits=[visit(5, 15), visit(12, 17.5, track_id=2)], average=7.75)
    assert at(14.9, made_up).average == "-"
    assert at(15, made_up).average == "10.0 s"
    assert at(15, made_up).timers == {2: "3 s"}
    assert rows(at(15, made_up))[0] == ("0:15", "Visit ended, 10.0 s")
    assert at(17.5, made_up).average == "7.8 s"


def test_a_visit_under_way_at_the_start_is_at_least_and_left_out_of_the_average():
    made_up = report(visits=[visit(0, 6.29, track_id=3, start_cut=True)])
    assert at(4, made_up).timers == {3: "at least 4 s"}
    assert rows(at(4, made_up)) == [("0:00", "Already at the counter")]
    ended = at(6.29, made_up)
    assert rows(ended)[0] == ("0:06", "Visit ended, at least 6.2 s")   # rounded down: 6.3 would be untrue
    assert ended.average == "-" and ended.counter_visits == 1


def test_a_visit_still_going_at_the_end_is_at_least_and_never_ends():
    made_up = report(visits=[visit(20, 29.97, track_id=4, end_cut=True)])
    assert at(25, made_up).timers == {4: "5 s"}
    last = at(29.9666, made_up)
    assert last.timers == {4: "at least 9 s"}
    assert rows(last)[0] == ("0:29", "Still at the counter, at least 9.9 s")
    assert last.average == "-"


def test_a_visit_cut_off_because_tracking_stopped_near_the_end_keeps_its_length():
    made_up = report(visits=[visit(20, 28.6, track_id=4, end_cut=True)])
    assert at(29.9, made_up).timers == {4: "at least 8 s"}


def test_an_event_stays_new_for_a_second():
    made_up = report([event(4, "entry", "door_2")])
    assert at(4.5, made_up).new_events == [event(4, "entry", "door_2")]
    assert at(5.1, made_up).new_events == [] and at(3.9, made_up).new_events == []


def test_the_clock_and_progress():
    state = at(15.9, report())
    assert (state.clock, state.length, state.progress) == ("0:15", "0:30", 0.53)
    assert at(0, report(duration=75.0)).length == "1:15"


def test_the_last_frame_agrees_with_the_report():
    made_up = report(
        [event(1.11, "exit"), event(12.41, "entry"), event(29.95, "exit", "door_2")],
        [visit(0, 4.3, 1, start_cut=True), visit(5.03, 9.36, 2), visit(6.67, 26.3, 3),
         visit(26.9, 29.97, 4, end_cut=True)], average=11.98)
    last = at(899 / 30, made_up)
    assert (last.entries, last.exits, last.counter_visits) == (1, 2, 4)
    assert last.average == "12.0 s"
    assert len(last.rows) == 3 + 2 * 4
    times = [row.time_s for row in last.rows]
    assert times == sorted(times, reverse=True)
