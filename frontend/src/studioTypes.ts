export type Device = { id: string; name: string; kind: 'router' | 'endpoint'; x: number; y: number };
export type Connection = {
  id: string; source: string; target: string; source_port: string; target_port: string;
  cost: number; reverse_cost: number | null; capacity_mbps: number | null;
  reverse_capacity_mbps: number | null; source_ip: string | null; target_ip: string | null;
};
export type Demand = { source: string; target: string; mbps: number; packet_bytes: number; protocol: 'UDP' | 'TCP' | 'ICMP' };
export type StudioDocument = { format: 'impacttwin.network.v1'; nodes: Device[]; links: Connection[]; demands: Demand[] };
export type GnnetArc = { bandwidth: number; port: number | string | null; attributes: Record<string, unknown> };
export type GnnetLink = { id: string; source: string; target: string; forward: GnnetArc; reverse: GnnetArc | null };
export type GnnetFlow = { route: string[]; offered_rate: number; packet_size: number; workload: string };
export type GnnetSource = { dataset: string; partition: string; archive: string; scenario: string; row: number;
  graph: string; routing: string; workload_intensity: number; configuration_sha256: string };
export type GnnetDocument = { format: 'impacttwin.gnnet.v1'; routing: 'explicit'; provenance: GnnetSource;
  nodes: (Device & { attributes: Record<string, unknown> })[]; links: GnnetLink[]; flows: GnnetFlow[] };
export type NetworkDocument = StudioDocument | GnnetDocument;
export type Project = { id: string; name: string; description: string; revision: number; archived: boolean; example: boolean };
export type Snapshot = Project & { loaded_revision: number; document: NetworkDocument };
export type Revision = { revision: number; saved_at: string | null };
export type Route = {
  source: string; destination: string; reachable: boolean; cost: number | null; ecmp: boolean;
  edges: [string, string][]; bottleneck_capacity: number | null; configured_demand: number;
};
type RouteSide = {
  flows: Route[]; links: { source: string; destination: string; offered_load_ratio: number | null }[];
  strong_components: string[][];
};
export type StudioReview = {
  project_id: string; baseline_revision: number; provenance: string; baseline: RouteSide; proposed: RouteSide;
  affected_flow_pairs: [string, string][]; affected_links: [string, string][];
  prediction: { reasons: string[]; status: string };
};
export type Selection = { kind: 'device' | 'link'; id: string } | null;
export const projectUrl = (id: string) => '/api/studio/projects/' + encodeURIComponent(id);
