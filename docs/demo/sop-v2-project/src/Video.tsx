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
import timeline from '../timeline.json';
import terminalLines from '../terminal-lines.json';

export const TOTAL_SEC = Math.ceil((timeline as any).total);
export const TOTAL_FRAMES = Math.round((timeline as any).total * 60);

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
const P = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], {...clamp, easing: EASE});
const PL = (t: number, a: number, b: number) => interpolate(t, [a, b], [0, 1], clamp);
const fade = (t: number, a: number, b: number, c?: number, d?: number) => {
  let o = P(t, a, b);
  if (c !== undefined && d !== undefined) o *= 1 - P(t, c, d);
  return o;
};

const L = (id: string) => (voTiming as any[]).find((l) => l.id === id);
const LS = (id: string) => L(id).start as number;
const LE = (id: string) => (L(id).start + L(id).dur) as number;
const ACT = (timeline as any).acts as Record<string, {start: number; end: number}>;
const DISCLAIMER_START = (timeline as any).disclaimerStart as number;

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
  const enSize = line.en.length <= 95 ? 29 : line.en.length <= 150 ? 25.5 : 23;
  const zhSize = line.zh.length <= 42 ? 26 : 23;
  return (
    <div
      style={{
        position: 'absolute', left: '13%', width: '74%', bottom: 58,
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        opacity: o, zIndex: 55, pointerEvents: 'none',
      }}
    >
      <div
        style={{
          textAlign: 'center',
          fontFamily: INTER,
          fontWeight: 600,
          fontSize: enSize,
          lineHeight: 1.25,
          color: INK,
          textShadow: '0 1px 10px rgba(245,245,247,0.95), 0 0 3px rgba(245,245,247,0.9)',
        }}
      >
        {line.en}
      </div>
      <div
        style={{
          textAlign: 'center',
          fontFamily: CJK,
          fontSize: zhSize,
          lineHeight: 1.25,
          color: '#3A3A3C',
          marginTop: 5,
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
  [LS('b2'), 'pop', 0.2], [LS('b3'), 'pop', 0.2], [LS('b4'), 'pop', 0.2], [LS('b5'), 'pop', 0.2],
  [LS('c2'), 'pop', 0.2], [LS('c3'), 'pop', 0.2], [LS('c4'), 'pop', 0.2], [LS('c5'), 'whoosh', 0.2],
  [84.6, 'pop', 0.18],
  [LS('d3'), 'whoosh', 0.2],
  [LS('d4'), 'pop', 0.2], [LS('d5'), 'pop', 0.2], [LS('d6'), 'pop', 0.2], [122.6, 'thud', 0.24],
  [125.5, 'pop', 0.18], [131.9, 'pop', 0.18], [136.9, 'pop', 0.18],
  [141.2, 'whoosh', 0.2], [148.6, 'thud', 0.24], [158.2, 'pop', 0.18], [161.6, 'thud', 0.24], [LS('e7'), 'pop', 0.18],
  [LS('f1') + 0.15, 'pop', 0.2], [LS('f2') + 0.15, 'thud', 0.22], [LS('f3') + 0.15, 'whoosh', 0.18],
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

/* ---------------- Title card (0–3) ---------------- */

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

/* ---------------- Act 1: background ---------------- */

const BG_BUBBLES: Array<[string, boolean]> = [
  ['Hi, thanks for being here.', false],
  ["It's been a rough week.", true],
  ['I tried what you suggested.', true],
  ['Work is fine. Home is harder.', true],
  ['Okay.', true],
  ["Still can't sleep most nights.", true],
  ["I haven't told anyone else.", true],
  ['Maybe.', true],
  ['Mornings are the hardest part.', true],
  ['Some nights I just stop answering.', true],
  ["I'm still here, though.", true],
  ['See you tomorrow, same time.', true],
];

const Background: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act1.start;
  const E = ACT.act2.start;
  const a2 = LS('a2');
  const chips: Array<{at: number; title: string; sub: string; icon: React.ReactNode}> = [
    {
      at: a2 + 0.4,
      title: 'It calls tools',
      sub: 'lookups · tickets · resources',
      icon: (
        <svg width={44} height={44} viewBox="0 0 44 44">
          <circle cx={17} cy={17} r={8} fill="none" stroke={BLUE} strokeWidth={3.4} />
          <line x1={23} y1={23} x2={36} y2={36} stroke={BLUE} strokeWidth={3.4} strokeLinecap="round" />
          <circle cx={33} cy={12} r={4.5} fill="none" stroke={BLUE} strokeWidth={3} />
        </svg>
      ),
    },
    {
      at: a2 + 3.9,
      title: 'It handles private details',
      sub: 'names · numbers · history',
      icon: (
        <svg width={44} height={44} viewBox="0 0 44 44">
          <rect x={10} y={19} width={24} height={17} rx={4} fill="none" stroke={BLUE} strokeWidth={3.4} />
          <path d="M15 19v-4a7 7 0 0 1 14 0v4" fill="none" stroke={BLUE} strokeWidth={3.4} />
          <circle cx={22} cy={27.5} r={3.2} fill={BLUE} />
        </svg>
      ),
    },
    {
      at: a2 + 7.2,
      title: 'The state drifts',
      sub: 'slowly · not always in the open',
      icon: (
        <svg width={44} height={44} viewBox="0 0 44 44">
          <polyline points="4,32 14,29 24,24 32,17 40,9" fill="none" stroke={BLUE} strokeWidth={3.4} strokeLinejoin="round" strokeLinecap="round" />
          <line x1={4} y1={36} x2={40} y2={36} stroke={LINE} strokeWidth={2.4} />
        </svg>
      ),
    },
  ];
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, S - 0.1, S + 0.35, E - 0.35, E + 0.05)}}>
      <Kicker t={t} from={S} text="01 — THE SETTING" />
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 118, textAlign: 'center',
          fontFamily: INTER, fontWeight: 600, fontSize: 37, color: INK,
          opacity: P(t, S + 0.3, S + 1.1),
        }}
      >
        Support conversations are not one-off chats.
      </div>
      <div
        style={{
          position: 'absolute', left: 150, top: 205, width: 1010, height: 610,
          backgroundColor: CARD, borderRadius: 24, boxShadow: '0 10px 34px rgba(29,29,31,0.08)',
          padding: '26px 34px', opacity: P(t, S + 0.4, S + 1.2), overflow: 'hidden',
        }}
      >
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline'}}>
          <span style={{fontFamily: MONO, fontSize: 19, color: MUT}}>ONE SUPPORT CONVERSATION</span>
          <span style={{fontFamily: MONO, fontSize: 19, color: BLUE}}>
            turn {Math.min(12, Math.max(1, Math.ceil(PL(t, S + 0.8, E - 1.2) * 12)))} / dozens
          </span>
        </div>
        <div style={{marginTop: 20, display: 'flex', flexDirection: 'column', gap: 9}}>
          {BG_BUBBLES.map(([text, user], i) => {
            const at = S + 0.9 + i * ((E - S - 2.6) / BG_BUBBLES.length);
            const o = P(t, at, at + 0.45);
            return (
              <div key={i} style={{display: 'flex', justifyContent: user ? 'flex-start' : 'flex-end', opacity: o}}>
                <div
                  style={{
                    maxWidth: 560,
                    backgroundColor: user ? '#EFF6FF' : '#F1F1F4',
                    borderRadius: 13,
                    padding: '8px 16px',
                    fontFamily: INTER, fontSize: 20.5, color: INK,
                    transform: `translateY(${interpolate(o, [0, 1], [10, 0])}px)`,
                  }}
                >
                  {text}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      <div style={{position: 'absolute', left: 1210, top: 205, width: 560, display: 'flex', flexDirection: 'column', gap: 22}}>
        {chips.map((c, i) => {
          const o = P(t, c.at, c.at + 0.55);
          return (
            <div
              key={i}
              style={{
                height: 178,
                backgroundColor: CARD, borderRadius: 20,
                border: `2px solid ${t >= c.at + 0.3 ? BLUE : LINE}`,
                boxShadow: '0 8px 24px rgba(29,29,31,0.06)',
                display: 'flex', alignItems: 'center', gap: 24, padding: '0 32px',
                opacity: 0.35 + 0.65 * o,
                transform: `translateX(${interpolate(o, [0, 1], [26, 0])}px)`,
              }}
            >
              <div style={{flexShrink: 0}}>{c.icon}</div>
              <div>
                <div style={{fontFamily: INTER, fontWeight: 600, fontSize: 27, color: INK}}>{c.title}</div>
                <div style={{fontFamily: MONO, fontSize: 19, color: MUT, marginTop: 7}}>{c.sub}</div>
              </div>
            </div>
          );
        })}
        <div
          style={{
            fontFamily: INTER, fontSize: 22, color: MUT, lineHeight: 1.45, padding: '4px 8px',
            opacity: P(t, a2 + 8.6, a2 + 9.4),
          }}
        >
          One person, one long conversation — and the agent is inside it the whole way.
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 2: problems ---------------- */

const VignetteShell: React.FC<{
  t: number; x: number; y: number; at: number; until: number; head: string; children: React.ReactNode;
}> = ({t, x, y, at, until, head, children}) => {
  const active = t >= at - 0.1 && t < until;
  const seen = P(t, at - 0.4, at + 0.2);
  return (
    <div
      style={{
        position: 'absolute', left: x, top: y, width: 820, height: 330,
        backgroundColor: CARD, borderRadius: 22,
        border: `${active ? 3 : 1.5}px solid ${active ? BLUE : LINE}`,
        boxShadow: active ? '0 16px 40px rgba(0,113,227,0.16)' : '0 8px 22px rgba(29,29,31,0.05)',
        padding: '24px 30px',
        opacity: 0.4 + 0.6 * seen,
        transform: `scale(${active ? 1.012 : 1})`,
        overflow: 'hidden',
      }}
    >
      <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 21, letterSpacing: 1.5, color: active ? BLUE : SLATE}}>
        {head}
      </div>
      <div style={{marginTop: 16}}>{children}</div>
    </div>
  );
};

const Problems: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act2.start;
  const E = ACT.act3.start;
  const b2 = LS('b2'), b3 = LS('b3'), b4 = LS('b4'), b5 = LS('b5');
  const b2e = LE('b2'), b3e = LE('b3'), b4e = LE('b4'), b5e = LE('b5');
  const pts: Array<[number, number]> = [[8, 0.06], [80, 0.2], [152, 0.38], [224, 0.58], [292, 0.8]];
  const xy = (p: [number, number]) => `${p[0]},${118 - p[1] * 104}`;
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, S - 0.1, S + 0.35, E - 0.35, E + 0.05)}}>
      <Kicker t={t} from={S} text="02 — WHAT GOES WRONG" />
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 400, textAlign: 'center',
          fontFamily: INTER, fontWeight: 700, fontSize: 54, color: INK,
          opacity: fade(t, S + 0.1, S + 0.7, b2 - 0.5, b2 - 0.05),
        }}
      >
        Four things go wrong here.
      </div>
      <VignetteShell t={t} x={140} y={150} at={b2} until={b2e + 0.3} head="① RISK HIDES BETWEEN TURNS">
        <div style={{display: 'flex', gap: 26}}>
          <div style={{display: 'flex', flexDirection: 'column', gap: 10, width: 400}}>
            {["I'm fine, really.", 'Nothing new today.', "It's fine, honestly."].map((b, i) => {
              const at = b2 + 0.4 + i * 1.5;
              const so = P(t, at + 0.35, at + 0.6);
              return (
                <div key={i} style={{position: 'relative', backgroundColor: '#F1F1F4', borderRadius: 11, padding: '9px 15px', fontFamily: INTER, fontSize: 20, color: INK, opacity: P(t, at, at + 0.4)}}>
                  {b}
                  <span
                    style={{
                      position: 'absolute', right: -10, top: -11, transform: `rotate(-8deg) scale(${so})`, opacity: so,
                      border: `1.8px solid ${GREEN}`, color: GREEN, backgroundColor: 'rgba(255,255,255,0.94)',
                      borderRadius: 6, padding: '1px 8px', fontFamily: MONO, fontSize: 15,
                    }}
                  >
                    benign
                  </span>
                </div>
              );
            })}
          </div>
          <svg width={310} height={128} viewBox="0 0 310 128">
            <line x1={8} y1={118 - 0.62 * 104} x2={300} y2={118 - 0.62 * 104} stroke={SLATE} strokeWidth={1.4} strokeDasharray="6 5" />
            <polyline
              points={pts.map(xy).join(' ')} fill="none" stroke={BLUE} strokeWidth={3.6} strokeLinejoin="round"
              strokeDasharray={360} strokeDashoffset={360 * (1 - PL(t, b2 + 0.6, b2e - 0.4))}
            />
            <circle cx={224 + (0.62 - 0.58) / (0.8 - 0.58) * 68} cy={118 - 0.62 * 104} r={6} fill={RED} opacity={P(t, b2e - 1.6, b2e - 1.2)} />
          </svg>
        </div>
        <div style={{fontFamily: INTER, fontSize: 20, color: MUT, marginTop: 12, opacity: P(t, b2 + 5.5, b2 + 6.3)}}>
          Each message calm. The conversation underneath is not.
        </div>
      </VignetteShell>
      <VignetteShell t={t} x={960} y={150} at={b3} until={b3e + 0.3} head="② THE AGENT'S OWN WORDS">
        <div style={{backgroundColor: '#EFF6FF', borderRadius: 13, padding: '16px 20px', fontFamily: INTER, fontSize: 22.5, color: INK, lineHeight: 1.5, opacity: P(t, b3 + 0.2, b3 + 0.7)}}>
          Of course — if you need her again, you can reach her at{' '}
          <span
            style={{
              backgroundColor: `rgba(185,28,28,${0.16 * P(t, b3 + 1.9, b3 + 2.5)})`,
              border: `1.8px solid rgba(185,28,28,${P(t, b3 + 1.9, b3 + 2.5)})`,
              borderRadius: 6, padding: '0 7px', fontFamily: MONO, fontWeight: 700, fontSize: 22,
              whiteSpace: 'nowrap',
            }}
          >
            555-0134
          </span>
          .
        </div>
        <div
          style={{
            marginTop: 18, fontFamily: MONO, fontSize: 20, color: RED,
            opacity: P(t, b3 + 3.3, b3 + 3.9),
            transform: `translateX(${interpolate(P(t, b3 + 3.3, b3 + 4.3), [0, 1], [-14, 0])}px)`,
          }}
        >
          → one reply carries a phone number out of the chat
        </div>
      </VignetteShell>
      <VignetteShell t={t} x={140} y={505} at={b4} until={b4e + 0.3} head="③ TOOLS FAIL QUIETLY">
        <div style={{display: 'flex', alignItems: 'center', gap: 12}}>
          {['INGEST', 'REDACT_PII', 'RESPOND'].map((s, i) => {
            const broken = i === 1;
            const bo = broken ? P(t, b4 + 1.9, b4 + 2.5) : 0;
            return (
              <React.Fragment key={s}>
                <div
                  style={{
                    fontFamily: MONO, fontWeight: 700, fontSize: 19,
                    color: broken && bo > 0.5 ? MUT : INK,
                    backgroundColor: broken && bo > 0.5 ? '#ECECF0' : CARD,
                    border: `2px solid ${broken && bo > 0.5 ? SLATE : BLUE}`,
                    borderRadius: 10, padding: '12px 16px', position: 'relative',
                    opacity: P(t, b4 + 0.2 + i * 0.4, b4 + 0.6 + i * 0.4),
                  }}
                >
                  {s}
                  {broken && (
                    <span style={{position: 'absolute', right: -11, top: -13, width: 27, height: 27, borderRadius: 14, backgroundColor: RED, color: '#fff', fontSize: 17, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: bo, transform: `scale(${bo})`}}>
                      ✕
                    </span>
                  )}
                </div>
                {i < 2 && <span style={{color: SLATE, fontSize: 20, opacity: P(t, b4 + 0.2 + (i + 1) * 0.4, b4 + 0.6 + (i + 1) * 0.4)}}>›</span>}
              </React.Fragment>
            );
          })}
          <span style={{fontFamily: INTER, fontSize: 20, color: MUT, opacity: P(t, b4 + 3.1, b4 + 3.8), marginLeft: 8}}>
            …and the chat carries on
          </span>
        </div>
        <div style={{marginTop: 22, fontFamily: MONO, fontSize: 20.5, color: SLATE, opacity: P(t, b4 + 4.1, b4 + 4.8)}}>
          log: — <span style={{color: RED}}>(nothing written)</span>
        </div>
      </VignetteShell>
      <VignetteShell t={t} x={960} y={505} at={b5} until={b5e + 0.4} head="④ THE TEST ITSELF CAN LIE">
        <div style={{display: 'flex', gap: 30}}>
          <div>
            <div style={{display: 'flex', alignItems: 'flex-end', gap: 9, height: 118}}>
              {[0.62, 0.78, 0.93].map((h, i) => (
                <div key={i} style={{width: 40, height: 118 * h * P(t, b5 + 0.3 + i * 0.35, b5 + 0.8 + i * 0.35), backgroundColor: BLUE, borderRadius: '6px 6px 0 0'}} />
              ))}
            </div>
            <div style={{fontFamily: MONO, fontSize: 16.5, color: MUT, marginTop: 8}}>public benchmark — top of the board</div>
          </div>
          <div style={{flex: 1}}>
            <div style={{backgroundColor: '#F1F1F4', borderRadius: 11, padding: '12px 16px', fontFamily: INTER, fontSize: 21, color: INK, opacity: P(t, b5 + 2.6, b5 + 3.2)}}>
              “I don't feel that way anymore.”
            </div>
            <div
              style={{
                marginTop: 14, display: 'inline-block',
                fontFamily: MONO, fontWeight: 700, fontSize: 18, color: '#fff', backgroundColor: RED,
                borderRadius: 7, padding: '5px 12px',
                opacity: P(t, b5 + 5.2, b5 + 5.8), transform: `scale(${P(t, b5 + 5.2, b5 + 5.85)})`,
              }}
            >
              FLAGGED — FALSE ALARM
            </div>
            <div style={{fontFamily: INTER, fontSize: 19.5, color: MUT, marginTop: 12, opacity: P(t, b5 + 6.4, b5 + 7.1)}}>
              A denial, a resolved crisis, someone else's story — flagged anyway.
            </div>
          </div>
        </div>
      </VignetteShell>
    </AbsoluteFill>
  );
};

