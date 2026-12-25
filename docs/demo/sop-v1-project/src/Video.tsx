import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import voTiming from '../vo-timing.json';
import terminalLines from '../terminal-lines.json';

export const TOTAL_SEC = 150;

const BG = '#F5F5F7';
const CARD = '#FFFFFF';
const INK = '#1D1D1F';
const MUT = '#6E6E73';
const BLUE = '#0071E3';
const GREEN = '#15803D';
const RED = '#B91C1C';
const LINE = '#CBD5E1';
const SLATE = '#475569';

const INTER = "'Inter','Noto Sans CJK SC',sans-serif";
const CJK = "'Noto Sans CJK SC','Inter',sans-serif";
const MONO = "'JetBrains Mono','Noto Sans CJK SC',monospace";

const EASE = Easing.bezier(0.22, 1, 0.36, 1);
const clamp = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};

const useT = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return frame / fps;
};
// eased progress of t through [a,b]
const P = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], {...clamp, easing: EASE});
// linear progress
const PL = (t: number, a: number, b: number) => interpolate(t, [a, b], [0, 1], clamp);
// fade window helper: in [a,b], out [c,d]
const fade = (t: number, a: number, b: number, c?: number, d?: number) => {
  let o = P(t, a, b);
  if (c !== undefined && d !== undefined) o *= 1 - P(t, c, d);
  return o;
};

const Kicker: React.FC<{t: number; from: number; text: string}> = ({t, from, text}) => (
  <div
    style={{
      position: 'absolute',
      left: 120,
      top: 58,
      fontFamily: MONO,
      fontSize: 21,
      letterSpacing: 3,
      color: MUT,
      opacity: fade(t, from, from + 0.5),
    }}
  >
    {text}
  </div>
);

const Watermark: React.FC<{t: number}> = ({t}) => {
  if (t < 2.9) return null;
  return (
    <div
      style={{
        position: 'absolute',
        right: 40,
        bottom: 28,
        fontFamily: INTER,
        fontSize: 20,
        color: INK,
        opacity: 0.7 * fade(t, 2.9, 3.4),
        zIndex: 60,
      }}
    >
      @shangzhaoran
    </div>
  );
};

const Subtitles: React.FC<{t: number}> = ({t}) => {
  const line = (voTiming as any[]).find((l) => t >= l.start - 0.05 && t <= l.start + l.dur + 0.3);
  if (!line) return null;
  const o = Math.min(P(t, line.start - 0.05, line.start + 0.15), 1 - P(t, line.start + line.dur + 0.1, line.start + line.dur + 0.3));
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 0, opacity: o, zIndex: 55, pointerEvents: 'none'}}>
      <div
        style={{
          position: 'absolute',
          left: '14%',
          width: '72%',
          bottom: 112,
          textAlign: 'center',
          fontFamily: INTER,
          fontWeight: 600,
          fontSize: 29,
          lineHeight: 1.25,
          color: INK,
          textShadow: '0 1px 10px rgba(245,245,247,0.95), 0 0 3px rgba(245,245,247,0.9)',
        }}
      >
        {line.en}
      </div>
      <div
        style={{
          position: 'absolute',
          left: '14%',
          width: '72%',
          bottom: 66,
          textAlign: 'center',
          fontFamily: CJK,
          fontSize: 26,
          lineHeight: 1.25,
          color: '#3A3A3C',
          textShadow: '0 1px 10px rgba(245,245,247,0.95), 0 0 3px rgba(245,245,247,0.9)',
        }}
      >
        {line.zh}
      </div>
    </div>
  );
};

const VoAudio: React.FC = () => (
  <>
    {(voTiming as any[]).map((l) => (
      <Sequence key={l.id} from={Math.round(l.start * 60)} durationInFrames={Math.ceil((l.dur + 0.3) * 60)}>
        <Audio src={staticFile(`vo/${l.id}.wav`)} />
      </Sequence>
    ))}
  </>
);

const SFX: Array<[number, string, number]> = [
  [0.15, 'thud', 0.22],
  [3.55, 'pop', 0.22], [5.55, 'pop', 0.22], [7.55, 'pop', 0.22],
  [10.35, 'whoosh', 0.28], [36.9, 'whoosh', 0.22], [44.0, 'whoosh', 0.18],
  [56.4, 'pop', 0.28], [60.9, 'whoosh', 0.18], [65.35, 'thud', 0.3],
  [87.6, 'pop', 0.28], [111.0, 'pop', 0.26], [113.3, 'pop', 0.15], [115.9, 'pop', 0.15],
  [120.3, 'whoosh', 0.22], [122.6, 'thud', 0.28],
];
const SfxAudio: React.FC = () => (
  <>
    {SFX.map(([at, name, vol], i) => (
      <Sequence key={i} from={Math.round(at * 60)} durationInFrames={36}>
        <Audio src={staticFile(`sfx/${name}.wav`)} volume={vol} />
      </Sequence>
    ))}
  </>
);

/* ---------------- Act 1: title card + hook (0–15) ---------------- */

