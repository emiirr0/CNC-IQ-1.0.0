import { useCallback, useEffect, useMemo, useState } from "react";
import { getAccessToken, oidcEnabled, signIn, signOut } from "./auth";

type Telemetry = {
  sampled_at: string; spindle_rpm: number; feed_rate: number;
  x_position_mm: number; y_position_mm: number; z_position_mm: number;
  spindle_load_pct: number; tool_life_min: number; cycle_time_s: number;
  machine_status: number; vibration_mm_s: number; coolant_temp_c: number;
  production_counter: number; plc_ready: boolean; plc_state: number;
  alarm_code: number; quality: string; source: string;
};
type MachineStatus = {
  machine_id: number; communication: string; telemetry_source: string;
  plc_communication: string; last_sample_at: string | null; age_seconds: number | null;
  plc_ready: boolean | null; plc_state: number | null; alarm_code: number | null;
  quality: string | null; latest: Telemetry | null;
};
type Alarm = { id: number; alarm_code: number; severity: string; opened_at: string; closed_at: string | null; acknowledged_by?: string | null };
type Cycle = { id: number; cycle_no: number; started_at: string; ended_at: string | null; result: string; source: string };
type Anomaly = { id: number; model_version: string; score: number; features: Record<string, number>; created_at: string };
type Oee = { availability: number; performance: number; quality: number; oee: number; production_counter: number; basis: string };

const alarmNames: Record<number, [string, string]> = {
  1001: ["Acil durdurma · simülasyon", "Emergency stop · simulation"], 1002: ["Sensör verisi geçersiz", "Invalid sensor data"],
  1003: ["Sensör arızası", "Sensor fault"], 1004: ["Heartbeat zaman aşımı", "Heartbeat timeout"],
  1101: ["Spindle titreşimi yüksek", "High spindle vibration"], 1102: ["Spindle yükü yüksek", "High spindle load"], 1103: ["Takım ömrü doldu", "Tool life exhausted"],
};
async function getJson<T>(path: string): Promise<T> {
  const token = await getAccessToken();
  const response = await fetch(path, { headers: token ? { Authorization: `Bearer ${token}` } : undefined });
  if (response.status === 401 && oidcEnabled) { await signIn(); throw new Error("Sign-in required"); }
  if (!response.ok) throw new Error(`${localStorage.getItem("cnciq-locale") === "en" ? "API response" : "API yanıtı"} ${response.status}`);
  return response.json() as Promise<T>;
}
function formatTime(value: string | null | undefined, locale: string) {
  if (!value) return locale === "tr" ? "Henüz veri yok" : "No data yet";
  return new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date(value));
}
function TrendChart({ rows, locale }: { rows: Telemetry[]; locale: string }) {
  const series = useMemo(() => {
    const points = [...rows].reverse().slice(-60);
    if (!points.length) return [];
    const values = points.map((row) => row.spindle_rpm);
    const max = Math.max(3000, ...values);
    return values.map((value, index) => ({
      x: points.length === 1 ? 400 : 20 + (index * 760) / (points.length - 1),
      y: 150 - (value / max) * 125, value,
    }));
  }, [rows]);
  const path = series.map((point, index) => `${index === 0 ? "M" : "L"}${point.x},${point.y}`).join(" ");
  const latest = series.at(-1)?.value;
  return <div className="chart-wrap">
    <div className="chart-meta"><span>{locale === "tr" ? "Spindle hızı" : "Spindle speed"}</span><strong>{latest === undefined ? "—" : `${latest.toFixed(0)} rpm`}</strong></div>
    <svg className="chart" viewBox="0 0 800 180" role="img" aria-label={locale === "tr" ? "Spindle hız eğrisi" : "Spindle speed trend"}>
      {[25, 65, 105, 150].map((y) => <line key={y} x1="20" x2="780" y1={y} y2={y} className="grid-line" />)}
      {path && <path d={path} className="chart-line" />}
      {!path && <text x="400" y="92" textAnchor="middle" className="empty-label">{locale === "tr" ? "Telemetri bekleniyor" : "Waiting for telemetry"}</text>}
    </svg><div className="chart-axis"><span>{locale === "tr" ? "Eski" : "Older"}</span><span>{locale === "tr" ? "Son 60 örnek" : "Last 60 samples"}</span><span>{locale === "tr" ? "Yeni" : "Newer"}</span></div>
  </div>;
}