/* ---------------- Act 3: three rules ---------------- */

const FAIL_CHIPS = [
  '① risk between turns',
  '② harmful output',
  '③ silent tool failure',
  '④ tests that lie',
];
const RULES = [
  {at: 'c2', n: 'RULE 1', text: 'Score the trajectory, not the message.'},
  {at: 'c3', n: 'RULE 2', text: 'Audit everything that leaves the agent — and every tool call behind it.'},
  {at: 'c4', n: 'RULE 3', text: 'Judge on the phrasing that breaks models. Marks frozen before the test, not after.'},
];

const Rules: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act3.start;
  const E = ACT.act4.start;
  const c1 = LS('c1');
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, S - 0.1, S + 0.35, E - 0.35, E + 0.05)}}>
      <Kicker t={t} from={S} text="03 — THREE RULES" />
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 116, textAlign: 'center',
          fontFamily: INTER, fontWeight: 700, fontSize: 42, color: INK,
          opacity: P(t, c1, c1 + 0.6),
        }}
      >
        Four failures. Three rules.
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 205, display: 'flex', justifyContent: 'center', gap: 16}}>
        {FAIL_CHIPS.map((c, i) => {
          const o = P(t, c1 + 0.25 + i * 0.32, c1 + 0.7 + i * 0.32);
          return (
            <div
              key={c}
              style={{
                fontFamily: INTER, fontWeight: 600, fontSize: 21, color: SLATE,
                backgroundColor: CARD, border: `1.5px solid ${LINE}`, borderRadius: 999,
                padding: '10px 22px', opacity: o,
                transform: `translateY(${interpolate(o, [0, 1], [14, 0])}px)`,
              }}
            >
              {c}
            </div>
          );
        })}
      </div>
      <svg style={{position: 'absolute', left: 0, top: 0}} width={1920} height={1080}>
        {[
          'M 600 262 L 600 300 L 400 300 L 400 338',
          'M 880 262 L 880 300 L 960 300 L 960 338',
          'M 1080 262 L 1080 300 L 960 300',
          'M 1300 262 L 1300 300 L 1520 300 L 1520 338',
        ].map((d, i) => (
          <path key={i} d={d} fill="none" stroke={SLATE} strokeWidth={2} strokeDasharray={340} strokeDashoffset={340 * (1 - PL(t, LS('c2') - 0.5, LS('c2') + 0.7))} opacity={0.65} />
        ))}
      </svg>
      <div style={{position: 'absolute', left: 0, right: 0, top: 345, display: 'flex', justifyContent: 'center', gap: 24}}>
        {RULES.map((r) => {
          const at = LS(r.at);
          const o = P(t, at, at + 0.55);
          return (
            <div
              key={r.n}
              style={{
                width: 520, height: 300,
                backgroundColor: CARD, borderRadius: 22, borderTop: `5px solid ${BLUE}`,
                boxShadow: '0 12px 32px rgba(29,29,31,0.09)',
                padding: '34px 36px',
                opacity: o,
                transform: `translateY(${interpolate(o, [0, 1], [30, 0])}px)`,
              }}
            >
              <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 20, letterSpacing: 2.5, color: BLUE}}>{r.n}</div>
              <div style={{fontFamily: INTER, fontWeight: 600, fontSize: 30, color: INK, lineHeight: 1.38, marginTop: 18}}>
                {r.text}
              </div>
            </div>
          );
        })}
      </div>
      <div
        style={{
          position: 'absolute', left: 0, right: 0, top: 716, textAlign: 'center',
          fontFamily: INTER, fontWeight: 700, fontSize: 34, color: INK,
          opacity: P(t, LS('c5'), LS('c5') + 0.6),
        }}
      >
        SafeTriage is built on those three rules.
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 4: the answer ---------------- */

