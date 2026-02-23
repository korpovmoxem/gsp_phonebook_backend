import pytest
from fastapi.testclient import TestClient


@pytest.mark.integration
class TestGetOrganizationTree:
    """
    [GET] /organization/tree
    """

    def test_get_organization_tree_success(
            self,
            client: TestClient,
            mock_redis
    ):

        response = client.get("/organization/tree")
        assert response.status_code == 200

        data = response.json()
        assert data['result']