export default function App() {
  const [locale, setLocale] = useState<"tr" | "en">(() => localStorage.getItem("cnciq-locale") === "en" ? "en" : "tr");
  const tx = (tr: string, en: string) => locale === "tr" ? tr : en;
  const [status, setStatus] = useState<MachineStatus | null>(null);
  const [telemetry, setTelemetry] = useState<Telemetry[]>([]);
  const [alarms, setAlarms] = useState<Alarm[]>([]);
  const [cycles, setCycles] = useState<Cycle[]>([]);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [oee, setOee] = useState<Oee | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [roles, setRoles] = useState<string[]>([]);
  const [insight, setInsight] = useState<{summary:string; findings:string[]; suggested_checks:string[]; provider:string; advisory_only:boolean} | null>(null);
  const [aiBusy, setAiBusy] = useState(false);
  const requestInsight = async () => {
    setAiBusy(true);
    try { const token = await getAccessToken(); const response = await fetch(`/api/v1/ai/insights?language=${locale}`, { method: "POST", headers: token ? { Authorization: `Bearer ${token}` } : undefined }); if (response.status === 401 && oidcEnabled) { await signIn(); return; } if (!response.ok) throw new Error(`API ${response.status}`); setInsight(await response.json()); }
    catch (reason) { setError(`${locale === "tr" ? "AI analizi alınamadı" : "AI analysis unavailable"}: ${reason instanceof Error ? reason.message : "error"}`); }
    finally { setAiBusy(false); }
  };
  const refresh = useCallback(async () => {
    try {
      const [s, t, a, c, n, o, me] = await Promise.all([
        getJson<MachineStatus>("/api/v1/machines/1/status"),
        getJson<Telemetry[]>("/api/v1/machines/1/telemetry?limit=60"),
        getJson<Alarm[]>("/api/v1/alarms?machine_id=1&state=open&limit=10"),
        getJson<Cycle[]>("/api/v1/machines/1/cycles?limit=8"),
        getJson<Anomaly[]>("/api/v1/anomalies?machine_id=1&limit=5"),
        getJson<Oee>("/api/v1/machines/1/oee"),
        getJson<{roles: string[]}>("/api/v1/auth/me"),
      ]);
      setStatus(s); setTelemetry(t); setAlarms(a); setCycles(c); setAnomalies(n); setOee(o);
      setRoles(me.roles);
      setUpdatedAt(new Date().toISOString()); setError(null);
    } catch (reason) { setError(reason instanceof Error ? reason.message : tx("API bağlantısı kurulamadı", "Could not connect to the API")); }
  }, [locale]);
  const acknowledgeAlarm = async (alarmId: number) => {
    const token = await getAccessToken();
    const response = await fetch(`/api/v1/alarms/${alarmId}/acknowledge`, { method: "POST", headers: token ? { Authorization: `Bearer ${token}` } : undefined });
    if (!response.ok) { setError(`${tx("Alarm onaylanamadı", "Alarm could not be acknowledged")}: ${response.status}`); return; }
    await refresh();
  };
  useEffect(() => { void refresh(); const timer = window.setInterval(() => void refresh(), 2000); return () => window.clearInterval(timer); }, [refresh]);

  const latest = status?.latest;
  const simulated = status?.telemetry_source === "simulation";
  const plcSample = status?.telemetry_source === "openplc";
  const machineState = status?.alarm_code ? tx("Alarm", "Alarm") : latest?.machine_status === 3 ? tx("Alarm", "Alarm") : latest?.machine_status === 2 ? tx("İşliyor", "Running") : latest?.machine_status === 1 ? tx("Hazır / boşta", "Ready / idle") : tx("Beklemede", "Standby");
  const metrics = [
    [tx("SPINDLE HIZI", "SPINDLE SPEED"), latest ? latest.spindle_rpm.toFixed(0) : "—", "rpm", tx("Anlık devir", "Current speed"), "orange", "◉"],
    [tx("İLERLEME HIZI", "FEED RATE"), latest ? latest.feed_rate.toFixed(0) : "—", "mm/min", tx("Kesme ilerlemesi", "Cutting feed"), "blue", "➜"],
    [tx("X EKSENİ", "X AXIS"), latest ? latest.x_position_mm.toFixed(1) : "—", "mm", tx("Tabla konumu", "Table position"), "green", "X"],
    [tx("Y EKSENİ", "Y AXIS"), latest ? latest.y_position_mm.toFixed(1) : "—", "mm", tx("Tabla konumu", "Table position"), "violet", "Y"],
    [tx("Z EKSENİ", "Z AXIS"), latest ? latest.z_position_mm.toFixed(1) : "—", "mm", tx("Spindle konumu", "Spindle position"), "blue", "Z"],
    [tx("SPINDLE YÜKÜ", "SPINDLE LOAD"), latest ? latest.spindle_load_pct.toFixed(1) : "—", "%", tx("Motor yükü", "Motor load"), "orange", "ϟ"],
    [tx("TAKIM ÖMRÜ", "TOOL LIFE"), latest ? latest.tool_life_min.toString() : "—", tx("dk", "min"), tx("Tahmini kalan süre", "Estimated remaining life"), "green", "⌁"],
    [tx("ÇEVRİM SÜRESİ", "CYCLE TIME"), latest ? latest.cycle_time_s.toFixed(0) : "—", tx("sn", "s"), tx("Mevcut çevrim", "Current cycle"), "violet", "◷"],
    [tx("TİTREŞİM", "VIBRATION"), latest ? latest.vibration_mm_s.toFixed(2) : "—", "mm/s", tx("RMS · spindle yatağı", "RMS · spindle bearing"), "orange", "≋"],
    [tx("SOĞUTMA SIVISI", "COOLANT"), latest ? latest.coolant_temp_c.toFixed(1) : "—", "°C", tx("Tank sıcaklığı", "Tank temperature"), "blue", "❄"],
    [tx("ÜRETİM SAYACI", "PRODUCTION COUNT"), latest ? latest.production_counter.toString() : "—", tx("parça", "parts"), tx("Tamamlanan iş", "Completed parts"), "green", "▤"],
    ["OEE", oee ? oee.oee.toFixed(1) : "—", "%", tx("Tahmini · vardiya örnekleri", "Estimated · shift samples"), "violet", "◒"],
  ];

  return <main className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">C</div><div><strong>CNC<span>-IQ</span></strong><small>INTELLIGENT MONITORING</small></div></div>
      <div className="nav-label">{tx("ÇALIŞMA ALANI", "WORKSPACE")}</div>
      <a className="nav-item active" href="#overview"><span className="nav-icon">◫</span>{tx("Makine görünümü", "Machine overview")}</a>
      <a className="nav-item" href="#cycles"><span className="nav-icon">⌁</span>{tx("Üretim geçmişi", "Production history")}</a>
      <a className="nav-item" href="#alarms"><span className="nav-icon">◉</span>{tx("Alarm merkezi", "Alarm center")}{alarms.length > 0 && <b className="nav-count">{alarms.length}</b>}</a>
      <a className="nav-item" href="#oee"><span className="nav-icon">◒</span>{tx("OEE ve raporlar", "OEE & reports")}</a>
      <div className="sidebar-bottom"><div className="sidebar-divider"/><span className="live-dot"/> {simulated ? tx("Dijital ikiz · Simülasyon", "Digital twin · Simulation") : tx("PLC veri kaynağı", "PLC data source")}<small>OpenPLC Runtime v4 · Modbus TCP</small></div>
    </aside>
    <section className="main-panel">
      <header className="topbar"><div className="breadcrumb">{tx("Üretim", "Production")} <span>/</span> {tx("Makine görünümü", "Machine overview")}</div><div className="topbar-right"><button className="language-switch" onClick={() => setLocale((old) => { const next = old === "tr" ? "en" : "tr"; localStorage.setItem("cnciq-locale", next); return next; })}>{locale === "tr" ? "EN" : "TR"}</button>{oidcEnabled && <button className="language-switch" onClick={() => void signOut()}>{tx("Oturumu kapat", "Sign out")}</button>}<span className="environment"><i/>{simulated ? tx("SİMÜLASYON", "SIMULATION") : plcSample ? tx("GERÇEK PLC", "LIVE PLC") : tx("PLC BEKLENİYOR", "PLC PENDING")}</span><div className="avatar">IQ</div></div></header>
      {error && <div className="error-banner"><span>{tx("Bağlantı sorunu", "Connection issue")}</span><p>{error}. {tx("Son kayıtlı değerler eski olabilir.", "Last recorded values may be stale.")}</p><button onClick={() => void refresh()}>{tx("Yeniden dene", "Retry")}</button></div>}
      <div className="page-content">
        <section className="page-heading" id="overview"><div><div className="eyebrow">{tx("MAKİNE 01 · CNC FREZELEME", "MACHINE 01 · CNC MILLING")}</div><h1>{tx("Makine izleme", "Machine monitoring")}</h1><p>{tx("Spindle, eksenler ve üretim performansı", "Spindle, axes and production performance")}</p></div>
          <div className={`connection-pill ${simulated ? "simulation" : plcSample && status?.plc_communication === "connected" ? "connected" : "disconnected"}`}><i/>{simulated ? status?.plc_communication === "connected" ? tx("Simülasyon · OpenPLC bağlantısı aktif", "Simulation · OpenPLC connected") : tx("Simülasyon verisi · PLC seçilmedi", "Simulation data · PLC not selected") : plcSample && status?.plc_communication === "connected" ? tx("PLC Modbus bağlantısı aktif", "PLC Modbus connected") : tx("PLC bağlantısı bekleniyor", "Waiting for PLC connection")}</div>
        </section>
        <section className="machine-card"><div className="machine-icon">⌖</div><div className="machine-title"><span>{tx("MAKİNE DURUMU", "MACHINE STATUS")}</span><h2>{tx("CNC İşleme Merkezi 01", "CNC Machining Center 01")}</h2><small>{simulated ? tx("Dijital ikiz · sentetik CNC çevrimi", "Digital twin · simulated CNC cycle") : "OpenPLC Runtime v4 · Modbus TCP"}</small></div>
          <div className="machine-state"><span className={`state-dot ${status?.alarm_code ? "alarm-dot" : ""}`}/>{machineState}</div>
          <div className="machine-updated"><span>{tx("SON ÖRNEK", "LAST SAMPLE")}</span><strong>{formatTime(status?.last_sample_at, locale)}</strong><small>{status?.age_seconds == null ? "—" : tx(`${status.age_seconds.toFixed(1)} sn önce`, `${status.age_seconds.toFixed(1)} s ago`)}</small></div></section>
        <section className="metric-grid cnc-metric-grid">{metrics.map(([label,value,unit,foot,color,icon]) => <article className="metric-card" key={label}><div className="metric-top"><span>{label}</span><span className={`metric-icon ${color}`}>{icon}</span></div><strong>{value}<small>{unit}</small></strong><div className="metric-foot">{foot}</div></article>)}</section>
        <section className="content-grid"><article className="panel trend-panel"><div className="panel-heading"><div><h3>{tx("Spindle hız profili", "Spindle speed profile")}</h3><p>{tx("Son telemetri örnekleri", "Recent telemetry samples")}</p></div><span className="live-label"><i/> {tx("CANLI", "LIVE")}</span></div><TrendChart rows={telemetry} locale={locale}/></article>
          <article className="panel alarms-panel" id="alarms"><div className="panel-heading"><div><h3>{tx("Aktif alarmlar", "Active alarms")}</h3><p>{tx("PLC alarm register'ı ve analiz uyarıları", "PLC alarm register and analysis alerts")}</p></div><span className="count-badge">{alarms.length}</span></div>
            {alarms.length ? <div className="alarm-list">{alarms.map((alarm) => <div className="alarm-row" key={alarm.id}><span className="alarm-mark">!</span><div><strong>{alarmNames[alarm.alarm_code]?.[locale === "tr" ? 0 : 1] ?? `Alarm ${alarm.alarm_code}`}</strong><small>{formatTime(alarm.opened_at, locale)}</small></div><span className="severity">{alarm.severity === "critical" ? tx("KRİTİK", "CRITICAL") : tx("UYARI", "WARNING")}</span>{alarm.acknowledged_by ? <span className="ack-state">{tx("Görüldü", "Seen")}</span> : roles.some((role)=>["cnciq_operator","cnciq_admin"].includes(role)) && <button className="ack-button" onClick={()=>void acknowledgeAlarm(alarm.id)}>{tx("Onayla", "Acknowledge")}</button>}</div>)}</div> : <div className="empty-state"><span>✓</span><strong>{tx("Aktif alarm yok", "No active alarms")}</strong><small>{tx("Makine alarmı oluştuğunda burada görünür.", "Machine alarms will appear here.")}</small></div>}</article>
        </section>
        <section className="panel oee-panel" id="oee"><div className="panel-heading"><div><h3>{tx("OEE · Ekipman etkinliği", "OEE · Equipment effectiveness")}</h3><p>Availability × Performance × Quality</p></div><a className="subtle-link export-link" href="/api/v1/machines/1/cycles.csv">{tx("Çevrim CSV indir", "Export cycles CSV")}</a><span className="subtle-link">{oee?.basis === "no_data" ? tx("Veri bekleniyor", "Waiting for data") : tx("Kalite tahmini · hurda sinyali yok", "Estimated quality · no reject signal")}</span></div><div className="oee-breakdown">{[["OEE",oee?.oee],[tx("KULLANILABİLİRLİK", "AVAILABILITY"),oee?.availability],[tx("PERFORMANS", "PERFORMANCE"),oee?.performance],[tx("KALİTE", "QUALITY"),oee?.quality]].map(([label,val])=><div className="oee-part" key={String(label)}><span>{label}</span><strong>{val == null ? "—" : `${val}%`}</strong><div className="oee-track"><i style={{width:`${Math.min(100,Number(val)||0)}%`}}/></div></div>)}</div></section>
        <section className="panel cycles-panel" id="cycles"><div className="panel-heading"><div><h3>{tx("Son üretim çevrimleri", "Recent production cycles")}</h3><p>{tx("Makine durum geçişlerinden çıkarılan kayıtlar", "Records derived from machine state transitions")}</p></div><a className="subtle-link export-link" href="/api/v1/machines/1/telemetry.csv">{tx("Telemetri CSV indir", "Export telemetry CSV")}</a><span className="subtle-link">{tx("Parça sayacı", "Part count")} · {latest?.production_counter ?? 0}</span></div>
          {cycles.length ? <div className="cycle-table"><div className="table-head"><span>{tx("ÇEVRİM", "CYCLE")}</span><span>{tx("BAŞLANGIÇ", "STARTED")}</span><span>{tx("BİTİŞ", "ENDED")}</span><span>{tx("DURUM · KAYNAK", "STATE · SOURCE")}</span></div>{cycles.slice(0,5).map((cycle)=><div className="table-row" key={cycle.id}><strong>#{cycle.cycle_no.toString().padStart(4,"0")}</strong><span>{formatTime(cycle.started_at, locale)}</span><span>{formatTime(cycle.ended_at, locale)}</span><span className="cycle-result">{cycle.source === "legacy" ? tx("Eski kayıt", "Legacy") : cycle.result}<small className="cycle-source">{cycle.source === "simulation" ? tx("SİMÜLASYON", "SIMULATION") : cycle.source === "openplc" ? "OPENPLC" : tx("ARŞİV", "ARCHIVE")}</small></span></div>)}</div>:<div className="table-empty">{tx("Makine çevrimi bekleniyor.", "Waiting for machine cycles.")}</div>}</section>
        <section className="panel anomaly-panel"><div className="panel-heading"><div><h3>{tx("Kestirimci bakım · anomali izleme", "Predictive maintenance · anomaly monitoring")}</h3><p>scikit-learn Isolation Forest · {tx("gölge mod", "shadow mode")}</p></div><span className="subtle-link">{anomalies.length} {tx("kayıt", "events")}</span></div>
          {anomalies.length ? <div className="anomaly-list">{anomalies.map((item)=><div className="anomaly-row" key={item.id}><span className="anomaly-icon">≋</span><div><strong>{tx("Olağandışı spindle örüntüsü", "Unusual spindle pattern")}</strong><small>{formatTime(item.created_at, locale)} · {item.model_version}</small></div><span className="anomaly-score">{tx("Skor", "Score")} {item.score.toFixed(3)}</span></div>)}</div>:<div className="table-empty">{tx("Model olağandışı bir örnek bildirmedi.", "No unusual samples reported by the model.")}</div>}</section>
        <section className="panel ai-panel"><div className="panel-heading"><div><h3>{tx("AI destekli durum özeti", "AI-assisted condition insight")}</h3><p>{tx("Yalnızca gözlemsel öneriler · makine komutu üretmez", "Read-only advisory · never issues machine commands")}</p></div><button className="ai-button" onClick={() => void requestInsight()} disabled={aiBusy}>{aiBusy ? tx("Analiz ediliyor…", "Analyzing…") : tx("Telemetriyi analiz et", "Analyze telemetry")}</button></div>{insight && <div className="ai-result"><strong>{insight.summary}</strong>{insight.findings.length > 0 && <ul>{insight.findings.map((item, i)=><li key={i}>{item}</li>)}</ul>}{insight.suggested_checks.length > 0 && <p>{tx("Güvenli kontroller", "Safe checks")}: {insight.suggested_checks.join(" · ")}</p>}<small>{insight.provider} · {tx("Tavsiye amaçlıdır; operatör değerlendirmesi gerekir.", "Advisory only; operator review required.")}</small></div>}</section>
        <footer className="page-footer"><span>CNC-IQ · INTELLIGENT CNC MONITORING</span><span>{tx("Son yenileme", "Last refresh")} {formatTime(updatedAt, locale)}</span></footer>
      </div>
    </section>
  </main>;
}