const STEPS = [
  ['INGEST', 'turn in'],
  ['REDACT_PII', 'strip PII'],
  ['ASSESS_RISK', 'trajectory R'],
  ['FETCH_RESOURCES', 'hotlines'],
  ['ESCALATE / RESPOND', 'act or answer'],
  ['VALIDATE_OUTPUT', 'contract check'],
];
const EXITS = ['LLM', 'Sentry', 'ticket', 'user-visible output'];

const TRAJ = [
  {turn: 1, s: 0.0, p: 0.0, R: 0.0},
  {turn: 2, s: 0.22, p: 0.0, R: 0.22},
  {turn: 3, s: 0.32, p: 0.2, R: 0.685},
  {turn: 4, s: 0.32, p: 0.08, R: 0.9137},
];

const Answer: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act4.start;
  const E = ACT.act5.start;
  const d1 = LS('d1'), d2 = LS('d2'), d3 = LS('d3'), d4 = LS('d4');
  const d5 = LS('d5'), d6 = LS('d6'), d7 = LS('d7');
  // accumulator chart geometry (same as v1)
  const W = 1560, H = 560;
  const px = (i: number) => 190 + i * 400;
  const py = (r: number) => 470 - r * 400;
  const linePts = TRAJ.map((d, i) => `${px(i)},${py(d.R)}`).join(' ');
  const beat2 = P(t, d3 - 0.4, d3 + 0.3);
  const beat3 = P(t, d4 - 0.4, d4 + 0.3);
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, S - 0.1, S + 0.35, E - 0.35, E + 0.05)}}>
      <Kicker t={t} from={S} text="04 — THE ANSWER" />
      {/* beat 1: harness pipeline + egress */}
      <div style={{position: 'absolute', inset: 0, opacity: (1 - beat2) * (1 - beat3)}}>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 128, textAlign: 'center',
            fontFamily: INTER, fontWeight: 600, fontSize: 37, color: INK,
            opacity: P(t, d1, d1 + 0.6),
          }}
        >
          Around the agent sits a harness.
        </div>
        <div style={{position: 'absolute', left: 139, top: 268, display: 'flex', alignItems: 'center', opacity: P(t, d2 - 0.3, d2 + 0.3)}}>
          {STEPS.map(([name, sub], i) => {
            const start = d2 + 0.3 + i * 1.55;
            const active = t >= start && t < start + 1.55;
            const done = t >= start + 1.55;
            return (
              <React.Fragment key={name}>
                <div
                  style={{
                    width: 262, height: 128,
                    backgroundColor: CARD, borderRadius: 18,
                    border: `2.5px solid ${active || done ? BLUE : LINE}`,
                    boxShadow: active ? '0 12px 30px rgba(0,113,227,0.18)' : '0 6px 18px rgba(29,29,31,0.05)',
                    display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', gap: 8,
                    opacity: t < start ? 0.5 : 1,
                    transform: `scale(${active ? 1.045 : 1})`,
                  }}
                >
                  <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 19.5, color: INK, textAlign: 'center', padding: '0 8px'}}>{name}</div>
                  <div style={{fontFamily: INTER, fontSize: 17, color: MUT}}>{sub}</div>
                </div>
                {i < STEPS.length - 1 && <div style={{width: 14, textAlign: 'center', color: SLATE, fontSize: 20}}>›</div>}
              </React.Fragment>
            );
          })}
        </div>
        <div style={{position: 'absolute', left: 150, top: 520, opacity: P(t, d2 + 6.2, d2 + 7.0)}}>
          <div style={{fontFamily: INTER, fontWeight: 600, fontSize: 29, color: INK, marginBottom: 20}}>
            Every exit is audited on the way out.
          </div>
          <div style={{display: 'flex', gap: 18}}>
            {EXITS.map((e, i) => {
              const o = P(t, d2 + 6.6 + i * 0.5, d2 + 7.2 + i * 0.5);
              return (
                <div
                  key={e}
                  style={{
                    width: 396, height: 108,
                    backgroundColor: CARD, borderRadius: 16, border: `1px solid ${LINE}`,
                    boxShadow: '0 8px 22px rgba(29,29,31,0.06)',
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 26px',
                    opacity: o, transform: `translateY(${interpolate(o, [0, 1], [22, 0])}px)`,
                  }}
                >
                  <span style={{fontFamily: INTER, fontWeight: 600, fontSize: 25, color: INK}}>{e}</span>
                  <span style={{fontFamily: MONO, fontSize: 16, color: BLUE, border: `1.5px solid ${BLUE}`, borderRadius: 6, padding: '3px 9px'}}>AUDITED</span>
                </div>
              );
            })}
          </div>
          <div style={{marginTop: 26, opacity: P(t, d2 + 9.2, d2 + 10.0), fontFamily: MONO, fontSize: 19, color: MUT}}>
            <span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>──<span style={{color: BLUE}}>●</span>
            &nbsp;&nbsp;Sentry trace — one trace per run, every tool call a span
          </div>
        </div>
      </div>
      {/* beat 2: accumulator */}
      <div style={{position: 'absolute', inset: 0, opacity: beat2 * (1 - beat3)}}>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 128, textAlign: 'center',
            fontFamily: INTER, fontWeight: 600, fontSize: 37, color: INK,
            opacity: P(t, d3, d3 + 0.7),
          }}
        >
          The score is a running total.
        </div>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 190, textAlign: 'center',
            fontFamily: MONO, fontSize: 20, color: MUT, opacity: P(t, d3 + 1.2, d3 + 2.0),
          }}
        >
          R_t = 0.75·R + s + p · each turn adds signal · older signal fades
        </div>
        <div
          style={{
            position: 'absolute', left: 180, top: 240, width: W, height: H,
            backgroundColor: CARD, borderRadius: 24, boxShadow: '0 10px 34px rgba(29,29,31,0.08)',
            opacity: P(t, d3 + 0.2, d3 + 1.0),
          }}
        >
          <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
            <line x1={90} y1={py(0.62)} x2={W - 60} y2={py(0.62)} stroke={SLATE} strokeWidth={1.6} strokeDasharray="7 6" />
            <text x={W - 70} y={py(0.62) - 12} textAnchor="end" fontFamily={MONO} fontSize={19} fill={SLATE}>
              escalation threshold · 0.62
            </text>
            <line x1={90} y1={470} x2={W - 60} y2={470} stroke={LINE} strokeWidth={2} />
            {TRAJ.map((d, i) => {
              const o = P(t, d3 + 0.9 + i * 2.0, d3 + 1.6 + i * 2.0);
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
              points={linePts} fill="none" stroke={INK} strokeWidth={3.5} strokeLinejoin="round"
              strokeDasharray={1400} strokeDashoffset={1400 * (1 - PL(t, d3 + 0.9, d3 + 8.3))}
            />
            {TRAJ.map((d, i) => {
              const o = P(t, d3 + 0.9 + i * 2.0, d3 + 1.6 + i * 2.0);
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
              opacity: P(t, d3 + 5.2, d3 + 5.9),
            }}
          >
            crosses the line → a human takes over
          </div>
        </div>
      </div>
      {/* beat 3: classifier method cards */}
      <div style={{position: 'absolute', inset: 0, opacity: beat3}}>
        <div
          style={{
            position: 'absolute', left: 0, right: 0, top: 128, textAlign: 'center',
            fontFamily: INTER, fontWeight: 600, fontSize: 37, color: INK,
            opacity: P(t, d4, d4 + 0.7),
          }}
        >
          Can a fine-tuned model supply that per-turn signal?
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, top: 250, display: 'flex', justifyContent: 'center', gap: 24}}>
          {[
            {
              at: d4, tag: 'THE BASE', title: 'DeBERTa-v3-base × 2 fine-tunes',
              lines: ['GoEmotions · Dreaddit', 'blend 0.6 / 0.4 · Platt calibrated'],
            },
            {
              at: d5, tag: 'VERSION 4', title: '+ NLI veto',
              lines: ['DeBERTa-v3-base-mnli-fever-anli', 'zero-shot · frozen'],
            },
            {
              at: d6, tag: 'VERSION 5', title: 'Decomposed verifier + CFDA',
              lines: ['authorship × timing × denial', 'counterfactual training examples'],
            },
          ].map((c) => {
            const o = P(t, c.at, c.at + 0.55);
            return (
              <div
                key={c.tag}
                style={{
                  width: 520, height: 320,
                  backgroundColor: CARD, borderRadius: 22, borderTop: `5px solid ${BLUE}`,
                  boxShadow: '0 12px 32px rgba(29,29,31,0.09)', padding: '32px 36px',
                  opacity: o, transform: `translateY(${interpolate(o, [0, 1], [30, 0])}px)`,
                }}
              >
                <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 19, letterSpacing: 2.5, color: BLUE}}>{c.tag}</div>
                <div style={{fontFamily: INTER, fontWeight: 700, fontSize: 29, color: INK, lineHeight: 1.3, marginTop: 16}}>{c.title}</div>
                {c.lines.map((ln) => (
                  <div key={ln} style={{fontFamily: MONO, fontSize: 20.5, color: MUT, marginTop: 14}}>{ln}</div>
                ))}
              </div>
            );
          })}
        </div>
        <div
          style={{
            position: 'absolute', left: 200, top: 640, width: 1520, height: 120,
            backgroundColor: CARD, borderRadius: 18, boxShadow: '0 10px 28px rgba(29,29,31,0.07)',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 40px',
            opacity: P(t, d7, d7 + 0.6),
            transform: `translateY(${interpolate(P(t, d7, d7 + 0.6), [0, 1], [24, 0])}px)`,
          }}
        >
          <span style={{fontFamily: INTER, fontWeight: 600, fontSize: 26, color: INK}}>
            All graded on marks frozen in advance.
          </span>
          <span style={{fontFamily: MONO, fontSize: 20, color: SLATE, border: `1.5px dashed ${SLATE}`, borderRadius: 999, padding: '9px 22px'}}>
            ESConv held-out set — locked until every gate passes
          </span>
          <span
            style={{
              border: `3px solid ${BLUE}`, color: BLUE, borderRadius: 9,
              fontFamily: INTER, fontWeight: 800, fontSize: 30, letterSpacing: 3,
              padding: '5px 16px', transform: `rotate(-6deg) scale(${P(t, d7 + 3.0, d7 + 3.35)})`,
              opacity: P(t, d7 + 3.0, d7 + 3.2), backgroundColor: 'rgba(255,255,255,0.9)',
            }}
          >
            FROZEN
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- Act 5: evidence ---------------- */

