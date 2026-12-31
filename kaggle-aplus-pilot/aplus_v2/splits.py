from __future__ import annotations


def make_outer_folds(groups: list[str]) -> list[dict]:
    """Leave-one-group-out folds; groups sorted unique (group = physical hole or session proxy)."""
    groups = sorted(set(groups))
    if len(groups) < 2:
        raise ValueError("need at least 2 groups for leave-one-group-out")
    return [{"test_group": g, "train_groups": [x for x in groups if x != g]} for g in groups]


def make_inner_folds(train_groups: list[str]) -> list[dict]:
    train_groups = sorted(set(train_groups))
    if len(train_groups) < 2:
        raise ValueError("need at least 2 inner-train groups")
    return [{"val_group": g, "train_groups": [x for x in train_groups if x != g]} for g in train_groups]


def assert_no_group_leakage(outer: dict, inner: dict | None = None) -> None:
    test = outer["test_group"]
    train = set(outer["train_groups"])
    if test in train:
        raise AssertionError("outer test in train")
    if inner is not None:
        val = inner["val_group"]
        itrain = set(inner["train_groups"])
        if val in itrain:
            raise AssertionError("inner val in inner train")
        if val == test:
            raise AssertionError("inner val leaks outer test")
        if test in itrain:
            raise AssertionError("outer test leaks inner train")
        if not itrain.issubset(train):
            raise AssertionError("inner train not subset of outer train")
        if val not in train:
            raise AssertionError("inner val must come from outer train")


def all_nested_splits(groups: list[str]) -> list[dict]:
    groups = sorted(set(groups))
    outers = make_outer_folds(groups)
    out = []
    for o in outers:
        inners = make_inner_folds(o["train_groups"])
        for i in inners:
            assert_no_group_leakage(o, i)
        out.append({"outer": o, "inner": inners})
    return out


def verify_each_group_tested_once(groups: list[str], splits: list[dict]) -> bool:
    tested = [s["outer"]["test_group"] for s in splits]
    return sorted(tested) == sorted(set(groups)) and len(tested) == len(set(groups))


def stratified_group_folds(rows: list[dict], *, seed: int = 0, n_splits: int = 5) -> list[dict]:
    """Plan development-only folds by road_id and scene_type; never reads scores or test rows."""
    from sklearn.model_selection import StratifiedGroupKFold
    dev = [r for r in rows if r.get("role") == "main" and r.get("split") == "development"]
    if not dev:
        raise ValueError("development_manifest_empty")
    scenes = [str(r.get("scene_type", "")) for r in dev]
    roads = [str(r.get("road_id", "")) for r in dev]
    if any(not r for r in roads) or set(scenes) != {"positive", "negative"}:
        raise ValueError("development_requires_both_scene_types_and_road_ids")
    if len(set(roads)) < n_splits:
        raise ValueError("development_has_fewer_roads_than_folds")
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds, assigned = [], {}
    for fold, (_, val) in enumerate(splitter.split(dev, scenes, roads), start=1):
        val_rows = [dev[int(i)] for i in val]
        val_roads = {str(r["road_id"]) for r in val_rows}
        if {str(r["scene_type"]) for r in val_rows} != {"positive", "negative"}:
            raise ValueError(f"fold_{fold}_validation_missing_scene_type")
        for road in val_roads:
            if road in assigned:
                raise ValueError(f"road_assigned_twice:{road}")
            assigned[road] = fold
        train = [r for r in dev if str(r["road_id"]) not in val_roads]
        if {"positive", "negative"}.difference(str(r["scene_type"]) for r in train):
            raise ValueError(f"fold_{fold}_training_missing_scene_type")
        folds.append({"fold": fold, "train_scene_ids": [r["scene_id"] for r in train],
                      "validation_scene_ids": [r["scene_id"] for r in val_rows],
                      "validation_road_ids": sorted(val_roads)})
    if set(assigned) != set(roads):
        raise ValueError("not_every_development_road_validated_once")
    return folds
