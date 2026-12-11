import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CalendarDays,
  CheckCheck,
  ChevronDown,
  CircleCheck,
  Clapperboard,
  Clock3,
  FlaskConical,
  GalleryVerticalEnd,
  Instagram,
  Layers3,
  LayoutDashboard,
  ListChecks,
  LoaderCircle,
  LogOut,
  Menu,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  ScanEye,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Upload,
  Video,
  X,
} from "lucide-react";
import { Art, Brand, Empty, Pill, Pipeline, Section } from "./components";
import {
  api,
  date,
  StudioError,
  type Account,
  type Detail,
  type Entry,
  type Job,
  type Stats,
  type Studio,
} from "./services";
import "./style.css";
import { Records, Document } from "./records";
import { ProductionDrawer } from "./ProductionDrawer";
import { ReleaseImporter } from "./ReleaseImporter";

const groups = [
  [
    "WORKSPACE",
    [
      ["overview", "Overview", LayoutDashboard],
      ["accounts", "Instagram accounts", Instagram],
      ["references", "Reference library", GalleryVerticalEnd],
      ["style", "Style profile", SlidersHorizontal],
      ["trends", "Trend research", Radio],
    ],
  ],
  [
    "PRODUCTION",
    [
      ["pipeline", "Content pipeline", Layers3],
      ["preview", "Editor preview", Clapperboard],
      ["qa", "Quality reports", ScanEye],
      ["approvals", "Approval queue", ListChecks],
      ["calendar", "Publishing calendar", CalendarDays],
      ["published", "Published Reels", Video],
    ],
  ],
  [
    "INTELLIGENCE",
    [
      ["analytics", "Performance", BarChart3],
      ["experiments", "Experiments", FlaskConical],
      ["activity", "Agent activity", Activity],
      ["settings", "Settings", Settings2],
    ],
  ],
] as const;
const desc: Record<string, string> = {
  overview:
    "A live view of your content operation, from first idea to final cut.",
  accounts:
    "Authorize a professional account, confirm its identity, and choose your workspace.",
  references:
    "Upload examples to teach the studio reusable creative characteristics.",
  style: "Versioned creative direction derived from your reference footage.",
  trends: "Attributed sources, recurring patterns, and research timestamps.",
  pipeline: "Inspect checkpoints, production revisions, and recovery actions.",
  preview: "Watch finished masters and inspect the edit decisions behind them.",
  qa: "Evidence from the ten mandatory checks on each production.",
  approvals:
    "Preview the final cut and approve the exact version to be published.",
  calendar: "Scheduled releases in your studio timezone.",
  published: "Verified Reel identifiers and publication records.",
  analytics:
    "Observed account metrics. Unavailable measurements remain missing.",
  experiments:
    "Compare one creative variable across comparable observation windows.",
  activity: "An account-scoped record of agent handoffs and failures.",
  settings:
    "Control scheduling, creative direction, and provider configuration.",
};
const fallbackStats: Stats = {
  queued: 0,
  generated: 0,
  published: 0,
  qa_rate: null,
  failed: 0,
  approved: 0,
  autonomous: false,
  next_slot: null,
  recent_performance: null,
};
const known = groups.flatMap((g) => g[1].map((n) => n[0] as string));
function route() {
  const value = location.hash.slice(1);
  return known.includes(value) ? value : "overview";
}
function Login({ done }: { done: () => void }) {
  const [msg, message] = useState(""),
    [busy, loading] = useState(false);
  return (
    <div className="login">
      <div className="login-visual">
        <Brand />
        <div>
          <div className="eyebrow">INDEPENDENT PRODUCTION SYSTEM</div>
          <h1>
            The short-form
            <br />
            production studio.
          </h1>
          <p>
            One workspace for creative direction, final cuts, and verified
            releases.
          </p>
        </div>
        <Art />
        <small>CUTROOM &nbsp; / &nbsp; STUDIO SYSTEMS</small>
      </div>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const data = Object.fromEntries(new FormData(e.currentTarget));
          loading(true);
          try {
            await api("/login", data);
            done();
          } catch (x) {
            message(String(x));
          } finally {
            loading(false);
          }
        }}
      >
        <span className="symbol">
          <Clapperboard />
        </span>
        <div className="eyebrow">STUDIO ACCESS</div>
        <h2>Welcome back.</h2>
        <p>Sign in to your production workspace.</p>
        <label>
          Username
          <input autoComplete="username" name="username" required autoFocus />
        </label>
        <label>
          Password
          <input
            autoComplete="current-password"
            type="password"
            name="password"
            required
          />
        </label>
        {msg && <p role="alert">{msg}</p>}
        <button className="primary" disabled={busy}>
          Enter studio <ArrowRight size={17} />
        </button>
      </form>
    </div>
  );
}

