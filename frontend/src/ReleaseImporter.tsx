import { useEffect, useState } from "react";
import { CalendarDays, ArrowRight } from "lucide-react";
import { Section } from "./components";
import { api, date, type Account } from "./services";

type Item = { slug: string; title: string; ready: boolean };
type Plan = {
  account: string;
  account_id: string;
  timezone: string;
  plan_id: string;
  items: {
    slug: string;
    title: string;
    slot: string;
    job_id: string | null;
    state: string | null;
  }[];
};

export function ReleaseImporter({
  account,
  changed,
}: {
  account?: Account;
  changed: () => void;
}) {
  const [items, library] = useState<Item[]>([]),
    [ids, select] = useState<string[]>([]),
    [only, mode] = useState(true);
  const [plan, preview] = useState<Plan | null>(null),
    [busy, loading] = useState(false),
    [msg, message] = useState("");
  useEffect(() => {
    let active = true;
    api<Item[]>("/release-library")
      .then((r) => {
        if (active) {
          library(r);
          select(r.filter((x) => x.ready).map((x) => x.slug));
        }
      })
      .catch((e) => {
        if (active) message(String(e));
      });
    return () => {
      active = false;
    };
  }, []);
  const invalidate = () => {
    preview(null);
    message("");
  };
  const toggle = (slug: string) => {
    invalidate();
    select(
      items
        .filter(
          (x) =>
            x.ready &&
            (x.slug === slug ? !ids.includes(slug) : ids.includes(x.slug)),
        )
        .map((x) => x.slug),
    );
  };
  const request = async (commit: boolean) => {
    if (!account) return;
    loading(true);
    message("");
    try {
      const base = `/accounts/${account.id}/releases/`;
      if (commit && plan) {
        const res = await api<Plan & { created: number }>(base + "stage", {
          ids,
          queue_only: only,
          plan_id: plan.plan_id,
        });
        preview(res);
        message(
          `${res.created} new release${res.created === 1 ? "" : "s"} staged for @${res.account}.`,
        );
        changed();
      } else {
        preview(await api<Plan>(base + "plan", { ids, queue_only: only }));
      }
    } catch (e) {
      preview(null);
      message(String(e));
    } finally {
      loading(false);
    }
  };
  return (
    <Section label="Verified local Reels" aside={<CalendarDays size={17} />}>
      <div className="release-import">
        <p>
          Choose finished cuts to add to{" "}
          {account ? `@${account.username}’s` : "your account’s"} release
          calendar. Slots already in use are preserved.
        </p>
        <div className="release-choices">
          {items.map((r) => (
            <label key={r.slug}>
              <input
                type="checkbox"
                disabled={!r.ready || busy}
                checked={ids.includes(r.slug)}
                onChange={() => toggle(r.slug)}
              />
              <span>{r.title}</span>
              <small>
                {r.ready ? "Verified export" : "Files missing or changed"}
              </small>
            </label>
          ))}
        </div>
        {account?.status === "confirmed" ? (
          <>
            <label className="release-mode">
              <input
                type="checkbox"
                checked={only}
                disabled={busy}
                onChange={(e) => {
                  invalidate();
                  mode(e.target.checked);
                }}
              />
              Publish queued Reels only; pause new video generation
            </label>
            {plan && (
              <div className="release-slots">
                <small>
                  {plan.timezone} · @{plan.account}
                </small>
                {plan.items.map((r) => (
                  <div key={r.slug}>
                    <span>{r.title}</span>
                    <span>
                      {date(r.slot, plan.timezone)}
                      {r.job_id ? ` · ${r.state}` : ""}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <div className="actions">
              <button
                disabled={!ids.length || busy}
                onClick={() => request(false)}
              >
                Preview slots
              </button>
              {plan && plan.items.some((r) => !r.job_id) && (
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => request(true)}
                >
                  Stage for @{plan.account}
                </button>
              )}
              {plan?.items.some((r) => r.job_id) && (
                <a href="#approvals">
                  Open approval queue <ArrowRight size={13} />
                </a>
              )}
            </div>
          </>
        ) : (
          <p>
            <a href="#accounts">Connect and confirm an Instagram account</a> to
            preview its slots.
          </p>
        )}
        {msg && <p role="status">{msg}</p>}
      </div>
    </Section>
  );
}
