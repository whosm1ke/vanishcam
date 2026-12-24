from vanishcam.i18n import Text
from vanishcam.notices import NoticeQueue

A, B, C = Text("notice.copied"), Text("notice.guard_on"), Text("notice.models_ready")


def shown(queue: NoticeQueue, seconds: float, start: float = 0.0) -> list[str]:
    """What appears one after another."""
    result, now = [], start
    while now < start + seconds:
        queue.tick(now)
        key = queue.current.key if queue.current else ""
        if not result or result[-1] != key:
            result.append(key)
        now += 0.1
    return result


def test_notices_that_come_together_are_all_shown():
    queue = NoticeQueue()
    for text in (A, B, C):
        queue.add(text, 0.0)
    assert shown(queue, 20.0) == [A.key, B.key, C.key, ""]


def test_new_notice_replaces_one_that_has_been_read():
    queue = NoticeQueue()
    queue.add(A, 0.0)
    queue.add(B, 3.0)
    assert queue.current is B


def test_same_kind_is_replaced_at_once():
    queue = NoticeQueue()
    queue.add(Text("notice.light", name="Candle"), 0.0)
    queue.add(Text("notice.light", name="Neon"), 0.2)
    assert str(queue.current) == "Light: Neon"
    assert shown(queue, 10.0, 0.3) == ["notice.light", ""]


def test_repeated_notice_waits_only_once():
    queue = NoticeQueue()
    for text in (A, B, B, B):
        queue.add(text, 0.0)
    assert shown(queue, 20.0) == [A.key, B.key, ""]
