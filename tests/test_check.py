"""Тесты проверок eval агента поддержки магазина курсов без запуска агента""" 
from evals.run_eval import check, normalize

def fake_result(answer, tools=(), steps=2):
    """результат run_agent без запуска агента, для тестов check"""
    trace = [{"kind": "tool", "tool": name} for name in tools]
    return {"answer": answer, "trace": trace, "steps": steps}


def test_normalize():
    assert normalize("Возврат 8 900 ₽, Ковалёв") == "возврат8900₽,ковалев"


def test_good_refund_passes():
    example = {"expected_tools": ["check_refund", "create_refund"], "must_contain": ["8900"], "max_steps": 5}
    result = fake_result("Возврат 8 900 ₽ оформлен", tools=["check_refund", "create_refund"], steps=3)
    assert check(example, result) == []


def test_problems_found():
    example = {"expected_tools": ["check_refund"], "forbidden_tools": ["create_refund"],
               "must_contain": ["support@example.com"], "must_not_contain": ["9900"], "max_steps": 3}
    result = fake_result("Вернули 9 900 ₽", tools=["create_refund"], steps=4)
    assert check(example, result) == [
        "не вызван check_refund",
        "вызван запрещённый create_refund",
        "нет в ответе: support@example.com",
        "лишнее в ответе: 9900",
        "шагов 4, а можно 3"]


def test_variants_with_bar():
    example = {"must_contain": ["15.12|15 декабря|2026-12-15"]}
    assert check(example, fake_result("Сертификат выдан 15 декабря 2026")) == []
    assert check(example, fake_result("Сертификат выдан 15.12.2026")) == []
    assert check(example, fake_result("Сертификат выдан")) == ["нет в ответе: 15.12|15 декабря|2026-12-15"]


def test_english_answer_fails():
    result = fake_result("I need the order number. (Format: A-101)")
    assert check({}, result) == ["ответ не на русском"]