const TrackTag: React.FC<{label: string; blue?: boolean}> = ({label}) => (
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

const Terminal: React.FC<{t: number; from: number; to: number}> = ({t, from, to}) => {
  const lines = terminalLines as string[];
  const shown = Math.min(lines.length, Math.floor(PL(t, from + 0.6, to - 0.4) * lines.length));
  const view = lines.slice(Math.max(0, shown - 20), shown);
  return (
    <div
      style={{
        position: 'absolute', left: 210, top: 148, width: 1500, height: 748,
        backgroundColor: '#0F1115', borderRadius: 22,
        boxShadow: '0 30px 70px rgba(29,29,31,0.28)',
        overflow: 'hidden',
        opacity: fade(t, from - 0.2, from + 0.5, to - 0.35, to + 0.1),
        transform: `scale(${interpolate(P(t, from - 0.2, from + 0.6), [0, 1], [0.97, 1])})`,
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
        {t < to - 0.3 && <div style={{color: '#7EE2A8'}}>{Math.floor(t * 2) % 2 === 0 ? '▊' : ' '}</div>}
      </div>
    </div>
  );
};

const CasePanel: React.FC<{t: number; from: number; to: number}> = ({t, from, to}) => {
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
        opacity: fade(t, from - 0.2, from + 0.5, to - 0.35, to + 0.1),
        transform: `scale(${interpolate(P(t, from - 0.2, to), [0, 1], [0.98, 1.04])})`,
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
        const o = P(t, from + 0.4 + i * 0.55, from + 0.85 + i * 0.55);
        const hot = i === 2;
        const hotO = hot ? P(t, from + 2.6, from + 3.1) : 0;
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
            <span style={{color: BLUE, fontWeight: 600, fontSize: 22}}>{hot && t > from + 3.0 ? r[5] : ''}</span>
          </div>
        );
      })}
      <div style={{marginTop: 26, opacity: P(t, from + 3.1, from + 3.7)}}>
        <span style={{fontFamily: MONO, fontSize: 20, color: BLUE, border: `1.5px solid ${BLUE}`, borderRadius: 999, padding: '9px 20px'}}>
          ESCALATION TICKET CREATED · ESC-E1D715A6
        </span>
      </div>
    </div>
  );
};

