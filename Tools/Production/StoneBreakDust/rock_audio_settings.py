"""Apply or read back harvest concurrency only inside the isolated StoneAudioR2 host."""
import json
import os
from pathlib import Path
import unreal as ue

root = Path(os.environ["STONE_AUDIO_R2"]).resolve()
host = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
if host != root / "Host" or not (host / "StoneAudioR2.uproject").is_file():
    raise RuntimeError("Requires isolated StoneAudioR2 project")
apply_changes = os.environ.get("STONE_SET_CONCURRENCY") == "1"
spec = json.loads((root / "import_spec_r2.json").read_text(encoding="utf-8-sig"))
audio = "/Game/Items/ProductionTools/StoneBreakDust/Audio/"
data = {"before": {}, "groups": {}, "waves": {}}


def asset(name, kind):
    obj = ue.load_asset(audio + name)
    if not isinstance(obj, kind):
        raise ValueError(name)
    return obj


def group_settings(group):
    cfg = group.get_editor_property("concurrency")
    return {k: str(cfg.get_editor_property(k)) for k in
            ("resolution_rule", "max_count", "limit_to_owner", "retrigger_time")}


for group in ("Hit", "Break"):
    config = spec["concurrencies"][group]
    name = "CON_Stone" + group
    assert config["name"] == name
    con = asset(name, ue.SoundConcurrency)
    data["before"][name] = group_settings(con)
    cfg = con.get_editor_property("concurrency")
    if apply_changes:
        cfg.set_editor_property("max_count", config["max_count"])
        cfg.set_editor_property("resolution_rule", getattr(ue.MaxConcurrentResolutionRule, config["resolution_rule"]))
        con.set_editor_property("concurrency", cfg)
        if not ue.EditorAssetLibrary.save_loaded_asset(con, only_if_is_dirty=False):
            raise RuntimeError(name)
    data["groups"][name] = group_settings(con)
    assert cfg.get_editor_property("resolution_rule") == ue.MaxConcurrentResolutionRule.STOP_OLDEST
    assert cfg.get_editor_property("max_count") == 8
    assert not cfg.get_editor_property("limit_to_owner")
    assert cfg.get_editor_property("retrigger_time") <= 0

att = asset("ATT_StoneHarvest", ue.SoundAttenuation)
cfg = att.get_editor_property("attenuation")
data["attenuation"] = dict(inner=cfg.get_editor_property("attenuation_shape_extents").x,
                           falloff=cfg.get_editor_property("falloff_distance"),
                           spatialize=cfg.get_editor_property("spatialize"),
                           attenuate=cfg.get_editor_property("attenuate"))
assert data["attenuation"] == dict(inner=320., falloff=2700., spatialize=True, attenuate=True)
for row in spec["sounds"]:
    name = row["asset_name"]
    wave = asset(name, ue.SoundWave)
    prop = wave.get_editor_property
    groups = [g.get_name() for g in prop("concurrency_set")]
    assert groups == ["CON_Stone" + ("Break" if "_Break_" in name else "Hit")]
    assert not prop("looping") and not prop("override_concurrency")
    assert prop("attenuation_settings") == att
    assert prop("loading_behavior") == ue.SoundWaveLoadingBehavior.FORCE_INLINE
    assert prop("duration") > 0.0 and prop("pitch") == 1.0
    data["waves"][name] = dict(groups=groups, duration=prop("duration"), loading=str(prop("loading_behavior")),
                               master_sha256=ue.EditorAssetLibrary.get_metadata_tag(wave, "FPSGAME_MasterSha256"))
assert len(data["waves"]) == 6
out = root / ("settings.json" if apply_changes else "readback.json")
out.write_text(json.dumps(data, indent=2), encoding="utf-8")
ue.log("ROCK_AUDIO_R2: " + str(out))
