"""Rules the win-probability model must never break, checked over every state it can reach."""
import glob, json, os, pickle, sys, unittest
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import ballsim as B, challenger as H, scorecard

C = pickle.load(open(os.path.join(ROOT, "data", "cache.pkl"), "rb"))
MODEL = C["final"]


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.V, cls.U = {}, {}
        for env in (120, 165, 200, 240):            # 120 and 240 lie outside anything seen so far
            k = B.anchor(MODEL.coef[0], env)
            cls.V[env] = B.solve_chase(MODEL.coef[1], env, k); cls.U[env] = B.solve_first(MODEL.coef[0], env, cls.V[env], k)

    def test_always_a_probability(self):
        for T in list(self.V.values()) + list(self.U.values()):
            self.assertTrue(np.isfinite(T).all()); self.assertGreaterEqual(T.min(), 0); self.assertLessEqual(T.max(), 1 + 1e-9)

    def test_finished_matches(self):
        for V in self.V.values():
            self.assertTrue((V[:, :, 0] == 1).all(), "target reached is a win")
            self.assertTrue((V[0, 1:, 2:] == 0).all(), "no balls left is a loss"); self.assertTrue((V[1:, 0, 2:] == 0).all(), "all out is a loss")

    def test_direction(self):
        # One state is allowed a wider margin: no wicket lost with one ball left, seen once in 505 chases that reached the last ball.
        # With almost nothing to learn from there, needing four can come out up to about 1.5 points likelier than needing three.
        margin = np.full((120, 10, 1), .01); margin[0, 9] = .03
        for V in self.V.values():
            self.assertTrue((np.diff(V[1:, 1:], axis=2) <= margin).all(), "needing more runs never clearly helps")
            self.assertTrue((np.diff(V[1:, 1:], axis=1)[:, :, 2:] >= -.02).all(), "more wickets in hand never clearly hurts")

    def test_average_innings_follows_conditions(self):
        for env in (150, 175, 200):
            self.assertAlmostEqual(B.expected_total(MODEL.coef[0], env, B.anchor(MODEL.coef[0], env)), env, delta=.5)

    def test_no_missing_odds(self):
        self.assertFalse(np.isnan(C["wp"][C["usable"][C["D"]["m"]]]).any())


class Frozen(unittest.TestCase):
    def test_frozen_models_still_give_the_same_odds(self):
        files = glob.glob(scorecard.MODELS); self.assertTrue(files)
        for f in files:
            with open(f, encoding="utf-8") as fh: F = json.load(fh)
            for k, p in scorecard.odds(F, *scorecard.EXAMPLES).items(): np.testing.assert_allclose(p, F["check"][k], atol=1e-7, err_msg=f"{f} {k}")

    def test_challengers_still_give_the_same_odds(self):
        for f in glob.glob(os.path.join(scorecard.FOLDER, "*-challenger.json")):
            with open(f, encoding="utf-8") as fh: J = json.load(fh)
            got = H.example(H.unpack(J)); self.assertEqual([len(p) for p in got], [len(p) for p in J["check"]])
            for p, q in zip(got, J["check"]): np.testing.assert_allclose(p, q, atol=1e-5, err_msg=f); self.assertGreater(np.ptp(q), .05)

    def test_a_challenger_cannot_see_the_future(self):
        """Changing what happens later must not change odds already given."""
        for f in glob.glob(os.path.join(scorecard.FOLDER, "*-challenger.json")):
            with open(f, encoding="utf-8") as fh: F = H.unpack(json.load(fh))
            D, ms = C["D"], C["matches"]; k = max(i for i, m in enumerate(ms) if C["usable"][i] and m["winner"]); z = D["m"] == k; m = ms[k]; code = C["teams"][0]
            b = {n: D[n][z].copy() for n in ("bat", "bowl", "non", "inn", "s0", "w0", "b0")}; b["c"] = B.outcome(D)[z]
            game = (dict(m, xi=(m["players"][m["t1"]], m["players"][m["t2"]])), (code[m["t1"]], code[m["t2"]]), b, C["env"][k])
            p = H.season(F, [game + (1., True)])[0]; cut = int((b["inn"] == 0).sum()) + 40; b["c"][cut:] = 5; q = H.season(F, [game + (0., True)])[0]
            np.testing.assert_allclose(p[:cut + 1], q[:cut + 1], atol=1e-12); self.assertGreater(abs(p[cut + 1:] - q[cut + 1:]).max(), 1e-4)


if __name__ == "__main__":
    from report import Result
    unittest.main(testRunner=unittest.TextTestRunner(resultclass=Result), warnings="ignore")