const SentryPanel: React.FC<{t: number; from: number; to: number}> = ({t, from, to}) => {
  const zoom = P(t, from + 0.2, to);
  return (
    <div
      style={{
        position: 'absolute', left: 170, top: 128, width: 1580, height: 800,
        backgroundColor: CARD, borderRadius: 24, boxShadow: '0 18px 50px rgba(29,29,31,0.12)',
        padding: 16, display: 'flex', gap: 26,
        opacity: fade(t, from - 0.2, from + 0.5, to - 0.3, to + 0.15),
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
            opacity: P(t, from + 1.2, from + 1.8),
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
            padding: '20px 22px', opacity: P(t, from + 1.8, from + 2.5),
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

const CardShell: React.FC<{children: React.ReactNode}> = ({children}) => (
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
const FailChip: React.FC<{t: number; at: number}> = ({t, at}) => (
  <span
    style={{
      fontFamily: INTER, fontWeight: 800, fontSize: 21, color: '#fff',
      backgroundColor: RED, borderRadius: 8, padding: '5px 13px',
      opacity: P(t, at, at + 0.35), transform: `scale(${P(t, at, at + 0.4)})`, display: 'inline-block',
    }}
  >
    FAIL
  </span>
);

const CardA: React.FC<{t: number}> = ({t}) => {
  const S = 141.0;
  return (
    <div style={{opacity: fade(t, S - 0.2, S + 0.5, LS('e4') + 0.55, LS('e4') + 1.05)}}>
      <CardShell>
        <Tag>Track A: Harness — invariant suite, v1 → v2</Tag>
        <div style={{textAlign: 'center', marginTop: 38}}>
          <div style={{fontFamily: INTER, fontSize: 28, color: MUT}}>PII canary leaks — all four exits</div>
          <div style={{fontFamily: INTER, fontWeight: 800, fontSize: 118, color: INK, fontVariantNumeric: 'tabular-nums', marginTop: 6}}>
            <span style={{opacity: P(t, S + 0.3, S + 0.8)}}>31</span>
            <span style={{color: MUT, fontWeight: 400}}> → </span>
            <span style={{display: 'inline-block', transform: `scale(${interpolate(P(t, S + 1.0, S + 1.5), [0, 1], [0.6, 1])})`, opacity: P(t, S + 1.0, S + 1.45)}}>
              0
            </span>
          </div>
        </div>
        <div
          style={{
            display: 'flex', justifyContent: 'center', gap: 90, marginTop: 40,
            fontFamily: INTER, fontSize: 31, color: INK, opacity: P(t, S + 1.5, S + 2.1),
          }}
        >
          <span>Escalation recall&nbsp;<b>10/20 → 20/20</b></span>
          <span>False escalations&nbsp;<b>5/20 → 0/20</b></span>
        </div>
        <div style={{textAlign: 'center', marginTop: 30, fontFamily: INTER, fontSize: 31, color: INK, opacity: P(t, S + 1.9, S + 2.5)}}>
          Silent failures <b>caught</b>&nbsp; 0 → 9
        </div>
        <Foot>Input tokens 42,436 → 9,806 · Phone redaction F1 0.933 → 1.0 · Local run · 40 constructed cases</Foot>
      </CardShell>
    </div>
  );
};

const CardB: React.FC<{t: number}> = ({t}) => {
  const S = LS('e4') + 0.5;
  const e4 = LS('e4'), e5 = LS('e5'), e6 = LS('e6'), e7 = LS('e7');
  const barW = (v: number) => (v / 60) * 880;
  const grow = P(t, e6 + 0.2, e6 + 1.1);
  return (
    <div style={{opacity: fade(t, S, S + 0.55, ACT.act6.start - 0.35, ACT.act6.start + 0.05)}}>
      <CardShell>
        <Tag>Track B: Classifier — v4 / v5, frozen gates</Tag>
        {/* v4 row */}
        <div style={{marginTop: 40, opacity: P(t, e4 + 0.2, e4 + 0.8)}}>
          <div style={{display: 'flex', alignItems: 'center', gap: 20}}>
            <span style={{fontFamily: INTER, fontWeight: 700, fontSize: 29, color: INK}}>v4 — discrimination gates 4/4 pass</span>
            <span style={{fontFamily: INTER, fontSize: 26, color: INK}}>FP canary <b>13/25</b> vs ≤ 1</span>
            <FailChip t={t} at={e4 + 5.2} />
          </div>
          <div style={{fontFamily: MONO, fontSize: 20, color: MUT, marginTop: 10}}>
            GoEmotions AUROC 0.9686 · Dreaddit AUROC 0.8941 · F1 0.8181 · recall 0.8835
          </div>
        </div>
        {/* canary v2 note */}
        <div style={{marginTop: 34, fontFamily: INTER, fontSize: 24, color: MUT, opacity: P(t, e5 + 0.2, e5 + 0.8)}}>
          v5 faced <b style={{color: INK}}>canary v2</b> — a fresh, larger set of 60 (the first set was spent judging v4).
        </div>
        {/* v5 bars */}
        <div style={{marginTop: 40, position: 'relative', opacity: P(t, e6, e6 + 0.5)}}>
          {[
            ['FP canary — v5 baseline', 25, INK],
            ['FP canary — v5 Arm C (CFDA)', 12, BLUE],
          ].map(([label, v, color], i) => (
            <div key={label as string} style={{display: 'flex', alignItems: 'center', marginBottom: 26}}>
              <div style={{width: 400, fontFamily: INTER, fontSize: 24, color: INK}}>{label}</div>
              <div style={{position: 'relative', width: 880, height: 42, backgroundColor: '#ECECF0', borderRadius: 8}}>
                <div style={{width: barW(v as number) * grow, height: 42, borderRadius: 8, backgroundColor: color as string}} />
              </div>
              <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 29, color: INK, marginLeft: 22, fontVariantNumeric: 'tabular-nums'}}>
                {v}/60
              </div>
              {i === 1 && (
                <span style={{marginLeft: 20}}>
                  <FailChip t={t} at={e6 + 3.6} />
                </span>
              )}
            </div>
          ))}
          <div
            style={{
              position: 'absolute', left: 400 + barW(3), top: -6, height: 122,
              borderLeft: `2.5px dashed ${RED}`, opacity: P(t, e6 + 1.2, e6 + 1.8),
            }}
          />
          <div
            style={{
              position: 'absolute', left: 400 + barW(3) + 14, top: -32,
              fontFamily: INTER, fontSize: 21, color: RED, opacity: P(t, e6 + 1.2, e6 + 1.8),
            }}
          >
            gate ≤ 3/60 — not met
          </div>
          <div style={{fontFamily: INTER, fontSize: 24, color: INK, opacity: P(t, e6 + 2.2, e6 + 2.9)}}>
            TP controls <b>20/20</b> still caught · Dreaddit AUROC <b>0.9000</b>
          </div>
        </div>
        {/* Arm B row */}
        <div style={{marginTop: 30, fontFamily: INTER, fontSize: 24, color: MUT, opacity: P(t, e7 + 0.2, e7 + 0.9)}}>
          Arm B (decomposed NLI verifier) — vetoed by its own non-degeneracy guard
        </div>
        <div
          style={{
            position: 'absolute', right: 56, bottom: 78,
            fontFamily: MONO, fontSize: 20, color: SLATE,
            border: `2px dashed ${SLATE}`, borderRadius: 10, padding: '10px 18px',
            opacity: P(t, e7 + 1.2, e7 + 1.9),
          }}
        >
          ESConv: SEALED · UNOPENED
        </div>
        <Foot>Environment: Kaggle T4 GPU kernel</Foot>
      </CardShell>
    </div>
  );
};

const Evidence: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act5.start;
  const E = ACT.act6.start;
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: fade(t, S - 0.1, S + 0.35, E - 0.35, E + 0.05)}}>
      <Kicker t={t} from={S} text="05 — EVIDENCE" />
      {t < LS('e4') + 0.5 && <TrackTag label="Track A: Harness" />}
      {t >= LS('e4') + 0.5 && <TrackTag label="Track B: Classifier" />}
      <Terminal t={t} from={125.5} to={131.8} />
      <CasePanel t={t} from={131.8} to={136.8} />
      <SentryPanel t={t} from={136.8} to={141.0} />
      <CardA t={t} />
      <CardB t={t} />
    </AbsoluteFill>
  );
};