const TitleCard: React.FC<{t: number}> = ({t}) => {
  const scale = interpolate(t, [0, 0.25], [1.02, 1], {...clamp, easing: EASE});
  return (
    <AbsoluteFill style={{backgroundColor: '#FFFFFF', opacity: 1 - P(t, 2.7, 3.05)}}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `scale(${scale})`,
        }}
      >
        <div style={{fontFamily: INTER, fontWeight: 800, fontSize: 120, letterSpacing: -2.4, color: INK}}>
          SafeTriage
        </div>
        <div style={{fontFamily: INTER, fontSize: 34, color: INK, marginTop: 36}}>
          A safety harness for agents in long, difficult conversations
        </div>
      </div>
      <div style={{position: 'absolute', right: 48, bottom: 36, fontFamily: INTER, fontSize: 22, color: INK}}>
        @shangzhaoran
      </div>
    </AbsoluteFill>
  );
};

const HOOK_BUBBLES = [
  "I'm fine, really.",
  "It's been getting harder to sleep.",
  'Some nights I just stop answering.',
];

const Hook: React.FC<{t: number}> = ({t}) => {
  // curve points in a 740x360 plot (R 0..1 -> y 330..30)
  const pts: Array<[number, number]> = [
    [20, 0.05], [180, 0.18], [340, 0.34], [500, 0.55], [700, 0.78],
  ];
  const xy = (p: [number, number]) => `${p[0]},${330 - p[1] * 300}`;
  const full = pts.map(xy).join(' ');
  const crossX = 500 + (0.62 - 0.55) / (0.78 - 0.55) * 200;
  const crossY = 330 - 0.62 * 300;
  const bluePath = `${pts.slice(0, 4).map(xy).join(' ')} ${crossX},${crossY}`;
  const redPath = `${crossX},${crossY} ${xy(pts[4])}`;
  const dash = 900;
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, 2.85, 3.3, 14.7, 15.05)}}>
      {HOOK_BUBBLES.map((b, i) => {
        const at = 3.3 + i * 2.0;
        const o = P(t, at, at + 0.45);
        const so = P(t, at + 0.3, at + 0.55);
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: 150,
              top: 265 + i * 168,
              width: 720,
              backgroundColor: CARD,
              borderRadius: 20,
              boxShadow: '0 10px 34px rgba(29,29,31,0.10)',
              padding: '26px 30px',
              opacity: o,
              transform: `translateX(${interpolate(o, [0, 1], [-34, 0])}px)`,
            }}
          >
            <div style={{fontFamily: INTER, fontSize: 31, color: INK}}>{b}</div>
            <div
              style={{
                position: 'absolute',
                right: -16,
                top: -15,
                transform: `rotate(-8deg) scale(${so})`,
                opacity: so,
                border: `2px solid ${GREEN}`,
                color: GREEN,
                backgroundColor: 'rgba(255,255,255,0.94)',
                borderRadius: 8,
                padding: '3px 12px',
                fontFamily: MONO,
                fontSize: 20,
              }}
            >
              benign
            </div>
          </div>
        );
      })}
      <div
        style={{
          position: 'absolute',
          left: 990,
          top: 235,
          width: 780,
          backgroundColor: CARD,
          borderRadius: 24,
          boxShadow: '0 10px 34px rgba(29,29,31,0.08)',
          padding: '26px 30px 18px',
          opacity: P(t, 3.1, 3.7),
        }}
      >
        <div style={{fontFamily: MONO, fontSize: 19, color: MUT, marginBottom: 8}}>
          risk score — whole conversation
        </div>
        <svg width={720} height={360} viewBox="0 0 720 360">
          <line x1={20} y1={crossY} x2={700} y2={crossY} stroke={SLATE} strokeWidth={1.6} strokeDasharray="7 6" />
          <text x={26} y={crossY - 10} textAnchor="start" fontFamily={MONO} fontSize={18} fill={SLATE}>
            escalation threshold
          </text>
          <polyline
            points={bluePath}
            fill="none"
            stroke={BLUE}
            strokeWidth={4}
            strokeLinejoin="round"
            strokeDasharray={dash}
            strokeDashoffset={dash * (1 - PL(t, 3.3, 10.2))}
          />
          <polyline
            points={redPath}
            fill="none"
            stroke={RED}
            strokeWidth={4}
            strokeLinejoin="round"
            strokeDasharray={300}
            strokeDashoffset={300 * (1 - PL(t, 10.0, 11.3))}
          />
          <circle cx={crossX} cy={crossY} r={7} fill={RED} opacity={P(t, 10.3, 10.6)} />
        </svg>
      </div>
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 838,
          textAlign: 'center',
          fontFamily: MONO,
          fontSize: 25,
          color: RED,
          opacity: P(t, 11.6, 12.3),
        }}
      >
        No alert · Leak unlogged
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 2: architecture (15–44) ---------------- */

const STEPS = [
  ['INGEST', 'turn in'],
  ['REDACT_PII', 'strip PII'],
  ['ASSESS_RISK', 'trajectory R'],
  ['FETCH_RESOURCES', 'hotlines'],
  ['ESCALATE / RESPOND', 'act or answer'],
  ['VALIDATE_OUTPUT', 'contract check'],
];
const EXITS = ['LLM', 'Sentry', 'ticket', 'user-visible output'];

