"""`--help` and unknown flags on the prepare-pr scripts that parse argv by hand.

`pr_findings.py` and `pr_status.py` took any argument they did not know as the
PR number, so `--help` reached `gh pr view --help --json ...`. gh prints its own
help and exits 0, and the scripts then crashed in `json.loads` on that text. A
usage request must print the script's own usage and an unknown flag must be a
usage error, both without asking gh anything.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from skill_script_helpers import load_skill_script

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "kiro_crew"
    / "builtin_skills"
    / "kirocrew-dev"
    / "kirocrew-prepare-pr"
    / "scripts"
)
HAND_PARSED_SCRIPTS = ("pr_findings.py", "pr_status.py")


def _load_without_gh(name: str):
    module = load_skill_script("prepare_pr_usage_" + name[:-3], SCRIPTS / name)

    def refuse_gh(args: list[str]) -> tuple[int, str, str]:
        raise AssertionError("argument handling must not run {}".format(args))

    module.run = refuse_gh
    return module


@pytest.mark.parametrize("name", HAND_PARSED_SCRIPTS)
@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_a_help_flag_prints_the_usage_and_exits_zero(name: str, flag: str, capsys) -> None:
    module = _load_without_gh(name)

    assert module.main([name, flag]) == 0

    out = capsys.readouterr().out
    assert out.strip() == module.__doc__.strip()
    assert "Usage:" in out


@pytest.mark.parametrize("name", HAND_PARSED_SCRIPTS)
def test_a_help_flag_after_a_pr_number_still_prints_the_usage(name: str, capsys) -> None:
    module = _load_without_gh(name)

    assert module.main([name, "42", "--help"]) == 0

    assert "Usage:" in capsys.readouterr().out


@pytest.mark.parametrize("name", HAND_PARSED_SCRIPTS)
def test_an_unknown_flag_is_a_usage_error_not_a_pr_number(name: str, capsys) -> None:
    module = _load_without_gh(name)

    assert module.main([name, "--no-such-flag"]) == 2

    err = capsys.readouterr().err
    assert "unrecognized argument '--no-such-flag'" in err
    assert "could not read PR" not in err
