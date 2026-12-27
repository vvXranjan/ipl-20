"""Repeat each test failure as a GitHub annotation, so it can be read without opening the log."""
import os, unittest

NAME = os.environ.get("BROWSER", "test")


class Result(unittest.TextTestResult):
    def note(self, test, err): print(f"\n::error title={NAME} {str(test).split(' ')[0]}::" + (str(test).split(") ", 1)[-1][:120] + " | " + str(err[1])[:700]).replace("%", "%25").replace("\n", "%0A"), flush=True)
    def addFailure(self, t, e): super().addFailure(t, e); self.note(t, e)
    def addError(self, t, e): super().addError(t, e); self.note(t, e)
    def addSubTest(self, t, s, e):
        super().addSubTest(t, s, e)
        if e: self.note(s, e)
