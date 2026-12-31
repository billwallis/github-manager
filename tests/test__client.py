import pytest

from github_manager import client


@pytest.fixture
def github_client() -> client.GitHubClient:
    return client.GitHubClient(api_token="**secret!**")


def test__client__can_be_instantiated(github_client: client.GitHubClient):
    assert github_client.headers == {
        "Authorization": "Bearer **secret!**",  # TODO: Switch to an auth class
        "Content-Type": "application/json",
    }
