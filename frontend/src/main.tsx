import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AudioLines,
  Bike,
  Boxes,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  ClipboardList,
  History,
  IndianRupee,
  LayoutDashboard,
  Menu,
  Mic,
  Moon,
  Search,
  Send,
  Settings,
  Square,
  Sun,
  Wallet,
  Warehouse,
  Wrench,
  MessageSquare,
  Globe2,
  LoaderCircle,
  Store,
} from "lucide-react";
import {
  api,
  dayLabel,
  money,
  type Activity,
  type Card,
  type Job,
  type Locale,
  type Workshop,
} from "./types";
import { translate } from "./i18n";
import { useVoice } from "./useVoice";
import { browserSpeech } from "./browserSpeech";
import "./style.css";

const pages = [
  "Overview",
  "Voice Assistant",
  "Repair Jobs",
  "Payments",
  "Inventory",
  "Activity History",
  "Settings",
];
const icons = [
  LayoutDashboard,
  AudioLines,
  Wrench,
  Wallet,
  Boxes,
  History,
  Settings,
];
const suggestions = [
  "Aaj kitna collection hua?",
  "Mere pending jobs batao.",
  "Aaj ka cash collection batao.",
];
const repairExample =
  "Sharma ji ki Activa aayi hai, brake pad change karna hai. 450 ka part aur 200 labour. Kal shaam delivery hai.";
const initials = (s: string) =>
  s
    .split(" ")
    .slice(0, 2)
    .map((x) => x[0])
    .join("");
