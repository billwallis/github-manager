# This should be hooked into the main CLI. Will refactor later (maybe)

# python -m src.github_manager.update_secrets
from __future__ import annotations

import argparse
import functools
import http
import os
import pathlib
from typing import Callable, Protocol

from github_manager import colours
from github_manager.client import (
    GitHubClient,
    PublicKey,
    Secret as GitHubSecret,
)
from github_manager.secret_config import (
    Config,
    Environment,
    Repository,
    Secret as ConfigSecret,
    read_config,
)

HERE = pathlib.Path(__file__).parent
DRY_RUN = True


class Response(Protocol):
    @property
    def status_code(self) -> int: ...
    def raise_for_status(self) -> None: ...
    def json(self) -> PublicKey: ...


def _get_public_key(func: Callable[[], Response]) -> PublicKey:
    resp = func()
    if resp.status_code != http.HTTPStatus.OK:
        resp.raise_for_status()

    return resp.json()


class CreateOrUpdateSecretFunc(Protocol):
    def __call__(self, secret: GitHubSecret) -> Response: ...


def _create_or_update_secret(
    func: CreateOrUpdateSecretFunc,
    config_secret: ConfigSecret,
    public_key: PublicKey,
):
    encrypted = GitHubSecret.from_value(
        name=config_secret.name,
        value=config_secret.value,
        public_key=public_key,
    )
    if not DRY_RUN:
        assert func(secret=encrypted).status_code in [
            http.HTTPStatus.CREATED,     # Secret created, 201
            http.HTTPStatus.NO_CONTENT,  # Secret updated, 204
        ]


def _update_repository_secrets(
    client: GitHubClient,
    owner: str,
    repository: Repository,
):
    public_key = _get_public_key(
        func=functools.partial(
            client.get_repository_public_key,
            owner=owner,
            repo=repository.name,
        )
    )
    for secret in repository.secrets:
        print(f"    - updating secret {secret.name}")
        _create_or_update_secret(
            func=functools.partial(
                client.create_or_update_repository_secret,
                owner=owner,
                repo=repository.name,
            ),
            config_secret=secret,
            public_key=public_key,
        )


def _update_environment_secrets(
    client: GitHubClient,
    owner: str,
    repo: str,
    environment: Environment,
):
    public_key = _get_public_key(
        func=functools.partial(
            client.get_environment_public_key,
            owner=owner,
            repo=repo,
            environment_name=environment.name,
        )
    )
    for secret in environment.secrets:
        print(f"      - updating secret {secret.name}")
        _create_or_update_secret(
            func=functools.partial(
                client.create_or_update_environment_secret,
                owner=owner,
                repo=repo,
                environment_name=environment.name,
            ),
            config_secret=secret,
            public_key=public_key,
        )


def update_secrets_from_config(config: Config) -> None:
    gh = GitHubClient(api_token=os.environ["GITHUB_TOKEN"])
    for organisation in config.organisations:
        print(colours.colour(organisation.name, colours.CYAN))
        for repository in organisation.repositories:
            print(colours.colour(f"  {repository.name}", colours.MAGENTA))
            _update_repository_secrets(
                client=gh,
                owner=organisation.name,
                repository=repository,
            )

            for environment in repository.environments:
                print(colours.colour(f"    {environment.name}", colours.GREEN))
                _update_environment_secrets(
                    client=gh,
                    owner=organisation.name,
                    repo=repository.name,
                    environment=environment,
                )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config",
        type=pathlib.Path,
        default=HERE / "github-config.yaml"
    )
    args = parser.parse_args()

    config = read_config(args.config)
    try:
        update_secrets_from_config(config)
        return 0
    except Exception as err:
        print(colours.colour(str(err), colours.RED))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())  # pragma: no cover
