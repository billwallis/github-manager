from __future__ import annotations

import base64
import dataclasses
import datetime
import functools
import http
import json
from collections.abc import Callable
from typing import (
    Any,
    TypedDict,
    NotRequired,
    Protocol,
    Required,
)

import nacl.encoding
import nacl.public
import requests

REST_API_BASE_URL = "https://api.github.com"
GRAPHQL_API_BASE_URL = "https://api.github.com/graphql"
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_PAGE_SIZE = 20
MAX_RETRIES = 5


def retry(
    exceptions: type[Exception] | tuple[type[Exception], ...],
    times: int = MAX_RETRIES,
) -> Callable[..., Callable[..., Any]]:
    """
    Source - https://stackoverflow.com/a/64030200
    Posted by mrkiril
    Retrieved 2026-02-09, License - CC BY-SA 4.0
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            attempt = 0
            while attempt < times:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    print(
                        f"Exception thrown {type(e).__name__} when attempting to run %s,"
                        " attempt %d of %d" % (func, attempt, times)
                    )
                    attempt += 1
            return func(*args, **kwargs)

        return wrapper

    return decorator


class _PageInfo(TypedDict):
    endCursor: NotRequired[str]
    startCursor: NotRequired[str]
    hasPreviousPage: NotRequired[bool]
    hasNextPage: NotRequired[bool]


@dataclasses.dataclass
class PageInfo:
    end_cursor: str
    start_cursor: str
    has_previous_page: bool
    has_next_page: bool

    @classmethod
    def from_json(cls, page_info: _PageInfo) -> PageInfo:
        return cls(
            end_cursor=page_info.get("endCursor", ""),
            start_cursor=page_info.get("startCursor", ""),
            has_previous_page=page_info.get("hasPreviousPage", False),
            has_next_page=page_info.get("hasNextPage", False),
        )


class _RateLimit(TypedDict):
    limit: NotRequired[int]
    cost: NotRequired[int]
    remaining: NotRequired[int]
    resetAt: NotRequired[str]


@dataclasses.dataclass
class RateLimit:
    limit: int
    cost: int
    remaining: int
    reset_at: str

    @classmethod
    def from_json(
        cls,
        rate_limit: _RateLimit,
    ) -> RateLimit:
        return cls(
            limit=rate_limit.get("limit", -1),
            cost=rate_limit.get("cost", -1),
            remaining=rate_limit.get("remaining", -1),
            reset_at=rate_limit.get("resetAt", str(datetime.datetime.now())),
        )

    def display(self) -> str:
        return f"cost {self.cost}, remaining {self.remaining}, reset at {self.reset_at}"


class PublicKey(TypedDict):
    key_id: Required[str]
    key: Required[str]


def encrypt_secret(
    secret_value: str,
    public_key: str,
) -> str:
    """
    https://docs.github.com/en/rest/guides/encrypting-secrets-for-the-rest-api#example-encrypting-a-secret-using-python
    """

    public_key = nacl.public.PublicKey(
        public_key.encode("utf-8"),
        nacl.encoding.Base64Encoder,
    )
    sealed_box = nacl.public.SealedBox(public_key)
    encrypted = sealed_box.encrypt(secret_value.encode("utf-8"))

    return base64.b64encode(encrypted).decode("utf-8")


@dataclasses.dataclass
class Secret:
    name: str
    encrypted_value: str
    key_id: str

    def as_data(self) -> str:
        return json.dumps(
            {
                "encrypted_value": self.encrypted_value,
                "key_id": self.key_id,
            }
        )


class _BaseGitHubClient(Protocol):
    @property
    def headers(self) -> dict[str, str]: ...
    def post(self, **kwargs: Any) -> requests.Response: ...


class _SecretsGitHubClient(_BaseGitHubClient):
    """
    Mixin for the GitHub Actions Secrets set of endpoints.

    https://docs.github.com/en/rest/actions/secrets
    """

    def list_repository_secrets(
        self,
        owner: str,
        repo: str,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#list-repository-secrets
        """

        endpoint = f"repos/{owner}/{repo}/actions/secrets"
        return requests.get(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def list_environment_secrets(
        self,
        owner: str,
        repo: str,
        environment_name: str,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#list-environment-secrets
        """

        endpoint = f"repos/{owner}/{repo}/environments/{environment_name}/secrets"
        return requests.get(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def get_environment_secret(
        self,
        owner: str,
        repo: str,
        environment_name: str,
        secret_name: str,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#get-an-environment-secret
        """

        endpoint = f"repos/{owner}/{repo}/environments/{environment_name}/secrets/{secret_name}"
        return requests.get(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def get_repository_public_key(
        self,
        owner: str,
        repo: str,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#get-a-repository-public-key
        """

        endpoint = f"repos/{owner}/{repo}/actions/secrets/public-key"
        return requests.get(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def create_or_update_repository_secret(
        self,
        owner: str,
        repo: str,
        secret: Secret,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#create-or-update-a-repository-secret
        """

        endpoint = f"repos/{owner}/{repo}/actions/secrets/{secret.name}"
        return requests.put(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            data=secret.as_data(),
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def get_environment_public_key(
        self,
        owner: str,
        repo: str,
        environment_name: str,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#get-an-environment-public-key
        """

        endpoint = f"repos/{owner}/{repo}/environments/{environment_name}/secrets/public-key"
        return requests.get(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

    def create_or_update_environment_secret(
        self,
        owner: str,
        repo: str,
        environment_name: str,
        secret: Secret,
    ) -> requests.Response:
        """
        https://docs.github.com/en/rest/actions/secrets#create-or-update-an-environment-secret
        """

        endpoint = f"repos/{owner}/{repo}/environments/{environment_name}/secrets/{secret.name}"
        return requests.put(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=self.headers,
            data=secret.as_data(),
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )


def _extract_page_info(data: dict) -> PageInfo:
    """
    Extract the pagination information from the response.

    Note: this only supports a single paginated query.
    """

    def _walk_dict(dict_: dict) -> _PageInfo:
        try:
            page_info = dict_["pageInfo"]
            assert isinstance(page_info, dict)  # noqa: S101
            return page_info
            # return _PageInfo(
            #     **{k: page_info.get(k) for k in _PageInfo.__annotations__.keys()}
            # )
        except KeyError:
            for k in dict_.values():
                if page_info := _walk_dict(k):
                    return page_info
        except TypeError:
            return {}

        return {}  # Why is this needed by the type checker? Anything here would be an exception, so no return

    return PageInfo.from_json(_walk_dict(data))


class _GraphQLGitHubClient(_BaseGitHubClient):
    """
    Mixin for the GraphQL endpoint.

    https://docs.github.com/en/graphql
    """

    @retry(
        times=3,
        exceptions=(
            requests.exceptions.JSONDecodeError,
            requests.exceptions.ChunkedEncodingError,
        ),
    )
    def _graphql(
        self,
        query: str,
        variables: dict[str, Any],
    ) -> requests.Response:
        """
        Execute a GraphQL query against GitHub.

        https://docs.github.com/en/graphql/reference
        """

        response = requests.post(
            url=GRAPHQL_API_BASE_URL,
            headers=self.headers,
            json={
                "query": query,
                "variables": variables,
            },
            timeout=DEFAULT_TIMEOUT_SECONDS,
        )

        return response

    def graphql(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> list[Any]:
        """
        Execute a GraphQL query against GitHub.

        Paginated results are continued until all results have been retrieved.
        """

        if variables is None:
            variables = {}

        query_vars = {
            "page_size": DEFAULT_PAGE_SIZE,
            "page_after": "",
        } | variables

        pages = []
        more_pages = True
        while more_pages:
            # print("Executing with vars:", query_vars)

            response = self._graphql(
                query=query,
                variables=query_vars,
            )
            if response.status_code != http.HTTPStatus.OK:
                raise ValueError(response.text)
            if errors := response.json().get("errors"):
                raise ValueError(json.dumps(errors, indent=2))

            data = response.json()["data"]
            pages.append(data)

            page_info = _extract_page_info(data)
            query_vars["page_after"] = page_info.end_cursor
            more_pages = page_info.has_next_page

            # print(RateLimit.from_json(response["data"]["rateLimit"]).display())

        return pages


class GitHubClient(
    _SecretsGitHubClient,
    _GraphQLGitHubClient,
):
    def __init__(self, api_token: str) -> None:
        self._api_token = api_token

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_token}",
            "Content-Type": "application/json",
        }

    def post(self, **kwargs: Any) -> requests.Response:
        endpoint = kwargs.pop("endpoint")
        headers = kwargs.pop("headers") or self.headers
        timeout = kwargs.pop("timeout") or DEFAULT_TIMEOUT_SECONDS
        return requests.post(
            url=f"{REST_API_BASE_URL}/{endpoint}",
            headers=headers,
            timeout=timeout,
            **kwargs,
        )
