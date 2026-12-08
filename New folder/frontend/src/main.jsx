import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Tasks, Coach, Timer, Settings } from "./tools";
import "./style.css";

const pages = [
  "Overview",
  "AI Coach",
  "Tasks",
  "Focus Timer",
  "Analytics",
  "Settings",
];
const glyphs = ["▦", "✧", "☑", "◷", "▥", "⚙"];
const path = () => decodeURI(location.hash.slice(1)) || "Home";
export function go(page) {
  location.hash = encodeURI(page);
}
function Mark() {
  return (
    <span className="mark" aria-hidden="true">
      <i />
      <i />
      <i />
    </span>
  );
}
function Brand() {
  return (
    <div className="brand">
      <Mark />
      <span>
        Procrastination
        <br />
        Breaker AI
      </span>
    </div>
  );
}
function Landing() {
  return (
    <div className="landing">
      <header>
        <Brand />
        <button onClick={() => go("Login")}>Log in ↗</button>
      </header>
      <main className="landingGrid">
        <section>
          <div className="eyebrow">PERSONAL PRODUCTIVITY COACH</div>
          <h1>
            Make room
            <br />
            for <em>focus.</em>
          </h1>
          <p>
            Turn the work you keep putting off into one clear next step. Plan
            with your AI coach, start a focus session, and see your progress.
          </p>
          <button className="primary" onClick={() => go("Register")}>
            Create your workspace →
          </button>
        </section>
        <div className="poster">
          <div className="posterTop">
            FOCUS TIMER <span>01 / 01</span>
          </div>
          <div className="orbit">
            <b>25:00</b>
            <small>ONE FOCUS SESSION</small>
          </div>
          <div className="posterFoot">One task at a time.</div>
        </div>
      </main>
    </div>
  );
}
function Auth({ register, login, run, busy }) {
  return (
    <main className="auth card">
      <Brand />
      <h1>{register ? "Create your workspace" : "Welcome back"}</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const v = Object.fromEntries(new FormData(e.target));
          run(async () =>
            login(
              await api("/" + (register ? "register" : "login"), "POST", {
                ...v,
                ...(register
                  ? {
                      timezone:
                        Intl.DateTimeFormat().resolvedOptions().timeZone ||
                        "UTC",
                    }
                  : {}),
              }),
            ),
          );
        }}
      >
        {register && (
          <label>
            Name
            <input
              name="name"
              autoComplete="given-name"
              maxLength="60"
              required
            />
          </label>
        )}
        <label>
          Email
          <input name="email" type="email" autoComplete="email" required />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            minLength={register ? 10 : 1}
            maxLength="128"
            autoComplete={register ? "new-password" : "current-password"}
            required
          />
        </label>
        {register && <small>Use at least 10 characters.</small>}
        <button className="primary" disabled={busy}>
          {register ? "Register" : "Log in"} →
        </button>
      </form>
      <button
        className="link"
        onClick={() => go(register ? "Login" : "Register")}
      >
        {register ? "Already registered? Log in" : "Create an account"}
      </button>
      <button className="link" onClick={() => go("Home")}>
        Back to home
      </button>
    </main>
  );
}
function Charts({ stats }) {
  return (
    <div className="grid2">
      <section className="card">
        <div className="eyebrow">LAST 7 DAYS</div>
        <h2>Productivity score</h2>
        <div className="bars">
          {stats.week.map((d) => (
            <div key={d.day}>
              <small>{d.score}</small>
              <i style={{ height: Math.max(2, (90 * d.score) / 100) }} />
              <small>
                {new Intl.DateTimeFormat("en", {
                  weekday: "short",
                  timeZone: "UTC",
                }).format(new Date(d.day + "T12:00Z"))}
              </small>
            </div>
          ))}
        </div>
      </section>
      <section className="card">
        <div className="eyebrow">ALL TASKS</div>
        <h2>Task completion</h2>
        <small>{stats.total} total tasks</small>
        <div className="chartRow">
          <div
            className="donut"
            style={{
              "--pct":
                (stats.total ? (100 * stats.completed) / stats.total : 0) + "%",
            }}
          >
            <b>
              {stats.total
                ? Math.round((100 * stats.completed) / stats.total)
                : 0}
              %
            </b>
          </div>
          <div>
            <p>● {stats.completed} completed</p>
            <p>○ {stats.pending} pending</p>
          </div>
        </div>
      </section>
    </div>
  );
}
function Dashboard({ s, analytics, action, busy }) {
  let a = s.stats;
  return (
    <>
      <div className="top">
        <div className="eyebrow">
          {analytics ? "WORKSPACE INSIGHTS" : s.today}
        </div>
        <h1>
          {analytics
            ? "Productivity analytics"
            : "Hello, " + s.user.name.split(" ")[0] + "."}
        </h1>
      </div>
      {!analytics && (
        <section className="banner">
          <div>
            <div className="eyebrow">DAILY MOTIVATION</div>
            <h2>{s.motivation}</h2>
            <button className="primary" onClick={() => go("AI Coach")}>
              Talk to your coach ↗
            </button>
          </div>
          <div className="art" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
        </section>
      )}
      <div className="metrics">
        {[
          ["Daily score", a.score + "/100"],
          ["Focus hours today", (a.minutes / 60).toFixed(1)],
          ["Tasks pending", a.pending],
          ["Current streak", a.streak + " days"],
        ].map(([k, v]) => (
          <div className="card" key={k}>
            <small>{k}</small>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <Charts stats={a} />
      {analytics ? (
        <section className="card">
          <h2>Daily activity</h2>
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  {[
                    "Date",
                    "Tasks finished",
                    "Focus minutes",
                    "Sessions",
                    "Score",
                  ].map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {a.week
                  .slice()
                  .reverse()
                  .map((d) => (
                    <tr key={d.day}>
                      {[d.day, d.done, d.minutes, d.sessions, d.score].map(
                        (x, i) => (
                          <td key={i}>{x}</td>
                        ),
                      )}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <section className="card">
          <div className="eyebrow">TODAY’S PLAN</div>
          <h2>Daily goals</h2>
          <form
            key={s.today}
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              let f = new FormData(e.target);
              action("/goal", "PUT", {
                tasks: +f.get("tasks"),
                minutes: +f.get("minutes"),
              });
            }}
          >
            <label>
              Tasks · {a.week.at(-1).done} finished
              <input
                name="tasks"
                type="number"
                min="1"
                max="50"
                defaultValue={s.goal.tasks}
                required
              />
            </label>
            <label>
              Focus minutes · {a.minutes} logged
              <input
                name="minutes"
                type="number"
                min="1"
                max="720"
                defaultValue={s.goal.minutes}
                required
              />
            </label>
            <button disabled={busy}>Save goals</button>
          </form>
        </section>
      )}
    </>
  );
}
function App() {
  const [page, P] = useState(path),
    [s, S] = useState(null),
    [busy, B] = useState(false),
    [err, E] = useState(""),
    [ready, R] = useState(false);
  const lock = useRef(false);
  async function refresh() {
    const data = await api("/workspace");
    S(data);
    document.documentElement.dataset.theme = data.user.theme;
  }
  async function run(fn) {
    if (lock.current) return;
    lock.current = true;
    B(true);
    E("");
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      lock.current = false;
      B(false);
    }
  }
  async function action(url, method, body, after) {
    return run(async () => {
      await api(url, method, body);
      await refresh();
      after?.();
    });
  }
  function clear() {
    sessionStorage.removeItem("pb-session");
    S(null);
    document.documentElement.dataset.theme = "light";
    go("Login");
  }
  useEffect(() => {
    const nav = () => {
      P(path());
      E("");
    };
    const expired = () => {
      clear();
      E("Please log in again.");
    };
    window.addEventListener("hashchange", nav);
    window.addEventListener("session-expired", expired);
    if (sessionStorage.getItem("pb-session"))
      run(refresh).finally(() => R(true));
    else R(true);
    return () => {
      window.removeEventListener("hashchange", nav);
      window.removeEventListener("session-expired", expired);
    };
  }, []);
  useEffect(() => {
    if (!s) return;
    const id = setInterval(() => {
      if (!document.hidden && !lock.current) run(refresh);
    }, 60000);
    return () => clearInterval(id);
  }, [!!s]);
  const props = { s, busy, run, action, refresh };
  let active = pages.includes(page) ? page : "Overview";
  return (
    <>
      {err && (
        <div role="alert" className="error">
          {err}
          <button onClick={() => E("")} aria-label="Dismiss error">
            ×
          </button>
        </div>
      )}
      {!ready ? (
        <p className="auth">Opening workspace…</p>
      ) : !s ? (
        sessionStorage.getItem("pb-session") ? (
          <div className="auth card">
            <h2>Reconnect to your workspace</h2>
            <button onClick={() => run(refresh)}>Retry</button>
            <button onClick={clear}>Log out</button>
          </div>
        ) : page === "Home" ? (
          <Landing />
        ) : (
          <Auth
            key={page}
            register={page === "Register"}
            run={run}
            busy={busy}
            login={async (data) => {
              sessionStorage.setItem("pb-session", data.token);
              await refresh();
              go("Overview");
            }}
          />
        )
      ) : (
        <div className="shell">
          <aside>
            <Brand />
            <nav>
              {pages.map((p, i) => (
                <button
                  aria-current={p === active ? "page" : undefined}
                  className={p === active ? "active" : ""}
                  key={p}
                  onClick={() => go(p)}
                >
                  <span>{glyphs[i]}</span>
                  {p}
                </button>
              ))}
            </nav>
            <button
              className="logout"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await api("/logout", "POST");
                  clear();
                })
              }
            >
              Log out ↗
            </button>
          </aside>
          <main className="workspace">
            <header className="crumb">
              Workspace <span>/</span> {active}
              <button
                className="avatar"
                onClick={() => go("Settings")}
                aria-label="Open profile"
              >
                {s.user.name[0].toUpperCase()}
              </button>
            </header>
            <article>
              {active === "Overview" || active === "Analytics" ? (
                <Dashboard {...props} analytics={active === "Analytics"} />
              ) : active === "Tasks" ? (
                <Tasks {...props} />
              ) : active === "AI Coach" ? (
                <Coach {...props} />
              ) : active === "Focus Timer" ? (
                <Timer {...props} />
              ) : (
                <Settings {...props} />
              )}
            </article>
          </main>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
