"""Train-only scenario batches and checkpointable multi-target optimization."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .gnnet import _capacity_features, _graph_features, _read_route_file, _scenario_load, _with_bandwidth_overrides
from .gnnet_audit import _topology
from .models import build_model

TARGETS = ("delay", "delay_variance", "drop_fraction")
# Fixed numerical transforms, with no fitted statistics or validation inputs.
LOG_FEATURES = (5, 6, 10, 11, 12, 13, 15)
_campaign_routes = lru_cache(maxsize=64)(_read_route_file)


def configuration_batch(graph, routes, scenario, pairs):
    features = []
    for src, dst, rate, packet_size in pairs:
        route = routes[src, dst]
        base = _graph_features(graph, src, dst, route, rate, packet_size)
        features.append(np.concatenate((base, _capacity_features(route, scenario)), axis=1))
    x = np.stack(features)
    x[..., LOG_FEATURES] = np.log1p(x[..., LOG_FEATURES])
    edges = sorted(scenario[0])
    return torch.from_numpy(x), torch.tensor(edges, dtype=torch.long).T.contiguous()


def make_batch(meta, data, ordinals):
    graph = _topology(data["graph_path"])
    if data["override_path"] is not None:
        graph = _with_bandwidth_overrides(graph, data["override_path"])
    routes = _campaign_routes(data["route_path"], meta["n"])
    scenario = _scenario_load(graph, routes, data["traffic_rows"])
    pairs = ((*divmod(int(data["index"][i]), meta["n"]), data["rate"][i], data["packet_size"][i]) for i in ordinals)
    x, edges = configuration_batch(graph, routes, scenario, pairs)
    labels = data["target_rows"][list(ordinals)]
    generated, dropped = labels[:, 1], labels[:, 2]
    valid_drop = (np.isfinite(generated) & np.isfinite(dropped) & (generated > 0)
                  & (dropped >= 0) & (dropped <= generated))
    drop = np.divide(dropped, generated, out=np.zeros_like(generated), where=valid_drop)
    values = np.column_stack((labels[:, 3], labels[:, 10], drop))
    valid = np.isfinite(values) & (values >= 0)
    valid[:, 2] &= valid_drop
    return x, edges, torch.tensor(np.where(valid, values, 0), dtype=torch.float32), torch.from_numpy(valid)


def make_model(hidden):
    model = build_model("GraphSAGE", 18, hidden)
    model.head[-1] = nn.Linear(hidden, len(TARGETS))
    return model


def masked_loss(logits, target, valid):
    target = torch.where(valid, target, torch.zeros_like(target))
    regression = (nn.functional.softplus(logits[:, :2]) - torch.log1p(target[:, :2])).square()
    drop = nn.functional.binary_cross_entropy_with_logits(logits[:, 2], target[:, 2], reduction="none")
    losses = torch.cat((regression, drop[:, None]), dim=1)
    counts = valid.sum(dim=0)
    if not torch.any(counts):
        raise ValueError("No supervised targets in scenario batch")
    return ((losses * valid).sum(dim=0) / counts.clamp_min(1))[counts > 0].mean()


def save_checkpoint(path, config, model, optimizer, scheduler, progress):
    path = Path(path)
    temporary = path.with_suffix(".pending")
    torch.save({"schema": 1, "config": config, "model": model.state_dict(),
                "optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(),
                "torch_rng": torch.get_rng_state(), "progress": progress}, temporary)
    temporary.replace(path)


def restore_checkpoint(path, config, model, optimizer, scheduler):
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["schema"] != 1 or state["config"] != config:
        raise ValueError("Checkpoint data or training configuration changed")
    model.load_state_dict(state["model"])
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    torch.set_rng_state(state["torch_rng"])
    return state["progress"]
