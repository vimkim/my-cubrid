"""The TOML inventory of personal CUBRID tool checkouts."""

import re
import tomllib
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

FIELDS = {"name", "path", "github", "recipe"}


@dataclass(frozen=True)
class Project:
    name: str
    path: Path
    github: str
    recipe: str = "sync"

    @property
    def url(self):
        return f"https://github.com/{self.github}.git"


def default_text(resource="inventory.toml"):
    return resources.files(__package__).joinpath(resource).read_text()


def load(path=None, resource="inventory.toml"):
    """Parse and validate the whole inventory before any command runs."""
    text = default_text(resource) if path is None else Path(path).expanduser().read_text()
    data = tomllib.loads(text)
    if set(data) != {"projects"} or not isinstance(data["projects"], list):
        raise ValueError("expected a projects array of tables")
    projects, names, paths = [], set(), set()
    for item in data["projects"]:
        if not isinstance(item, dict) or set(item) - FIELDS:
            raise ValueError("invalid project fields")
        for key in ("name", "path", "github"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"project requires a nonempty {key}")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item["name"]):
            raise ValueError(f"invalid project name: {item['name']!r}")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", item["github"]):
            raise ValueError(f"{item['name']}: github must be owner/repository")
        recipe = item.get("recipe", "sync")
        if not isinstance(recipe, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", recipe):
            raise ValueError(f"{item['name']}: recipe must be a single just recipe name")
        path = Path(item["path"]).expanduser()
        if not path.is_absolute():
            raise ValueError(f"{item['name']}: path must be absolute or start with ~/")
        path = path.absolute()
        if item["name"] in names or path in paths:
            raise ValueError(f"duplicate project name or path: {item['name']}")
        names.add(item["name"])
        paths.add(path)
        projects.append(Project(item["name"], path, item["github"], recipe))
    return projects
