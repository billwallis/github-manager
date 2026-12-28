import dataclasses
import os
import pathlib
import yaml
from typing import Self


def _parse_value(text: str) -> str:
    if text.startswith("$"):
        return os.environ[text[1:]]
    else:
        return text


@dataclasses.dataclass
class Secret:
    name: str
    value: str = dataclasses.field(repr=False)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        return cls(
            name=data["name"],
            value=_parse_value(data["value"]),
        )


@dataclasses.dataclass
class Environment:
    name: str
    secrets: list[Secret]

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        return cls(
            name=data["name"],
            secrets=[Secret.from_dict(s) for s in data["secrets"]],
        )


@dataclasses.dataclass
class Repository:
    name: str
    secrets: list[Secret]
    environments: list[Environment]

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        return cls(
            name=data["name"],
            secrets=[Secret.from_dict(s) for s in data["secrets"]],
            environments=[Environment.from_dict(e) for e in data["environments"]],
        )


@dataclasses.dataclass
class Organisation:
    name: str
    repositories: list[Repository]

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        return cls(
            name=data["name"],
            repositories=[Repository.from_dict(r) for r in data["repositories"]],
        )


@dataclasses.dataclass
class Config:
    organisations: list[Organisation]

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        return cls(organisations=[Organisation.from_dict(o) for o in data["organisations"]])


def read_config(filepath: pathlib.Path) -> Config:
    with open(filepath) as f:
        return Config.from_dict(yaml.safe_load(f))
