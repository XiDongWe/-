import pytest
from backend.models import Quiz, Settings


def test_invalid():
    with pytest.raises(ValueError):
        Settings(url="https://x.com?key=123")
    with pytest.raises(ValueError):
        Quiz(question="q", options=["A", "B"], answer=2, why="x")