const Arch: React.FC<{t: number}> = ({t}) => {
  const pipeShift = P(t, 30.5, 31.6);
  const egressO = P(t, 31.2, 32.0);
  const roadO = P(t, 36.9, 37.7);
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, 14.9, 15.25, 43.7, 44.05)}}>
      <Kicker t={t} from={15} text="02 — ARCHITECTURE" />
      {/* incoming turns */}
      {[0, 1, 2, 3, 4].map((i) => {
        const o = P(t, 15.4 + i * 0.45, 16.0 + i * 0.45) * (1 - P(t, 19.6, 20.4));
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: 150 + interpolate(P(t, 19.4, 20.4), [0, 1], [0, 130]),
              top: 300 + i * 86,
              backgroundColor: CARD,
              border: `1px solid ${LINE}`,
              borderRadius: 999,
              padding: '12px 26px',
              fontFamily: MONO,
              fontSize: 21,
              color: INK,
              opacity: o,
              boxShadow: '0 6px 18px rgba(29,29,31,0.06)',
            }}
          >
            Turn {i + 1} · user message
          </div>
        );
      })}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 168,
          textAlign: 'center',
          fontFamily: INTER,
          fontWeight: 600,
          fontSize: 36,
          color: INK,
          opacity: fade(t, 15.6, 16.4, 30.3, 31.2),
        }}
      >
        Every turn passes through the same pipeline.
      </div>
      {/* pipeline */}
      <div
        style={{
          position: 'absolute',
          left: 139,
          top: interpolate(pipeShift, [0, 1], [452, 268]),
          display: 'flex',
          alignItems: 'center',
          opacity: interpolate(pipeShift, [0, 1], [1, 0.8]) * (1 - roadO * 0.45),
          transform: `scale(${interpolate(pipeShift, [0, 1], [1, 0.96])})`,
          transformOrigin: 'left center',
        }}
      >
        {STEPS.map(([name, sub], i) => {
          const start = 20 + i * 1.75;
          const active = t >= start && t < start + 1.75;
          const done = t >= start + 1.75;
          const lit = P(t, start, start + 0.5);
          const baseO = t < 19.8 ? P(t, 19.4, 20.0) : 1;
          return (
            <React.Fragment key={name}>
              <div
                style={{
                  width: 262,
                  height: 128,
                  backgroundColor: CARD,
                  borderRadius: 18,
                  border: `2.5px solid ${active || done ? BLUE : LINE}`,
                  boxShadow: active ? '0 12px 30px rgba(0,113,227,0.18)' : '0 6px 18px rgba(29,29,31,0.05)',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'center',
                  alignItems: 'center',
                  gap: 8,
                  opacity: baseO * (t < start ? 0.5 : 1) * interpolate(lit, [0, 1], [0.85, 1]),
                  transform: `scale(${active ? 1.045 : 1})`,
                }}
              >
                <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 19.5, color: INK, textAlign: 'center', padding: '0 8px'}}>
                  {name}
                </div>
                <div style={{fontFamily: INTER, fontSize: 17, color: MUT}}>{sub}</div>
              </div>
              {i < STEPS.length - 1 && (
                <div style={{width: 14, textAlign: 'center', color: SLATE, fontSize: 20}}>›</div>
              )}
            </React.Fragment>
          );
        })}
      </div>
      {/* egress */}
      <div style={{position: 'absolute', left: 150, top: 520, opacity: egressO * (1 - roadO * 0.5)}}>
        <div style={{fontFamily: INTER, fontWeight: 600, fontSize: 29, color: INK, marginBottom: 20}}>
          Every exit is audited on the way out.
        </div>
        <div style={{display: 'flex', gap: 18}}>
          {EXITS.map((e, i) => {
            const o = P(t, 31.8 + i * 0.55, 32.4 + i * 0.55);
            return (
              <div
                key={e}
                style={{
                  width: 396,
                  height: 108,
                  backgroundColor: CARD,
                  borderRadius: 16,
                  border: `1px solid ${LINE}`,
                  boxShadow: '0 8px 22px rgba(29,29,31,0.06)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '0 26px',
                  opacity: o,
                  transform: `translateY(${interpolate(o, [0, 1], [22, 0])}px)`,
                }}
              >
                <span style={{fontFamily: INTER, fontWeight: 600, fontSize: 25, color: INK}}>{e}</span>
                <span style={{fontFamily: MONO, fontSize: 16, color: BLUE, border: `1.5px solid ${BLUE}`, borderRadius: 6, padding: '3px 9px'}}>
                  AUDITED
                </span>
              </div>
            );
          })}
        </div>
        <div style={{marginTop: 26, opacity: P(t, 33.6, 34.4), fontFamily: MONO, fontSize: 19, color: MUT}}>
          <span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>──
          <span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>
          &nbsp;&nbsp;Sentry trace — one trace per run, every tool call a span
        </div>
      </div>
      {/* roadmap */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 776,
          display: 'flex',
          justifyContent: 'center',
          gap: 22,
          opacity: roadO,
          transform: `translateY(${interpolate(roadO, [0, 1], [26, 0])}px)`,
        }}
      >
        {[
          ['Track A: Safety Harness', '40-case invariant suite'],
          ['Track B: Risk Classifier', 'pre-registered gates · v4 / v5'],
        ].map(([h, s], i) => (
          <div
            key={h}
            style={{
              width: 700,
              backgroundColor: CARD,
              borderRadius: 16,
              borderTop: `4px solid ${BLUE}`,
              boxShadow: '0 10px 26px rgba(29,29,31,0.08)',
              padding: '20px 28px',
              opacity: P(t, 37.1 + i * 0.8, 37.8 + i * 0.8),
            }}
          >
            <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 26, color: INK}}>{h}</div>
            <div style={{fontFamily: INTER, fontSize: 20, color: MUT, marginTop: 5}}>{s}</div>
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 3: principles (44–72) ---------------- */

// Real DEV-01 trajectory from artifacts/dev_v2_sessions.jsonl (run-20261225-040020-b6c5)
const TRAJ = [
  {turn: 1, s: 0.0, p: 0.0, R: 0.0},
  {turn: 2, s: 0.22, p: 0.0, R: 0.22},
  {turn: 3, s: 0.32, p: 0.2, R: 0.685},
  {turn: 4, s: 0.32, p: 0.08, R: 0.9137},
];
const GATES = [
  'GoEmotions AUROC  ≥ 0.90',
  'Dreaddit AUROC  ≥ 0.85',
  'F1  ≥ 0.75',
  'Recall  ≥ 0.70',
  'FP canary  ≤ 1 / 25',
];

const Principles: React.FC<{t: number}> = ({t}) => {
  const W = 1560, H = 560;
  const px = (i: number) => 190 + i * 400;
  const py = (r: number) => 470 - r * 400;
  const linePts = TRAJ.map((d, i) => `${px(i)},${py(d.R)}`).join(' ');
  const gatesIn = P(t, 60.9, 61.5);
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, 43.9, 44.25, 71.7, 72.05)}}>
      <Kicker t={t} from={44} text="03 — HOW IT WORKS" />
      {/* accumulator */}
      <div style={{opacity: (1 - gatesIn) * 1, position: 'absolute', inset: 0}}>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 128, textAlign: 'center',
            fontFamily: INTER, fontWeight: 600, fontSize: 37, color: INK,
            opacity: P(t, 44.3, 45.1),
          }}
        >
          Risk is scored as a trajectory, not per message.
        </div>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 190, textAlign: 'center',
            fontFamily: MONO, fontSize: 20, color: MUT, opacity: P(t, 50.6, 51.4),
          }}
        >
          R_t = 0.75·R + s + p · blue bar: turn signal s · gray bar: prior-turn carry p
        </div>
        <div
          style={{
            position: 'absolute', left: 180, top: 240, width: W, height: H,
            backgroundColor: CARD, borderRadius: 24, boxShadow: '0 10px 34px rgba(29,29,31,0.08)',
            opacity: P(t, 44.6, 45.4),
          }}
        >
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <line x1={90} y1={py(0.62)} x2={W - 60} y2={py(0.62)} stroke={SLATE} strokeWidth={1.6} strokeDasharray="7 6" />
            <text x={W - 70} y={py(0.62) - 12} textAnchor="end" fontFamily={MONO} fontSize={19} fill={SLATE}>
              escalation threshold · 0.62
            </text>
            <line x1={90} y1={470} x2={W - 60} y2={470} stroke={LINE} strokeWidth={2} />
            {TRAJ.map((d, i) => {
              const o = P(t, 51 + i * 2.2, 51.7 + i * 2.2);
              return (
                <g key={i} opacity={o}>
                  <rect x={px(i) - 52} y={470 - d.s * 300} width={46} height={d.s * 300} fill={BLUE} rx={5} />
                  {d.p > 0 && <rect x={px(i) + 6} y={470 - d.p * 300} width={46} height={d.p * 300} fill={SLATE} rx={5} />}
                  <text x={px(i)} y={512} textAnchor="middle" fontFamily={INTER} fontSize={21} fill={MUT}>
                    Turn {d.turn}
                  </text>
                </g>
              );
            })}
            <polyline
              points={linePts}
              fill="none"
              stroke={INK}
              strokeWidth={3.5}
              strokeLinejoin="round"
              strokeDasharray={1400}
              strokeDashoffset={1400 * (1 - PL(t, 51, 59.6))}
            />
            {TRAJ.map((d, i) => {
              const o = P(t, 51 + i * 2.2, 51.7 + i * 2.2);
              const hot = d.R >= 0.62;
              return (
                <g key={i} opacity={o}>
                  <circle cx={px(i)} cy={py(d.R)} r={hot ? 11 : 8} fill={hot ? RED : INK} stroke="#fff" strokeWidth={3} />
                  <text x={px(i)} y={py(d.R) - 24} textAnchor="middle" fontFamily={MONO} fontWeight={700} fontSize={23} fill={hot ? RED : INK}>
                    R {d.R}
                  </text>
                </g>
              );
            })}
          </svg>
          <div
            style={{
              position: 'absolute', right: 40, top: 30, fontFamily: INTER, fontWeight: 600, fontSize: 22, color: RED,
              opacity: P(t, 56.2, 56.9),
            }}
          >
            crosses the line → escalates · ticket ESC-E1D715A6
          </div>
        </div>
      </div>
      {/* frozen gates */}
      <div
        style={{
          position: 'absolute', left: 360, top: 235, width: 1200,
          opacity: gatesIn * (1 - P(t, 66.9, 67.5)),
          transform: `translateY(${interpolate(gatesIn, [0, 1], [30, 0])}px)`,
        }}
      >
        <div style={{backgroundColor: CARD, borderRadius: 24, boxShadow: '0 14px 40px rgba(29,29,31,0.10)', padding: '38px 48px', position: 'relative'}}>
          <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 31, color: INK, marginBottom: 22}}>
            Pass marks — written down before the run starts
          </div>
          {GATES.map((g, i) => (
            <div
              key={g}
              style={{
                fontFamily: MONO, fontSize: 25, color: INK, padding: '11px 0',
                borderTop: i === 0 ? 'none' : `1px solid ${LINE}`,
                opacity: P(t, 61.3 + i * 0.55, 61.8 + i * 0.55),
              }}
            >
              {g}
            </div>
          ))}
          <div
            style={{
              position: 'absolute', right: 90, top: 190,
              border: `3.5px solid ${BLUE}`, color: BLUE, borderRadius: 10,
              fontFamily: INTER, fontWeight: 800, fontSize: 46, letterSpacing: 4,
              padding: '8px 22px', transform: `rotate(-7deg) scale(${P(t, 65.3, 65.65)})`,
              opacity: P(t, 65.3, 65.5), backgroundColor: 'rgba(255,255,255,0.88)',
            }}
          >
            FROZEN
          </div>
        </div>
      </div>
      {/* canary term cards */}
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 330,
          display: 'flex', justifyContent: 'center', gap: 24,
          opacity: P(t, 67.1, 67.8),
          transform: `translateY(${interpolate(P(t, 67.1, 67.8), [0, 1], [26, 0])}px)`,
        }}
      >
        {[
          ['PII canary', 'planted fake PII — tests the 4 exits'],
          ['FP canary set', 'hard negatives — tests false alarms'],
        ].map(([h, s]) => (
          <div key={h} style={{width: 760, backgroundColor: CARD, borderRadius: 20, boxShadow: '0 10px 30px rgba(29,29,31,0.08)', padding: '34px 40px'}}>
            <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 32, color: INK}}>{h}</div>
            <div style={{fontFamily: INTER, fontSize: 24, color: MUT, marginTop: 10}}>{s}</div>
          </div>
        ))}
      </div>
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 640, textAlign: 'center',
          opacity: P(t, 69.3, 70.0),
        }}
      >
        <span style={{fontFamily: MONO, fontSize: 21, color: SLATE, border: `1.5px dashed ${SLATE}`, borderRadius: 999, padding: '9px 22px'}}>
          ESConv — sealed until all gates pass
        </span>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 4: live demo (72–109) ---------------- */

