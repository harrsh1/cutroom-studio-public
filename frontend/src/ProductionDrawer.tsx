import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Pill } from "./components";
import { Document } from "./records";
import { date, type Detail } from "./services";

export function ProductionDrawer({
  detail,
  zone,
  paused,
  busy,
  error,
  close,
  decide,
}: {
  detail: Detail;
  zone: string;
  paused: boolean;
  busy: boolean;
  error: string;
  close: () => void;
  decide: (action: string, id?: string) => void;
}) {
  const panel = useRef<HTMLElement>(null);
  const saved = new Intl.DateTimeFormat("sv-SE", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  })
    .format(new Date(detail.slot))
    .replace(" ", "T");
  const [draft, setDraft] = useState(saved);
  const dirty = detail.can_reschedule && draft !== saved;
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    panel.current?.focus();
    function key(event: KeyboardEvent) {
      if (event.key === "Escape") close();
      if (event.key === "Tab") {
        const buttons = panel.current?.querySelectorAll<HTMLElement>(
          "button:not(:disabled),summary,input,video[controls]",
        );
        if (!buttons?.length) return;
        const first = buttons[0],
          last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("keydown", key);
      previous?.focus();
    };
  }, [detail.id]);
  return (
    <div className="shade">
      <section
        ref={panel}
        tabIndex={-1}
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Production details"
      >
        <button className="close" onClick={close} aria-label="Close">
          <X />
        </button>
        <div className="eyebrow">PRODUCTION DETAIL</div>
        <h2>{detail.title}</h2>
        <Pill>
          {detail.state === "PUBLISHING" && detail.can_reschedule
            ? "Scheduled"
            : detail.state}
        </Pill>
        <p>
          {date(detail.slot, zone)} · Revision {detail.revision}
        </p>
        {detail.can_reschedule && (
          <form
            className="inline-form"
            onSubmit={(e) => {
              e.preventDefault();
              decide(
                "reschedule",
                String(new FormData(e.currentTarget).get("time")),
              );
            }}
          >
            <label>
              Publish date and time ({zone})
              <input
                name="time"
                type="datetime-local"
                required
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
              />
            </label>
            <button disabled={busy || !dirty}>Save schedule</button>
            {dirty && (
              <small role="status">
                Unsaved time · Save schedule
                {detail.state === "APPROVAL"
                  ? " or save and approve below"
                  : ""}
                .
              </small>
            )}
          </form>
        )}
        {paused && detail.can_reschedule && (
          <p>
            <strong>Automation is paused.</strong> You can save or approve now;
            resume automation before the scheduled time.
          </p>
        )}
        {detail.preview && <video controls src={detail.preview} />}
        <h3>Caption</h3>
        <p>{detail.metadata?.caption || "Not generated"}</p>
        <p>{detail.metadata?.hashtags.join(" ")}</p>
        <details>
          <summary>Creative brief</summary>
          <Document value={detail.brief} />
        </details>
        <details>
          <summary>Editing manifest</summary>
          <Document value={detail.timeline} />
        </details>
        <h3>Quality report</h3>
        {detail.checks?.map((c) => (
          <details key={c.stage}>
            <summary>
              {c.stage}. {c.name} · {c.status}
            </summary>
            <p>{c.evidence}</p>
            {c.correction && <p>{c.correction}</p>}
          </details>
        ))}
        {(error || detail.error) && (
          <p className="alert">{error || detail.error}</p>
        )}
        <div className="actions">
          {detail.state === "APPROVAL" && (
            <>
              <button
                className="primary"
                disabled={busy || (dirty && !draft)}
                onClick={() => decide("approve", dirty ? draft : "")}
              >
                {dirty ? "Save time and approve" : "Approve this cut"}
              </button>
              <button disabled={busy} onClick={() => decide("reject")}>
                Reject
              </button>
            </>
          )}
          {detail.state === "DEAD" && (
            <button onClick={() => decide("retry")} disabled={busy}>
              Retry production
            </button>
          )}
          {detail.state === "PUBLISHING" &&
            detail.can_reschedule &&
            !paused &&
            !dirty && (
              <button disabled={busy} onClick={() => decide("publish-now")}>
                Publish now
              </button>
            )}
        </div>
        {detail.state === "UNCERTAIN" && (
          <form
            className="inline-form"
            onSubmit={(e) => {
              e.preventDefault();
              decide(
                "reconcile",
                String(new FormData(e.currentTarget).get("id")),
              );
            }}
          >
            <label>
              Published Instagram media ID
              <input name="id" inputMode="numeric" pattern="[0-9]+" required />
            </label>
            <button disabled={busy}>Verify existing publication</button>
          </form>
        )}
      </section>
    </div>
  );
}
