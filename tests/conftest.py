"""Setup shared by every test file: one real build into a temporary folder."""
import pytest

import build


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("build") / "clean"  # not created yet, as in a fresh clone
    build.build(folder)
    return folder
