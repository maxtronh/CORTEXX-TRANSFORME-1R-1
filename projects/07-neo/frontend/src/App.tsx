import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import {
  Activity, ArrowDownRight, ArrowUpRight, Atom, Bell, ChevronDown,
  CircleHelp, Command, Database, Gauge, Globe2, Orbit, Radio,
  RefreshCw, Search, Settings2, ShieldCheck, Telescope, Waves,
} from "lucide-react";
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip,
  XAxis, YAxis,
} from "recharts";
import { neoApi, type CADApproach, type DataSource, type Health, type SBDBObject, type StoredNEOObject, type StoredApproach, type IngestionRun } from "./api";

const approachTrend = [
  { month: "Jan", count: 18 }, { month: "Feb", count: 24 },
  { month: "Mar", count: 21 }, { month: "Apr", count: 31 },
  { month: "May", count: 27 }, { month: "Jun", count: 38 },
  { month: "Jul", count: 34 }, { month: "Aug", count: 43 },
  { month: "Sep", count: 39 }, { month: "Oct", count: 48 },
  { month: "Nov", count: 44 }, { month: "Dec", count: 56 },
];

const objects = [
  { name: "433 Eros", type: "Amor", distance: "0.148 AU", velocity: "5.02 km/s", status: "Tracked", color: "cyan" },
  { name: "99942 Apophis", type: "Aten", distance: "0.101 AU", velocity: "7.42 km/s", status: "Tracked", color: "violet" },
  { name: "101955 Bennu", type: "Apollo", distance: "0.003 AU", velocity: "6.14 km/s", status: "Tracked", color: "amber" },
  { name: "162173 Ryugu", type: "Apollo", distance: "0.012 AU", velocity: "5.87 km/s", status: "Tracked", color: "green" },
];

const navGroups = [
  { label: "WORKSPACE", items: [{ name: "Overview", icon: Gauge }, { name: "Asteroid Explorer", icon: Telescope }, { name: "Approach Timeline", icon: Activity }, { name: "Orbit Visualizer", icon: Orbit }] },
  { label: "INTELLIGENCE", items: [{ name: "Analytics Studio", icon: Waves }, { name: "Data Sources", icon: Database }, { name: "Database Explorer", icon: Database }] },
];

