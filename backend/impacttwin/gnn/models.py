"""Four comparable graph-level regression models implemented in native PyTorch.

Input contract: x [N,F], edge_index [2,E] with undirected edges represented in
both directions. Output: one scalar per graph. No PyG dependency is required.
"""
from __future__ import annotations
import torch
from torch import nn
import torch.nn.functional as F


def _aggregate_mean(x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
    n = x.size(-2)
    if edge_index.numel() == 0:
        return torch.zeros_like(x)
    src, dst = edge_index[0].long(), edge_index[1].long()
    out = torch.zeros_like(x)
    out.index_add_(-2, dst, x.index_select(-2, src))
    deg = torch.zeros((n, 1), device=x.device, dtype=x.dtype)
    deg.index_add_(0, dst, torch.ones((dst.numel(), 1), device=x.device, dtype=x.dtype))
    return out / deg.clamp_min(1)


def _scaled_laplacian(x: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
    """Return the symmetric normalized Laplacian scaled for Chebyshev filters.

    With lambda_max(L_norm) approximated by 2, L_tilde = L_norm - I = -D^-1/2 A D^-1/2.
    Isolated nodes yield a zero row/column rather than NaNs.
    """
    n = x.size(-2)
    adjacency = torch.zeros((n, n), device=x.device, dtype=x.dtype)
    if edge_index.numel():
        src, dst = edge_index[0].long(), edge_index[1].long()
        adjacency[src, dst] = 1
        adjacency[dst, src] = 1
    adjacency.fill_diagonal_(0)
    degree = adjacency.sum(dim=1)
    inv_sqrt_degree = degree.clamp_min(1).rsqrt()
    normalized_adjacency = inv_sqrt_degree[:, None] * adjacency * inv_sqrt_degree[None, :]
    return -normalized_adjacency


class GraphSAGELayer(nn.Module):
    def __init__(self, in_dim, out_dim):
        super().__init__(); self.self_lin=nn.Linear(in_dim,out_dim); self.neigh_lin=nn.Linear(in_dim,out_dim)
    def forward(self,x,edge_index): return F.relu(self.self_lin(x)+self.neigh_lin(_aggregate_mean(x,edge_index)))

class GraphSAGE(nn.Module):
    def __init__(self, in_dim, hidden=64, dropout=.15):
        super().__init__(); self.l1=GraphSAGELayer(in_dim,hidden); self.l2=GraphSAGELayer(hidden,hidden); self.drop=dropout; self.head=nn.Sequential(nn.Linear(hidden*2,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))
    def forward(self,x,edge_index):
        h=F.dropout(self.l1(x,edge_index),self.drop,training=self.training); h=self.l2(h,edge_index)
        return self.head(torch.cat([h.mean(-2),h.max(-2).values],dim=-1)).squeeze(-1)

class ChebLayer(nn.Module):
    """Chebyshev spectral convolution using scaled-Laplacian recurrence."""
    def __init__(self,in_dim,out_dim,k=3):
        super().__init__(); self.k=k; self.lins=nn.ModuleList(nn.Linear(in_dim,out_dim,bias=False) for _ in range(k)); self.bias=nn.Parameter(torch.zeros(out_dim))
    def forward(self,x,edge_index,laplacian=None):
        if laplacian is None:
            laplacian = _scaled_laplacian(x, edge_index)
        t0=x; terms=[self.lins[0](t0)]
        if self.k>1:
            t1=laplacian@x; terms.append(self.lins[1](t1))
            for i in range(2,self.k):
                t2=2*(laplacian@t1)-t0; terms.append(self.lins[i](t2)); t0,t1=t1,t2
        return F.relu(sum(terms)+self.bias)
class ChebNet(nn.Module):
    def __init__(self,in_dim,hidden=64,dropout=.15):
        super().__init__(); self.c1=ChebLayer(in_dim,hidden,3); self.c2=ChebLayer(hidden,hidden,3); self.drop=dropout; self.head=nn.Sequential(nn.Linear(hidden*2,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))
    def forward(self,x,edge_index):
        laplacian = _scaled_laplacian(x, edge_index)
        h=F.dropout(self.c1(x,edge_index,laplacian),self.drop,training=self.training)
        h=self.c2(h,edge_index,laplacian if h.dtype == laplacian.dtype else None)
        return self.head(torch.cat([h.mean(-2),h.max(-2).values],dim=-1)).squeeze(-1)

class ResGatedLayer(nn.Module):
    def __init__(self,in_dim,out_dim):
        super().__init__(); self.src=nn.Linear(in_dim,out_dim); self.gate=nn.Linear(in_dim*2,out_dim); self.update=nn.Sequential(nn.Linear(out_dim,out_dim),nn.GELU(),nn.Linear(out_dim,out_dim)); self.skip=nn.Linear(in_dim,out_dim); self.norm=nn.LayerNorm(out_dim)
    def forward(self,x,edge_index):
        agg=x.new_zeros((*x.shape[:-1],self.skip.out_features)); den=torch.zeros_like(agg)
        if edge_index.numel():
            s,d=edge_index[0].long(),edge_index[1].long(); source=x.index_select(-2,s); dest=x.index_select(-2,d); g=torch.sigmoid(self.gate(torch.cat([source,dest],-1))); msg=self.src(source)*g; agg.index_add_(-2,d,msg); den.index_add_(-2,d,g)
        agg=agg/den.clamp_min(1e-6); return F.gelu(self.norm(self.skip(x)+self.update(agg)))
class ResGatedGCN(nn.Module):
    def __init__(self,in_dim,hidden=64,dropout=.15):
        super().__init__(); self.l1=ResGatedLayer(in_dim,hidden); self.l2=ResGatedLayer(hidden,hidden); self.drop=dropout; self.head=nn.Sequential(nn.Linear(hidden*2,hidden),nn.GELU(),nn.Dropout(dropout),nn.Linear(hidden,1))
    def forward(self,x,edge_index):
        h=F.dropout(self.l1(x,edge_index),self.drop,training=self.training); h=self.l2(h,edge_index)
        return self.head(torch.cat([h.mean(-2),h.max(-2).values],dim=-1)).squeeze(-1)

class GraphAttentionLayer(nn.Module):
    """Multi-head scaled dot-product attention masked to graph neighbors."""
    def __init__(self,in_dim,out_dim,heads=4):
        super().__init__(); self.heads=heads; self.dk=out_dim; self.q=nn.Linear(in_dim,heads*out_dim); self.k=nn.Linear(in_dim,heads*out_dim); self.v=nn.Linear(in_dim,heads*out_dim); self.out=nn.Linear(heads*out_dim,out_dim); self.skip=nn.Linear(in_dim,out_dim); self.norm=nn.LayerNorm(out_dim)
    def forward(self,x,edge_index):
        n=x.size(-2); h=self.heads; d=self.dk
        shape=(*x.shape[:-1],h,d)
        q=self.q(x).view(shape); k=self.k(x).view(shape); v=self.v(x).view(shape)
        mask=torch.eye(n,dtype=torch.bool,device=x.device)
        if edge_index.numel(): mask[edge_index[0].long(),edge_index[1].long()]=True
        scores=torch.einsum('...ihd,...jhd->...hij',q,k)/(d**.5); scores=scores.masked_fill(~mask,torch.finfo(scores.dtype).min)
        attn=torch.softmax(scores,dim=-1); z=torch.einsum('...hij,...jhd->...ihd',attn,v).reshape(*x.shape[:-1],h*d)
        return F.gelu(self.norm(self.skip(x)+self.out(z)))
class GraphTransformer(nn.Module):
    def __init__(self,in_dim,hidden=32,dropout=.15):
        super().__init__(); self.t1=GraphAttentionLayer(in_dim,hidden,4); self.t2=GraphAttentionLayer(hidden,hidden,4); self.drop=dropout; self.head=nn.Sequential(nn.Linear(hidden*2,hidden),nn.GELU(),nn.Dropout(dropout),nn.Linear(hidden,1))
    def forward(self,x,edge_index):
        h=F.dropout(self.t1(x,edge_index),self.drop,training=self.training); h=self.t2(h,edge_index)
        return self.head(torch.cat([h.mean(-2),h.max(-2).values],dim=-1)).squeeze(-1)

MODEL_REGISTRY={"GraphSAGE":GraphSAGE,"ChebNet":ChebNet,"ResGatedGCN":ResGatedGCN,"GraphTransformer":GraphTransformer}
def build_model(name: str, in_dim: int, hidden: int=64, dropout: float=.15):
    if name not in MODEL_REGISTRY: raise ValueError(f"Unknown model {name!r}; choose from {', '.join(MODEL_REGISTRY)}")
    return MODEL_REGISTRY[name](in_dim,hidden,dropout)