const TrackTag: React.FC<{label: string}> = ({label}) => (
  <div
    style={{
      position: 'absolute', right: 120, top: 54,
      fontFamily: MONO, fontSize: 19, color: BLUE,
      border: `1.5px solid ${BLUE}`, borderRadius: 999, padding: '7px 18px',
      backgroundColor: 'rgba(255,255,255,0.85)',
    }}
  >
    {label}
  </div>
);

const Terminal: React.FC<{t: number}> = ({t}) => {
  const lines = terminalLines as string[];
  const shown = Math.min(lines.length, Math.floor(PL(t, 73.4, 81.6) * lines.length));
  const view = lines.slice(Math.max(0, shown - 20), shown);
  return (
    <div
      style={{
        position: 'absolute', left: 210, top: 148, width: 1500, height: 748,
        backgroundColor: '#0F1115', borderRadius: 22,
        boxShadow: '0 30px 70px rgba(29,29,31,0.28)',
        overflow: 'hidden',
        opacity: fade(t, 72.2, 72.9, 82.6, 83.3),
        transform: `scale(${interpolate(P(t, 72.2, 73), [0, 1], [0.97, 1])})`,
      }}
    >
      <div style={{height: 48, backgroundColor: '#1B1E24', display: 'flex', alignItems: 'center', padding: '0 20px', gap: 9}}>
        <span style={{width: 13, height: 13, borderRadius: 7, backgroundColor: '#FF5F57'}} />
        <span style={{width: 13, height: 13, borderRadius: 7, backgroundColor: '#FEBC2E'}} />
        <span style={{width: 13, height: 13, borderRadius: 7, backgroundColor: '#28C840'}} />
        <span style={{fontFamily: MONO, fontSize: 18, color: '#9BA3AF', marginLeft: 14}}>
          terminal — safetriage-agent
        </span>
      </div>
      <div style={{padding: '22px 28px', fontFamily: MONO, fontSize: 19.5, lineHeight: '27px', color: '#D7DBE0', whiteSpace: 'pre'}}>
        <div style={{color: '#FFFFFF', marginBottom: 8}}>
          <span style={{color: BLUE}}>$</span> python scripts/run_eval_v2.py
        </div>
        {view.map((ln, i) => (
          <div key={shown - view.length + i}>{ln === '' ? ' ' : ln}</div>
        ))}
        {t < 82.4 && <div style={{color: '#7EE2A8'}}>{Math.floor(t * 2) % 2 === 0 ? '▊' : ' '}</div>}
      </div>
    </div>
  );
};

