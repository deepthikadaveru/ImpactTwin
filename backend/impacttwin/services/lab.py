import json,shutil,subprocess
class LabAdapter:
    def status(self):
        if not shutil.which("docker"):return {"available":False,"message":"Docker CLI unavailable in API runtime.","nodes":[]}
        p=subprocess.run(["docker","ps","--format","{{json .}}"],capture_output=True,text=True,timeout=8)
        if p.returncode:return {"available":False,"message":(p.stderr or "Docker query failed")[:400],"nodes":[]}
        rows=[]
        for line in p.stdout.splitlines():
            try:r=json.loads(line)
            except json.JSONDecodeError:continue
            if "clab-impacttwin-" in r.get("Names",""):rows.append({"name":r.get("Names"),"status":r.get("Status"),"image":r.get("Image")})
        return {"available":bool(rows),"message":"ImpactTwin lab nodes detected." if rows else "Docker reachable; no ImpactTwin lab nodes detected.","nodes":rows}
    def exec(self,node,command):
        if not node.startswith("clab-impacttwin-"):raise ValueError("Refusing commands outside ImpactTwin lab.")
        if not shutil.which("docker"):raise RuntimeError("Docker CLI unavailable.")
        p=subprocess.run(["docker","exec",node,*command],capture_output=True,text=True,timeout=20)
        if p.returncode:raise RuntimeError((p.stderr or p.stdout)[-500:])
        return p.stdout
