const BASE=(import.meta.env.VITE_API_BASE_URL||'http://localhost:8000').replace(/\/$/,'');
export async function api<T>(path:string,options?:RequestInit):Promise<T>{const r=await fetch(`${BASE}${path}`,{...options,headers:{'Content-Type':'application/json',...(options?.headers||{})}});if(!r.ok){let m=`Request failed (${r.status})`;try{m=(await r.json()).detail||m}catch{}throw new Error(m)}return r.json() as Promise<T>}
export const apiUrl=(path:string)=>`${BASE}${path}`;
export const exportUrl=()=>apiUrl('/api/dataset/export.csv');