type T = (s: string) => string;
function Badge({ s, t }: { s: string; t: T }) {
  return (
    <span className={"badge " + s.toLowerCase().replaceAll(" ", "-")}>
      <i />
      {t(s)}
    </span>
  );
}
function Jobs({
  rows,
  open,
  t,
}: {
  rows: Job[];
  open: (j: Job) => void;
  t: T;
}) {
  return (
    <div className="job-list">
      <div className="jobrow labels">
        <span>{t("Customer / vehicle")}</span>
        <span>{t("Status")}</span>
        <span>{t("Balance")}</span>
      </div>
      {rows.map((j) => (
        <button className="jobrow" key={j.id} onClick={() => open(j)}>
          <span className="identity">
            <i className={"avatar color" + (j.id % 4)}>
              {initials(j.customer)}
            </i>
            <span>
              <strong>{j.customer}</strong>
              <small>{j.vehicle}</small>
            </span>
          </span>
          <span>
            <Badge s={j.status} t={t} />
          </span>
          <b>{money(j.balance)}</b>
        </button>
      ))}
      {!rows.length && <p className="empty">No matching jobs.</p>}
    </div>
  );
}
function Feed({ rows }: { rows: Activity[] }) {
  return (
    <div>
      {rows.map((a) => (
        <div key={a.id} className="feed">
          <i className="mini">
            {a.kind === "payment" ? (
              <Wallet />
            ) : a.kind === "inventory" ? (
              <Boxes />
            ) : (
              <Wrench />
            )}
          </i>
          <div>
            <strong>{a.title}</strong>
            <small>{a.detail}</small>
          </div>
          <time>{dayLabel(a.at)}</time>
        </div>
      ))}
    </div>
  );
}
function DataCard({ data }: { data: Card }) {
  return (
    <div className="previewfields">
      {Object.entries(data)
        .filter(
          ([k, v]) =>
            ![
              "id",
              "job_id",
              "before",
              "demo",
              "modified",
              "created",
              "registration",
              "original",
            ].includes(k) && v != null,
        )
        .map(([k, v]) => (
          <div key={k} className={Array.isArray(v) ? "wide" : ""}>
            <small>{k.replaceAll("_", " ")}</small>
            <strong>
              {Array.isArray(v)
                ? v.map((x, i) => (
                    <span className="cardline" key={i}>
                      {x.name
                        ? x.name +
                          " · " +
                          (x.after !== undefined
                            ? x.before + " → " + x.after
                            : x.quantity)
                        : [x.customer, x.vehicle, x.code]
                            .filter(Boolean)
                            .join(" · ")}
                    </span>
                  ))
                : typeof v === "number" &&
                    [
                      "parts",
                      "labour",
                      "total",
                      "balance",
                      "amount",
                      "paid",
                      "collections",
                    ].includes(k)
                  ? money(v)
                  : String(v)
                      .replace("T18:00", " · 6 PM")
                      .replace("T09:00", " · 9 AM")}
            </strong>
          </div>
        ))}
    </div>
  );
}
function Wave({ active = false }: { active?: boolean }) {
  return (
    <span aria-hidden className={"wave " + (active ? "moving" : "")}>
      {[
        8, 14, 22, 12, 30, 40, 21, 32, 47, 28, 18, 37, 25, 13, 22, 9, 16, 7,
      ].map((h, i) => (
        <i key={i} style={{ height: h, animationDelay: i * 0.06 + "s" }} />
      ))}
    </span>
  );
}
function currentPage() {
  const segment = location.hash.slice(1).split("/")[0];
  return pages.find((p) => encodeURIComponent(p) === segment) || "Overview";
}
function App() {
  const [page, setPage] = useState(currentPage),
    [drawer, showDrawer] = useState(false);
  const [locale, setLocale] = useState<Locale>(
      (localStorage.getItem("lang") as Locale) || "en-IN",
    ),
    [dark, setDark] = useState(localStorage.getItem("theme") === "dark");
  const [d, setData] = useState<Workshop | null>(null),
    [failure, setFailure] = useState(""),
    [mode, setMode] = useState(""),
    [search, setSearch] = useState(""),
    [filter, setFilter] = useState(""),
    [jobCode, setJobCode] = useState(location.hash.split("/")[1] || ""),
    [text, setText] = useState(""),
    [name, setName] = useState(""),
    [notice, setNotice] = useState("");
  const voice = useVoice(locale, refresh),
    chatEnd = useRef<HTMLDivElement>(null),
    t: T = (s) => translate(s, locale);
  const detail = d?.jobs.find((j) => j.code === jobCode);
  async function refresh() {
    const res = await api<Workshop>("workshop");
    setData(res);
    setName(res.workshop);
    setFailure("");
  }
  useEffect(() => {
    refresh().catch(() =>
      setFailure(
        "Could not connect to the workshop. Check that the backend is running.",
      ),
    );
    api<{ mode: string }>("health")
      .then((x) => setMode(x.mode))
      .catch(() => {});
    const onHash = () => {
      setPage(currentPage());
      setJobCode(location.hash.split("/")[1] || "");
      voice.stop();
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => {
    if (page !== "Overview") return;
    const sync = () => {
      if (!document.hidden)
        refresh().catch(() =>
          setFailure("Connection lost. Showing the last workshop figures."),
        );
    };
    const timer = setInterval(sync, 30000);
    window.addEventListener("focus", sync);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", sync);
    };
  }, [page]);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    localStorage.setItem("lang", locale);
    document.documentElement.lang = locale;
  }, [locale]);
  useEffect(() => {
    chatEnd.current?.scrollIntoView({ block: "nearest" });
  }, [voice.history.length]);
  function go(p: string, code = "") {
    voice.stop();
    showDrawer(false);
    setJobCode(code);
    setPage(p);
    const hash = "#" + encodeURIComponent(p) + (code ? "/" + code : "");
    if (location.hash !== hash) history.pushState(null, "", hash);
    window.scrollTo(0, 0);
  }
  function start() {
    go(pages[1]);
    voice.listen();
  }
  function suggest(s: string) {
    go(pages[1]);
    setText(s);
  }
  const lang = (
    <label className="selectwrap">
      <Globe2 size={15} />
      <select
        aria-label="Language"
        value={locale}
        onChange={(e) => {
          voice.stop();
          setLocale(e.target.value as Locale);
        }}
      >
        <option value="en-IN">English</option>
        <option value="hi-IN">हिन्दी</option>
        <option value="mr-IN">मराठी</option>
      </select>
      <ChevronDown size={12} />
    </label>
  );
  const head = (title: string, to?: string) => (
    <div className="panelhead">
      <h2>{t(title)}</h2>
      {to && (
        <button className="textbtn" onClick={() => go(to)}>
          {t("View all")} <ChevronRight size={14} />
        </button>
      )}
    </div>
  );
  const open = (j: Job) => {
    go("Repair Jobs", j.code);
  };
  const week = Array.from({ length: 7 }, (_, i) => {
    const dt = new Date((d?.today || "2000-01-01") + "T00:00:00Z");
    dt.setUTCDate(dt.getUTCDate() - 6 + i);
    const date = dt.toISOString().slice(0, 10);
    return {
      day: dt.toLocaleDateString(locale, { weekday: "short", timeZone: "UTC" }),
      v:
        d?.payments
          .filter((p) => p.at.startsWith(date))
          .reduce((a, p) => a + p.amount, 0) || 0,
    };
  });
  function chart() {
    return (
      <section className="panel">
        {head("Collections this week")}
        <div className="chart">
          {week.map((x, i) => (
            <div key={i} title={money(x.v)}>
              <small>{money(x.v)}</small>
              <i
                style={{
                  height: Math.max(
                    2,
                    (65 * x.v) / Math.max(1, ...week.map((a) => a.v)),
                  ),
                }}
              />
              <small>{x.day}</small>
            </div>
          ))}
        </div>
      </section>
    );
  }
  const dateText = new Date().toLocaleDateString(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "Asia/Kolkata",
  });
  function toggleTheme() {
    setDark((v) => !v);
  }
  return (
    <div className="app">
      {drawer && (
        <button
          aria-label="Close navigation"
          className="scrim"
          onClick={() => showDrawer(false)}
        />
      )}
      <aside className={drawer ? "expanded" : ""}>
        <div className="brand">
          <img src="/logo.svg" alt="" />
          <span>
            Karigar<b>AI</b>
          </span>
        </div>
        <div className="navtitle">{t("Workspace")}</div>
        <nav>
          {pages.map((p, i) => {
            const Icon = icons[i];
            return (
              <React.Fragment key={p}>
                {i === 6 && (
                  <div className="navtitle settingslabel">
                    {t("Preferences")}
                  </div>
                )}
                <button
                  aria-current={page === p ? "page" : undefined}
                  className={page === p ? "selected" : ""}
                  onClick={() => go(p)}
                >
                  <Icon size={19} />
                  {t(p)}
                </button>
              </React.Fragment>
            );
          })}
        </nav>
        <div className="sidefoot">
          <div className="shopicon">
            <Store size={20} />
          </div>
          <div>
            <strong>{d?.workshop || "KarigarAI"}</strong>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <div className="crumb">
            <button
              className="mobileonly iconbtn"
              aria-label="Navigation"
              onClick={() => showDrawer(true)}
            >
              <Menu />
            </button>
            <Warehouse size={17} />
            <span>{t("Workshop")}</span>
            <b>/</b>
            <strong>{t(page)}</strong>
          </div>
          <div className="tools">
            <span className="date">
              <CalendarDays size={15} />
              {dateText}
            </span>
            {lang}
            <button
              className="iconbtn"
              title="Toggle theme"
              aria-label="Toggle theme"
              onClick={toggleTheme}
            >
              {dark ? <Sun size={17} /> : <Moon size={17} />}
            </button>
          </div>
        </header>
        <div className="content">
          <div className="title">
            <div>
              <h1>{t(page === "Overview" ? "Workshop overview" : page)}</h1>
              <p>
                {page === "Overview"
                  ? t("Your workshop at a glance.")
                  : (
                      {
                        "Voice Assistant":
                          "Speak naturally to manage your workshop.",
                        "Repair Jobs": "Track repairs from intake to delivery.",
                        Payments:
                          "Collections, payment records and customer balances.",
                        Inventory: "Parts on hand and recent stock movements.",
                        "Activity History":
                          "A record of changes in your workshop.",
                        Settings: "Manage your workshop and voice preferences.",
                      } as Record<string, string>
                    )[page]}
              </p>
            </div>

          </div>
          {failure && (
            <div role="alert" className="warning">
              {failure}{" "}
              <button onClick={() => location.reload()}>Reconnect</button>
            </div>
          )}
          {!d && !failure && <p>Loading workshop…</p>}
          {d && page === "Overview" && (
            <>
              <section className="hero">
                <div className="hero-content">
                  <div className="hero-label">
                    <AudioLines size={16} />
                    {t("Voice console")}
                  </div>
                  <h2>{t("Speak to your workshop.")}</h2>
                  <p>
                    {t("Log repairs, record payments and check dues by voice.")}
                  </p>
                  <button className="talk" onClick={start} disabled={!voice.ready}>
                    <Mic size={19} />
                    {t("Start speaking")}
                  </button>
                </div>
                <img src="/scooter.svg" alt="" className="scooter" />
              </section>
              <div className="suggest">
                <small>{t("Try a command")}</small>
                {suggestions.slice(0, 2).map((s) => (
                  <button onClick={() => suggest(s)} key={s}>
                    “{s}”
                  </button>
                ))}
              </div>
              <div className="metrics">
                {[
                  {
                    label: "Today’s jobs",
                    v: d.metrics.todayJobs,
                    icon: ClipboardList,
                    sub: "Jobs opened today",
                    color: "amber",
                  },
                  {
                    label: "Awaiting delivery",
                    v: d.metrics.awaiting,
                    icon: Bike,
                    sub: "Ready for handover",
                    color: "blue",
                  },
                  {
                    label: "Today’s collections",
                    v: money(d.metrics.collections),
                    icon: Wallet,
                    sub: "Cash and UPI received",
                    color: "green",
                  },
                  {
                    label: "Outstanding",
                    v: money(d.metrics.outstanding),
                    icon: IndianRupee,
                    sub: "Across open balances",
                    color: "rose",
                  },
                ].map((m) => (
                  <article key={m.label}>
                    <div>
                      <span className={"metricicon " + m.color}>
                        <m.icon size={18} />
                      </span>
                      <h3>{t(m.label)}</h3>
                    </div>
                    <strong>{m.v}</strong>
                    <small>{t(m.sub)}</small>
                  </article>
                ))}
              </div>
              <div className="columns">
                <section className="panel">
                  {head("Repair queue", "Repair Jobs")}
                  <Jobs
                    rows={d.jobs
                      .filter(
                        (j) => !["Delivered", "Cancelled"].includes(j.status),
                      )
                      .slice(0, 4)}
                    open={open}
                    t={t}
                  />
                </section>
                <section className="panel deliveries">
                  {head("Upcoming deliveries")}{" "}
                  {d.jobs
                    .filter(
                      (j) => !["Delivered", "Cancelled"].includes(j.status),
                    )
                    .sort((a, b) => a.delivery.localeCompare(b.delivery))
                    .slice(0, 3)
                    .map((j) => (
                      <button key={j.id} onClick={() => open(j)}>
                        <span className="calendar">
                          <small>
                            {new Date(j.delivery + "+05:30").toLocaleDateString(
                              locale,
                              { month: "short", timeZone: "Asia/Kolkata" },
                            )}
                          </small>
                          <b>{j.delivery.slice(8, 10)}</b>
                        </span>
                        <span>
                          <strong>{j.vehicle}</strong>
                          <small>{j.customer}</small>
                        </span>
                        <span className="due">{j.delivery.slice(11)}</span>
                      </button>
                    ))}
                </section>
              </div>
              <div className="columns">
                <section className="panel">
                  {head("Recent activity", "Activity History")}
                  <Feed rows={d.activity.slice(0, 3)} />
                </section>
                <section className="panel">
                  {head("Low stock", "Inventory")}
                  {d.items
                    .filter((i) => i.quantity <= i.minimum)
                    .map((i) => (
                      <div className="feed" key={i.id}>
                        <Boxes size={17} />
                        <strong>{i.name}</strong>
                        <span className="due">{i.quantity} left</span>
                      </div>
                    ))}
                </section>
              </div>
            </>
          )}
          {page === "Voice Assistant" && (
            <>
              <section className="voicebox">
                <div className="hero-label">
                  <AudioLines size={16} />
                  {t("Voice console")}
                </div>
                <div className="microw">
                  <Wave active={voice.phase === "Listening"} />
                  <button
                    aria-label={
                      voice.phase === "Idle"
                        ? "Start microphone"
                        : voice.phase === "Listening" ? "Finish recording" : "Stop session"
                    }
                    disabled={voice.phase === "Processing" || !voice.ready}
                    className="bigmic"
                    onClick={() =>
                      voice.phase === "Idle" ? voice.listen() : voice.finishOrStop()
                    }
                  >
                    {voice.phase === "Processing" ? (
                      <LoaderCircle className="spin" />
                    ) : voice.phase === "Idle" ? (
                      <Mic />
                    ) : (
                      <Square />
                    )}
                  </button>
                  <Wave active={voice.phase === "Listening"} />
                </div>
                <h2>
                  {voice.phase === "Idle"
                    ? t("Start speaking")
                    : voice.phase + "…"}
                </h2>
                <p>
                  {voice.live ||
                    (voice.phase === "Listening"
                      ? "Pause or tap to finish · "
                      : "Local Whisper · ") +
                      (voice.available ? "Available" : "Unavailable") +
                      " · " +
                      locale}
                </p>
              </section>
              <div className="voiceopts">
                <label>
                  <input
                    type="checkbox"
                    checked={voice.hands}
                    onChange={(e) => voice.setHands(e.target.checked)}
                  />
                  {t("Hands-free mode")}
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={voice.spoken}
                    onChange={(e) => voice.setSpoken(e.target.checked)}
                  />
                  {t("Spoken responses")}
                </label>
                <span>{mode} mode</span>
              </div>
              {voice.error && (
                <p className="warning" role="alert">
                  <CircleAlert size={16} />
                  {voice.error}
                </p>
              )}
              <section className="panel chat">
                {head("Conversation")}
                <div className="thread" aria-live="polite">
                  {!voice.history.length && (
                    <div className="empty">
                      <MessageSquare />
                      <p>Start with a repair job, a payment or a question.</p>
                    </div>
                  )}
                  {voice.history.map((h, i) => (
                    <div key={i}>
                      <p className="bubble user">{h.user}</p>
                      <p className="bubble">{h.assistant}</p>
                    </div>
                  ))}
                  <div ref={chatEnd} />
                </div>
                {(voice.pending || voice.card) && (
                  <div className="preview">
                    <h3>
                      {voice.pending
                        ? voice.pending.missing.length
                          ? "More details needed"
                          : "Review before saving"
                        : "Workshop result"}
                    </h3>
                    <DataCard data={voice.pending?.data || voice.card || {}} />
                    {voice.pending && (
                      <div className="actions">
                        <button
                          className="primary"
                          disabled={
                            !!voice.pending.missing.length ||
                            voice.phase === "Processing"
                          }
                          onClick={() => voice.send("Haan, save karo")}
                        >
                          <Check size={16} />
                          {t("Confirm")}
                        </button>
                        <button onClick={() => voice.send("Cancel")}>
                          {t("Cancel")}
                        </button>
                      </div>
                    )}
                  </div>
                )}
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const sent = text;
                    if (await voice.send(sent))
                      setText((current) => (current === sent ? "" : current));
                  }}
                >
                  <label htmlFor="fallback">{t("Text fallback")}</label>
                  <div>
                    <input
                      id="fallback"
                      value={text}
                      maxLength={800}
                      onChange={(e) => setText(e.target.value)}
                      placeholder="Type a workshop command…"
                    />
                    <button
                      className="primary"
                      disabled={
                        !text.trim() ||
                        !voice.ready ||
                        voice.phase === "Processing"
                      }
                    >
                      <Send size={16} />
                      {t("Send")}
                    </button>
                  </div>
                </form>
              </section>
              <div className="suggest wrap">
                <small>{t("Try a command")}</small>
                {[repairExample, ...suggestions].map((s, i) => (
                  <button key={s} onClick={() => setText(s)}>
                    {i ? s : "Create a Sharma Activa job"}
                  </button>
                ))}
              </div>
              <p className="privacy">
                {browserSpeech ? "Voice clips are transcribed in this browser." : "Voice clips are transcribed on the workshop server."} KarigarAI stores transcripts and drafts
                locally on the workshop server. Optional AI extraction sends
                transcripts to the configured provider.
              </p>
            </>
          )}
          {d && page === "Repair Jobs" && (
            <>
              {detail ? (
                <section className="panel detail">
                  <button className="textbtn" onClick={() => go("Repair Jobs")}>
                    ‹ {t("Repair Jobs")}
                  </button>
                  <h2>{detail.vehicle}</h2>
                  <p>
                    {detail.code} · {detail.customer}{" "}
                    {detail.demo ? "· Demo record" : ""}
                  </p>
                  <Badge s={detail.status} t={t} />
                  <DataCard
                    data={{
                      repair: detail.repair,
                      parts: detail.parts,
                      labour: detail.labour,
                      total: detail.total,
                      paid: detail.paid,
                      balance: detail.balance,
                      delivery: detail.delivery,
                    }}
                  />
                  {head("Payment history")}
                  {d.payments
                    .filter((p) => p.job_id === detail.id)
                    .map((p) => (
                      <p key={p.id}>
                        {dayLabel(p.at)} · {p.method} · {money(p.amount)}
                      </p>
                    ))}
                </section>
              ) : (
                <section className="panel">
                  <div className="filters">
                    <label>
                      <Search size={16} />
                      <input
                        aria-label="Search jobs"
                        placeholder={t("Search jobs")}
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                      />
                    </label>
                    <select
                      aria-label="Filter status"
                      value={filter}
                      onChange={(e) => setFilter(e.target.value)}
                    >
                      <option value="">{t("All statuses")}</option>
                      {[
                        "Pending",
                        "In Progress",
                        "Ready",
                        "Delivered",
                        "Cancelled",
                      ].map((s) => (
                        <option key={s} value={s}>
                          {t(s)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <Jobs
                    rows={d.jobs.filter(
                      (j) =>
                        (!filter || filter === j.status) &&
                        [j.customer, j.vehicle, j.code, j.repair]
                          .join(" ")
                          .toLowerCase()
                          .includes(search.toLowerCase()),
                    )}
                    open={open}
                    t={t}
                  />
                </section>
              )}
            </>
          )}
          {d && page === "Payments" && (
            <>
              <div className="columns">
                {chart()}
                <section className="panel">
                  {head("Outstanding")}
                  {d.jobs
                    .filter((j) => j.balance > 0 && j.status !== "Cancelled")
                    .sort((a, b) => b.balance - a.balance)
                    .map((j) => (
                      <button
                        className="payrow"
                        onClick={() => open(j)}
                        key={j.id}
                      >
                        <span>{j.customer}</span>
                        <b>{money(j.balance)}</b>
                      </button>
                    ))}
                </section>
              </div>
              <section className="panel">
                {head("Payment history")}
                {d.payments.map((p) => (
                  <div className="feed" key={p.id}>
                    <i className="mini green">
                      <Wallet />
                    </i>
                    <div>
                      <strong>{p.customer}</strong>
                      <small>
                        {p.vehicle} · {p.method} · {dayLabel(p.at)}
                        {p.demo ? " · Demo" : ""}
                      </small>
                    </div>
                    <b>{money(p.amount)}</b>
                  </div>
                ))}
              </section>
            </>
          )}
          {d && page === "Inventory" && (
            <>
              <div className="itemgrid">
                {d.items.map((i) => (
                  <article className="panel stock" key={i.id}>
                    <div>
                      <Boxes size={20} />
                      {i.quantity <= i.minimum && (
                        <span className="badge pending">{t("Low stock")}</span>
                      )}
                    </div>
                    <h3>{i.name}</h3>
                    <b>{i.quantity}</b>
                    <small>Minimum stock · {i.minimum}</small>
                  </article>
                ))}
              </div>
              <section className="panel">
                {head("Stock movements")}
                {d.movements.length ? (
                  d.movements.map((m) => (
                    <p className="feed" key={m.id}>
                      {m.item} · {m.delta > 0 ? "+" : ""}
                      {m.delta} · {dayLabel(m.at)}
                    </p>
                  ))
                ) : (
                  <p className="empty">
                    Confirmed stock adjustments appear here.
                  </p>
                )}
              </section>
            </>
          )}
          {d && page === "Activity History" && (
            <section className="panel">
              {head("Recent activity")}
              <Feed rows={d.activity} />
            </section>
          )}
          {d && page === "Settings" && (
            <section className="panel settings">
              {head("Workshop")}
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await api("settings", "PATCH", { name });
                    await refresh();
                    setNotice("Workshop name saved.");
                  } catch {
                    setNotice("Save failed. Try again.");
                  }
                }}
              >
                <label>
                  {t("Workshop name")}
                  <input
                    required
                    maxLength={80}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <button className="primary">{t("Save")}</button>
              </form>
              <div className="setting">
                <strong>{t("Language")}</strong>
                {lang}
              </div>
              <div className="setting">
                <strong>{t("Theme")}</strong>
                <button onClick={toggleTheme}>{dark ? "Dark" : "Light"}</button>
              </div>
              <div className="setting">
                <strong>Interpreter</strong>
                <span>{mode}</span>
              </div>
              <p role="status">{notice}</p>
            </section>
          )}
          <footer>
            <span>KarigarAI</span> · Your workshop. Your voice. Your business.
          </footer>
        </div>
      </main>
      <div className="bottomnav">
        {[0, 2, 1, 3, 6].map((i) => {
          const I = i === 1 ? Mic : icons[i];
          return (
            <button
              aria-label={pages[i]}
              className={
                i === 1 ? "center" : page === pages[i] ? "current" : ""
              }
              key={i}
              onClick={() => (i === 1 ? start() : go(pages[i]))}
            >
              <I size={21} />
              {i !== 1 && <small>{t(pages[i])}</small>}
            </button>
          );
        })}
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
