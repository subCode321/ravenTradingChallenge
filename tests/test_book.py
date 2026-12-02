from collector.book import DepthEvent, OrderBook, Result, Rule


def ev(U, u, pu=None, b=(), a=()):
    return DepthEvent(U, u, pu, [list(x) for x in b], [list(x) for x in a])


SNAP_B = [["100.0", "1"], ["99.0", "2"]]
SNAP_A = [["101.0", "3"], ["102.0", "4"]]


# ---------------------------------------------------------------- spot rules

def test_spot_sync_drops_stale_and_bridges():
    book = OrderBook(Rule.SPOT)
    assert book.on_event(ev(5, 8)) is Result.BUFFERED          # entirely before the snapshot
    assert book.on_event(ev(9, 12, b=[("100.0", "5")])) is Result.BUFFERED   # straddles id 10
    assert book.on_snapshot(10, SNAP_B, SNAP_A) is Result.SYNCED
    assert book.live and book.update_id == 12
    assert book.bids[100.0] == 5.0                            # the straddling event was applied
    assert book.on_event(ev(13, 13, a=[("101.0", "0")])) is Result.APPLIED
    assert 101.0 not in book.asks                              # qty 0 removes the level


def test_spot_snapshot_older_than_first_event_is_rejected():
    book = OrderBook(Rule.SPOT)
    book.on_event(ev(50, 55))
    assert book.on_snapshot(40, SNAP_B, SNAP_A) is Result.SNAPSHOT_TOO_OLD
    assert book.buffered == 1                                  # buffer kept for the retry
    assert book.on_snapshot(52, SNAP_B, SNAP_A) is Result.SYNCED


def test_spot_missed_event_is_a_gap():
    book = OrderBook(Rule.SPOT)
    book.on_event(ev(10, 11))
    book.on_snapshot(10, SNAP_B, SNAP_A)
    assert book.on_event(ev(14, 15)) is Result.GAP             # 12..13 never arrived
    assert not book.live and book.awaiting_snapshot and not book.bids


def test_spot_old_event_after_sync_is_ignored():
    book = OrderBook(Rule.SPOT)
    book.on_event(ev(10, 11))
    book.on_snapshot(10, SNAP_B, SNAP_A)
    assert book.on_event(ev(9, 10)) is Result.IGNORED


def test_spot_waits_when_buffer_is_all_stale():
    book = OrderBook(Rule.SPOT)
    book.on_event(ev(1, 3))
    assert book.on_snapshot(5, SNAP_B, SNAP_A) is Result.WAITING
    assert book.on_event(ev(4, 5)) is Result.IGNORED
    assert book.on_event(ev(6, 7)) is Result.APPLIED and book.live


# ------------------------------------------------------------- futures rules

def test_futures_sync_and_pu_chain():
    book = OrderBook(Rule.FUTURES)
    book.on_event(ev(1, 4, pu=0))                              # u < lastUpdateId: dropped
    book.on_event(ev(5, 10, pu=4, b=[("100.0", "7")]))         # U <= 8 <= u: bridges
    assert book.on_snapshot(8, SNAP_B, SNAP_A) is Result.SYNCED
    assert book.bids[100.0] == 7.0 and book.update_id == 10
    assert book.on_event(ev(11, 12, pu=10)) is Result.APPLIED
    assert book.on_event(ev(13, 15, pu=11)) is Result.GAP      # pu must equal previous u (12)


def test_futures_event_with_u_equal_to_snapshot_bridges():
    book = OrderBook(Rule.FUTURES)
    book.on_event(ev(6, 8, pu=5))
    assert book.on_snapshot(8, SNAP_B, SNAP_A) is Result.SYNCED


def test_futures_first_event_after_snapshot_must_cover_it():
    book = OrderBook(Rule.FUTURES)
    book.on_event(ev(20, 25, pu=19))
    assert book.on_snapshot(10, SNAP_B, SNAP_A) is Result.GAP  # 11..19 missing


def test_removing_unknown_level_is_fine_and_top_is_sorted():
    book = OrderBook(Rule.FUTURES)
    book.on_event(ev(8, 9, pu=7, b=[("50.0", "0")], a=[("103.0", "1")]))
    book.on_snapshot(8, SNAP_B, SNAP_A)
    bp, bq, ap, aq = book.top(10)
    assert bp == [100.0, 99.0] and bq == [1.0, 2.0]
    assert ap == [101.0, 102.0, 103.0] and aq == [3.0, 4.0, 1.0]
    assert not book.crossed()
