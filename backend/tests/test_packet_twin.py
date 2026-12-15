from types import SimpleNamespace as N
from impacttwin.services.packet_twin import simulate, paired_twin
import pytest


def network(capacity=10, rate=1, connected=True):
    return N(nodes=[N(id="a"),N(id="b")],
             links=[N(source="a",target="b",cost=10,capacity_mbps=capacity,
                      reverse_cost=10,reverse_capacity_mbps=capacity)] if connected else [],
             demands=[N(source="a",target="b",mbps=rate,packet_bytes=1000,protocol="UDP")])


def test_single_link_delay_and_conservation():
    row=simulate(network(),.08,0,1)[0]
    assert row["generated"]==10
    assert row["delivered"]==10
    assert row["dropped"]==0
    assert row["delay_ms"]==pytest.approx(1.8)


def test_failed_connection_counts_all_generated_packets_as_dropped():
    row=simulate(network(connected=False),.08,32,1)[0]
    assert row["generated"]==row["dropped"]==10
    assert row["delay_ms"] is None
    assert row["drop_fraction"]==1


def test_finite_queue_under_overload():
    r=paired_twin(network(),network(capacity=.5),.08,0,1)
    assert r["baseline"][0]["dropped"]==0
    after=r["proposed"][0]
    assert after["dropped"]>0
    assert after["generated"]==after["delivered"]+after["dropped"]


def test_budget_refusal():
    with pytest.raises(ValueError,match="limit"):
        simulate(network(rate=100000),10)
