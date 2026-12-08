import React, { useEffect, useState, useRef } from "react";
import { api } from "./api";
function Title({ tag, children }) {
  return (
    <div className="top">
      <div className="eyebrow">{tag}</div>
      <h1>{children}</h1>
    </div>
  );
}
const blank = {
  title: "",
  priority: "Medium",
  category: "Study",
  deadline: "",
};
export function Tasks({ s, busy, action }) {
  const [draft, D] = useState(blank),
    [filter, F] = useState("All"),
    [remove, X] = useState(null);
  const field = (k) => ({
    value: draft[k] || "",
    onChange: (e) => D({ ...draft, [k]: e.target.value }),
  });
  const rows = s.tasks.filter(
    (t) => filter === "All" || (filter === "Completed") === !!t.done,
  );
  return (
    <>
      <Title tag="TASK MANAGER">Your tasks</Title>
      <section className="card">
        <h2>{draft.id ? "Edit task" : "Add a task"}</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const { title, priority, deadline, category } = draft;
            action(
              "/tasks" + (draft.id ? "/" + draft.id : ""),
              draft.id ? "PUT" : "POST",
              { title, priority, deadline: deadline || null, category },
              () => D(blank),
            );
          }}
        >
          <label>
            Task name
            <input
              {...field("title")}
              placeholder="What do you want to finish?"
              maxLength="180"
              required
            />
          </label>
          <div className="row">
            <label>
              Priority
              <select {...field("priority")}>
                {["Low", "Medium", "High"].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <label>
              Category
              <input {...field("category")} maxLength="50" required />
            </label>
            <label>
              Deadline
              <input type="date" {...field("deadline")} />
            </label>
            <button className="primary" disabled={busy}>
              {draft.id ? "Save changes" : "Add task"}
            </button>
            {draft.id && (
              <button type="button" onClick={() => D(blank)}>
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>
      <section className="card">
        <div className="tabs">
          {["All", "Pending", "Completed"].map((x) => (
            <button
              className={filter === x ? "selected" : ""}
              key={x}
              onClick={() => F(x)}
            >
              {x}
            </button>
          ))}
        </div>
        {!rows.length && (
          <p>
            No {filter === "All" ? "" : filter.toLowerCase() + " "}tasks yet.
          </p>
        )}
        {rows.map((t) => (
          <div className="task" key={t.id}>
            <input
              aria-label={"Toggle " + t.title}
              type="checkbox"
              checked={!!t.done}
              disabled={busy}
              onChange={() =>
                action("/tasks/" + t.id + "/status", "PUT", { done: !t.done })
              }
            />
            <div className="grow">
              <strong className={t.done ? "strike" : ""}>{t.title}</strong>
              <small>
                {t.plan_order ? "Step " + t.plan_order + " · " : ""}
                {t.category} · {t.priority} priority
                {t.deadline ? " · " + t.deadline : ""}
              </small>
              {t.estimate && (
                <small>
                  {t.estimate} min · {t.schedule}
                </small>
              )}
            </div>
            <button
              onClick={() => {
                D(t);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
            >
              Edit
            </button>
            <button onClick={() => X(t.id)}>Delete</button>
            {remove === t.id && (
              <div className="confirm">
                <span>Delete this task?</span>
                <button
                  disabled={busy}
                  onClick={() =>
                    action("/tasks/" + t.id, "DELETE", undefined, () => {
                      X(null);
                      if (draft.id === t.id) D(blank);
                    })
                  }
                >
                  Confirm
                </button>
                <button onClick={() => X(null)}>Cancel</button>
              </div>
            )}
          </div>
        ))}
      </section>
    </>
  );
}
export function Coach({ s, busy, run, refresh, action }) {
  const [mode, M] = useState("Conversation"),
    [draft, D] = useState(""),
    [plan, P] = useState(null);
  const bottom = useRef(null);
  useEffect(() => {
    if (s.chat.length) bottom.current?.scrollIntoView({ block: "nearest" });
  }, [s.chat.length, mode]);
  const split = mode === "Task breakdown";
  return (
    <>
      <Title tag="AI PRODUCTIVITY COACH">Find your next step</Title>
      <div className="tabs">
        {["Conversation", "Task breakdown"].map((x) => (
          <button
            className={mode === x ? "selected" : ""}
            onClick={() => M(x)}
            key={x}
          >
            {x}
          </button>
        ))}
      </div>
      <section className="card coach">
        {split ? (
          <>
            <h2>Break down a large task</h2>
            <p>
              Describe the outcome, your deadline, and how much time you have.
            </p>
            {plan && (
              <>
                <ol>
                  {plan.map((p, i) => (
                    <li key={i}>
                      <b>{p.title}</b>
                      <small>
                        {p.minutes} min · {p.schedule} · {p.priority} priority
                      </small>
                    </li>
                  ))}
                </ol>
                <button
                  disabled={busy}
                  onClick={() =>
                    action("/tasks/import", "POST", { steps: plan }, () =>
                      P(null),
                    )
                  }
                >
                  Add these steps to Tasks
                </button>
              </>
            )}
          </>
        ) : (
          <div className="messages">
            {!s.chat.length && (
              <>
                <div className="coachIcon">✧</div>
                <h2>What are you putting off?</h2>
                <p>
                  Tell me where you’re stuck. We can choose a small first step
                  together.
                </p>
                <div className="row">
                  {["Help me start studying", "Plan my next hour"].map((x) => (
                    <button key={x} onClick={() => D(x)}>
                      {x}
                    </button>
                  ))}
                </div>
              </>
            )}
            {s.chat.map((m) => (
              <div key={m.id} className={"bubble " + m.role}>
                <small>{m.role === "user" ? "You" : "Your coach"}</small>
                <div>{m.content}</div>
              </div>
            ))}
            <div ref={bottom} />
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!draft.trim()) return;
            run(async () => {
              const res = await api(split ? "/breakdown" : "/chat", "POST", {
                message: draft.trim(),
              });
              if (split) P(res.steps);
              D("");
              await refresh();
            });
          }}
        >
          <label>
            {split ? "Large task" : "Your message"}
            <textarea
              value={draft}
              onChange={(e) => D(e.target.value)}
              maxLength={3000}
              required
              placeholder={
                split
                  ? "Prepare my seminar presentation by Friday…"
                  : "I have an assignment due tomorrow…"
              }
            />
          </label>
          <button className="primary" disabled={busy || !draft.trim()}>
            {busy
              ? "Working…"
              : split
                ? "Create breakdown →"
                : "Send message ↑"}
          </button>
        </form>
        <small>
          Messages and relevant task and goal details are sent to Gemini when
          you submit.
        </small>
      </section>
    </>
  );
}
export function Timer({ s, busy, action, refresh, run }) {
  const t = s.timer;
  const [kind, K] = useState("focus"),
    [duration, D] = useState(25),
    [clock, C] = useState(Date.now);
  const synced = useRef("");
  useEffect(() => {
    const id = setInterval(() => C(Date.now()), 250);
    return () => clearInterval(id);
  }, []);
  const secs = t
    ? t.ends
      ? Math.max(0, Math.ceil(t.ends - clock / 1000))
      : t.remaining
    : duration * 60;
  useEffect(() => {
    if (t?.ends && secs === 0 && !busy && synced.current !== t.ends) {
      synced.current = t.ends;
      run(refresh);
    }
    if (!t) synced.current = "";
  }, [secs, t, busy]);
  const command = (cmd, body = {}) =>
    action("/timer/" + cmd, "POST", { ...body, id: t?.id });
  return (
    <>
      <Title tag="FOCUS MODE">One task at a time</Title>
      <section className="card timer">
        <div className="tabs">
          {["focus", "break"].map((k) => (
            <button
              disabled={!!t}
              key={k}
              className={(t?.kind || kind) === k ? "selected" : ""}
              onClick={() => {
                K(k);
                D(k === "focus" ? 25 : 5);
              }}
            >
              {k === "focus" ? "Focus" : "Break"}
            </button>
          ))}
        </div>
        <div className="timerFace">
          <b>
            {String(Math.floor(secs / 60)).padStart(2, "0")}:
            {String(secs % 60).padStart(2, "0")}
          </b>
          <small>
            {t ? (t.ends ? "IN SESSION" : "PAUSED") : "READY TO START"}
          </small>
        </div>
        <form
          className="center"
          onSubmit={(e) => {
            e.preventDefault();
            command(
              !t ? "start" : t.ends ? "pause" : "resume",
              !t ? { kind, minutes: Number(duration) } : {},
            );
          }}
        >
          {!t && (
            <label>
              Session length (minutes)
              <input
                type="number"
                min="1"
                max="180"
                required
                value={duration}
                onChange={(e) => D(e.target.value)}
              />
            </label>
          )}
          <div className="row">
            <button className="primary" disabled={busy}>
              {!t ? "Start session" : t.ends ? "Pause" : "Resume"}
            </button>
            {t && (
              <button
                type="button"
                disabled={busy}
                onClick={() => command("reset")}
              >
                Reset
              </button>
            )}
          </div>
        </form>
      </section>
      <section className="card">
        <h2>Today’s focus</h2>
        <p>
          {s.stats.week.at(-1).sessions} completed sessions · {s.stats.minutes}{" "}
          minutes
        </p>
      </section>
    </>
  );
}
export function Settings({ s, action, busy }) {
  return (
    <>
      <Title tag="YOUR WORKSPACE">Profile and settings</Title>
      <section className="card">
        <p>Signed in as {s.user.email}</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            action(
              "/profile",
              "PUT",
              Object.fromEntries(new FormData(e.target)),
            );
          }}
        >
          <label>
            Display name
            <input
              name="name"
              defaultValue={s.user.name}
              required
              maxLength="60"
            />
          </label>
          <label>
            Time zone
            <input
              name="timezone"
              defaultValue={s.user.timezone}
              placeholder="Asia/Kolkata"
              required
            />
          </label>
          <label>
            Appearance
            <select name="theme" defaultValue={s.user.theme}>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </label>
          <button disabled={busy} className="primary">
            Save settings
          </button>
        </form>
      </section>
    </>
  );
}
