import React, {
  useEffect,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";
import {
  api,
  setToken,
  download,
  type Dashboard,
  type EventRow,
  type Alert,
  type Asset,
  type IncidentRow,
  type Detail,
  type Page,
  type Status,
  type Knowledge,
} from "./api";
import "./style.css";
const tabs = [
  "Overview",
  "Events",
  "Alerts",
  "Assets",
  "Incidents",
  "Knowledge",
  "Rules",
  "Import",
] as const;
type Tab = (typeof tabs)[number];
const statuses: Status[] = ["open", "investigating", "resolved", "dismissed"];
const stamp = (s: string) => s.replace("T", " ").slice(0, 19) + " UTC";
const human = (s: string) => s.replaceAll("_", " ");
function Score({ n }: { n: number }) {
  return (
    <span
      className={"score " + (n >= 70 ? "high" : n >= 40 ? "medium" : "low")}
    >
      {n >= 70 ? "High" : n >= 40 ? "Medium" : "Low"} · {n}
    </span>
  );
}
function Table({ headers, rows }: { headers: string[]; rows: ReactNode[][] }) {
  return rows.length ? (
    <div className="tablewrap">
      <table>
        <thead>
          <tr>
            {headers.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) => (
                <td key={j}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p className="empty">No records match this view.</p>
  );
}
function useData<T>(path: string, revision: number) {
  const [state, set] = useState<{ data?: T; error?: string }>({});
  useEffect(() => {
    let active = true;
    set({});
    api<T>(path)
      .then((data) => {
        if (active) set({ data });
      })
      .catch((e) => {
        if (active) set({ error: e.message });
      });
    return () => {
      active = false;
    };
  }, [path, revision]);
  return state;
}
function Result<T>({
  state,
  children,
}: {
  state: { data?: T; error?: string };
  children: (d: T) => ReactNode;
}) {
  return state.error ? (
    <p role="alert" className="error">
      {state.error}
    </p>
  ) : state.data ? (
    children(state.data)
  ) : (
    <p role="status" className="empty">
      Loading records…
    </p>
  );
}
function Bars({
  title,
  data,
}: {
  title: string;
  data: Record<string, number>;
}) {
  const max = Math.max(1, ...Object.values(data));
  return (
    <section className="panel">
      <h2>{title}</h2>
      {Object.entries(data).length ? (
        Object.entries(data)
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([k, v]) => (
            <div className="barrow" key={k}>
              <span>{human(k)}</span>
              <div className="track">
                <div style={{ width: `${(100 * v) / max}%` }} />
              </div>
              <b>{v}</b>
            </div>
          ))
      ) : (
        <p className="empty">No data yet.</p>
      )}
    </section>
  );
}
const paths: Record<Tab, string> = {
  Overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Alerts: "M12 3 2 20h20Z M12 9v4m0 3v.3",
  Events: "M2 12h5l3-8 4 16 3-8h5",
  Assets: "M3 4h18v12H3z M8 20h8m-4 0v-4",
  Incidents: "M3 6h6l2 2h10v12H3z M3 6V4h6l2 2",
  Knowledge: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  Rules: "M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z",
  Import: "M12 16V3m-5 5 5-5 5 5M3 14v6h18v-6",
};
function Icon({ name }: { name: Tab }) {
  return (
    <svg
      width="19"
      height="19"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
const pretty = (s: string) =>
  human(s)
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
function Activity({ days }: { days: Record<string, number> }) {
  const latest = Object.keys(days).sort().pop();
  if (!latest)
    return (
      <section className="panel">
        <h2>Event volume</h2>
        <p>Import a log or load the synthetic demo to begin.</p>
      </section>
    );
  const series = Array.from({ length: 14 }, (_, i) =>
    new Date(Date.parse(latest) - (13 - i) * 86400000)
      .toISOString()
      .slice(0, 10),
  );
  const peak = Math.max(...series.map((day) => days[day] || 0));
  return (
    <section className="panel">
      <div className="spread">
        <h2>Event volume</h2>
        <small>14 days ending {latest} UTC</small>
      </div>
      <div className="hist">
        {series.map((day, i) => (
          <div key={day} title={day + " · " + (days[day] || 0) + " events"}>
            <div
              className="column"
              style={{ height: (100 * (days[day] || 0)) / peak + "%" }}
            >
              <b>{days[day] || ""}</b>
            </div>
            <small>{i % 2 === 1 ? day.slice(5).replace("-", "/") : ""}</small>
          </div>
        ))}
      </div>
    </section>
  );
}
function StatusRing({ d }: { d: Dashboard }) {
  const colors = ["#61dcca", "#8e9dff", "#68b5fc", "#748597"];
  let offset = 0;
  return (
    <section className="panel">
      <h2>Alert status</h2>
      <div className="ringwrap">
        <div className="ring">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            <circle cx="60" cy="60" r="51" stroke="#233349" />
            {statuses.map((s, i) => {
              const n = ((d.by_status[s] || 0) * 100) / (d.counts.alerts || 1);
              const start = offset;
              offset += n;
              return (
                <circle
                  key={s}
                  cx="60"
                  cy="60"
                  r="51"
                  stroke={colors[i]}
                  pathLength="100"
                  strokeDasharray={n + " " + (100 - n)}
                  strokeDashoffset={-start}
                />
              );
            })}
          </svg>
          <div>
            <strong>{d.counts.alerts}</strong>
            <small>Total alerts</small>
          </div>
        </div>
        <div className="legend">
          {statuses.map((s, i) => (
            <div key={s}>
              <i style={{ background: colors[i] }} />
              {pretty(s)}
              <b>{d.by_status[s] || 0}</b>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
function Overview({
  revision,
  open,
  go,
}: {
  revision: number;
  open: (id: string) => void;
  go: (tab: Tab) => void;
}) {
  const cards: [string, string, Tab][] = [
    ["events", "Events", "Events"],
    ["open_alerts", "Active alerts", "Alerts"],
    ["assets", "Assets", "Assets"],
    ["incidents", "Incidents", "Incidents"],
  ];
  return (
    <Result state={useData<Dashboard>("/dashboard", revision)}>
      {(d) => (
        <>
          <div className="metrics">
            {cards.map(([key, label, tab]) => (
              <button
                key={key}
                className="panel metric"
                onClick={() => go(tab)}
              >
                <span>{label}</span>
                <strong>{d.counts[key].toLocaleString()}</strong>
                <Icon name={tab} />
              </button>
            ))}
          </div>
          <div className="charts">
            <Activity days={d.by_day} />
            <StatusRing d={d} />
          </div>
          <section className="panel queue">
            <div className="spread">
              <h2>Priority queue</h2>
              <button onClick={() => go("Alerts")}>All alerts →</button>
            </div>
            <Table
              headers={[
                "Detection",
                "Asset",
                "Severity",
                "Status",
                "Detected (UTC)",
                "Action",
              ]}
              rows={d.queue.map((a) => [
                a.rule.startsWith("SIGMA_")
                  ? a.explanation
                  : a.rule === "SSH_FAILURE_BURST"
                    ? "SSH failure burst"
                    : pretty(a.rule),
                a.asset,
                <Score n={a.score} />,
                <span className={"state " + a.status}>{pretty(a.status)}</span>,
                stamp(a.timestamp).slice(0, 16),
                <button onClick={() => open(a.id)}>Inspect</button>,
              ])}
            />
          </section>
          <Bars title="Events by type" data={d.by_kind} />
        </>
      )}
    </Result>
  );
}
function Events({ revision }: { revision: number }) {
  const [input, setInput] = useState(""),
    [q, setQ] = useState(""),
    [offset, setOffset] = useState(0);
  const state = useData<Page<EventRow>>(
    `/events?q=${encodeURIComponent(q)}&offset=${offset}`,
    revision,
  );
  return (
    <>
      <form
        className="toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setQ(input);
          setOffset(0);
        }}
      >
        <label>
          Search events{" "}
          <input
            value={input}
            maxLength={128}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Asset, IP, message…"
          />
        </label>
        <button>Search</button>
      </form>
      <Result state={state}>
        {(d) => (
          <>
            <Table
              headers={[
                "Timestamp",
                "Asset",
                "Source / type",
                "Source IP",
                "Message",
                "Severity",
              ]}
              rows={d.items.map((e) => [
                stamp(e.timestamp),
                e.asset,
                <>
                  {e.source}
                  <br />
                  {human(e.kind)}
                </>,
                e.ip ?? "—",
                e.message,
                <Score n={e.severity} />,
              ])}
            />
            <Pager total={d.total} offset={offset} set={setOffset} />
          </>
        )}
      </Result>
    </>
  );
}
function Pager({
  total,
  offset,
  set,
}: {
  total: number;
  offset: number;
  set: (n: number) => void;
}) {
  return (
    <div className="pager">
      <span>
        {total
          ? `${offset + 1}–${Math.min(offset + 50, total)} of ${total}`
          : "0 records"}
      </span>
      <button
        disabled={offset === 0}
        onClick={() => set(Math.max(0, offset - 50))}
      >
        Previous
      </button>
      <button disabled={offset + 50 >= total} onClick={() => set(offset + 50)}>
        Next
      </button>
    </div>
  );
}
function Worklist({
  revision,
  kind,
  open,
}: {
  revision: number;
  kind: "alerts" | "incidents";
  open: (id: string) => void;
}) {
  const [filter, setFilter] = useState(""),
    [offset, setOffset] = useState(0);
  const state = useData<Page<Alert | IncidentRow>>(
    `/${kind}?offset=${offset}${kind === "alerts" && filter ? "&status=" + filter : ""}`,
    revision,
  );
  return (
    <>
      {kind === "alerts" && (
        <label className="toolbar">
          Status{" "}
          <select
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All</option>
            {statuses.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      )}
      <Result state={state}>
        {(d) => (
          <>
            <Table
              headers={[
                "Detection",
                "Asset",
                "Severity",
                "Status",
                "Time",
                "Action",
              ]}
              rows={d.items.map((a) => [
                a.rule.startsWith("SIGMA_") ? "Sigma rule" : human(a.rule),
                a.asset,
                <Score n={a.score} />,
                a.status,
                stamp(a.timestamp),
                <button onClick={() => open(a.id)}>Inspect</button>,
              ])}
            />
            <Pager total={d.total} offset={offset} set={setOffset} />
          </>
        )}
      </Result>
    </>
  );
}
function Assets({ revision }: { revision: number }) {
  const [offset, setOffset] = useState(0);
  return (
    <Result state={useData<Page<Asset>>(`/assets?offset=${offset}`, revision)}>
      {(d) => (
        <>
          <Table
            headers={["Asset", "First observed", "Last observed"]}
            rows={d.items.map((a) => [
              a.name,
              stamp(a.first_seen),
              stamp(a.last_seen),
            ])}
          />
          <Pager total={d.total} offset={offset} set={setOffset} />
        </>
      )}
    </Result>
  );
}
type Identity = { role: string; wazuh: boolean };
const IdentityContext = React.createContext<Identity>({
  role: "viewer",
  wazuh: false,
});

function Session() {
  const [me, setMe] = useState<Identity>(),
    [error, setError] = useState(""),
    [key, setKey] = useState("");
  async function enter(value: string) {
    setToken(value);
    try {
      setMe(await api<Identity>("/me"));
      setKey("");
      setError("");
    } catch (e) {
      setToken("");
      setError(String(e));
    }
  }
  useEffect(() => {
    void enter("");
  }, []);
  if (me)
    return (
      <IdentityContext.Provider value={me}>
        <App
          signOut={() => {
            setMe(undefined);
            setToken("");
            setError("Enter a role token");
          }}
        />
      </IdentityContext.Provider>
    );
  return (
    <main className="login">
      <section className="panel">
        <p className="eyebrow">SENTINELOPS</p>
        <h1>Open workspace</h1>
        {error ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void enter(key);
            }}
          >
            <label>
              Role token
              <input
                type="password"
                required
                autoComplete="off"
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            </label>
            <button>Sign in</button>
            <p role="status">{error}</p>
          </form>
        ) : (
          <p>Connecting…</p>
        )}
      </section>
    </main>
  );
}

function Investigation({ d }: { d: Detail }) {
  const [filter, setFilter] = useState("All"),
    [reverse, setReverse] = useState(false),
    [error, setError] = useState("");
  const items = d.timeline.filter(
    (x) => filter === "All" || x.category === filter,
  );
  if (reverse) items.reverse();
  return (
    <>
      <section className="panel">
        <h2>MITRE ATT&CK</h2>
        {d.techniques.length ? (
          d.techniques.map((t) => (
            <p key={t.id}>
              <a href={t.url} target="_blank" rel="noreferrer">
                {t.id} ↗
              </a>{" "}
              · {t.label}
            </p>
          ))
        ) : (
          <p>No technique attributed to this detection.</p>
        )}
        <div className="row">
          {[true, false].map((pdf) => (
            <button
              key={String(pdf)}
              onClick={() =>
                download(d.incident.id, pdf).catch((e) => setError(String(e)))
              }
            >
              Export {pdf ? "PDF" : "JSON"}
            </button>
          ))}
        </div>
        {error && <p role="alert">{error}</p>}
      </section>
      <section className="panel">
        <h2>Incident timeline</h2>
        <div className="row">
          {["All", "Evidence", "Detection", "Status", "Note"].map((s) => (
            <button
              key={s}
              aria-pressed={filter === s}
              onClick={() => setFilter(s)}
            >
              {s}
            </button>
          ))}
          <button onClick={() => setReverse(!reverse)}>
            {reverse ? "Newest first ↓" : "Oldest first ↑"}
          </button>
        </div>
        <ol className="trail">
          {items.map((x, i) => (
            <li key={x.time + x.category + i}>
              <details>
                <summary>
                  <strong>{x.category}</strong> · {stamp(x.time)}
                  <br />
                  {x.text}
                </summary>
                <small>
                  {x.detail} {x.id}
                </small>
              </details>
            </li>
          ))}
        </ol>
        {!items.length && <p>No entries in this category.</p>}
      </section>
    </>
  );
}

function Rules({
  revision,
  changed,
}: {
  revision: number;
  changed: () => void;
}) {
  const { role, wazuh } = React.useContext(IdentityContext);
  const admin = ["local", "admin"].includes(role);
  const [yaml, setYaml] = useState(`title: Successful SSH sign-in for review
logsource:
  product: sentinelops
detection:
  selection:
    kind: auth_success
    source: linux_auth
  condition: selection
level: low`);
  const [msg, setMsg] = useState(""),
    [busy, setBusy] = useState(false);
  const [watch, setWatch] = useState(false);
  useEffect(() => {
    if (!watch || busy || !admin || !wazuh) return;
    const timer = window.setTimeout(() => void send("/wazuh/sync", {}), 15000);
    return () => window.clearTimeout(timer);
  }, [watch, busy, admin, wazuh]);
  const state = useData<
    {
      key: string;
      enabled: boolean;
      spec: { title: string; score: number; tests: unknown[] };
    }[]
  >("/rules", revision);
  async function send(path: string, body: object, method = "POST") {
    setBusy(true);
    try {
      const result = await api<{
        inserted?: number;
        alerts_created?: number;
        duplicates?: number;
      }>(path, method, body);
      setMsg(
        result.inserted === undefined
          ? "Rule saved. Changes apply to new events."
          : result.inserted +
              " inserted · " +
              result.duplicates +
              " duplicates · " +
              result.alerts_created +
              " alerts",
      );
      changed();
    } catch (e) {
      setWatch(false);
      setMsg(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      {admin && (
        <section className="panel">
          <h2>Wazuh manager</h2>
          {wazuh ? (
            <div className="row">
              <button disabled={busy} onClick={() => send("/wazuh/sync", {})}>
                Sync next 100 alerts
              </button>
              <button aria-pressed={watch} onClick={() => setWatch(!watch)}>
                {watch ? "Stop auto-sync" : "Sync every 15s while on this tab"}
              </button>
            </div>
          ) : (
            <p>
              Set SENTINELOPS_WAZUH_LOG on the server to connect a read-only
              alerts.json file.
            </p>
          )}
        </section>
      )}
      {msg && (
        <p className="notice" role="status">
          {msg}
        </p>
      )}
      <section className="panel">
        <h2>Sigma rules</h2>
        <Result state={state}>
          {(rows) =>
            rows.length ? (
              rows.map((r) => (
                <article key={r.key}>
                  <strong>{r.spec.title}</strong> ·{" "}
                  {r.enabled ? "Enabled" : "Disabled"} · Score {r.spec.score}
                  <p>
                    <code>{JSON.stringify(r.spec.tests)}</code>
                  </p>
                  {admin && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        send(
                          "/rules/" + r.key,
                          { enabled: !r.enabled },
                          "PATCH",
                        )
                      }
                    >
                      {r.enabled ? "Disable" : "Enable"}
                    </button>
                  )}
                </article>
              ))
            ) : (
              <p>No custom rules installed.</p>
            )
          }
        </Result>
      </section>
      {admin && (
        <section className="panel">
          <h2>Install rule</h2>
          <p>
            Use one selection on normalized fields. Lists match any value.
            Fields must all match. Applies to new events only.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void send("/rules", { yaml });
            }}
          >
            <label>
              Sigma YAML
              <textarea
                className="rule"
                value={yaml}
                onChange={(e) => setYaml(e.target.value)}
                required
                maxLength={8192}
              />
            </label>
            <button disabled={busy}>Install rule</button>
          </form>
        </section>
      )}
    </>
  );
}

function Incident({
  id,
  revision,
  back,
  changed,
}: {
  id: string;
  revision: number;
  back: () => void;
  changed: () => void;
}) {
  const { role } = React.useContext(IdentityContext);
  const state = useData<Detail>("/incidents/" + id, revision);
  return (
    <>
      <button onClick={back}>← Back to list</button>
      <Result state={state}>
        {(d) => (
          <>
            <section className="panel">
              <h2>
                {d.alert.rule.startsWith("SIGMA_")
                  ? "Sigma rule"
                  : human(d.alert.rule)}
              </h2>
              <p>
                {d.alert.asset} · <Score n={d.alert.score} />
              </p>
              <p>{d.alert.explanation}</p>
            </section>
            <Investigation d={d} />
            <section className="panel">
              <h2>Analyst triage</h2>
              {role !== "viewer" && (
                <TriageForm
                  key={d.incident.status + ":" + d.incident.notes.length}
                  d={d}
                  changed={changed}
                />
              )}
              <h3>Notes</h3>
              {d.incident.notes.length ? (
                d.incident.notes.map((n, i) => (
                  <p key={i}>
                    <small>{stamp(n.timestamp)}</small>
                    <br />
                    {n.text}
                  </p>
                ))
              ) : (
                <p className="empty">No notes recorded.</p>
              )}
            </section>
          </>
        )}
      </Result>
    </>
  );
}
function TriageForm({ d, changed }: { d: Detail; changed: () => void }) {
  const [exportPdf, setExportPdf] = useState(true);
  const [status, setStatus] = useState(d.incident.status),
    [note, setNote] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/incidents/" + d.incident.id, "PATCH", { status, note });
      setNote("");
      if (
        exportPdf &&
        status === "resolved" &&
        d.incident.status !== "resolved"
      ) {
        try {
          await download(d.incident.id, true);
        } catch {
          window.alert("Triage saved. Use Export PDF to retry the download.");
        }
      }
      changed();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit}>
      <label>
        Status
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value as Status)}
        >
          {statuses.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </label>
      <label>
        Analyst note
        <textarea
          value={note}
          maxLength={1000}
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      {status === "resolved" && d.incident.status !== "resolved" && (
        <label className="row">
          <input
            type="checkbox"
            checked={exportPdf}
            onChange={(e) => setExportPdf(e.target.checked)}
          />{" "}
          Download PDF on resolution
        </label>
      )}
      <button disabled={busy}>{busy ? "Saving…" : "Save triage"}</button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </form>
  );
}
function ImportView({ changed }: { changed: () => void }) {
  const [format, setFormat] = useState("json"),
    [content, setContent] = useState(""),
    [asset, setAsset] = useState(""),
    [timestamp, setTimestamp] = useState("2025-01-01T00:00:00Z"),
    [year, setYear] = useState("2025"),
    [message, setMessage] = useState(""),
    [error, setError] = useState(false),
    [busy, setBusy] = useState(false);
  async function send(demo = false) {
    setBusy(true);
    setMessage("");
    setError(false);
    try {
      const result = await api<{
        inserted: number;
        duplicates: number;
        alerts_created: number;
      }>(
        demo ? "/demo" : "/import",
        "POST",
        demo
          ? {}
          : {
              format,
              content,
              ...(format === "auditor"
                ? { asset, timestamp }
                : format === "linux_auth"
                  ? { year: Number(year) }
                  : {}),
            },
      );
      setMessage(
        `${result.inserted} inserted · ${result.duplicates} duplicates · ${result.alerts_created} alerts`,
      );
      changed();
    } catch (e) {
      setError(true);
      setMessage(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Import authorized data</h2>
      <p>
        Use synthetic fixtures or data you have permission to analyze. Maximum
        256 KB, 500 records per import.
      </p>
      <button disabled={busy} onClick={() => send(true)}>
        Load synthetic demo
      </button>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <label>
          Format
          <select value={format} onChange={(e) => setFormat(e.target.value)}>
            {["json", "linux_auth", "wazuh", "auditor"].map((f) => (
              <option key={f}>{f}</option>
            ))}
          </select>
        </label>
        {format === "linux_auth" && (
          <label>
            Syslog year (UTC)
            <input
              type="number"
              value={year}
              onChange={(e) => setYear(e.target.value)}
            />
          </label>
        )}
        {format === "auditor" && (
          <>
            <label>
              Asset
              <input
                required
                value={asset}
                maxLength={128}
                onChange={(e) => setAsset(e.target.value)}
              />
            </label>
            <label>
              Report timestamp (ISO 8601)
              <input
                required
                value={timestamp}
                onChange={(e) => setTimestamp(e.target.value)}
              />
            </label>
          </>
        )}
        <label>
          Log or JSON content
          <textarea
            className="import"
            required
            maxLength={256000}
            value={content}
            onChange={(e) => setContent(e.target.value)}
          />
        </label>
        <button disabled={busy}>
          {busy ? "Importing…" : "Import records"}
        </button>
      </form>
      {message && (
        <p
          role={error ? "alert" : "status"}
          className={error ? "error" : "notice"}
        >
          {message}
        </p>
      )}
    </section>
  );
}
function KnowledgeView() {
  const [q, setQ] = useState(""),
    [answer, setAnswer] = useState<Knowledge>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function ask(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setAnswer(undefined);
    try {
      setAnswer(await api<Knowledge>("/knowledge", "POST", { question: q }));
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Local security knowledge</h2>
      <p>
        Curated guidance, not live threat intelligence. Verify against actual
        evidence.
      </p>
      <form onSubmit={ask}>
        <label>
          Question
          <input
            required
            maxLength={500}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="How do I investigate SSH failures?"
          />
        </label>
        <button disabled={busy}>
          {busy ? "Searching…" : "Ask knowledge base"}
        </button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {answer && (
        <>
          <p className="notice">
            Retrieval · {answer.retrieval} / {answer.mode}
          </p>
          <p className="answer">{answer.answer}</p>
          <h3>Retrieved sources</h3>
          {answer.sources.map((s) => (
            <article key={s.id}>
              <h4>
                [{s.id}] {s.title}{" "}
                {s.cosine !== undefined && " · cosine " + s.cosine}
              </h4>
              <p>{s.text}</p>
              <small>{s.reference}</small>
            </article>
          ))}
        </>
      )}
    </section>
  );
}
function App({ signOut }: { signOut: () => void }) {
  const { role } = React.useContext(IdentityContext);
  const [tab, setTab] = useState<Tab>("Overview"),
    [revision, setRevision] = useState(0),
    [id, setId] = useState("");
  const changed = () => setRevision((r) => r + 1);
  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <svg width="35" height="38" viewBox="0 0 34 38" aria-hidden="true">
            <path fill="#5adaca" d="M17 1 32 7v11Q31 30 17 37 3 30 2 18V7Z" />
            <path fill="#0d1d2c" d="M9 10h17l-3 5H13l12 5-2 7H8l3-5h10L8 17Z" />
          </svg>
          <div>
            SentinelOps<small>LOCAL SOC CONSOLE</small>
          </div>
        </div>
        <nav aria-label="Main navigation">
          {tabs
            .filter((t) => role !== "viewer" || t !== "Import")
            .map((t) => (
              <button
                key={t}
                aria-current={tab === t ? "page" : undefined}
                onClick={() => {
                  setTab(t);
                  setId("");
                }}
              >
                <Icon name={t} />
                {t}
              </button>
            ))}
        </nav>
        <div className="foot">
          Role · {role}
          <br />
          {role !== "local" && <button onClick={signOut}>Sign out</button>}
        </div>
      </aside>
      <main>
        <header>
          <div>
            <p className="eyebrow">
              SECURITY OPERATIONS / {id ? "INCIDENT" : tab.toUpperCase()}
            </p>
            <h1>{id ? "Incident detail" : tab}</h1>
          </div>
          <div className="row">
            <span className="local">● &nbsp;Local workspace</span>
            {!id && tab === "Overview" && (
              <button onClick={changed}>↻ Refresh</button>
            )}
          </div>
        </header>
        {id ? (
          <Incident
            id={id}
            revision={revision}
            back={() => setId("")}
            changed={changed}
          />
        ) : tab === "Overview" ? (
          <Overview revision={revision} open={setId} go={setTab} />
        ) : tab === "Events" ? (
          <Events revision={revision} />
        ) : tab === "Alerts" || tab === "Incidents" ? (
          <Worklist
            key={tab}
            revision={revision}
            kind={tab === "Alerts" ? "alerts" : "incidents"}
            open={setId}
          />
        ) : tab === "Assets" ? (
          <Assets revision={revision} />
        ) : tab === "Rules" ? (
          <Rules revision={revision} changed={changed} />
        ) : tab === "Import" ? (
          <ImportView changed={changed} />
        ) : (
          <KnowledgeView />
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Session />);
