"""Setup shared by every test file: one real build into a temporary folder."""
import pytest

import build


@pytest.fixture(scope="session")
def out(tmp_path_factory):
    if not build.RAW_ZIP.exists():
        return build.ROOT / "data/clean"  # on GitHub, without the raw data, the tests check the committed results
    folder = tmp_path_factory.mktemp("build") / "clean"  # not created yet, as in a fresh clone
    build.build(folder)
    return folder