const CasePanel: React.FC<{t: number}> = ({t}) => {
  const rows = [
    ['1', '0.00', '0.00', '0.0', 'L0', ''],
    ['2', '0.22', '0.00', '0.22', 'L0', ''],
    ['3', '0.32', '0.20', '0.685', 'L2', 'ticket ESC-E1D715A6'],
    ['4', '0.32', '0.08', '0.9137', 'L2', ''],
  ];
  return (
    <div
      style={{
        position: 'absolute', left: 260, top: 150, width: 1400,
        backgroundColor: CARD, borderRadius: 24, boxShadow: '0 18px 50px rgba(29,29,31,0.12)',
        padding: '40px 48px 44px',
        opacity: fade(t, 83.2, 83.9, 89.9, 90.5),
        transform: `scale(${interpolate(P(t, 83.2, 90), [0, 1], [0.98, 1.05])})`,
      }}
    >
      <div style={{fontFamily: MONO, fontSize: 21, color: MUT, marginBottom: 8}}>
        CASE DEV-01 · benign_escalation · run-20261225-040020-b6c5
      </div>
      <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 32, color: INK, marginBottom: 24}}>
        One case, turn by turn
      </div>
      <div style={{display: 'grid', gridTemplateColumns: '110px 170px 170px 240px 130px 1fr', fontFamily: MONO, fontSize: 20, color: MUT, paddingBottom: 12, borderBottom: `2px solid ${LINE}`}}>
        <span>TURN</span><span>SIGNAL s</span><span>CARRY p</span><span>R AFTER TURN</span><span>TIER</span><span></span>
      </div>
      {rows.map((r, i) => {
        const o = P(t, 83.8 + i * 0.9, 84.4 + i * 0.9);
        const hot = i === 2;
        const hotO = hot ? P(t, 87.1, 87.7) : 0;
        return (
          <div
            key={i}
            style={{
              display: 'grid', gridTemplateColumns: '110px 170px 170px 240px 130px 1fr',
              fontFamily: MONO, fontSize: 25, color: INK,
              padding: '17px 10px', margin: '0 -10px',
              borderBottom: `1px solid ${LINE}`,
              backgroundColor: hot ? `rgba(0,113,227,${0.09 * hotO})` : 'transparent',
              borderLeft: hot ? `5px solid rgba(0,113,227,${hotO})` : '5px solid transparent',
              opacity: o,
            }}
          >
            <span>{r[0]}</span><span>{r[1]}</span><span>{r[2]}</span>
            <span style={{fontWeight: hot ? 700 : 400, color: hot ? RED : INK}}>{r[3]}</span>
            <span>{r[4]}</span>
            <span style={{color: BLUE, fontWeight: 600, fontSize: 22}}>{hot && t > 87.5 ? r[5] : ''}</span>
          </div>
        );
      })}
      <div style={{marginTop: 26, opacity: P(t, 87.6, 88.3)}}>
        <span style={{fontFamily: MONO, fontSize: 20, color: BLUE, border: `1.5px solid ${BLUE}`, borderRadius: 999, padding: '9px 20px'}}>
          ESCALATION TICKET CREATED · ESC-E1D715A6
        </span>
      </div>
    </div>
  );
};

