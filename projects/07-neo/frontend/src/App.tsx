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
import { neoApi, type CADApproach, type Health } from "./api";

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
  { label: "INTELLIGENCE", items: [{ name: "Analytics Studio", icon: Waves }, { name: "Data Sources", icon: Database }] },
];

function App() {
  const [active, setActive] = useState("Overview");
  const [health, setHealth] = useState<Health | null>(null);
  const [apiState, setApiState] = useState<"checking" | "online" | "offline">("checking");
  const [query, setQuery] = useState("");
  const [approaches, setApproaches] = useState<CADApproach[]>([]);
  const [approachState, setApproachState] = useState<"loading" | "live" | "error">("loading");

  useEffect(() => {
    neoApi.health().then((result) => {
      setHealth(result);
      setApiState("online");
    }).catch(() => setApiState("offline"));
    neoApi.approaches().then((result) => {
      setApproaches(result.close_approaches ?? []);
      setApproachState("live");
    }).catch(() => setApproachState("error"));
  }, []);

  const filtered = objects.filter((item) => item.name.toLowerCase().includes(query.toLowerCase()));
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
          <section className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> NEAR-EARTH OBJECT INTELLIGENCE</div><h1>Mission overview<span>.</span></h1><p>Your orbital research, organized in one place.</p></div><div className="heading-actions"><button className="secondary-button" onClick={() => window.location.reload()}><RefreshCw size={15} /> Refresh data</button><button className="primary-button"><Command size={15} /> Explore objects</button></div></section>

          <section className="hero-panel"><div className="hero-copy"><div className="hero-tag"><Radio size={13} /> ORBITAL MONITORING</div><h2>Understanding our<br /><em>cosmic neighborhood.</em></h2><p>Explore near-Earth objects, study orbital behavior, and follow close approaches using published NASA/JPL data.</p><button className="hero-link" onClick={() => setActive("Asteroid Explorer")}>Open asteroid explorer <ArrowUpRight size={15} /></button></div><div className="orbit-art" aria-hidden="true"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="orbit orbit-three" /><div className="planet planet-sun" /><div className="planet planet-earth" /><div className="planet planet-moon" /><div className="orbit-label label-earth">EARTH</div><div className="orbit-label label-sun">SOL</div><div className="orbit-label label-neo">NEO-433</div><div className="star star-a" /><div className="star star-b" /><div className="star star-c" /></div><div className="hero-foot"><span><ShieldCheck size={14} /> Source-attributed observations</span><span><Globe2 size={14} /> JPL Small-Body Dynamics</span><span className="preview-pill">UI PREVIEW DATA</span></div></section>

          <section className="metric-grid"><Metric icon={<Telescope size={17} />} label="Objects monitored" value="34,208" change="+2.4%" note="sample dashboard metric" tone="cyan" /><Metric icon={<Activity size={17} />} label="Close approaches" value="1,284" change="+8.1%" note="sample dashboard metric" tone="violet" /><Metric icon={<Orbit size={17} />} label="Orbit solutions" value="28,619" change="+1.6%" note="sample dashboard metric" tone="blue" /><Metric icon={<Database size={17} />} label="Data sources" value="02" change="Connected" note={health?.service ?? "Awaiting API response"} tone="green" /></section>

          <section className="analytics-grid"><div className="panel chart-panel"><div className="panel-heading"><div><span className="panel-kicker">OBSERVATION ACTIVITY</span><h3>Close approach trend</h3><p>Illustrative monthly series · not live JPL counts</p></div><button className="select-button">Last 12 months <ChevronDown size={14} /></button></div><div className="chart-legend"><span><i /> Recorded approaches</span><small>DEMO SERIES</small></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={approachTrend} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}><defs><linearGradient id="approachFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#38d6d0" stopOpacity={0.25} /><stop offset="100%" stopColor="#38d6d0" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#202b40" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: "#71809a", fontSize: 11 }} dy={10} /><YAxis axisLine={false} tickLine={false} tick={{ fill: "#71809a", fontSize: 11 }} /><Tooltip contentStyle={{ background: "#101a2b", border: "1px solid #29364d", borderRadius: 10, color: "#e8f0ff" }} /><Area type="monotone" dataKey="count" stroke="#38d6d0" strokeWidth={2.5} fill="url(#approachFill)" /></AreaChart></ResponsiveContainer></div></div>
          <div className="panel source-panel"><div className="panel-heading"><div><span className="panel-kicker">DATA PIPELINE</span><h3>Source status</h3><p>Local API health · upstream not verified</p></div><span className="live-badge"><i /> LIVE CHECK</span></div><SourceRow icon={<Globe2 size={17} />} name="JPL Small-Body Database" detail="Object and orbital parameters" state={apiState} /><SourceRow icon={<Waves size={17} />} name="JPL Close Approach Data" detail="Earth encounter observations" state={apiState} /><div className="source-note"><ShieldCheck size={15} /><span>{health?.upstream === "not_checked" ? "Backend healthy; upstream services are not checked by this endpoint." : "Connection indicator reflects the local API health endpoint."}</span></div></div></section>

          <section className="panel table-panel"><div className="panel-heading table-heading"><div><span className="panel-kicker">OBJECT CATALOG</span><h3>Tracked objects</h3><p>Example catalog rows for the dashboard preview</p></div><div className="table-actions"><div className="search-field"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search objects..." /></div><button className="select-button">All types <ChevronDown size={14} /></button></div></div><div className="table-scroll"><table><thead><tr><th>OBJECT DESIGNATION</th><th>ORBIT CLASS</th><th>APPROACH DISTANCE</th><th>RELATIVE VELOCITY</th><th>STATUS</th></tr></thead><tbody>{filtered.map((item) => <tr key={item.name}><td><span className="object-icon"><Orbit size={15} /></span><strong>{item.name}</strong></td><td><span className={`type-chip ${item.color}`}>{item.type}</span></td><td>{item.distance}</td><td>{item.velocity}</td><td><span className="tracked"><i /> {item.status}</span></td></tr>)}</tbody></table>{filtered.length === 0 && <div className="empty-state">No matching preview objects.</div>}</div><div className="table-footer"><span>Showing {filtered.length} of {objects.length} illustrative entries</span><button onClick={() => setActive("Asteroid Explorer")}>View catalog <ArrowUpRight size={14} /></button></div></section>
          <section className="panel table-panel"><div className="panel-heading table-heading"><div><span className="panel-kicker">LIVE JPL CAD RESPONSE</span><h3>Close approach records</h3><p>{approachState === "live" ? "Values returned by the NASA/JPL CAD API" : approachState === "error" ? "Live request unavailable; no sample records substituted" : "Loading API records…"}</p></div><div className="table-actions"><div className="search-field"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search designation..." /></div></div></div><div className="table-scroll"><table><thead><tr><th>OBJECT DESIGNATION</th><th>APPROACH DATE</th><th>DISTANCE (AU)</th><th>RELATIVE VELOCITY (KM/S)</th><th>BODY</th></tr></thead><tbody>{filteredApproaches.map((item, index) => <tr key={`${item.des ?? "unknown"}-${item.cd ?? index}-${item.orbit_id ?? ""}`}><td><strong>{item.des ?? "Not supplied"}</strong></td><td>{item.cd ?? "Not supplied"}</td><td>{item.dist == null ? "Not supplied" : item.dist.toLocaleString(undefined, { maximumFractionDigits: 8 })}</td><td>{item.v_rel == null ? "Not supplied" : item.v_rel.toLocaleString(undefined, { maximumFractionDigits: 4 })}</td><td>{item.body ?? "Not supplied"}</td></tr>)}</tbody></table>{approachState === "live" && filteredApproaches.length === 0 && <div className="empty-state">No records matched the current API response.</div>}{approachState === "error" && <div className="empty-state">Could not load JPL CAD records. Check the backend and refresh.</div>}</div><div className="table-footer"><span>{approachState === "live" ? `Showing ${filteredApproaches.length} of ${approaches.length} returned records` : "No live records available"}</span><span>API rows: {approaches.length}</span></div></section>
          <footer className="footer"><span>NEO ANALYTICS <b>·</b> RESEARCH INTERFACE</span><span>Scientific data should always be interpreted with source context and uncertainty.</span></footer>
        </div>
      </main>
    </div>
  );
}

function Metric({ icon, label, value, change, note, tone }: { icon: ReactNode; label: string; value: string; change: string; note: string; tone: string }) {
  const positive = change.startsWith("+");
  return <div className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-bottom"><span className={positive ? "metric-change positive" : "metric-change neutral"}>{positive ? <ArrowUpRight size={13} /> : null}{change}</span><small>{note}</small></div></div>;
}

function SourceRow({ icon, name, detail, state }: { icon: ReactNode; name: string; detail: string; state: "checking" | "online" | "offline" }) {
  return <div className="source-row"><div className="source-icon">{icon}</div><div className="source-info"><strong>{name}</strong><small>{detail}</small></div><span className={`source-state ${state}`}><i />{state === "online" ? "Backend online" : state === "offline" ? "Backend offline" : "Checking"}</span></div>;
}

export default App;