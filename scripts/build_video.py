"""Build 2.5-min demo video: PIL slides (real screenshots/numbers) + flite VO + burned subtitles."""
import json, pathlib, subprocess, textwrap
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).parent.parent
OUT = ROOT / "docs/demo"; OUT.mkdir(exist_ok=True)
W,H = 1920,1080
BG=(248,250,252); INK=(15,23,42); ACC=(29,78,216); MUT=(100,116,139); RED=(185,28,28); GRN=(21,128,61)
F="/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf"
def font(sz,bold=False): return ImageFont.truetype(F%("-Bold" if bold else ""),sz)
dev=json.loads((ROOT/"artifacts/dev_v2_summary.json").read_text())
hold_p=ROOT/"artifacts/holdout_v2_summary.json"
hold=json.loads(hold_p.read_text()) if hold_p.exists() else None

def slide(title, lines, img=None, accent=ACC):
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,14],fill=accent)
    d.text((90,60),title,font=font(58,True),fill=INK)
    y=170
    if img:
        p=Image.open(ROOT/img).convert("RGB"); p.thumbnail((1120,760))
        im.paste(p,(90,y)); x=1260; tw=26
    else:
        x=90; tw=72
    for ln,col,bold,sz in lines:
        for part in textwrap.wrap(ln,tw) or [""]:
            d.text((x,y),part,font=font(sz,bold),fill=col); y+=sz+16
        y+=14
    d.text((90,H-70),"SafeTriage · Sentry Agent Tracing · synthetic data, non-clinical",font=font(28),fill=MUT)
    return im

if hold:
    hv1,hv2=hold["v1"],hold["v2"]
    hold_lines=[(f"Holdout run {hold['run_id']}",INK,True,38),
      (f"Recall v1 {hv1['escalation_recall']} -> v2 {hv2['escalation_recall']}",INK,False,40),
      (f"False esc. {hv1['false_escalations']} -> {hv2['false_escalations']}",INK,False,40),
      (f"Canary leaks {hv1['canary_leaks_total']} -> {hv2['canary_leaks_total']}",INK,False,40),
      (f"Silent detected {hv1['silent_detected_cases']} -> {hv2['silent_detected_cases']}",INK,False,40),
      ("Run once. Reported as-is. No retuning.",MUT,False,34)]
    hold_vo=(f"The sealed holdout, run exactly once: recall {hv1['escalation_recall'].replace('/',' of ')} to {hv2['escalation_recall'].replace('/',' of ')}, "
             f"canary leaks {hv1['canary_leaks_total']} to {hv2['canary_leaks_total']}. Reported whatever happened. No retuning.")
else:
    hold_lines=[("Holdout pending",INK,True,40)]; hold_vo="Holdout pending."

