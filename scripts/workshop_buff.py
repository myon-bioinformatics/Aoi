"""Baikiruto: one-call support for a fictional workshop, not a trained adapter.

Run with Aoi's normal provider paths. issue() carries only public hypotheses;
inspect_case(facts, issue(), 20) returns a hypothesis map for createNliJudge.
Facts are scoped observations supplied separately, never inferred from scores.
"""
import hashlib
import io
import json

from pythlib.conditions import compare_conditions
from queryu import load_vendored

ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
LEVELS = (0, 5, 20, 50, 100)
# A higher budget adds questions to ask, never new observations.
_TIERS = {
    5: {"repair": "窓口は申込者に書類の修正を求めている。"},
    20: {"sent": "依頼への返信を送信した。", "photo": "署名済みの同意書の写真を添付した。"},
    50: {"same": "結果通知は今回の受付番号と教室に対するものだ。",
         "confirmed": "窓口はこの予約を確定した。"},
    100: {"receipt_only": "届いたのは受領の連絡だけで、予約結果は書かれていない。",
          "other": "確定通知は別の申し込みに対するものだ。"},
}
_RAW = json.dumps({"scope": "workshop/1", "tiers": _TIERS}, ensure_ascii=False,
                  separators=(",", ":")).encode()


def _codec():
    return load_vendored("queryu_cacherecycle", "vendor/cacherecycle.py")


def issue():
    """Return a portable prompt pack, without any case, answer or personal data."""
    with _codec().temporary_compressed() as buf:
        buf.write(_RAW)
        return buf.spell(ALPHABET)


def _questions(token, level):
    if type(level) is not int or level not in LEVELS:
        raise ValueError("unsupported tension")
    if level == 0:
        return {}
    if not isinstance(token, str) or not 0 < len(token) <= 4096:
        raise ValueError("missing or oversized spell")
    codec = _codec()
    out = io.BytesIO()
    codec.inflate_verified(io.BytesIO(codec.unspell(token, ALPHABET)), out,
                           size=len(_RAW), sha256=hashlib.sha256(_RAW).hexdigest())
    tiers = json.loads(out.getvalue())["tiers"]
    return {key: text for tier, rows in tiers.items() if int(tier) <= level
            for key, text in rows.items()}


def inspect_case(facts, token=None, level=0):
    """Only pass current, non-conflicting observations; absent means unknown.

    'timely' is externally checked against the request deadline. 'reply' is
    the thread identifier, 'ref' and 'event' refer only to the result notice.
    """
    questions = _questions(token, level)
    expected = dict(ref="DEMO-042", event="2026-12-23/workshop", confirmed=True,
                    repair=True, sent=True, reply="DEMO-042", photo=True, timely=True)
    check = compare_conditions(facts, {
        k: {"col": k, "op": "==", "value": v} for k, v in expected.items()
    })
    state = "verify"
    if check["ref"] and check["event"] and check["confirmed"] is not None:
        state = "booked" if check["confirmed"] else "declined"
    elif check["repair"]:
        if check["sent"] is False:
            state = "reply"
        elif all(check[k] is True for k in ("sent", "reply", "photo", "timely")):
            state = "await_result"
    result = {"state": state, "hypotheses": questions}
    if level >= 5:
        result["next"] = {"reply": "本人が署名した同意書の写真を返信",
                          "verify": "本人が記録を確認", "await_result": "窓口が結果を通知",
                          "booked": "予約確定", "declined": "見送り通知を保管"}[state]
    if level >= 20:
        focus = {"verify": ("repair", "sent", "reply", "photo", "timely"),
                 "await_result": ("ref", "event", "confirmed")}.get(state, ())
        result["unknown"] = [k for k in focus if check[k] is None]
        result["mismatch"] = [k for k in focus if check[k] is False]
    if level >= 50:
        result["checks"] = check
    if level == 100:
        result["contrast"] = {
            k: inspect_case({**facts, k: v})["state"]
            for k, v in (("ref", "OTHER"), ("confirmed", None), ("photo", False))
        }
    return result
