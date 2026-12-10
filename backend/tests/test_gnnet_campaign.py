import torch

from impacttwin.gnn.campaign import make_model, masked_loss, restore_checkpoint, save_checkpoint


def test_masked_targets_do_not_change_loss_or_gradient():
    logits = torch.zeros((2, 3), requires_grad=True)
    target = torch.tensor([[1., 2., .25], [3., 4., .5]])
    valid = torch.tensor([[True, False, True], [True, True, False]])
    changed = torch.where(valid, target, torch.full_like(target, float("nan")))
    reference = masked_loss(logits, target, valid)
    torch.testing.assert_close(reference, masked_loss(logits, changed, valid))
    reference.backward()
    assert torch.equal(logits.grad[~valid], torch.zeros(2))


def test_shared_scenario_outputs_three_targets_per_path():
    model = make_model(8)
    x = torch.ones((4, 3, 18))
    edges = torch.tensor([[0, 1], [1, 2]])
    assert model(x, edges).shape == (4, 3)


def test_checkpoint_restores_next_learning_rate_and_cursor(tmp_path):
    model = make_model(8)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.01)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=1, gamma=.5)
    optimizer.step()
    scheduler.step()
    path = tmp_path / "state.pt"
    save_checkpoint(path, {"seed": 7}, model, optimizer, scheduler, {"archive": 2})
    next_rng = torch.rand(4)
    new_model = make_model(8)
    new_optimizer = torch.optim.AdamW(new_model.parameters(), lr=.01)
    new_scheduler = torch.optim.lr_scheduler.StepLR(new_optimizer, step_size=1, gamma=.5)
    assert restore_checkpoint(path, {"seed": 7}, new_model, new_optimizer, new_scheduler) == {"archive": 2}
    torch.testing.assert_close(torch.rand(4), next_rng)
    new_optimizer.step()
    new_scheduler.step()
    assert new_optimizer.param_groups[0]["lr"] == .0025
