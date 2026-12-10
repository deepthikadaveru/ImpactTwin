"""Allocate joint-cell quotas close to population proportions under hard floors."""

from heapq import heapify, heappop, heappush


def allocate_joint_quotas(population, budget, routing_reservations, high_load_floor):
    """Return integer quotas; routing reservations are already selected unique paths."""
    total = sum(population.values())
    if not 0 < budget <= total or not 0 <= high_load_floor <= budget:
        raise ValueError("Invalid path budget or high-load floor.")
    if routing_reservations.keys() - population.keys() or any(
        not 0 <= count <= population[cell] for cell, count in routing_reservations.items()
    ):
        raise ValueError("Invalid topology–routing reservations.")
    quotas = {
        cell: max(routing_reservations.get(cell, 0), min(2, count) if count * 1000 < total else 0)
        for cell, count in population.items()
    }
    target = {cell: budget * count / total for cell, count in population.items()}

    def allocate(cells, amount):
        queue = [(quotas[cell] - target[cell], cell) for cell in cells if quotas[cell] < population[cell]]
        heapify(queue)
        for _ in range(amount):
            if not queue:
                raise ValueError("Path coverage floors are infeasible for the population.")
            _, cell = heappop(queue)
            quotas[cell] += 1
            if quotas[cell] < population[cell]:
                heappush(queue, (quotas[cell] - target[cell], cell))

    high = [cell for cell in population if cell.rsplit(":", 1)[-1] == "3"]
    allocate(high, max(0, high_load_floor - sum(quotas[cell] for cell in high)))
    remaining = budget - sum(quotas.values())
    if remaining < 0:
        raise ValueError("Path coverage floors exceed the budget.")
    allocate(population, remaining)
    return quotas
