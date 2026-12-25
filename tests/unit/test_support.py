from local_assistant.core.app_logging import close_logging, configure_logging
from local_assistant.core.support import event, support_report


def test_support_does_not_include_exception_values(tmp_path):
    folder = tmp_path / "logs"
    folder.mkdir()
    logger = configure_logging(folder)
    try:
        try:
            raise ValueError("sensitive-example-value")
        except ValueError as exc:
            event("TEST_FAILURE", exc)
        report = str(support_report(tmp_path))
        assert "TEST_FAILURE" in report
        assert "ValueError" in report
        assert "sensitive-example-value" not in report
    finally:
        close_logging(logger)