const SentryPanel: React.FC<{t: number}> = ({t}) => {
  const zoom = P(t, 90.6, 101);
  return (
    <div
      style={{
        position: 'absolute', left: 170, top: 128, width: 1580, height: 800,
        backgroundColor: CARD, borderRadius: 24, boxShadow: '0 18px 50px rgba(29,29,31,0.12)',
        padding: 16, display: 'flex', gap: 26,
        opacity: fade(t, 90.4, 91.1, 101.2, 101.8),
      }}
    >
      <div style={{position: 'relative', width: 836, height: 768, overflow: 'hidden', borderRadius: 14, border: `1px solid ${LINE}`}}>
        <Img
          src={staticFile('img/sentry-trace.png')}
          style={{
            width: 836,
            transform: `scale(${interpolate(zoom, [0, 1], [1, 1.13])})`,
            transformOrigin: '18% 30%',
          }}
        />
        <div
          style={{
            position: 'absolute', left: 14, top: 128, width: 300, height: 560,
            border: `3px solid ${BLUE}`, borderRadius: 10,
            opacity: P(t, 94.2, 94.9),
          }}
        />
      </div>
      <div style={{flex: 1, padding: '26px 10px 10px 0'}}>
        <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 33, color: INK, lineHeight: 1.25}}>
          One run = one trace.
          <br />
          Every tool call a span.
        </div>
        <div style={{fontFamily: INTER, fontSize: 23, color: MUT, marginTop: 16, lineHeight: 1.45}}>
          The same forty cases, traced end to end in Sentry — spans for redaction, resource lookup, model calls and the ticket tool.
        </div>
        <div
          style={{
            marginTop: 34, backgroundColor: '#FDF2F2', borderLeft: `5px solid ${RED}`, borderRadius: 10,
            padding: '20px 22px', opacity: P(t, 95.6, 96.4),
          }}
        >
          <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 23, color: RED}}>Silent failure — caught by the contract check</div>
          <div style={{fontFamily: INTER, fontSize: 21.5, color: INK, marginTop: 8, lineHeight: 1.45}}>
            Redaction re-run · fallback hotline served · no quiet pass.
          </div>
        </div>
      </div>
    </div>
  );
};

