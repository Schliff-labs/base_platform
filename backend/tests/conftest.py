import os
import tempfile

# Must be set before datalab is imported: tests never touch the real database.
os.environ["DATALAB_DATA"] = tempfile.mkdtemp(prefix="datalab-test-")

import time

import pytest
from fastapi.testclient import TestClient

from datalab import demo
from datalab.api.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def clean_root(tmp_path_factory):
    out = tmp_path_factory.mktemp("src") / "clean"
    demo.synthetic(out, episodes=16)
    return out


@pytest.fixture(scope="session")
def planted(tmp_path_factory, clean_root):
    out = tmp_path_factory.mktemp("src") / "planted"
    return out, demo.plant_defects(clean_root, out, episodes=16, clean=9)


@pytest.fixture(scope="session")
def wait(client):
    def _wait(response):
        assert response.status_code == 202, response.text
        deadline = time.time() + 60
        while time.time() < deadline:
            job = client.get(f"/api/jobs/{response.json()['id']}").json()
            if job["status"] in ("done", "failed"):
                return job
            time.sleep(0.05)
        raise AssertionError("job timed out")

    return _wait


@pytest.fixture
def imported(client, wait, planted, request):
    """A fresh import of the planted dataset, with QA and segmentation done."""
    name = request.node.name
    job = wait(client.post("/api/datasets/import", json={"path": str(planted[0]), "name": name, "consent": True}))
    assert job["status"] == "done", job["error"]
    ds = job["result"]["dataset_id"]
    for stage in ("qa", "segment"):
        job = wait(client.post(f"/api/datasets/{ds}/run", json={"stage": stage}))
        assert job["status"] == "done", job["error"]
    return ds
