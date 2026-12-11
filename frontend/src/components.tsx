import React from "react";
import {
  Clapperboard,
  Film,
  Layers3,
  ArrowUpRight,
  Focus,
  AudioLines,
  ScanLine,
} from "lucide-react";
import type { Job } from "./services";
import { date } from "./services";
export function Brand() {
  return (
    <div className="brand">
      <span>
        <Clapperboard size={21} />
      </span>
      Cutroom<b>®</b>
    </div>
  );
}
export function Pill({ children }: { children: React.ReactNode }) {
  return <span className="pill">{children}</span>;
}
export function Empty({ title, body }: { title: string; body: string }) {
  return (
    <div className="empty">
      <span>
        <Layers3 size={21} />
      </span>
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  );
}
export function Section({
  label,
  children,
  aside,
}: {
  label: string;
  children: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h3>{label}</h3>
        {aside}
      </div>
      {children}
    </section>
  );
}
export function Pipeline({
  jobs,
  zone,
  select,
}: {
  jobs: Job[];
  zone: string;
  select: (j: Job) => void;
}) {
  return jobs.length ? (
    <div className="rows">
      {jobs.map((j) => (
        <button className="job" key={j.id} onClick={() => select(j)}>
          <span className="job-icon">
            <Film size={18} />
          </span>
          <span>
            <strong>{j.title}</strong>
            <small>
              {date(j.slot, zone)} · Revision {j.revision}
            </small>
          </span>
          <Pill>
            {j.state === "PUBLISHING" && j.can_reschedule
              ? "Scheduled"
              : j.state}
          </Pill>
          <ArrowUpRight size={15} />
        </button>
      ))}
    </div>
  ) : (
    <Empty
      title="No productions in this view"
      body="Scheduled productions appear here as they move through the studio."
    />
  );
}
export function Art() {
  return (
    <div className="art" aria-hidden="true">
      <i className="cross a">+</i>
      <i className="cross b">+</i>
      <div className="film-card back"></div>
      <div className="film-card mid"></div>
      <div className="film-card front">
        <span>CR / STUDIO</span>
        <svg viewBox="0 0 150 130">
          <path fill="#ef815c" d="M0 10h150v100H0z" />
          <circle fill="#ffe3a5" cx="105" cy="48" r="25" />
          <path fill="#617564" d="M0 95l43-50 40 50 30-33 37 31v37H0z" />
          <path fill="#293d30" d="M0 104l35-18 23 10 37-33 55 51v16H0z" />
        </svg>
        <div>
          <ScanLine size={15} />
          <AudioLines size={24} />
          <Focus size={15} />
        </div>
      </div>
      <div className="art-label">
        FIG 01 <b>／</b> FRAME STUDY
      </div>
    </div>
  );
}