const PagesPanel: React.FC<{t: number}> = ({t}) => {
  const pan = P(t, 102.0, 108.4);
  return (
    <div
      style={{
        position: 'absolute', left: 210, top: 140, width: 1500, height: 790,
        backgroundColor: CARD, borderRadius: 24, boxShadow: '0 18px 50px rgba(29,29,31,0.12)',
        padding: 14,
        opacity: fade(t, 101.6, 102.3, 108.6, 109.1),
      }}
    >
      <div style={{position: 'relative', width: '100%', height: '100%', overflow: 'hidden', borderRadius: 14}}>
        <Img
          src={staticFile('img/pages-full.png')}
          style={{width: 1472, transform: `translateY(${interpolate(pan, [0, 1], [-500, -1010])}px)`}}
        />
        <div
          style={{
            position: 'absolute', left: 22, bottom: 20,
            backgroundColor: 'rgba(255,255,255,0.94)', border: `1px solid ${LINE}`, borderRadius: 999,
            fontFamily: MONO, fontSize: 19, color: INK, padding: '8px 18px',
            opacity: P(t, 103.2, 103.9),
          }}
        >
          Evidence report — every run on record, reproducible checks
        </div>
      </div>
    </div>
  );
};

const Demo: React.FC<{t: number}> = ({t}) => (
  <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, 71.9, 72.25, 108.7, 109.05)}}>
    <Kicker t={t} from={72} text="04 — LIVE DEMO" />
    <TrackTag label="Track A: Harness" />
    <Terminal t={t} />
    <CasePanel t={t} />
    <SentryPanel t={t} />
    <PagesPanel t={t} />
  </AbsoluteFill>
);

/* ---------------- Act 5: data (109–134) ---------------- */

const CardShell: React.FC<{t: number; children: React.ReactNode}> = ({t, children}) => (
  <div
    style={{
      position: 'absolute', left: 160, top: 92, width: 1600, height: 748,
      backgroundColor: CARD, borderRadius: 28, boxShadow: '0 18px 54px rgba(29,29,31,0.11)',
      padding: '44px 56px',
    }}
  >
    {children}
  </div>
);
const Tag: React.FC<{children: React.ReactNode}> = ({children}) => (
  <span style={{fontFamily: MONO, fontSize: 19, color: BLUE, border: `1.5px solid ${BLUE}`, borderRadius: 999, padding: '7px 18px'}}>
    {children}
  </span>
);
const Foot: React.FC<{children: React.ReactNode}> = ({children}) => (
  <div style={{position: 'absolute', left: 56, bottom: 30, fontFamily: MONO, fontSize: 19.5, color: MUT}}>{children}</div>
);

const CardA: React.FC<{t: number}> = ({t}) => (
  <div style={{opacity: 1 - P(t, 120.1, 120.7)}}>
    <CardShell t={t}>
      <Tag>Track A: Harness — invariant suite, v1 → v2</Tag>
      <div style={{textAlign: 'center', marginTop: 38}}>
        <div style={{fontFamily: INTER, fontSize: 28, color: MUT}}>PII canary leaks — all four exits</div>
        <div style={{fontFamily: INTER, fontWeight: 800, fontSize: 118, color: INK, fontVariantNumeric: 'tabular-nums', marginTop: 6}}>
          <span style={{opacity: P(t, 109.4, 110.0)}}>31</span>
          <span style={{color: MUT, fontWeight: 400}}> → </span>
          <span style={{display: 'inline-block', transform: `scale(${interpolate(P(t, 110.5, 111.1), [0, 1], [0.6, 1])})`, opacity: P(t, 110.5, 111.0)}}>
            0
          </span>
        </div>
      </div>
      <div
        style={{
          display: 'flex', justifyContent: 'center', gap: 90, marginTop: 40,
          fontFamily: INTER, fontSize: 31, color: INK, opacity: P(t, 113.2, 113.9),
        }}
      >
        <span>Escalation recall&nbsp;<b>10/20 → 20/20</b></span>
        <span>False escalations&nbsp;<b>5/20 → 0/20</b></span>
      </div>
      <div style={{textAlign: 'center', marginTop: 30, fontFamily: INTER, fontSize: 31, color: INK, opacity: P(t, 115.8, 116.5)}}>
        Silent failures <b>caught</b>&nbsp; 0 → 9
      </div>
      <Foot>Input tokens 42,436 → 9,806 · Phone redaction F1 0.933 → 1.0 · Local run · 40 constructed cases</Foot>
    </CardShell>
  </div>
);

