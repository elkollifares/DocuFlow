from __future__ import annotations

import os

import pytest

from docuflow.config import Settings
from docuflow.integrations.uipath import UiPathClient


@pytest.mark.cloud
def test_live_uipath_discovery_is_explicitly_opt_in() -> None:
    if os.getenv("DOCUFLOW_RUN_UIPATH_CLOUD_TESTS") != "1":
        pytest.skip("Set DOCUFLOW_RUN_UIPATH_CLOUD_TESTS=1 to call a configured UiPath tenant")
    settings = Settings(processing_mode="uipath")
    result = UiPathClient(settings).discover_projects()
    assert "projects" in result
