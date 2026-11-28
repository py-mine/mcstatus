import pytest

from mcstatus._utils.retry import retry
from tests.protocol.helpers import async_decorator


def test_sync_success():
    x = -1

    @retry(tries=2)
    def func():
        nonlocal x
        x += 1
        return 5 / x

    y = func()
    assert x == 1
    assert y == 5


def test_sync_fail():
    x = -1

    @retry(tries=2)
    def func():
        nonlocal x
        x += 1
        if x == 0:
            raise OSError("First error")
        if x == 1:
            raise RuntimeError("Second error")

    # We should get the last exception on failure (not OSError)
    with pytest.raises(RuntimeError, match=r"^Second error$"):
        func()


def test_async_success():
    x = -1

    @retry(tries=2)
    async def func():  # should be async without await # ruff: ignore[unused-async]
        nonlocal x
        x += 1
        return 5 / x

    y = async_decorator(func)()
    assert x == 1
    assert y == 5


def test_async_fail():
    x = -1

    @retry(tries=2)
    async def func():  # should be async without await # ruff: ignore[unused-async]
        nonlocal x
        x += 1
        if x == 0:
            raise OSError("First error")
        if x == 1:
            raise RuntimeError("Second error")

    # We should get the last exception on failure (not OSError)
    with pytest.raises(RuntimeError, match=r"^Second error$"):
        async_decorator(func)()


def test_negative_tries():
    @retry(tries=1)
    def func(tries: int):
        pytest.fail("Should not be reached")

    with pytest.raises(ValueError, match=r"^Argument 'tries' has to be a positive number$"):
        func(tries=0)


def test_async_negative_tries():
    @retry(tries=1)
    async def func(tries: int):  # should be async without await # ruff: ignore[unused-async]
        pytest.fail("Should not be reached")

    with pytest.raises(ValueError, match=r"^Argument 'tries' has to be a positive number$"):
        async_decorator(func)(tries=0)
