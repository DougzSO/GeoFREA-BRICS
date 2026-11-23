"""Bootstrap smoke test: the package imports. Without a test, pytest exits with code 5."""

import gfb


def test_package_imports():
    assert gfb.__version__