function StudioApp() {
  const [studio, setStudio] = useState<Studio | null>(),
    [aid, setAid] = useState(""),
    [page, setPage] = useState(route),
    [menu, setMenu] = useState(false),
    [err, error] = useState(""),
    [receipt, setReceipt] = useState(""),
    [busy, setBusy] = useState(false),
    [epoch, bump] = useState(0);
  const [data, setData] = useState<{
      key: string;
      s: Stats;
      j: Job[];
      rows: Entry[];
      learning: Entry[];
    } | null>(null),
    [detail, details] = useState<Detail | null>(null);
  const refresh = useCallback(async () => {
    try {
      const d = await api<Studio>("/me");
      setStudio(d);
      setAid((prev) => {
        const desired =
          new URLSearchParams(location.search).get("account") ||
          prev ||
          localStorage.getItem("account");
        return (
          d.accounts.find((a) => a.id === desired)?.id ||
          d.accounts[0]?.id ||
          ""
        );
      });
    } catch (e) {
      if (e instanceof StudioError && e.status === 401) setStudio(null);
      else error(String(e));
    }
  }, []);
  useEffect(() => {
    refresh();
    const f = () => {
      setPage(route());
      setMenu(false);
      details(null);
      error("");
    };
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, [refresh]);
  useEffect(() => {
    if (!studio || !aid) return;
    let active = true;
    const lib = [
      "references",
      "style",
      "trends",
      "qa",
      "published",
      "analytics",
      "experiments",
      "activity",
    ].includes(page)
      ? page
      : page === "overview"
        ? "activity"
        : "";
    const fetchData = async () => {
      try {
        const base = `/accounts/${aid}`;
        const [s, j, rows, learning] = await Promise.all([
          api<Stats>(base + "/overview"),
          api<Job[]>(base + "/jobs"),
          lib ? api<Entry[]>(base + "/library/" + lib) : [],
          page === "experiments"
            ? api<Entry[]>(base + "/library/learning")
            : [],
        ]);
        if (active) setData({ key: aid + page, s, j, rows, learning });
      } catch (e) {
        if (active) {
          if (e instanceof StudioError && e.status === 401) setStudio(null);
          error(String(e));
        }
      }
    };
    fetchData();
    const id = setInterval(fetchData, 15000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [aid, page, epoch, studio]);
  const a = studio?.accounts.find((x) => x.id === aid),
    current = data?.key === aid + page ? data : null,
    s = current?.s || fallbackStats,
    jobs = current?.j || [],
    rows = current?.rows || [];
  const action = async (f: () => Promise<unknown>) => {
    setBusy(true);
    error("");
    try {
      await f();
      await refresh();
      bump((v) => v + 1);
    } catch (e) {
      error(String(e));
    } finally {
      setBusy(false);
    }
  };
  const base = "/accounts/" + aid,
    go = (p: string) => {
      location.hash = p;
    },
    control = (v: string, value = "") =>
      action(() => api(base + "/control", { action: v, value }));
  const select = (j: Job) =>
    action(async () => details(await api<Detail>(base + "/jobs/" + j.id)));
  const decide = (v: string, media_id = "") =>
    action(async () => {
      if (detail) {
        const result = await api<{ slot: string; state: string }>(
          base + "/jobs/" + detail.id,
          {
            action: v,
            digest: detail.qa_digest,
            ...(v === "reschedule" || v === "approve"
              ? { local_time: media_id, expected_slot: detail.slot }
              : { media_id }),
          },
        );
        if (v === "reschedule" || v === "approve")
          setReceipt(
            `${detail.title} — ${v === "approve" ? "approved" : "schedule saved"} for ${date(result.slot, studio!.timezone)} (${studio!.timezone}).`,
          );
        details(null);
      }
    });
  const connect = () =>
    action(async () => {
      const result = await api<{ url: string }>("/oauth/start", {});
      location.assign(result.url);
    });
  if (studio === undefined)
    return (
      <main className="loading">
        <Brand />
        {err || "Opening studio…"}
      </main>
    );
  if (studio === null) return <Login done={refresh} />;
  const zone = studio.timezone,
    title =
      groups
        .flatMap((g) => g[1].map((n) => [n[0], n[1]]))
        .find((n) => n[0] === page)?.[1] || "Overview";
  const gate = (
    <button
      className="primary"
      onClick={
        a ? () => control(a.paused ? "resume" : "pause") : () => go("accounts")
      }
      disabled={busy}
    >
      {a ? (
        a.paused ? (
          <Play size={15} />
        ) : (
          <Pause size={15} />
        )
      ) : (
        <Plus size={16} />
      )}{" "}
      {a
        ? a.paused
          ? "Resume automation"
          : "Pause automation"
        : "Connect account"}
    </button>
  );
  return (
    <div className="app">
      <aside className={menu ? "side open" : "side"}>
        <Brand />
        <div className="side-label">CREATOR OPERATIONS</div>
        <nav>
          {groups.map(([heading, links]) => (
            <div key={heading}>
              <h5>{heading}</h5>
              {links.map(([id, text, Icon]) => (
                <a
                  key={id}
                  href={"#" + id}
                  className={id === page ? "active" : ""}
                >
                  <Icon size={16} />
                  {text}
                </a>
              ))}
            </div>
          ))}
        </nav>
        <div className="operator">
          <span>{studio.username.slice(0, 1).toUpperCase()}</span>
          <div>
            <b>{studio.username}</b>
            <small>Studio owner</small>
          </div>
          <button
            title="Sign out"
            onClick={() =>
              action(async () => {
                await api("/logout", {});
                setStudio(null);
              })
            }
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="mobile"
            onClick={() => setMenu(!menu)}
            aria-label="Navigation"
          >
            <Menu />
          </button>
          <span>
            Workspace <b>/</b> <strong>{title}</strong>
          </span>
          <div>
            <span className="env">
              <i />
              {studio.environment} studio
            </span>
            <span className="avatar">{studio.username[0].toUpperCase()}</span>
          </div>
        </header>
        <article>
          <div className="eyebrow">
            <i />
            {page === "overview" ? "OPERATIONS DESK" : "STUDIO WORKSPACE"}
          </div>
          <div className="page-title">
            <div>
              <h1>{page === "overview" ? "Studio overview" : title}</h1>
              <p>{desc[page]}</p>
            </div>
            {page === "overview" ? (
              gate
            ) : (
              <button
                className="icon-btn"
                disabled={busy}
                title="Refresh"
                onClick={() => action(async () => {})}
              >
                <RefreshCw size={17} />
              </button>
            )}
          </div>
          {err && (
            <div className="alert" role="alert">
              {err}
              <button onClick={() => error("")}>
                <X size={14} />
              </button>
            </div>
          )}
          {page === "overview" && (
            <>
              <div className="hero">
                <div>
                  <span className="hero-tag">
                    <i /> PRODUCTION CONTROL
                  </span>
                  <h2>
                    {a
                      ? a.paused
                        ? "Your studio is paused."
                        : "Your studio is running."
                      : "Set up your first release."}
                  </h2>
                  <p>
                    {a
                      ? `@${a.username} · ${s.autonomous ? "Autonomous publishing" : "Approval-led publishing"}`
                      : "Connect your Instagram account to start building the production queue."}
                  </p>
                  <button
                    className="hero-link"
                    onClick={() => go(a ? "pipeline" : "accounts")}
                  >
                    {a ? "Open pipeline" : "Set up Instagram"}{" "}
                    <ArrowUpRight size={15} />
                  </button>
                </div>
                <Art />
              </div>
              <div className="metrics">
                {[
                  [Layers3, "Queue depth", s.queued, "Upcoming productions"],
                  [
                    Clapperboard,
                    "Videos generated",
                    s.generated,
                    "Rendered masters",
                  ],
                  [
                    Video,
                    "Reels published",
                    s.published,
                    "Verified publications",
                  ],
                  [
                    ShieldCheck,
                    "QA pass rate",
                    s.qa_rate === null ? "—" : s.qa_rate + "%",
                    "Ten mandatory checks",
                  ],
                ].map(([Icon, label, num, foot]) => {
                  const I = Icon as typeof Layers3;
                  return (
                    <div key={String(label)}>
                      <span>
                        <I size={16} />
                        {String(label)}
                      </span>
                      <b>{aid && !current ? "…" : String(num)}</b>
                      <small>{String(foot)}</small>
                    </div>
                  );
                })}
              </div>
              <div className="columns">
                <Section
                  label="Production queue"
                  aside={
                    <button onClick={() => go("pipeline")}>
                      View pipeline <ArrowRight size={13} />
                    </button>
                  }
                >
                  <Pipeline
                    jobs={jobs
                      .filter(
                        (j) =>
                          !["COMPLETED", "REJECTED", "SKIPPED"].includes(
                            j.state,
                          ),
                      )
                      .slice(0, 4)}
                    zone={zone}
                    select={select}
                  />
                </Section>
                <Section label="Release schedule" aside={<Clock3 size={17} />}>
                  <div className="schedule">
                    <small>NEXT PUBLISHING SLOT</small>
                    <h3>
                      {s.next_slot ? date(s.next_slot, zone) : "Not scheduled"}
                    </h3>
                    <p>
                      Every {studio.interval} hours · {zone}
                    </p>
                    <hr />
                    <div>
                      Verified approvals <b>{Math.min(s.approved, 5)} / 5</b>
                    </div>
                    <div className="segments">
                      {[0, 1, 2, 3, 4].map((n) => (
                        <i key={n} className={n < s.approved ? "filled" : ""} />
                      ))}
                    </div>
                  </div>
                </Section>
              </div>
              <div className="columns">
                <Section label="Recent activity">
                  <Records items={rows.slice(0, 3)} zone={zone} />
                </Section>
                <Section label="Performance signal">
                  <div className="schedule">
                    <div>
                      Failed / uncertain jobs <b>{s.failed}</b>
                    </div>
                    {s.recent_performance ? (
                      <Document value={s.recent_performance.metrics} />
                    ) : (
                      <p>No observed metrics yet.</p>
                    )}
                  </div>
                </Section>
              </div>
            </>
          )}
          {page === "accounts" && (
            <Section
              label="Authorized accounts"
              aside={
                <button onClick={connect} disabled={busy}>
                  <Plus size={15} /> Connect Instagram
                </button>
              }
            >
              {!studio.accounts.length ? (
                <Empty
                  title="Connect a professional account"
                  body="Use Instagram Business Login to authorize a Business or Creator account. After sign-in, select and confirm the account here."
                />
              ) : (
                studio.accounts.map((x) => (
                  <div className="account-row" key={x.id}>
                    <Instagram />
                    <div>
                      <b>@{x.username}</b>
                      <small>{x.status}</small>
                    </div>
                    <button
                      onClick={() => {
                        localStorage.setItem("account", x.id);
                        history.replaceState(
                          null,
                          "",
                          location.pathname + location.hash,
                        );
                        setAid(x.id);
                        details(null);
                      }}
                    >
                      {aid === x.id ? "Selected" : "Select"}
                    </button>
                    {aid === x.id && x.status === "unconfirmed" && (
                      <button
                        className="primary"
                        onClick={() => control("confirm")}
                      >
                        Confirm identity
                      </button>
                    )}
                    {aid === x.id && x.status !== "disconnected" && (
                      <button onClick={() => control("disconnect")}>
                        Disconnect
                      </button>
                    )}
                  </div>
                ))
              )}
            </Section>
          )}
          {page === "settings" && (
            <>
              <Section label="Service configuration">
                <div className="settings-list">
                  {Object.entries(studio.integrations).map(([k, v]) => (
                    <div key={k}>
                      <b>{k}</b>
                      <span>
                        {typeof v === "boolean"
                          ? v
                            ? "Configured"
                            : "Not configured"
                          : v}
                      </span>
                    </div>
                  ))}
                </div>
              </Section>
              {studio.voice_preview && (
                <Section label="Local narration preview">
                  <div className="actions">
                    <div>
                      <b>{studio.integrations["Speech provider"]}</b>
                      <p>Original speech synthesized on this machine.</p>
                    </div>
                    <audio
                      aria-label="Listen to the local narration voice"
                      controls
                      preload="none"
                      src="/api/voice-preview"
                    />
                  </div>
                </Section>
              )}
              {a && (
                <Section label="Workspace controls">
                  <form
                    className="inline-form"
                    onSubmit={(e) => {
                      e.preventDefault();
                      control(
                        "niche",
                        String(new FormData(e.currentTarget).get("niche")),
                      );
                    }}
                  >
                    <label>
                      Content niche
                      <input name="niche" defaultValue={a.niche} required />
                    </label>
                    <button>Save niche</button>
                  </form>
                  <div className="actions">
                    {gate}
                    <button
                      onClick={() =>
                        control(
                          a.queue_only ? "generate-and-publish" : "queue-only",
                        )
                      }
                    >
                      {a.queue_only
                        ? "Enable new video generation"
                        : "Publish queued Reels only"}
                    </button>
                    <button
                      onClick={() =>
                        control(a.auto_allowed ? "auto-off" : "auto-on")
                      }
                    >
                      {a.auto_allowed ? "Disable" : "Allow"} autonomous mode
                    </button>
                    <button className="danger" onClick={() => control("stop")}>
                      Stop publishing
                    </button>
                  </div>
                </Section>
              )}
            </>
          )}
          {receipt && (
            <div role="status" className="panel actions">
              {receipt}
              <button onClick={() => setReceipt("")}>Dismiss</button>
            </div>
          )}
          {page === "calendar" && a?.paused && (
            <div className="panel actions">
              <strong>Publishing paused</strong>
              <span>Scheduled Reels won’t post until automation resumes.</span>
            </div>
          )}
          {page === "calendar" && (
            <ReleaseImporter
              key={aid || "no-account"}
              account={a}
              changed={() => {
                void refresh();
                bump((v) => v + 1);
              }}
            />
          )}
          {!a &&
            !["overview", "settings", "accounts", "calendar"].includes(
              page,
            ) && (
              <Section label="Workspace not connected">
                <Empty
                  title="Choose an Instagram account first"
                  body="This view belongs to a single authorized account. Connect an account to open its workspace."
                />
                <div className="actions">
                  <button onClick={() => go("accounts")}>
                    Open accounts <ArrowRight size={15} />
                  </button>
                </div>
              </Section>
            )}
          {a &&
            ["pipeline", "preview", "approvals", "calendar"].includes(page) && (
              <Section
                label={
                  page === "approvals"
                    ? "Awaiting a decision"
                    : page === "calendar"
                      ? `Release slots · ${zone}`
                      : "Productions"
                }
              >
                <Pipeline
                  jobs={jobs
                    .filter((j) =>
                      page === "preview"
                        ? j.has_video
                        : page === "approvals"
                          ? j.state === "APPROVAL"
                          : true,
                    )
                    .sort((a, b) =>
                      page === "calendar" ? a.slot.localeCompare(b.slot) : 0,
                    )}
                  zone={zone}
                  select={select}
                />
              </Section>
            )}
          {a && page === "references" && (
            <form
              className="upload panel"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                action(() => api(base + "/references", f));
              }}
            >
              <Upload />
              <div>
                <b>Add reference footage</b>
                <p>
                  MP4 or MOV · Up to 2 minutes · Use footage you can share with
                  the analysis provider.
                </p>
                <input
                  type="file"
                  accept="video/mp4,video/quicktime"
                  name="file"
                  required
                />
              </div>
              <button className="primary" disabled={busy}>
                Analyze reference
              </button>
            </form>
          )}
          {a && page === "experiments" && (
            <Section label="Start a controlled experiment">
              <form
                className="inline-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = Object.fromEntries(
                    new FormData(e.currentTarget),
                  );
                  action(() => api(base + "/experiments", form));
                }}
              >
                <label>
                  Variable
                  <select name="variable">
                    {[
                      "hook",
                      "subtitle style",
                      "introduction",
                      "duration",
                      "story structure",
                    ].map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Control
                  <input name="control" required />
                </label>
                <label>
                  Variant
                  <input name="variant" required />
                </label>
                <label>
                  Measure
                  <select name="metric">
                    <option>saved</option>
                    <option>shares</option>
                    <option>likes</option>
                  </select>
                </label>
                <button>Start test</button>
              </form>
            </Section>
          )}
          {a &&
            [
              "references",
              "style",
              "trends",
              "qa",
              "published",
              "analytics",
              "experiments",
              "activity",
            ].includes(page) && (
              <Section label={title + " records"}>
                <Records items={rows} zone={zone} />
              </Section>
            )}
          {a && page === "experiments" && (
            <Section label="Learning recommendations">
              <Records items={current?.learning || []} zone={zone} />
            </Section>
          )}
          <footer>
            <span>CUTROOM &nbsp; / &nbsp; CREATOR OPERATIONS</span>
            <span>Studio system · v1.0</span>
          </footer>
        </article>
      </main>
      {detail && (
        <ProductionDrawer
          key={detail.id + detail.slot}
          detail={detail}
          zone={zone}
          paused={!!a?.paused}
          busy={busy}
          error={err}
          close={() => details(null)}
          decide={decide}
        />
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<StudioApp />);