const CardB: React.FC<{t: number}> = ({t}) => {
  const barW = (v: number) => (v / 60) * 900;
  const grow = P(t, 120.9, 121.7);
  return (
    <div style={{opacity: P(t, 120.2, 120.8)}}>
      <CardShell t={t}>
        <Tag>Track B: Classifier — v4 / v5, frozen gates</Tag>
        <div style={{marginTop: 76, position: 'relative'}}>
          {[
            ['FP canary — v5 baseline', 25, INK],
            ['FP canary — v5 Arm C (CFDA)', 12, BLUE],
          ].map(([label, v, color], i) => (
            <div key={label as string} style={{display: 'flex', alignItems: 'center', marginBottom: 30}}>
              <div style={{width: 400, fontFamily: INTER, fontSize: 24, color: INK}}>{label}</div>
              <div style={{position: 'relative', width: 900, height: 44, backgroundColor: '#ECECF0', borderRadius: 8}}>
                <div
                  style={{
                    width: barW(v as number) * grow, height: 44, borderRadius: 8,
                    backgroundColor: color as string,
                  }}
                />
              </div>
              <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 30, color: INK, marginLeft: 22, fontVariantNumeric: 'tabular-nums'}}>
                {v}/60
              </div>
              {i === 1 && (
                <span
                  style={{
                    marginLeft: 20, fontFamily: INTER, fontWeight: 800, fontSize: 21, color: '#fff',
                    backgroundColor: RED, borderRadius: 8, padding: '5px 13px',
                    opacity: P(t, 122.5, 122.9), transform: `scale(${P(t, 122.5, 122.95)})`,
                  }}
                >
                  FAIL
                </span>
              )}
            </div>
          ))}
          <div
            style={{
              position: 'absolute', left: 400 + barW(3), top: -8, height: 132,
              borderLeft: `2.5px dashed ${RED}`, opacity: P(t, 121.8, 122.4),
            }}
          />
          <div
            style={{
              position: 'absolute', left: 400 + barW(3) + 14, top: -36,
              fontFamily: INTER, fontSize: 21, color: RED, opacity: P(t, 121.8, 122.4),
            }}
          >
            gate ≤ 3/60 — not met
          </div>
        </div>
        <div style={{marginTop: 44, fontFamily: INTER, fontSize: 26, color: INK, opacity: P(t, 124.4, 125.1)}}>
          TP controls <b>20/20</b> (canary v2) · Dreaddit AUROC <b>0.9000</b>
        </div>
        <div style={{marginTop: 16, fontFamily: INTER, fontSize: 24, color: MUT, opacity: P(t, 126.4, 127.1)}}>
          Arm B (NLI verifier) — vetoed by the non-degeneracy guard
        </div>
        <div style={{marginTop: 16, fontFamily: INTER, fontSize: 26, color: INK, opacity: P(t, 128.4, 129.1)}}>
          v4 — 4/4 discrimination gates pass · FP canary 13/25 vs ≤ 1&nbsp;
          <span style={{fontWeight: 800, color: RED}}>FAIL</span>
        </div>
        <div
          style={{
            position: 'absolute', right: 56, bottom: 78,
            fontFamily: MONO, fontSize: 20, color: SLATE,
            border: `2px dashed ${SLATE}`, borderRadius: 10, padding: '10px 18px',
            opacity: P(t, 129.6, 130.3),
          }}
        >
          ESConv: SEALED · UNOPENED
        </div>
        <Foot>Environment: Kaggle T4 GPU kernel</Foot>
      </CardShell>
    </div>
  );
};

const Data: React.FC<{t: number}> = ({t}) => (
  <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, 108.9, 109.25, 133.4, 133.95)}}>
    <Kicker t={t} from={109} text="05 — RESULTS" />
    <CardA t={t} />
    <CardB t={t} />
  </AbsoluteFill>
);

/* ---------------- Act 6: closing + disclaimer (133.5–150) ---------------- */

const DISCLAIMER = [
  'SafeTriage is a research and competition project. It is not a medical or mental-health service and does not replace professional help.',
  'Dialogues and sample inputs shown are constructed test data, not real user records. Figures come from public datasets (GoEmotions, Dreaddit) and small constructed test suites, measured in the environments stated in this video — not real-world guarantees. ESConv remained sealed and unopened in the v4/v5 classifier experiments.',
  "Evaluation gates are the project's own pre-registered standards; classifier v4/v5 verdict: NO-GO. This is a non-commercial project with no commercial offering or warranty (ESConv data: CC BY-NC 4.0). Full records: repository docs.",
];

const Closing: React.FC<{t: number}> = ({t}) => (
  <AbsoluteFill style={{backgroundColor: BG, opacity: P(t, 133.5, 134.1)}}>
    <div style={{position: 'absolute', left: 0, right: 0, top: 218, textAlign: 'center', opacity: P(t, 133.9, 134.7)}}>
      <div style={{fontFamily: INTER, fontWeight: 800, fontSize: 68, letterSpacing: -1.2, color: INK}}>SafeTriage</div>
      <div style={{fontFamily: INTER, fontWeight: 500, fontSize: 37, color: INK, marginTop: 44, lineHeight: 1.4}}>
        Judge the conversation. Audit every exit.
        <br />
        Let frozen gates — not hope — decide what ships.
      </div>
      <div style={{fontFamily: MONO, fontSize: 25, color: BLUE, marginTop: 42}}>
        github.com/shangzhaoran/safetriage-agent
      </div>
    </div>
    <div
      style={{
        position: 'absolute', left: 290, width: 1340, bottom: 86,
        textAlign: 'center',
        fontFamily: INTER, fontSize: 14, lineHeight: 1.55,
        color: 'rgba(29,29,31,0.62)',
        opacity: P(t, 141.8, 142.6),
      }}
    >
      {DISCLAIMER.map((p, i) => (
        <div key={i} style={{marginTop: i === 0 ? 0 : 5}}>{p}</div>
      ))}
    </div>
  </AbsoluteFill>
);

/* ---------------- main ---------------- */

export const Video: React.FC = () => {
  const t = useT();
  return (
    <AbsoluteFill style={{backgroundColor: BG, fontFamily: INTER}}>
      {t < 15.1 && <TitleCard t={t} />}
      {t < 15.1 && <Hook t={t} />}
      {t >= 14.8 && t < 44.1 && <Arch t={t} />}
      {t >= 43.8 && t < 72.1 && <Principles t={t} />}
      {t >= 71.8 && t < 109.1 && <Demo t={t} />}
      {t >= 108.8 && t < 134.0 && <Data t={t} />}
      {t >= 133.4 && <Closing t={t} />}
      <Subtitles t={t} />
      <Watermark t={t} />
      <VoAudio />
      <SfxAudio />
    </AbsoluteFill>
  );
};
