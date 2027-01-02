"""실행: python -m unittest discover -s tests"""
import unittest
from pathlib import Path

import pandas as pd

from src import diagnosis as dx

DF = pd.read_csv(Path(__file__).parents[1] / "data" / "cvs.csv", encoding="utf-8-sig")
SINRIM5, Q = 3110869, 20262


class RealDataTest(unittest.TestCase):
    """원본에서 확인한 값. 데이터를 갱신하면 함께 고친다."""

    def test_sinrim5_card(self):
        r = dx.diagnose(DF, SINRIM5, Q)
        t = r["비중"].set_index("구분")
        self.assertEqual([round(t.loc[k, c], 1) for k in ("21~24시", "30대") for c in ("상권", "서울")],
                         [25.5, 16.3, 39.6, 28.9])
        self.assertTrue(t.loc["21~24시", "강점"])
        self.assertEqual(len(dx.strengths(r)), 2)
        self.assertEqual(r["1건당 수준"], "비슷")

    def test_sinrim5_jump_is_flagged(self):
        g = dx.diagnose(DF, SINRIM5, Q)["성장"]
        self.assertTrue(g["주의"])
        self.assertEqual([(a, b) for a, b, _ in g["급변"]], [(20252, 20253)])

    def test_every_area(self):
        states = pd.Series([dx.diagnose(DF, a, Q)["상태"] for a in DF[DF[dx.Q] == Q][dx.AREA]]).value_counts()
        self.assertEqual(states.to_dict(), {"진단": 653, "진단 불가": 614, "진단 보류": 2})


class RuleTest(unittest.TestCase):
    def row(self, night, rest):
        data = {c: 0 for c in [*dx.TIMES.values(), *dx.AGES.values()]}
        data |= {dx.TIMES["21~24시"]: night, dx.TIMES["11~14시"]: rest, dx.AGES["30대"]: night + rest, dx.STORES: 1}
        return pd.DataFrame([data])

    def test_same_share_but_different_amount(self):
        """밤 비중이 30%로 같아도 금액이 적은 상권은 강점이 아니다."""
        zero = {n: 1.0 for n in [*dx.TIMES, *dx.AGES]}
        seoul = {"시간대": dict.fromkeys(dx.TIMES, 20.0), "연령대": dict.fromkeys(dx.AGES, 100.0), "점포당": zero | {"21~24시": 40}}
        a = dx.compare(self.row(90, 210), seoul).set_index("구분").loc["21~24시"]
        b = dx.compare(self.row(30, 70), seoul).set_index("구분").loc["21~24시"]
        self.assertEqual((a["강점"], a["비중만"], b["강점"], b["비중만"]), (True, False, False, True))

    def test_follow_ups_change_with_jump(self):
        """1시간당 매출이 많은 시간을 고르고, 매출이 급변했으면 이유부터 묻는다."""
        table = pd.DataFrame({"기준": "시간대", "구분": list(dx.TIMES), "상권": [24, 10, 15, 11, 20, 20]})
        calm = dx.follow_ups({"비중": table, "성장": {"주의": False}, "분기": Q})
        jump = dx.follow_ups({"비중": table, "성장": {"주의": True}, "분기": Q})
        self.assertEqual(calm[1][0], "21~24시에 방문하기")
        self.assertNotEqual(calm[0], jump[0])
        self.assertEqual((len(calm), len(jump)), (3, 3))
        self.assertIn("20.0% ÷ 3시간 = 1시간당 6.7%", calm[1][2]["자료"])

    def test_crowd_ignores_teens(self):
        base = dict.fromkeys(dx.PEOPLE.values(), 100) | {dx.Q: Q, "상권_구분_코드": "A"}
        rows = [base | {dx.AREA: 1, dx.PEOPLE["10대"]: 900}, base | {dx.AREA: 2, dx.PEOPLE["60대 이상"]: 900}, base | {dx.AREA: 3}]
        df = pd.DataFrame(rows)
        self.assertIsNone(dx.crowd(df, 1, Q))
        self.assertEqual(dx.crowd(df, 2, Q)["구분"], "60대 이상")

    def test_every_segment_has_questions(self):
        self.assertEqual(set(dx.QUESTIONS), {*dx.TIMES, *dx.AGES})


if __name__ == "__main__":
    unittest.main()
