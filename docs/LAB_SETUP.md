# Lab setup (WSL2/Linux)
Use only the isolated lab. Docker socket access is powerful.

See [the deployment readiness assessment](LAB_READINESS.md) for the latest runtime and startup-configuration checks before using this setup.

Build image:
```bash
docker build -t impacttwin/frr:1.0 lab/frr
```
Deploy from a Linux shell with Containerlab installed:
```bash
sudo containerlab deploy -t lab/topology.clab.yml
sudo containerlab inspect -t lab/topology.clab.yml
docker exec -it clab-impacttwin-r1 vtysh -c "show ip ospf neighbor"
docker exec -it clab-impacttwin-r1 vtysh -c "show ip route"
```
The FRR configs and link addressing must be validated against the chosen image before the topology is considered operational. Do not collect data until OSPF adjacency and end-to-end tests repeatedly pass. Destroy only this lab with `sudo containerlab destroy -t lab/topology.clab.yml`.

The campaign runner intentionally blocks mutation until every link maps to both endpoint interfaces and a verified restoration procedure is tested.
