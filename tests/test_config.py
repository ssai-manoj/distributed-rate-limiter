from src.config.settings import Algorithm, Settings


def test_default_settings():
    s = Settings()
    assert s.algorithm == Algorithm.TOKEN_BUCKET
    assert s.default_rate_limit == 100
    assert s.default_window_seconds == 60.0
    assert s.port == 8000


def test_algorithm_enum():
    assert Algorithm.TOKEN_BUCKET.value == "token_bucket"
    assert Algorithm.SLIDING_WINDOW.value == "sliding_window"


def test_settings_override():
    s = Settings(
        algorithm=Algorithm.SLIDING_WINDOW,
        default_rate_limit=50,
        port=9000,
    )
    assert s.algorithm == Algorithm.SLIDING_WINDOW
    assert s.default_rate_limit == 50
    assert s.port == 9000
