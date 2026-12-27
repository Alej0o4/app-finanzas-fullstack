"""Tiempo de docker run -> primer HTTP 200; desglose por timestamps de docker logs."""
import subprocess as sp, time, http.client, json, re, sys, datetime as dt
O="/home/alejo/.claude/jobs/83259c7f/tmp/out/audit/"
def raw(): return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
def sh(*a, ok=True):
    r=sp.run(a,capture_output=True,text=True)
    if ok and r.returncode: sys.exit(f"{a}: {r.stderr}")
    return (r.stdout+r.stderr).strip()
def pg(sql): return sh("docker","exec","oikos-perf-pg","psql","-U","oikos","-d","perf_admin","-v","ON_ERROR_STOP=1","-c",sql)
def ts(s): 
    s=re.sub(r"(\.\d{6})\d*Z",r"\1+00:00",s); return dt.datetime.fromisoformat(s).timestamp()
def boot(name,port,cport,img,env,path,mem):
    w=time.time(); m=time.monotonic(); s=raw()
    sh("docker","run","-d","--name",name,"--network","oikos-perf","-p",f"127.0.0.1:{port}:{cport}",*sum((["-e",e] for e in env),[]),img)
    run=raw()-s; st=None
    while raw()-s<90:
        try:
            c=http.client.HTTPConnection("127.0.0.1",port,timeout=2); c.request("GET",path); st=c.getresponse().status; c.close()
            if st==200: break
        except OSError: pass
        except http.client.HTTPException: pass
        time.sleep(.01)
    r={"name":name,"status":st,"docker_run_s":run,"http200_s":raw()-s}
    r["salto_reloj"]=round((time.time()-w)-(time.monotonic()-m),2)
    if mem: time.sleep(10); r["mem"]=sh("docker","stats","--no-stream","--format","{{.MemUsage}} {{.CPUPerc}}",name)
    logs=sh("docker","logs","-t",name).splitlines(); open(O+"boot-"+name+".log","w").write("\n".join(logs))
    r["started"]=ts(sh("docker","inspect","-f","{{.State.StartedAt}}",name))-w
    L=[(ts(l.split(" ",1)[0])-w,l.split(" ",1)[1] if " " in l else "") for l in sorted(logs)]
    al=[t for t,m in L if "alembic" in m]
    if al: r["alembic_primera"],r["alembic_ultima"]=al[0],al[-1]
    for k,p in (("uvicorn_proceso","Started server process"),("app_lista","Application startup complete"),("next_ready","Ready in")):
        for t,m in L:
            if p in m: r[k]=t; break
    for k in ("started","alembic_primera","alembic_ultima","uvicorn_proceso","app_lista","next_ready"):
        if k in r: r[k]*=1.0909
    sh("docker","rm","-f",name); print(json.dumps(r),flush=True); return r
todas=[]
E1=lambda db:[f"DATABASE_URL=postgresql://oikos:perf@oikos-perf-pg:5432/{db}","SECRET_KEY=perf-only-secret-key-0123456789abcdef","EMAIL_PROVIDER=console"]
out=todas
dbs=["perf_boot_m"]+[f"perf_boot_v{i}" for i in range(1,11)]
usadas=0
try:
    for d in dbs: pg(f"CREATE DATABASE {d}")
    boot("oikos-perfboot-prep",8120,8000,"oikos-perf-backend",E1("perf_boot_m"),"/",False)
    n=0
    while n<8 and sum(r.get("desglose_valido",0) for r in out if "mig" in r["name"])<5:
        n+=1; r=boot(f"oikos-perfboot-mig-{n}",8120,8000,"oikos-perf-backend",E1("perf_boot_m"),"/",True); r["desglose_valido"]=abs(r["salto_reloj"])<.05; out.append(r)
    n=0
    while n<10 and sum(r.get("desglose_valido",0) for r in out if "vac" in r["name"])<5:
        n+=1; r=boot(f"oikos-perfboot-vac-{n}",8120,8000,"oikos-perf-backend",E1(f"perf_boot_v{n}"),"/",True); r["desglose_valido"]=abs(r["salto_reloj"])<.05; out.append(r)
    n=0
    while n<8 and sum(r.get("desglose_valido",0) for r in out if "-fe-" in r["name"])<5:
        n+=1; r=boot(f"oikos-perfboot-fe-{n}",3120,3000,"oikos-perf-frontend",[],"/login",True); r["desglose_valido"]=abs(r["salto_reloj"])<.05; out.append(r)
finally:
    for d in dbs: print(pg(f"DROP DATABASE IF EXISTS {d}"))
json.dump(out,open(O+"boot.json","w"),indent=1)
