"""Configuration loading.

* ``load_settings``: ``config/settings.yaml`` with ``${ENV}`` expansion. A missing variable is an
  error: there is no default path (no silent fallback).
* ``load_parameters``: flat registry of range parameters. A scalar where a parameter is expected
  is rejected.
* ``assert_stage_ready``: a stage that depends on OPEN parameters refuses to run and lists them.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

import yaml
from pydantic import ValidationError

from gfb.core.schemas import Parameter, ParameterMap, Settings

_ENV_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_PARAM_KEYS = {"status", "low", "central", "high", "unit", "source_abnt", "notes"}


class ConfigError(Exception):
    """Invalid or incomplete configuration."""


class ParameterError(ConfigError):
    """A parameter is malformed (for example a single value instead of a range)."""


class OpenParametersError(ConfigError):
    """A stage depends on parameters whose status is OPEN."""

    def __init__(self, stage: str, open_names: List[str]):
        self.stage = stage
        self.open_names = open_names
        super().__init__(
            f"stage '{stage}' cannot run: {len(open_names)} OPEN parameter(s): "
            + ", ".join(open_names)
        )


# --------------------------------------------------------------------------------------
# .env and environment expansion
# --------------------------------------------------------------------------------------


def read_dotenv(path: Path) -> Dict[str, str]:
    """Parse a minimal ``KEY=VALUE`` file. Values are never logged or printed."""
    out: Dict[str, str] = {}
    if not path.is_file():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        out[key.strip()] = val
    return out


def _expand(obj: Any, env: Mapping[str, str]) -> Any:
    if isinstance(obj, str):
        def repl(m: re.Match) -> str:
            name = m.group(1)
            val = env.get(name)
            if val is None or val == "":
                raise ConfigError(
                    f"environment variable {name} is not set (copy .env.example to .env)"
                )
            return val

        return _ENV_RE.sub(repl, obj)
    if isinstance(obj, dict):
        return {k: _expand(v, env) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand(v, env) for v in obj]
    return obj


# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------


def load_settings(
    path: Path | str,
    env: Optional[Mapping[str, str]] = None,
    dotenv: Optional[Path | str] = None,
) -> Settings:
    """Load settings. Order of the environment: ``env`` argument, else ``os.environ`` overlaid on
    the ``.env`` file next to the repo root (real environment variables win)."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"settings file not found: {path}")
    if env is None:
        env_map: Dict[str, str] = {}
        dot = Path(dotenv) if dotenv is not None else path.parent.parent / ".env"
        env_map.update(read_dotenv(dot))
        env_map.update(os.environ)
        env = env_map
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    raw = _expand(raw, env)
    # paths that are relative to the settings file
    roads = raw.get("roads") or {}
    if "regions_file" in roads and not Path(roads["regions_file"]).is_absolute():
        roads["regions_file"] = str((path.parent / roads["regions_file"]).resolve())
    try:
        return Settings.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"invalid settings in {path}:\n{exc}") from exc


# --------------------------------------------------------------------------------------
# Parameters
# --------------------------------------------------------------------------------------


def _is_leaf(d: Mapping[str, Any]) -> bool:
    return bool(_PARAM_KEYS & set(d.keys()))


def _flatten(node: Mapping[str, Any], prefix: str, out: ParameterMap) -> None:
    for key, val in node.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(val, Mapping):
            if _is_leaf(val):
                try:
                    out[name] = Parameter.model_validate(dict(val))
                except ValidationError as exc:
                    raise ParameterError(f"parameter '{name}' is invalid:\n{exc}") from exc
            else:
                _flatten(val, name, out)
        else:
            raise ParameterError(
                f"parameter '{name}' is a single value ({val!r}); parameters must be "
                "{low, central, high, unit, source_abnt} or status OPEN"
            )


def parse_parameters(tree: Mapping[str, Any]) -> ParameterMap:
    out: ParameterMap = {}
    _flatten(tree or {}, "", out)
    return out


def load_parameters(path: Path | str) -> tuple[ParameterMap, Dict[str, List[str]]]:
    """Return ``(parameters, stage_requirements)`` from a YAML file with the keys
    ``parameters`` (nested tree) and ``stage_requirements`` (stage -> parameter names)."""
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"parameters file not found: {path}")
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    unknown = set(doc) - {"parameters", "stage_requirements"}
    if unknown:
        raise ConfigError(f"unknown top-level keys in {path}: {sorted(unknown)}")
    params = parse_parameters(doc.get("parameters") or {})
    reqs = {str(k): [str(n) for n in v] for k, v in (doc.get("stage_requirements") or {}).items()}
    for stage, names in reqs.items():
        missing = [n for n in names if n not in params]
        if missing:
            raise ConfigError(f"stage '{stage}' requires undefined parameter(s): {missing}")
    return params, reqs


def assert_stage_ready(
    stage: str,
    params: ParameterMap,
    requirements: Mapping[str, List[str]],
    allow_open: bool = False,
) -> None:
    """Raise ``OpenParametersError`` if ``stage`` depends on any OPEN parameter.

    ``allow_open=True`` is reserved for the ``draft`` run mode (Command 9); outputs of a draft run
    carry a DRAFT mark. A stage that is not declared in ``requirements`` is an error, not a pass.
    """
    if stage not in requirements:
        raise ConfigError(f"stage '{stage}' has no declared parameter requirements")
    undefined = [n for n in requirements[stage] if n not in params]
    if undefined:
        raise ConfigError(f"stage '{stage}' requires undefined parameter(s): {undefined}")
    open_names = [n for n in requirements[stage] if params[n].is_open]
    if open_names and not allow_open:
        raise OpenParametersError(stage, open_names)
