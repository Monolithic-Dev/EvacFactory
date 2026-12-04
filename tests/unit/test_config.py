from pathlib import Path

import pytest

from evacfactory.core.config import (
    ConfigError,
    load_knobs_config,
    load_legend_vocab,
    load_models_config,
    load_severity,
)


def test_knobs_default_valid() -> None:
    cfg = load_knobs_config(Path("configs/knobs.default.yaml"))
    assert "n_rooms" in cfg.knobs
    assert cfg.knobs["n_rooms"].default == 14
    assert cfg.knobs["style"].default == "cad"


def test_models_yaml_pricing_parses() -> None:
    cfg = load_models_config(Path("configs/models.yaml"))
    assert len(cfg.models) >= 4
    for model in cfg.models:
        assert (model.usd_per_mtok_in is None) == (model.usd_per_mtok_out is None)

    sev = load_severity(Path("configs/severity.yaml"))
    assert "exit_choice" in sev.rules

    vocab = load_legend_vocab(Path("configs/legend_vocab.yaml"))
    assert "open_door" in vocab.legend


def test_bad_range_raises_config_error(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "bad_knobs.yaml"
    bad_yaml.write_text(
        "knobs:\n  n_rooms:\n    type: int\n    min: 50\n    max: 10\n    default: 20\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_knobs_config(bad_yaml)
