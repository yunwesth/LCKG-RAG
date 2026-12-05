"""wiring: student data is optional; psycopg must not be needed when it is off, and records must not be traced."""
import subprocess
import sys

import pytest

from common.errors import ConfigError
from common.settings import LangfuseSettings, StudentDbSettings
from orchestrator import wiring

OFF = LangfuseSettings(LANGFUSE_HOST="", LANGFUSE_PUBLIC_KEY="", LANGFUSE_SECRET_KEY="")
CAPTURING = LangfuseSettings(LANGFUSE_HOST="http://x", LANGFUSE_PUBLIC_KEY="p", LANGFUSE_SECRET_KEY="s",
                             LANGFUSE_CAPTURE_CONTENT=True)


def test_wiring_imports_without_psycopg_installed():
    code = "import sys; sys.modules['psycopg'] = None; import orchestrator.wiring; print('ok')"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert out.stdout.strip() == "ok", out.stderr


def test_student_data_off_builds_nothing():
    assert wiring._student_tools(StudentDbSettings(STUDENT_DB_ENABLED=False)) == (None, None)


def test_student_data_on_refuses_langfuse_content_capture(monkeypatch):
    monkeypatch.setattr(wiring, "langfuse_settings", lambda: CAPTURING)
    with pytest.raises(ConfigError, match="LANGFUSE_CAPTURE_CONTENT=false"):
        wiring._student_tools(StudentDbSettings(STUDENT_DB_ENABLED=True))


def test_student_data_on_without_psycopg_is_a_clear_config_error(monkeypatch):
    monkeypatch.setattr(wiring, "langfuse_settings", lambda: OFF)
    monkeypatch.setitem(sys.modules, "student_tools.pg_reader", None)
    with pytest.raises(ConfigError, match="students"):
        wiring._student_tools(StudentDbSettings(STUDENT_DB_ENABLED=True))


def test_band_thresholds_must_be_in_order():
    with pytest.raises(ValueError, match="BAND_NEAR"):
        StudentDbSettings(STUDENT_BAND_NEAR=0.9, STUDENT_BAND_MASTERED=0.8)


def test_the_minimum_class_size_comes_from_settings(monkeypatch):
    from common.settings import StudentDbSettings
    from orchestrator.student.models import StudentRules
    monkeypatch.delenv("STUDENT_MIN_CLASS_SIZE", raising=False)      # a developer's .env must not change the default
    assert StudentRules.from_settings(StudentDbSettings(_env_file=None)).min_class_size == 5
    monkeypatch.setenv("STUDENT_MIN_CLASS_SIZE", "8")
    assert StudentRules.from_settings(StudentDbSettings(_env_file=None)).min_class_size == 8
    monkeypatch.setenv("STUDENT_MIN_CLASS_SIZE", "0")
    with pytest.raises(ValueError):
        StudentDbSettings(_env_file=None)