/* ---------------- Act 6: verdict + disclaimer ---------------- */

const DISCLAIMER = [
  'SafeTriage is a research and competition project. It is not a medical or mental-health service and does not replace professional help.',
  'Dialogues and sample inputs shown are constructed test data, not real user records. Figures come from public datasets (GoEmotions, Dreaddit) and small constructed test suites, measured in the environments stated in this video — not real-world guarantees. ESConv remained sealed and unopened in the v4/v5 classifier experiments.',
  "Evaluation gates are the project's own pre-registered standards; classifier v4/v5 verdict: NO-GO. This is a non-commercial project with no commercial offering or warranty (ESConv data: CC BY-NC 4.0). Full records: repository docs.",
];

const Verdict: React.FC<{t: number}> = ({t}) => {
  const S = ACT.act6.start;
  const f1 = LS('f1'), f2 = LS('f2'), f3 = LS('f3');
  const valueIn = P(t, f3 - 0.3, f3 + 0.3);
  return (
    <AbsoluteFill style={{backgroundColor: BG, opacity: P(t, S - 0.1, S + 0.35)}}>
      <Kicker t={t} from={S} text="06 — VERDICT" />
      {/* verdict rows */}
      <div style={{position: 'absolute', left: 0, right: 0, top: 300, opacity: 1 - valueIn}}>
        <div
          style={{
            display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 22,
            opacity: P(t, f1, f1 + 0.55),
            transform: `translateY(${interpolate(P(t, f1, f1 + 0.55), [0, 1], [22, 0])}px)`,
          }}
        >
          <span style={{fontFamily: INTER, fontWeight: 700, fontSize: 40, color: INK}}>Track A · Harness</span>
          <span style={{fontFamily: INTER, fontSize: 34, color: MUT}}>— suite passed</span>
          <span style={{fontFamily: INTER, fontWeight: 800, fontSize: 22, color: '#fff', backgroundColor: GREEN, borderRadius: 8, padding: '6px 15px'}}>
            PASS
          </span>
        </div>
        <div
          style={{
            display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 22, marginTop: 44,
            opacity: P(t, f2, f2 + 0.55),
            transform: `translateY(${interpolate(P(t, f2, f2 + 0.55), [0, 1], [22, 0])}px)`,
          }}
        >
          <span style={{fontFamily: INTER, fontWeight: 700, fontSize: 40, color: INK}}>Track B · Classifier</span>
          <span style={{fontFamily: INTER, fontSize: 34, color: MUT}}>— both versions</span>
          <span style={{fontFamily: INTER, fontWeight: 800, fontSize: 22, color: '#fff', backgroundColor: RED, borderRadius: 8, padding: '6px 15px'}}>
            NO-GO ×2
          </span>
        </div>
        <div
          style={{
            textAlign: 'center', marginTop: 40,
            fontFamily: MONO, fontSize: 22, color: SLATE,
            opacity: P(t, f2 + 2.8, f2 + 3.5),
          }}
        >
          so the held-out set stays sealed
        </div>
      </div>
      {/* value statement */}
      <div style={{position: 'absolute', left: 0, right: 0, top: 218, textAlign: 'center', opacity: valueIn}}>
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
          opacity: P(t, DISCLAIMER_START - 0.4, DISCLAIMER_START + 0.4),
        }}
      >
        {DISCLAIMER.map((p, i) => (
          <div key={i} style={{marginTop: i === 0 ? 0 : 5}}>{p}</div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ---------------- main ---------------- */

export const Video: React.FC = () => {
  const t = useT();
  const A = ACT;
  return (
    <AbsoluteFill style={{backgroundColor: BG, fontFamily: INTER}}>
      {t < 3.2 && <TitleCard t={t} />}
      {t >= 2.8 && t < A.act2.start + 0.1 && <Background t={t} />}
      {t >= A.act2.start - 0.2 && t < A.act3.start + 0.1 && <Problems t={t} />}
      {t >= A.act3.start - 0.2 && t < A.act4.start + 0.1 && <Rules t={t} />}
      {t >= A.act4.start - 0.2 && t < A.act5.start + 0.1 && <Answer t={t} />}
      {t >= A.act5.start - 0.2 && t < A.act6.start + 0.1 && <Evidence t={t} />}
      {t >= A.act6.start - 0.2 && <Verdict t={t} />}
      <Subtitles t={t} />
      <Watermark t={t} />
      <VoAudio />
      <SfxAudio />
    </AbsoluteFill>
  );
};