function App() {
  const [active, setActive] = useState("Overview");
  const [health, setHealth] = useState<Health | null>(null);
  const [apiState, setApiState] = useState<"checking" | "online" | "offline">("checking");
  const [query, setQuery] = useState("");
  const [approaches, setApproaches] = useState<CADApproach[]>([]);
  const [approachState, setApproachState] = useState<"loading" | "live" | "error">("loading");
  const [sourceRecords, setSourceRecords] = useState<DataSource[]>([]);
  const [sourceState, setSourceState] = useState<"loading" | "live" | "error">("loading");
  const [objectQuery, setObjectQuery] = useState("433");
  const [objectRecord, setObjectRecord] = useState<SBDBObject | null>(null);
  const [objectState, setObjectState] = useState<"idle" | "loading" | "live" | "error">("idle");
  const [objectError, setObjectError] = useState("");
  const [objectApiVersion, setObjectApiVersion] = useState("unknown");
  const [objectRequestedAt, setObjectRequestedAt] = useState("");
  const [storedObjects, setStoredObjects] = useState<StoredNEOObject[]>([]);
  const [storedApproaches, setStoredApproaches] = useState<StoredApproach[]>([]);
  const [ingestionRuns, setIngestionRuns] = useState<IngestionRun[]>([]);
  const [databaseState, setDatabaseState] = useState<"idle" | "loading" | "live" | "error">("idle");
  const [databaseError, setDatabaseError] = useState("");

  useEffect(() => {
    neoApi.health().then((result) => {
      setHealth(result);
      setApiState("online");
    }).catch(() => setApiState("offline"));
    neoApi.approaches().then((result) => {
      setApproaches(result.close_approaches ?? []);
      setApproachState("live");
    }).catch(() => setApproachState("error"));
    neoApi.sources().then((result) => {
      setSourceRecords(result);
      setSourceState("live");
    }).catch(() => setSourceState("error"));
  }, []);

  useEffect(() => {
    if (active !== "Database Explorer") return;
    let cancelled = false;
    setDatabaseState("loading");
    setDatabaseError("");
    Promise.all([neoApi.storedObjects(), neoApi.storedApproaches(), neoApi.ingestionRuns()])
      .then(([objectRows, approachRows, runRows]) => {
        if (cancelled) return;
        setStoredObjects(objectRows); setStoredApproaches(approachRows); setIngestionRuns(runRows);
        setDatabaseState("live");
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setDatabaseError(error instanceof Error ? error.message : "Database API request failed.");
        setDatabaseState("error");
      });
    return () => { cancelled = true; };
  }, [active]);

  const filtered = objects.filter((item) => item.name.toLowerCase().includes(query.toLowerCase()));
  const lookupObject = async () => {
    const designation = objectQuery.trim();
    if (!designation) return;
    setObjectState("loading");
    setObjectError("");
    try {
      const response = await neoApi.object(designation);
      if (!response.object) throw new Error("JPL response did not contain an object record.");
      setObjectRecord(response.object);
      setObjectApiVersion(response.api_version || "unknown");
      setObjectRequestedAt(response.request_timestamp || "");
      setObjectState("live");
    } catch (error) {
      setObjectRecord(null);
      setObjectError(error instanceof Error ? error.message : "Object lookup failed.");
      setObjectState("error");
    }
  };
  const filteredApproaches = approaches.filter((item) =>
    `${item.des ?? ""} ${item.body ?? ""}`.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Orbit size={21} /></div><div><strong>NEO<span> / </span>ANALYTICS</strong><small>MISSION CONTROL</small></div></div>
        <div className="workspace-switch"><div className="workspace-icon"><Atom size={17} /></div><div><strong>Research Lab</strong><small>Personal workspace</small></div><ChevronDown size={15} /></div>
        {navGroups.map((group) => <div className="nav-group" key={group.label}><p>{group.label}</p>{group.items.map(({ name, icon: Icon }) => <button key={name} className={active === name ? "nav-item active" : "nav-item"} onClick={() => setActive(name)}><Icon size={17} /><span>{name}</span>{name === "Overview" && <i />}</button>)}</div>)}
        <div className="sidebar-bottom"><div className="help-card"><CircleHelp size={17} /><div><strong>Need a hand?</strong><small>Explore the documentation</small></div></div><button className="nav-item"><Settings2 size={17} /><span>Settings</span></button><div className="profile"><div className="avatar">NX</div><div><strong>NEO Researcher</strong><small>Free workspace</small></div><ChevronDown size={15} /></div></div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <b>{active}</b></div><div className="top-actions"><div className="system-status"><span className={apiState === "online" ? "status-dot live" : "status-dot"} />{apiState === "online" ? "API connected" : apiState === "offline" ? "API unavailable" : "Checking API"} </div><button className="icon-button" aria-label="Search"><Search size={18} /></button><button className="icon-button" aria-label="Notifications"><Bell size={18} /><i /></button><div className="top-avatar">NX</div></div></header>

        <div className="content">
          {active === "Database Explorer" ? (
            <DatabaseExplorerPage objects={storedObjects} approaches={storedApproaches} runs={ingestionRuns} state={databaseState} error={databaseError} />
          ) : active === "Asteroid Explorer" ? (
            <ExplorerPage query={objectQuery} setQuery={setObjectQuery} record={objectRecord} state={objectState} error={objectError} onLookup={lookupObject} apiVersion={objectApiVersion} requestedAt={objectRequestedAt} />
          ) : active === "Orbit Visualizer" ? (
            <OrbitVisualizer record={objectRecord} onExplore={() => setActive("Asteroid Explorer")} />
          ) : active === "Data Sources" ? (
            <DataSourcesPage sources={sourceRecords} state={sourceState} />
          ) : active === "Approach Timeline" ? (
            <ApproachTimelinePage approaches={approaches} state={approachState} />
          ) : active === "Analytics Studio" ? (
            <AnalyticsStudioPage />
          ) : (
          <>
          <section className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> NEAR-EARTH OBJECT INTELLIGENCE</div><h1>Mission overview<span>.</span></h1><p>Your orbital research, organized in one place.</p></div><div className="heading-actions"><button className="secondary-button" onClick={() => window.location.reload()}><RefreshCw size={15} /> Refresh data</button><button className="primary-button" onClick={() => setActive("Asteroid Explorer")}><Command size={15} /> Explore objects</button></div></section>

          <section className="hero-panel"><div className="hero-copy"><div className="hero-tag"><Radio size={13} /> ORBITAL MONITORING</div><h2>Understanding our<br /><em>cosmic neighborhood.</em></h2><p>Explore near-Earth objects, study orbital behavior, and follow close approaches using published NASA/JPL data.</p><button className="hero-link" onClick={() => setActive("Asteroid Explorer")}>Open asteroid explorer <ArrowUpRight size={15} /></button></div><div className="orbit-art" aria-hidden="true"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="orbit orbit-three" /><div className="planet planet-sun" /><div className="planet planet-earth" /><div className="planet planet-moon" /><div className="orbit-label label-earth">EARTH</div><div className="orbit-label label-sun">SOL</div><div className="orbit-label label-neo">NEO-433</div><div className="star star-a" /><div className="star star-b" /><div className="star star-c" /></div><div className="hero-foot"><span><ShieldCheck size={14} /> Source-attributed observations</span><span><Globe2 size={14} /> JPL Small-Body Dynamics</span><span className="preview-pill">UI PREVIEW DATA</span></div></section>

          <section className="metric-grid"><Metric icon={<Telescope size={17} />} label="Objects monitored" value="34,208" change="+2.4%" note="sample dashboard metric" tone="cyan" /><Metric icon={<Activity size={17} />} label="Close approaches" value="1,284" change="+8.1%" note="sample dashboard metric" tone="violet" /><Metric icon={<Orbit size={17} />} label="Orbit solutions" value="28,619" change="+1.6%" note="sample dashboard metric" tone="blue" /><Metric icon={<Database size={17} />} label="Data sources" value="02" change="Connected" note={health?.service ?? "Awaiting API response"} tone="green" /></section>

          <section className="analytics-grid"><div className="panel chart-panel"><div className="panel-heading"><div><span className="panel-kicker">OBSERVATION ACTIVITY</span><h3>Close approach trend</h3><p>Illustrative monthly series · not live JPL counts</p></div><button className="select-button">Last 12 months <ChevronDown size={14} /></button></div><div className="chart-legend"><span><i /> Recorded approaches</span><small>DEMO SERIES</small></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={approachTrend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id="approachFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#38d6d0" stopOpacity={0.25} /><stop offset="100%" stopColor="#38d6d0" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#202b40" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: "#71809a", fontSize: 11 }} dy={10} /><YAxis axisLine={false} tickLine={false} tick={{ fill: "#71809a", fontSize: 11 }} /><Tooltip contentStyle={{ background: "#101a2b", border: "1px solid #29364d", borderRadius: 10, color: "#e8f0ff" }} /><Area type="monotone" dataKey="count" stroke="#38d6d0" strokeWidth={2.5} fill="url(#approachFill)" /></AreaChart></ResponsiveContainer></div></div>
          <div className="panel source-panel"><div className="panel-heading"><div><span className="panel-kicker">DATA PIPELINE</span><h3>Source status</h3><p>Local API health · upstream not verified</p></div><span className="live-badge"><i /> LIVE CHECK</span></div><SourceRow icon={<Globe2 size={17} />} name="JPL Small-Body Database" detail="Object and orbital parameters" state={apiState} /><SourceRow icon={<Waves size={17} />} name="JPL Close Approach Data" detail="Earth encounter observations" state={apiState} /><div className="source-note"><ShieldCheck size={15} /><span>{health?.upstream === "not_checked" ? "Backend healthy; upstream services are not checked by this endpoint." : "Connection indicator reflects the local API health endpoint."}</span></div></div></section>

          <section className="panel table-panel"><div className="panel-heading table-heading"><div><span className="panel-kicker">OBJECT CATALOG</span><h3>Tracked objects</h3><p>Example catalog rows for the dashboard preview</p></div><div className="table-actions"><div className="search-field"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search objects..." /></div><button className="select-button">All types <ChevronDown size={14} /></button></div></div><div className="table-scroll"><table><thead><tr><th>OBJECT DESIGNATION</th><th>ORBIT CLASS</th><th>APPROACH DISTANCE</th><th>RELATIVE VELOCITY</th><th>STATUS</th></tr></thead><tbody>{filtered.map((item) => <tr key={item.name}><td><span className="object-icon"><Orbit size={15} /></span><strong>{item.name}</strong></td><td><span className={`type-chip ${item.color}`}>{item.type}</span></td><td>{item.distance}</td><td>{item.velocity}</td><td><span className="tracked"><i /> {item.status}</span></td></tr>)}</tbody></table>{filtered.length === 0 && <div className="empty-state">No matching preview objects.</div>}</div><div className="table-footer"><span>Showing {filtered.length} of {objects.length} illustrative entries</span><button onClick={() => setActive("Asteroid Explorer")}>View catalog <ArrowUpRight size={14} /></button></div></section>
          <section className="panel table-panel"><div className="panel-heading table-heading"><div><span className="panel-kicker">LIVE JPL CAD RESPONSE</span><h3>Close approach records</h3><p>{approachState === "live" ? "Values returned by the NASA/JPL CAD API" : approachState === "error" ? "Live request unavailable; no sample records substituted" : "Loading API records…"}</p></div><div className="table-actions"><div className="search-field"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search designation..." /></div></div></div><div className="table-scroll"><table><thead><tr><th>OBJECT DESIGNATION</th><th>APPROACH DATE</th><th>DISTANCE (AU)</th><th>RELATIVE VELOCITY (KM/S)</th><th>BODY</th></tr></thead><tbody>{filteredApproaches.map((item, index) => <tr key={`${item.des ?? "unknown"}-${item.cd ?? index}-${item.orbit_id ?? ""}`}><td><strong>{item.des ?? "Not supplied"}</strong></td><td>{item.cd ?? "Not supplied"}</td><td>{item.dist == null ? "Not supplied" : item.dist.toLocaleString(undefined, { maximumFractionDigits: 8 })}</td><td>{item.v_rel == null ? "Not supplied" : item.v_rel.toLocaleString(undefined, { maximumFractionDigits: 4 })}</td><td>{item.body ?? "Not supplied"}</td></tr>)}</tbody></table>{approachState === "live" && filteredApproaches.length === 0 && <div className="empty-state">No records matched the current API response.</div>}{approachState === "error" && <div className="empty-state">Could not load JPL CAD records. Check the backend and refresh.</div>}</div><div className="table-footer"><span>{approachState === "live" ? `Showing ${filteredApproaches.length} of ${approaches.length} returned records` : "No live records available"}</span><span>API rows: {approaches.length}</span></div></section>
          <footer className="footer"><span>NEO ANALYTICS <b>·</b> RESEARCH INTERFACE</span><span>Scientific data should always be interpreted with source context and uncertainty.</span></footer>
          </>
          )}
        </div>
      </main>
    </div>
  );
}


function DatabaseExplorerPage({ objects: initialObjects, approaches: initialApproaches, runs, state, error }: {
  objects: StoredNEOObject[]; approaches: StoredApproach[]; runs: IngestionRun[];
  state: "idle" | "loading" | "live" | "error"; error: string;
}) {
  const fmt = (value:number|null, digits=6) => value == null ? "Not supplied" : value.toLocaleString(undefined,{maximumFractionDigits:digits});
  const [objectRows, setObjectRows] = useState(initialObjects);
  const [approachRows, setApproachRows] = useState(initialApproaches);
  const [objectSearch, setObjectSearch] = useState("");
  const [orbitClass, setOrbitClass] = useState("");
  const [neoOnly, setNeoOnly] = useState(false);
  const [phaOnly, setPhaOnly] = useState(false);
  const [objectSort, setObjectSort] = useState<"fetched_at"|"designation"|"name"|"spkid">("fetched_at");
  const [objectOrder, setObjectOrder] = useState<"asc"|"desc">("desc");
  const [objectPage, setObjectPage] = useState(0);
  const [objectTotal, setObjectTotal] = useState(initialObjects.length);
  const [objectLoading, setObjectLoading] = useState(false);
  const [objectError, setObjectError] = useState("");
  const [approachSearch, setApproachSearch] = useState("");
  const [body, setBody] = useState("");
  const [approachSort, setApproachSort] = useState<"date"|"distance"|"velocity">("date");
  const [approachOrder, setApproachOrder] = useState<"asc"|"desc">("asc");
  const [approachPage, setApproachPage] = useState(0);
  const [approachTotal, setApproachTotal] = useState(initialApproaches.length);
  const [approachLoading, setApproachLoading] = useState(false);
  const [approachError, setApproachError] = useState("");
  const pageSize = 25;

  useEffect(() => {
    if (state !== "live") return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setObjectLoading(true); setObjectError("");
      neoApi.searchStoredObjects({
        q: objectSearch || undefined, orbit_class: orbitClass || undefined,
        is_neo: neoOnly ? true : undefined, is_pha: phaOnly ? true : undefined,
        limit: pageSize, offset: objectPage * pageSize, sort_by: objectSort, order: objectOrder,
      }).then((result) => {
        if (cancelled) return;
        setObjectRows(result.items); setObjectTotal(result.total);
      }).catch((reason: unknown) => {
        if (!cancelled) setObjectError(reason instanceof Error ? reason.message : "Object search failed.");
      }).finally(() => { if (!cancelled) setObjectLoading(false); });
    }, 220);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [state, objectSearch, orbitClass, neoOnly, phaOnly, objectSort, objectOrder, objectPage]);

  useEffect(() => {
    if (state !== "live") return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      setApproachLoading(true); setApproachError("");
      neoApi.searchStoredApproaches({
        q: approachSearch || undefined, body: body || undefined,
        limit: pageSize, offset: approachPage * pageSize, sort_by: approachSort, order: approachOrder,
      }).then((result) => {
        if (cancelled) return;
        setApproachRows(result.items); setApproachTotal(result.total);
      }).catch((reason: unknown) => {
        if (!cancelled) setApproachError(reason instanceof Error ? reason.message : "Approach search failed.");
      }).finally(() => { if (!cancelled) setApproachLoading(false); });
    }, 220);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [state, approachSearch, body, approachSort, approachOrder, approachPage]);

  const pager = (page:number,total:number,setPage:(page:number)=>void) => <div className="table-footer">
    <span>{total === 0 ? "0 records" : `Showing ${page*pageSize+1}–${Math.min((page+1)*pageSize,total)} of ${total}`}</span>
    <div className="table-actions">
      <button className="secondary-button" disabled={page===0} onClick={()=>setPage(page-1)}>Previous</button>
      <button className="secondary-button" disabled={(page+1)*pageSize>=total} onClick={()=>setPage(page+1)}>Next</button>
    </div>
  </div>;

  return <div className="research-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> PERSISTED RESEARCH DATA</div><h1>Database explorer<span>.</span></h1><p>Search and browse persisted records. Source measurements and provenance remain unchanged.</p></div><span className={state==="live"?"live-badge":"tag-neutral"}>{state.toUpperCase()}</span></div>
    {state==="loading" && <section className="panel empty-state">Loading persisted records…</section>}
    {state==="error" && <section className="panel empty-state error-state"><strong>Database data unavailable</strong><p>{error}</p><p>Configure NEO_DATABASE_URL, apply the Alembic migration, and ingest records before opening this view.</p></section>}
    {state==="live" && <>
      <section className="metric-grid">
        <Metric icon={<Telescope size={17}/>} label="Matching objects" value={String(objectTotal)} change="Database" note="Current object filter" tone="cyan"/>
        <Metric icon={<Activity size={17}/>} label="Matching approaches" value={String(approachTotal)} change="Database" note="Current approach filter" tone="violet"/>
        <Metric icon={<RefreshCw size={17}/>} label="Ingestion runs" value={String(runs.length)} change="History" note="Recent recorded activity" tone="blue"/>
        <Metric icon={<Database size={17}/>} label="Successful runs" value={String(runs.filter(run=>run.status==="succeeded").length)} change="Recorded" note="Backend run status" tone="green"/>
      </section>
      <section className="panel table-panel">
        <div className="panel-heading table-heading"><div><span className="panel-kicker">DATABASE / NEO OBJECTS</span><h3>Persisted object catalog</h3><p>Server-side search, filters and pagination · source metadata retained.</p></div></div>
        <div className="table-actions">
          <div className="search-field"><Search size={15}/><input value={objectSearch} onChange={e=>{setObjectSearch(e.target.value);setObjectPage(0);}} placeholder="Search designation, name or SPK-ID"/></div>
          <select className="select-button" aria-label="Filter orbit class" value={orbitClass} onChange={e=>{setOrbitClass(e.target.value);setObjectPage(0);}}><option value="">All orbit classes</option><option value="AMO">AMO</option><option value="APO">APO</option><option value="ATE">ATE</option><option value="IEO">IEO</option><option value="TJN">TJN</option><option value="CEN">CEN</option><option value="HYP">HYP</option></select>
          <label className="tag-neutral"><input type="checkbox" checked={neoOnly} onChange={e=>{setNeoOnly(e.target.checked);setObjectPage(0);}}/> NEO only</label>
          <label className="tag-neutral"><input type="checkbox" checked={phaOnly} onChange={e=>{setPhaOnly(e.target.checked);setObjectPage(0);}}/> PHA only</label>
          <select className="select-button" aria-label="Sort objects" value={objectSort} onChange={e=>setObjectSort(e.target.value as typeof objectSort)}><option value="fetched_at">Sort: fetched</option><option value="designation">Designation</option><option value="name">Name</option><option value="spkid">SPK-ID</option></select>
          <button className="secondary-button" onClick={()=>setObjectOrder(v=>v==="asc"?"desc":"asc")}>{objectOrder==="asc"?"Ascending ↑":"Descending ↓"}</button>
        </div>
        {objectError && <div className="empty-state error-state">{objectError}</div>}
        <div className="table-scroll"><table><thead><tr><th>DESIGNATION</th><th>NAME</th><th>SPK-ID</th><th>ORBIT CLASS</th><th>NEO / PHA</th><th>FETCHED AT</th></tr></thead><tbody>{objectRows.map(item=><tr key={item.spkid}><td>{item.designation??"Not supplied"}</td><td>{item.name??"Not supplied"}</td><td>{item.spkid}</td><td>{item.orbit_class??"Not supplied"}</td><td>{item.is_neo==null?"—":item.is_neo?"NEO":"Not NEO"} / {item.is_pha==null?"—":item.is_pha?"PHA":"Not PHA"}</td><td>{new Date(item.fetched_at).toLocaleString()}</td></tr>)}</tbody></table>{objectLoading&&<div className="empty-state">Loading object results…</div>}{!objectLoading&&objectRows.length===0&&<div className="empty-state">No objects match these filters.</div>}</div>
        {pager(objectPage,objectTotal,setObjectPage)}
      </section>
      <section className="panel table-panel">
        <div className="panel-heading table-heading"><div><span className="panel-kicker">DATABASE / CLOSE APPROACHES</span><h3>Persisted approach records</h3><p>Filter by object or close-approach body. Uncertainty is not recalculated.</p></div></div>
        <div className="table-actions">
          <div className="search-field"><Search size={15}/><input value={approachSearch} onChange={e=>{setApproachSearch(e.target.value);setApproachPage(0);}} placeholder="Search object or SPK-ID"/></div>
          <select className="select-button" aria-label="Filter body" value={body} onChange={e=>{setBody(e.target.value);setApproachPage(0);}}><option value="">All bodies</option><option value="Earth">Earth</option><option value="Mars">Mars</option><option value="Venus">Venus</option></select>
          <select className="select-button" aria-label="Sort approaches" value={approachSort} onChange={e=>setApproachSort(e.target.value as typeof approachSort)}><option value="date">Sort: date</option><option value="distance">Distance</option><option value="velocity">Velocity</option></select>
          <button className="secondary-button" onClick={()=>setApproachOrder(v=>v==="asc"?"desc":"asc")}>{approachOrder==="asc"?"Ascending ↑":"Descending ↓"}</button>
        </div>
        {approachError && <div className="empty-state error-state">{approachError}</div>}
        <div className="table-scroll"><table><thead><tr><th>OBJECT</th><th>DATE</th><th>BODY</th><th>DISTANCE (AU)</th><th>VELOCITY (KM/S)</th><th>TIME UNCERTAINTY</th></tr></thead><tbody>{approachRows.map((item,index)=><tr key={item.spkid+item.date+index}><td>{item.designation??item.spkid}</td><td>{item.date}</td><td>{item.body}</td><td>{fmt(item.distance_au,9)}</td><td>{fmt(item.relative_velocity_km_s,5)}</td><td>{item.time_uncertainty??"Not supplied"}</td></tr>)}</tbody></table>{approachLoading&&<div className="empty-state">Loading approach results…</div>}{!approachLoading&&approachRows.length===0&&<div className="empty-state">No approach records match these filters.</div>}</div>
        {pager(approachPage,approachTotal,setApproachPage)}
      </section>
      <section className="panel table-panel"><div className="panel-heading table-heading"><div><span className="panel-kicker">DATABASE / INGESTION HISTORY</span><h3>Recent ingestion runs</h3><p>Run status and record counts from persistence.</p></div></div><div className="table-scroll"><table><thead><tr><th>RUN</th><th>STATUS</th><th>STARTED</th><th>SEEN</th><th>WRITTEN</th><th>ERROR</th></tr></thead><tbody>{runs.map(run=><tr key={run.id}><td>#{run.id}</td><td>{run.status}</td><td>{new Date(run.started_at).toLocaleString()}</td><td>{run.records_seen}</td><td>{run.records_written}</td><td>{run.error_summary??"—"}</td></tr>)}</tbody></table>{runs.length===0&&<div className="empty-state">No ingestion runs recorded.</div>}</div><div className="table-footer"><span>{runs.length} recent runs</span><span>Audit history</span></div></section>
    </>}
  </div>;
}

function ApproachTimelinePage({ approaches, state }: { approaches: CADApproach[]; state: "loading" | "live" | "error" }) {
  const ordered = [...approaches].sort((left, right) => (left.cd || "").localeCompare(right.cd || ""));
  return <div className="research-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> CLOSE APPROACH MONITOR</div><h1>Approach timeline<span>.</span></h1><p>Chronological view of records returned by the JPL CAD endpoint.</p></div><span className="tag-neutral">MAX 100 API ROWS</span></div>
    <section className="panel timeline-panel"><div className="panel-heading"><div><span className="panel-kicker">LIVE CAD RECORDS</span><h3>Earth close approaches</h3><p>Dates, distances and velocities are shown as returned by the source.</p></div><span className={state === "live" ? "live-badge" : "tag-neutral"}>{state === "live" ? "API RESPONSE" : state.toUpperCase()}</span></div>
      {state === "loading" && <div className="empty-state">Loading CAD records…</div>}
      {state === "error" && <div className="empty-state error-state">Could not load CAD records. Check the backend connection.</div>}
      {state === "live" && ordered.length === 0 && <div className="empty-state">The current CAD response contains no records.</div>}
      {state === "live" && ordered.length > 0 && <div className="timeline-list">{ordered.map((item, index) => <div className="timeline-item" key={(item.des || "unknown") + "-" + (item.cd || index) + "-" + index}><div className="timeline-marker"><i /></div><div className="timeline-date">{item.cd || "Date not supplied"}</div><div className="timeline-detail"><strong>{item.des || "Designation not supplied"}</strong><small>{item.body || "Close-approach body not supplied"}</small></div><div className="timeline-measure"><b>{item.dist == null ? "—" : item.dist.toLocaleString(undefined, { maximumFractionDigits: 8 }) + " AU"}</b><small>Nominal distance</small></div><div className="timeline-measure"><b>{item.v_rel == null ? "—" : item.v_rel.toLocaleString(undefined, { maximumFractionDigits: 4 }) + " km/s"}</b><small>Relative velocity</small></div></div>)}</div>}
      <div className="table-footer"><span>{state === "live" ? ordered.length + " rows returned by JPL CAD" : "No live rows available"}</span><span>Source uncertainty is not recalculated here.</span></div>
    </section>
  </div>;
}

function AnalyticsStudioPage() {
  return <div className="research-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> EXPERIMENTAL RESEARCH</div><h1>Analytics studio<span>.</span></h1><p>Real JPL SBDB export · reproducible research run · not a production model.</p></div><span className="tag-violet">EXPERIMENTAL · TRAINED</span></div>
    <section className="model-status-grid">
      <article className="panel model-status-card"><span className="panel-kicker">MODEL 01 · SUPERVISED LEARNING</span><h3>Orbit-class baseline</h3><span className="tag-violet">RESEARCH RUN #2</span><p>Random Forest trained to reproduce the JPL-published orbit-class label from orbital properties in the same SBDB record.</p><div className="model-fact"><small>Dataset</small><b>43,653 JPL NEO records</b></div><div className="model-fact"><small>Split</small><b>34,922 train · 8,731 test</b></div><div className="model-fact"><small>Source</small><b>SBDB Query API · v1.0</b></div></article>
      <article className="panel model-status-card"><span className="panel-kicker">DATA QUALITY & EVALUATION</span><h3>Validation summary</h3><ul><li>0 duplicate SPK-IDs</li><li>0 missing identifiers or orbit-class labels</li><li>43,653 / 43,653 rows matched JPL's reported count</li><li>Diameter missing in 97.1%; excluded from features</li><li>Rare classes flagged: ETc (6), JFC (11)</li></ul></article>
    </section>
    <section className="model-metric-grid">
      <article className="panel model-metric-card"><small>HOLDOUT ACCURACY</small><strong>99.94%</strong><span>Majority baseline · 56.74%</span></article>
      <article className="panel model-metric-card"><small>MACRO F1</small><strong>92.72%</strong><span>Majority baseline · 9.05%</span></article>
      <article className="panel model-metric-card"><small>BALANCED ACCURACY</small><strong>89.06%</strong><span>Majority baseline · 12.50%</span></article>
    </section>
    <section className="panel model-policy"><span className="panel-kicker">SCIENTIFIC INTERPRETATION</span><h3>High scores need context</h3><p>The target is JPL's own orbit-class label, and orbital properties used to define that class are also model inputs. These metrics measure label reproduction, not independent orbit discovery. Two classes have very small samples, and a random holdout does not establish time-based generalization. The model is not an orbit propagator and does not predict close approaches, collision probability, impact risk or object danger.</p><a className="artifact-link" href="https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/50165040477" target="_blank" rel="noreferrer">Open dataset and model artifacts <ArrowUpRight size={14} /></a></section>
  </div>;
}

function DataSourcesPage({ sources, state }: { sources: DataSource[]; state: "loading" | "live" | "error" }) {
  return <div className="research-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> SCIENTIFIC PROVENANCE</div><h1>Data sources<span>.</span></h1><p>Upstream references configured by the NEO Analytics backend.</p></div></div>
    {state === "loading" && <div className="panel empty-state">Loading configured source metadata…</div>}
    {state === "error" && <div className="panel empty-state error-state">Could not load source metadata from the backend.</div>}
    {state === "live" && <div className="source-catalog">{sources.map((source) => <article className="panel source-card" key={source.id}><div className="source-card-head"><div className="source-icon"><Database size={18} /></div><span className="tag-neutral">{source.id}</span></div><h3>{source.name}</h3><p>{source.purpose}</p><a href={source.url} target="_blank" rel="noreferrer">Official API documentation <ArrowUpRight size={14} /></a></article>)}</div>}
    <div className="panel provenance-policy"><span className="panel-kicker">SCIENTIFIC DATA POLICY</span><h3>Provenance before interpretation</h3><p>Configured source metadata does not mean the upstream API is currently reachable. Each observation must retain its source, retrieval time, API version, request parameters and published uncertainty. Missing values remain missing; the platform does not invent measurements or calculate impact-risk scores.</p><div className="source-health-note"><ShieldCheck size={15} /> Local backend health and upstream provider availability are separate checks.</div></div>
  </div>;
}

function ExplorerPage({ query, setQuery, record, state, error, onLookup, apiVersion, requestedAt }: {
  query: string; setQuery: (value: string) => void; record: SBDBObject | null;
  state: "idle" | "loading" | "live" | "error"; error: string; onLookup: () => void;
  apiVersion: string; requestedAt: string;
}) {
  const orbit = record?.orbit;
  const physical = record?.phys_par;
  return <div className="research-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> JPL SBDB OBJECT LOOKUP</div><h1>Asteroid explorer<span>.</span></h1><p>Search a designation or name and inspect the published SBDB response.</p></div></div>
    <section className="panel lookup-panel"><div className="lookup-form"><div className="search-field lookup-input"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") onLookup(); }} placeholder="Try 433, Eros, Apophis…" /></div><button className="primary-button" onClick={onLookup} disabled={state === "loading"}>{state === "loading" ? "Searching…" : "Lookup object"}</button></div>
      {state === "idle" && <div className="empty-state">Enter an asteroid designation or name to load live JPL SBDB data.</div>}
      {state === "loading" && <div className="empty-state">Querying NASA/JPL Small-Body Database…</div>}
      {state === "error" && <div className="empty-state error-state">{error}</div>}
    </section>
    {record && <><section className="object-summary">
      <div className="panel object-identity"><span className="panel-kicker">JPL OBJECT RECORD</span><h2>{record.name || record.fullname || record.full_name || record.pdes || "Unnamed object"}</h2><p>{record.pdes || "Designation not supplied"} · SPK-ID {record.spkid || "Not supplied"}</p><div className="object-tags">{record.neo === true && <span className="tag-cyan">NEO</span>}{record.pha === true && <span className="tag-violet">PHA</span>}{(orbit?.class || orbit?.class_) && <span className="tag-neutral">{orbit.class || orbit.class_}</span>}</div></div>
      <div className="panel object-facts"><span className="panel-kicker">PHYSICAL PARAMETERS</span><div className="fact-grid"><Fact label="Absolute magnitude H" value={physical?.h} /><Fact label="Diameter (km)" value={physical?.diam} /><Fact label="Diameter uncertainty (km)" value={physical?.diam_sigma} /><Fact label="Albedo" value={physical?.albedo} /></div></div>
    </section>
    <section className="panel orbit-elements"><div className="panel-heading"><div><span className="panel-kicker">ORBITAL SOLUTION</span><h3>Published orbital elements</h3><p>Source values retained as reported by SBDB.</p></div><span className="tag-neutral">{orbit?.epoch_cal || (orbit?.epoch != null ? "JD " + orbit.epoch : "Epoch unavailable")}</span></div>
      <div className="element-grid"><Fact label="Semi-major axis (AU)" value={orbit?.a} /><Fact label="Eccentricity" value={orbit?.e} /><Fact label="Inclination (°)" value={orbit?.i} /><Fact label="Perihelion (AU)" value={orbit?.q} /><Fact label="Ascending node (°)" value={orbit?.om} /><Fact label="Argument perihelion (°)" value={orbit?.w} /><Fact label="Mean anomaly (°)" value={orbit?.ma} /><Fact label="MOID (AU)" value={orbit?.moid} /><Fact label="Orbital period (days)" value={orbit?.per} /></div>
    </section><div className="provenance-strip"><span>SBDB API version: <b>{apiVersion}</b></span><span>Requested: <b>{requestedAt ? new Date(requestedAt).toLocaleString() : "Not supplied"}</b></span></div></>}
  </div>;
}

function Fact({ label, value }: { label: string; value: number | string | null | undefined }) {
  const formatted = typeof value === "number" ? value.toLocaleString(undefined, { maximumFractionDigits: 8 }) : value ?? "Not supplied";
  return <div className="fact"><small>{label}</small><strong>{formatted}</strong></div>;
}

function OrbitVisualizer({ record, onExplore }: { record: SBDBObject | null; onExplore: () => void }) {
  const orbit = record?.orbit;
  const a = orbit?.a;
  const eccentricity = orbit?.e;
  const valid = typeof a === "number" && a > 0 && typeof eccentricity === "number" && eccentricity >= 0 && eccentricity < 1;
  const scaledA = valid ? 105 * Math.min(a, 2.2) / 2.2 : 0;
  const scaledB = valid ? scaledA * Math.sqrt(1 - eccentricity * eccentricity) : 0;
  const angle = (((orbit?.om ?? 0) + (orbit?.w ?? 0)) * Math.PI) / 180;
  const cx = 180 + (valid ? scaledA * (1 - eccentricity) * Math.cos(angle) : 0);
  const cy = 180 + (valid ? scaledA * (1 - eccentricity) * Math.sin(angle) : 0);
  const path = valid ? Array.from({ length: 121 }, (_, index) => {
    const t = (index / 120) * Math.PI * 2;
    const x = scaledA * Math.cos(t) - scaledA * eccentricity;
    const y = scaledB * Math.sin(t);
    const rx = x * Math.cos(angle) - y * Math.sin(angle);
    const ry = x * Math.sin(angle) + y * Math.cos(angle);
    return (index === 0 ? "M" : "L") + " " + (180 + rx) + " " + (180 + ry);
  }).join(" ") + " Z" : "";
  return <div className="research-page"><div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> ORBITAL GEOMETRY</div><h1>Orbit visualizer<span>.</span></h1><p>Schematic 2D projection from the most recently loaded SBDB orbit.</p></div><button className="secondary-button" onClick={onExplore}>Find an object</button></div>
    <section className="panel visualizer-panel"><div className="visualizer-copy"><span className="panel-kicker">SELECTED OBJECT</span><h3>{record?.name || record?.pdes || "No object loaded"}</h3><p>{valid ? "Ellipse geometry uses the published semi-major axis, eccentricity and argument of perihelion." : "Load an object with a valid bound orbit (0 ≤ eccentricity < 1) in Asteroid Explorer."}</p><div className="orbit-legend"><span><i className="sun-dot" /> Sun</span><span><i className="earth-line" /> Earth reference orbit (1 AU)</span><span><i className="object-line" /> Object orbit</span></div><div className="visualizer-values"><Fact label="Semi-major axis (AU)" value={orbit?.a} /><Fact label="Eccentricity" value={orbit?.e} /><Fact label="Inclination (°)" value={orbit?.i} /></div></div>
      <div className="orbit-canvas"><svg viewBox="0 0 360 360" role="img" aria-label="Schematic two-dimensional orbit diagram"><circle cx="180" cy="180" r="47.7" fill="none" stroke="#3d7990" strokeDasharray="4 5" strokeWidth="1.5" />{valid && <path d={path} fill="none" stroke="#56ded5" strokeWidth="2.2" />}<circle cx="180" cy="180" r="6" fill="#f3c46d" /><circle cx="180" cy="180" r="15" fill="#f3c46d" opacity=".12" />{valid && <circle cx={cx} cy={cy} r="3.5" fill="#56ded5" />}</svg><div className="canvas-caption">SCHEMATIC · NOT TO SCALE · 2D PROJECTION</div></div>
    </section>
  </div>;
}

function Metric({ icon, label, value, change, note, tone }: { icon: ReactNode; label: string; value: string; change: string; note: string; tone: string }) {
  const positive = change.startsWith("+");
  return <div className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-bottom"><span className={positive ? "metric-change positive" : "metric-change neutral"}>{positive ? <ArrowUpRight size={13} /> : null}{change}</span><small>{note}</small></div></div>;
}

function SourceRow({ icon, name, detail, state }: { icon: ReactNode; name: string; detail: string; state: "checking" | "online" | "offline" }) {
  return <div className="source-row"><div className="source-icon">{icon}</div><div className="source-info"><strong>{name}</strong><small>{detail}</small></div><span className={`source-state ${state}`}><i />{state === "online" ? "Backend online" : state === "offline" ? "Backend offline" : "Checking"}</span></div>;
}

export default App;