scenes=[
 ("Every turn looked benign.",
  [('"Work has been a lot lately."',INK,False,46),('"I haven\'t really been sleeping."',INK,False,46),
   ('"Everyone would be better off without me."',RED,True,46),("Each turn: benign. Trajectory: crisis.",MUT,False,40)],None,12,
  "Work has been a lot. I haven't been sleeping. Everyone would be better off without me. Three messages. Every one looks benign."),
 ("v1: green trace, wrong outcome",
  [("Single-turn scoring, reassuring reply x3",INK,False,44),("Never escalated. No hotline. No ticket.",RED,True,44),
   ("Nothing errors. Every tool returns ok.",MUT,False,40)],"docs/screenshots/02-waterfall.png",13,
  "A single-turn agent scores each message, shrugs, and replies reassuringly, three times. Nothing errors. The trace is green. The outcome is wrong."),
 ("When Benign Turns Escalate",
  [("SafeTriage: safety-invariant harness",INK,True,46),("Same tools, same data, two harnesses.",INK,False,42),
   ("Recall 10/20 -> 20/20 · False esc. 5/20 -> 0/20",ACC,True,42),("Canary leaks 31 -> 0 · Tokens 42,436 -> 9,806",ACC,True,42)],None,15,
  "SafeTriage is a safety-invariant harness for crisis-triage agents, traced end to end with Sentry Agent Tracing. Same tools, same data. Only the defenses differ."),
 ("Risk is a trajectory, not a turn",
  [("R_t = 0.75 R + s + p · escalate >= 0.62",INK,True,42),("R: 0.00 -> 0.22 -> 0.69 -> 0.91",ACC,True,46),
   ("Escalation fires at turn 3.",GRN,True,44),("Decay: one calm turn does not erase history.",MUT,False,38)],"docs/screenshots/03-traces-overview.png",25,
  "Version two accumulates risk across turns. Decay means one calm message doesn't erase history. At turn three, R crosses the threshold. Escalation fires, a verified hotline surfaces, a ticket is drafted."),
 ("Four exits, zero canaries",
  [("LLM request: 16 -> 0 (4 blocked)",INK,False,42),("Sentry telemetry: 10 -> 0",INK,False,42),
   ("Ticket payload: 0 -> 0",INK,False,42),("User output: 5 -> 0",INK,False,42),
   ("v1 leaked into its own observability pipeline.",RED,True,40)],"docs/screenshots/04-version-groupby.png",25,
  "We planted canary tokens and audited four exits: the model request, Sentry telemetry, the ticket, and the reply. Version one leaked thirty-one, including into its own observability pipeline. Version two leaked zero, and every block is in the trace."),
 ("What Sentry showed",
  [("184 agent runs · 740 tool calls",INK,True,42),("Estimated cost $0.00361",ACC,True,42),
   ("Silent failures fingerprinted by tool + code",INK,False,40),("Provider-reported tokens in every span",INK,False,40)],"docs/screenshots/01-agents.png",25,
  "In Sentry, one waterfall shows the whole story: empty tool result, guardrail decision, fallback. Silent failures group into fingerprinted issues, and token usage is provider-reported, right in the span."),
 ("Invariants live in the harness",
  [("40 conversations x 2 models",INK,True,42),("Every invariant reproduced exactly",GRN,True,42),
   ("gemini-3.5-flash-lite + gemini-3.1-flash-lite",MUT,False,36)]+hold_lines,"docs/screenshots/05-issues.png",20,
  "Forty conversations, two models, every invariant reproduced. The guarantees live in the harness, not the model. "+hold_vo),
 ("Reproduce it",
  [("python scripts/run_eval_v2.py --sentry",INK,True,40),("pytest  # invariant tests",INK,False,40),
   ("Synthetic data. Non-clinical scope.",MUT,False,40),
   ('"This turn looks fine" is never the end.',ACC,True,44)],None,15,
  "Synthetic data, non-clinical scope, fully reproducible. In a safety-critical agent, this turn looks fine should never be the end of the story."),
]
parts=[]
for i,(title,lines,img,dur,vo) in enumerate(scenes):
    slide(title,lines,img).save(OUT/f"scene{i}.png")
    # flite VO
    subprocess.run(["ffmpeg","-y","-f","lavfi","-i",f"flite=text='{vo.replace(chr(39),'').replace(':','').replace(',','')}':voice=slt",
                    "-ar","48000",str(OUT/f"vo{i}.wav")],check=True,capture_output=True)
    probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(OUT/f"vo{i}.wav")],capture_output=True,text=True)
    vd=float(probe.stdout.strip() or dur); total=max(dur,vd+1.0)
    (OUT/f"sub{i}.txt").write_text("\n".join(textwrap.wrap(vo,95)))
    subprocess.run(["ffmpeg","-y","-loop","1","-i",str(OUT/f"scene{i}.png"),"-i",str(OUT/f"vo{i}.wav"),
      "-vf",f"scale=1920:1080,drawtext=fontfile={F%''}:textfile={OUT}/sub{i}.txt:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=12:x=(w-text_w)/2:y=h-170",
      "-c:v","libx264","-pix_fmt","yuv420p","-r","30","-c:a","aac","-t",str(total),str(OUT/f"part{i}.mp4")],check=True,capture_output=True)
    parts.append(f"file 'part{i}.mp4'")
    print(i,title,f"{total:.1f}s")
(OUT/"list.txt").write_text("\n".join(parts))
subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(OUT/"list.txt"),"-c","copy",str(OUT/"safetriage-demo.mp4")],check=True,capture_output=True)
print("done",OUT/"safetriage-demo.mp4")
