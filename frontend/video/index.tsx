import React from "react";
import {
  AbsoluteFill,
  Composition,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  registerRoot,
  staticFile,
  useCurrentFrame,
} from "remotion";
type Scene = {
  file: string;
  moving: boolean;
  sourceFrames: number;
  frames: number;
  caption: string;
  transition: string;
};
type Props = {
  scenes: Scene[];
  width: number;
  height: number;
  fps: number;
  layout: string;
};
function Shot({ s, layout, w }: { s: Scene; layout: string; w: number }) {
  const f = useCurrentFrame(),
    words = s.caption.split(/\s+/),
    group = layout === "kinetic" ? 3 : 6;
  const index = Math.min(
    Math.floor(words.length / group),
    Math.floor((f / s.frames) * Math.ceil(words.length / group)),
  );
  const style: React.CSSProperties = {
    width: "100%",
    height: "100%",
    objectFit: "cover",
    transform: `scale(${1 + (0.07 * f) / s.frames})`,
    filter: "saturate(1.04)",
  };
  return (
    <AbsoluteFill
      style={{
        opacity:
          s.transition === "fade"
            ? interpolate(f, [0, 5], [0, 1], { extrapolateRight: "clamp" })
            : 1,
      }}
    >
      {s.moving ? (
        <Loop durationInFrames={s.sourceFrames}>
          <OffthreadVideo src={staticFile(s.file)} style={style} muted />
        </Loop>
      ) : (
        <Img src={staticFile(s.file)} style={style} />
      )}
      <div
        style={{
          position: "absolute",
          bottom: "24%",
          left: "9%",
          width: "82%",
          textAlign: layout === "editorial" ? "left" : "center",
          color: "white",
          font: `700 ${w * 0.061}px/${1.16} sans-serif`,
        }}
      >
        <span
          style={{
            background: "#0f141ce8",
            boxDecorationBreak: "clone",
            padding: "0.04em .18em",
            borderRadius: 6,
          }}
        >
          {words.slice(index * group, index * group + group).join(" ")}
        </span>
      </div>
    </AbsoluteFill>
  );
}
function Reel(p: Props) {
  let start = 0;
  return (
    <AbsoluteFill style={{ background: "#10141b" }}>
      {p.scenes.map((s, i) => {
        const from = start;
        start += s.frames;
        return (
          <Sequence key={i} from={from} durationInFrames={s.frames}>
            <Shot s={s} w={p.width} layout={p.layout} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
}
registerRoot(() => (
  <Composition
    id="Reel"
    component={Reel}
    defaultProps={{
      scenes: [] as Scene[],
      width: 1080,
      height: 1920,
      fps: 30,
      layout: "editorial",
    }}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={90}
    calculateMetadata={({ props }) => ({
      width: props.width,
      height: props.height,
      fps: props.fps,
      durationInFrames: props.scenes.reduce((a, s) => a + s.frames, 0),
    })}
  />
));
