"""Render a captioned 155-second research demo from verified simulation outputs.

No synthetic narration is generated. The accompanying script is for the author.
Run from the repository root: python3 scripts/build_short_demo.py
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import subprocess
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/demo"
CACHE = ROOT / ".cache/demo"
W, H, FPS, DURATION = 1920, 1080, 20, 155
INK = "#152338"
MUTED = "#536176"
BLUE = "#2466cb"
RED = "#bb3f53"
LIGHT = "#edf2f8"
GRID = "#dce3ed"
WHITE = "#ffffff"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
MONO = "/System/Library/Fonts/Menlo.ttc"

CAPTIONS = [
 (0,10,"Can changing sensor confidence help a rover track its position? This software demo compares fixed and adaptive fusion in simulation."),
 (10,17,"We define speed and steering, then integrate them into a known path: sixty seconds, sampled twenty times per second."),
 (17,25,"We add noise, bias, and scheduled failures. During the drive, neither filter receives the true path or failure schedule."),
 (25,33,"Here is the command and captured output from a fresh combined-fault run. The seed makes this example reproducible."),
 (33,40,"Both filters receive identical sensor readings. The adaptive version changes the weights assigned to wheel and visual measurements."),
 (40,55,"Watch the sixty-second replay. Black is the true path, red is fixed fusion, and blue is adaptive fusion. Initially, both estimates stay close."),
 (55,65.2,"At fifteen seconds, simulated wheel slip begins. The adaptive filter detects disagreement and reduces its trust in wheel measurements."),
 (65.2,73,"Visual degradation now adds noise, bias, and missing measurements. The adaptive filter uses sensor disagreement and the simulated visual-quality signal."),
 (73,83.2,"The gyro also becomes noisier and develops extra bias. This version adapts wheel and visual confidence, but does not directly adapt gyro confidence."),
 (83.2,91,"As vision recovers, its covariance multiplier returns toward normal. The adaptive estimate has accumulated less position error in this example."),
 (91,100,"All injected faults have ended. Earlier position errors remain: reducing further drift does not automatically correct the entire estimated path."),
 (100,108,"For this one drive, position root-mean-square error falls from two point six zero nine meters to zero point six four three meters."),
 (108,116,"A single example is not enough. We also compare the methods across repeated trials with different random measurements and motion variations."),
 (116,128,"The main study includes five thousand paired trials: ten motion families, five sensor conditions, and one hundred trials per combination. Settings remain fixed."),
 (128,141,"Pooled mean position error falls from zero point nine five two to zero point three three seven meters, a sixty-four point six percent reduction in pooled means."),
 (141,155,"The benefit is strongest under wheel and visual degradation. Next steps are broader failure tests, direct gyro fault handling, and real rover data. These are simulation results."),
]

def font(size, bold=False, mono=False):
    return ImageFont.truetype(MONO if mono else BOLD if bold else FONT, size)

FONTS = {}
def f(size, bold=False, mono=False):
    key=(size,bold,mono)
    if key not in FONTS: FONTS[key]=font(*key)
    return FONTS[key]

def txt(draw, xy, text, size=32, color=INK, bold=False, anchor=None, mono=False):
    draw.text(xy, text, font=f(size,bold,mono), fill=color, anchor=anchor)

def wrap(draw,text,size,width,bold=False):
    lines=[]; line=""
    for word in text.split():
        candidate=(line+" "+word).strip()
        if draw.textlength(candidate,font=f(size,bold))>width and line:
            lines.append(line); line=word
        else: line=candidate
    if line: lines.append(line)
    return lines

def paragraph(draw,xy,text,size=34,width=1600,color=MUTED,bold=False,spacing=1.35):
    x,y=xy
    for line in wrap(draw,text,size,width,bold):
        txt(draw,(x,y),line,size,color,bold); y+=size*spacing
    return y

def card(draw,box,title,body,accent=BLUE):
    x,y,x2,y2=box
    draw.rounded_rectangle(box,20,fill=LIGHT)
    draw.rounded_rectangle((x,y,x+7,y2),3,fill=accent)
    txt(draw,(x+30,y+26),title,34,accent,True)
    paragraph(draw,(x+30,y+85),body,31,x2-x-60)

def base(title,subtitle):
    im=Image.new("RGB",(W,H),WHITE); d=ImageDraw.Draw(im)
    txt(d,(72,40),"ROVER ODOMETRY  /  SOFTWARE DEMO",23,MUTED,True)
    txt(d,(1848,40),"Akash Vasan",25,MUTED,anchor="ra")
    txt(d,(72,100),title,53,INK,True)
    txt(d,(74,173),subtitle,28,MUTED)
    d.line((72,224,1848,224),fill=GRID,width=2)
    return im

def decorate(im,t):
    d=ImageDraw.Draw(im)
    d.rectangle((0,947,W,H),fill=INK)
    caption=caption_text(next(c for a,b,c in CAPTIONS if a<=t<b))
    lines=wrap(d,caption,31,1740)
    assert len(lines)<=3, caption
    y=961+(110-37*len(lines))/2
    for line in lines:
        txt(d,(W/2,y),line,31,WHITE,anchor="ma"); y+=37
    d.rectangle((0,1074,int(W*t/DURATION),1079),fill=BLUE)
    return im

def caption_text(text):
    replacements={"two point six zero nine meters":"2.609 m", "zero point six four three meters":"0.643 m",
                  "zero point nine five two":"0.952", "zero point three three seven meters":"0.337 m",
                  "sixty-four point six percent":"64.6%", "five thousand paired trials":"5,000 paired trials"}
    for words,digits in replacements.items(): text=text.replace(words,digits)
    return text

def axes(draw,box,xlim,ylim,xticks,yticks,xlabel,ylabel):
    l,t,r,b=box
    def point(x,y):
        return (l+(x-xlim[0])/(xlim[1]-xlim[0])*(r-l), b-(y-ylim[0])/(ylim[1]-ylim[0])*(b-t))
    for x in xticks:
        px,_=point(x,ylim[0]); draw.line((px,t,px,b),fill=GRID,width=1)
        txt(draw,(px,b+14),f"{x:g}",22,MUTED,anchor="ma")
    for y in yticks:
        _,py=point(xlim[0],y); draw.line((l,py,r,py),fill=GRID,width=1)
        txt(draw,(l-14,py),f"{y:g}",22,MUTED,anchor="rm")
    draw.rectangle(box,outline=GRID,width=2)
    txt(draw,((l+r)/2,b+47),xlabel,26,MUTED,anchor="ma")
    if ylabel: txt(draw,(l,t-38),ylabel,26,MUTED)
    return point

def build(data,summary,run_log):
    frames={}
    im=base("Can changing sensor confidence reduce rover drift?","Adaptive sensor confidence for planar rover odometry")
    d=ImageDraw.Draw(im)
    txt(d,(90,295),"Same measurements.",77,INK,True)
    txt(d,(90,395),"Different confidence.",77,BLUE,True)
    paragraph(d,(95,535),"A reproducible simulation of wheel slip, visual degradation, and gyro error.",43,1500)
    card(d,(90,710,900,880),"FIXED FUSION","Keeps assumed sensor noise constant.",RED)
    card(d,(950,710,1830,880),"ADAPTIVE FUSION","Changes wheel and visual measurement weights.")
    frames["intro"]=im

    im=base("Start with known motion. Then create imperfect sensors.","A controlled experiment with an exact reference path")
    d=ImageDraw.Draw(im)
    card(d,(80,280,610,600),"1  DEFINE MOTION","Vary speed and turn rate. Integrate every 0.05 seconds to generate 1,201 reference samples.")
    card(d,(695,280,1225,600),"2  SIMULATE SENSORS","Add noise, scale error, gyro bias, visual quality changes, and dropouts.")
    card(d,(1310,280,1840,600),"3  COMPARE FILTERS","Give both filters the same readings. Compare their estimates against truth.")
    for x in [645,1260]: txt(d,(x,405),"→",49,BLUE,anchor="mm")
    txt(d,(90,675),"Scheduled faults in the example",35,INK,True)
    for x,title,body,color in [(90,"Wheels","15–27 s  ·  slip","#a46a14"),(700,"Vision","25.2–43.2 s  ·  noise + dropout","#8354a8"),(1310,"Gyro","33–51 s  ·  noise + bias","#147f7d")]:
        txt(d,(x,750),title,36,color,True); paragraph(d,(x,805),body,30,540)
    txt(d,(90,900),"The failure schedule is used for evaluation, not supplied to the estimator.",28,MUTED)
    frames["setup"]=im

    im=base("Run one reproducible experiment","Actual command and captured output  ·  combined faults, severity 1, seed 7")
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((80,275,1840,850),22,fill=INK)
    command=["$ python3 scripts/run_update2.py \\","    --scenario combined --severity 1.0 --seed 7 \\","    --output .cache/demo/example"]
    y=310
    for line in command: txt(d,(120,y),line,29,"#9cc2ff",mono=True); y+=46
    # Display the genuine run output, excluding only the machine-specific full path.
    lines=run_log.splitlines()[1:]
    y+=32
    for line in lines: txt(d,(120,y),line,26,WHITE,mono=True); y+=37
    txt(d,(90,887),"This panel displays recorded output; the next scene replays the generated data.",28,MUTED)
    frames["run"]=im

    im=base("Watch the same drive through two estimators","60-second simulation replay at real time  ·  identical sensor inputs")
    d=ImageDraw.Draw(im)
    point=axes(d,(130,300,1000,870),(-1,28),(-3,16),range(0,26,5),range(0,16,5),"Position x (m)","")
    txt(d,(151,311),"Position y (m)",24,MUTED)
    paths={key:[point(x,y) for x,y in zip(data[key+"_x_m"],data[key+"_y_m"])] for key in ["truth","fixed_vo_ekf","adaptive_vo_ekf"]}
    d.line(paths["truth"],fill="#d8dee8",width=3)
    for x,label,col in [(160,"True path",INK),(420,"Fixed fusion",RED),(730,"Adaptive fusion",BLUE)]:
        d.line((x,260,x+45,260),fill=col,width=5); txt(d,(x+58,244),label,27,col)
    txt(d,(1110,260),"Faults active in the simulator",30,INK,True)
    for y,label,interval,col in [(320,"Wheel slip","15–27 s","#a46a14"),(380,"Visual degradation","25.2–43.2 s","#8354a8"),(440,"Gyro degradation","33–51 s","#147f7d")]:
        txt(d,(1110,y),label,30,col,True); txt(d,(1470,y),interval,26,MUTED)
    txt(d,(1110,520),"Covariance multiplier: higher = less trust",28,INK,True)
    cp=axes(d,(1160,610,1790,815),(0,60),(0,80),[0,15,30,45,60],[0,40,80],"Simulation time (s)","")
    for x,label,col in [(1190,"Wheel","#a46a14"),(1510,"Visual","#8354a8")]:
        d.line((x,575,x+32,575),fill=col,width=4); txt(d,(x+44,558),label,25,col)
    frames["replay"]=im

    im=base("One example: less accumulated position error","Combined-fault demonstration  ·  seed 7  ·  position RMSE over the entire drive")
    d=ImageDraw.Draw(im)
    for box,title,value,col in [((90,290,905,620),"FIXED FUSION","2.609 m",RED),((1015,290,1830,620),"ADAPTIVE FUSION","0.643 m",BLUE)]:
        x,y,x2,y2=box; d.rounded_rectangle(box,22,fill=LIGHT)
        txt(d,(x+40,y+35),title,35,col,True); txt(d,(x+40,y+115),value,105,col,True)
    paragraph(d,(95,705),"This run illustrates the mechanism. Repeated paired trials test whether the benefit persists.",44,1690,INK)
    txt(d,(95,870),"RMSE = root-mean-square position error. Lower is better.",30,MUTED)
    frames["example"]=im

    im=base("Does the improvement persist across different drives?","5,000 paired trials  =  10 motion families × 5 conditions × 100 trials")
    d=ImageDraw.Draw(im)
    txt(d,(80,260),"Mean position RMSE (m)",31,INK,True)
    txt(d,(1050,260),"Mean paired improvement by motion family (%)",29,INK,True)
    conditions=["nominal","wheel_slip","visual_degradation","imu_degradation","combined"]
    labels=["Nominal","Wheel slip","Visual","Gyro","Combined"]
    for j,(c,label) in enumerate(zip(conditions,labels)):
        y=350+j*91; txt(d,(85,y),label,28,INK)
        v=summary["conditions"][c]["estimators"]
        for k,key,col in [(0,"fixed_vo_ekf",RED),(1,"adaptive_vo_ekf",BLUE)]:
            val=v[key]["ate_rmse_m"]["mean"]; end=310+val/2.25*565
            d.rectangle((310,y+k*31,end,y+23+k*31),fill=col)
            txt(d,(end+12,y+k*31-3),f"{val:.3f}",24,col)
    for x,label,col in [(310,"Fixed",RED),(580,"Adaptive",BLUE)]:
        d.rectangle((x,820,x+28,842),fill=col); txt(d,(x+42,814),label,27,col)
    families=list(summary["condition_trajectory_family"])
    # Use the recorded family ordering rather than alphabetical reordering.
    families=json.loads((ROOT/"results/motion_generalization/run_manifest.json").read_text())["trajectory_families"]
    for j,label in enumerate(["Nom.","Wheel","Visual","Gyro","All"]): txt(d,(1338+j*94,315),label,23,INK,anchor="ma")
    for i,family in enumerate(families):
        y=360+i*45
        txt(d,(1280,y+19),family.replace("_"," ").capitalize(),24,INK,anchor="rm")
        for j,c in enumerate(conditions):
            val=summary["condition_trajectory_family"][family][c]["paired"]["relative_improvement_percent"]["mean"]
            frac=max(0,min(1,val/90)); col=tuple(int(a+(b-a)*frac) for a,b in zip((237,242,248),(36,102,203)))
            x=1294+j*94; d.rectangle((x,y,x+87,y+39),fill=col)
            label=f"{val:.2f}" if -.05<val<0 else f"{val:.1f}"
            txt(d,(x+43,y+20),label,23,WHITE if frac>.55 else INK,anchor="mm")
    txt(d,(1080,835),"Positive values favor adaptive fusion.",27,MUTED)
    d.rounded_rectangle((85,880,1830,930),12,fill=LIGHT)
    txt(d,(960,903),"Pooled means: 0.952 → 0.337 m   |   64.6% lower pooled mean error",31,BLUE,True,anchor="mm")
    frames["aggregate"]=im

    im=base("What this demo establishes","A controlled simulation result, with clear next steps")
    d=ImageDraw.Draw(im)
    txt(d,(90,295),"Adaptive wheel and visual confidence",57,INK,True)
    txt(d,(90,375),"reduced drift under the tested faults.",57,BLUE,True)
    card(d,(90,500,900,810),"CURRENT LIMITS","Synthetic sensors and quality. One fault severity. No direct gyro-confidence adaptation.",RED)
    card(d,(950,500,1830,810),"NEXT STEPS","Test broader failures, add gyro fault handling, and validate with real rover data.")
    txt(d,(90,870),"Code and results: github.com/akashvasan/roverOdometry  ·  devBranch",31,MUTED)
    frames["close"]=im

    def render(t):
        key="intro" if t<10 else "setup" if t<25 else "run" if t<40 else "replay" if t<100 else "example" if t<116 else "aggregate" if t<141 else "close"
        im=frames[key].copy()
        if key=="replay":
            d=ImageDraw.Draw(im); sim_t=t-40; index=min(len(data)-1,round(sim_t/.05))
            for name,col in [("truth",INK),("fixed_vo_ekf",RED),("adaptive_vo_ekf",BLUE)]:
                pts=paths[name][:index+1]
                if len(pts)>1: d.line(pts,fill=col,width=4)
                x,y=pts[-1]; d.ellipse((x-7,y-7,x+7,y+7),fill=col)
            txt(d,(1845,168),f"t = {sim_t:04.1f} s",31,BLUE,True,anchor="ra")
            for y,start,end,col in [(320,15,27,"#a46a14"),(380,25.2,43.2,"#8354a8"),(440,33,51,"#147f7d")]:
                active=start<=sim_t<=end
                d.rounded_rectangle((1680,y-3,1830,y+38),12,fill=col if active else LIGHT)
                txt(d,(1755,y+17),"ACTIVE" if active else "off",22,WHITE if active else MUTED,True,anchor="mm")
            for column,col in [("wheel_covariance_scale","#a46a14"),("visual_covariance_scale","#8354a8")]:
                pts=[cp(x,y) for x,y in zip(data["time_s"][:index+1],data[column][:index+1])]
                if len(pts)>1: d.line(pts,fill=col,width=3)
            _,top=cp(sim_t,80); px,_=cp(sim_t,0)
            d.line((px,610,px,815),fill=MUTED,width=1)
            errs=[math.hypot(data[name+"_x_m"][index]-data["truth_x_m"][index],data[name+"_y_m"][index]-data["truth_y_m"][index]) for name in ["fixed_vo_ekf","adaptive_vo_ekf"]]
            txt(d,(1110,898),f"Current error:  fixed {errs[0]:.2f} m  |  adaptive {errs[1]:.2f} m",26,INK)
        return decorate(im,t)
    return render

def timestamp(t,sep=","):
    ms=round(t*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--preview-only",action="store_true"); args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True); CACHE.mkdir(parents=True,exist_ok=True)
    source=CACHE/"example/trajectories.csv"
    if not source.exists():
        with (ROOT/".cache/demo_run.log").open("w") as log:
            subprocess.run(["python3","scripts/run_update2.py","--scenario","combined","--severity","1.0","--seed","7","--output",".cache/demo/example"],cwd=ROOT,stdout=log,check=True)
    metrics=json.loads((CACHE/"example/metrics.json").read_text())
    original=json.loads((ROOT/"results/update2/metrics.json").read_text())
    assert metrics["estimators"]==original["estimators"], "Reproduced example changed"
    data=np.genfromtxt(source,delimiter=",",names=True)
    summary=json.loads((ROOT/"results/motion_generalization/summary.json").read_text())
    assert summary["total_paired_trials"]==5000
    render=build(data,summary,(ROOT/".cache/demo_run.log").read_text())
    times=[4,20,30,40,56,68,78,88,97,104,132,149]
    for t in times: render(t).save(CACHE/f"preview-{t:03}.png")
    (OUT/"Rover_Odometry_Demo.srt").write_text("\n\n".join(f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{caption_text(text)}" for i,(a,b,text) in enumerate(CAPTIONS,1))+"\n")
    script=["ROVER ODOMETRY DEMO - NARRATION SCRIPT", "Duration: 2 minutes 35 seconds. Video has captions and intentionally no audio.",
            "Record in your own voice. Follow each time window; pause briefly after short sentences.",
            "This is an animated replay of computed outputs, not a live hardware recording.", ""]
    for a,b,text in CAPTIONS: script.extend([f"{timestamp(a,'.')[:-4]} - {timestamp(b,'.')[:-4]}",text,""])
    script.extend(["RECORDING AND SHARING", "1. Import Rover_Odometry_Demo.mp4 into your video editor and add a voice-over track.",
                   "2. Record the script while watching the video. Keep the 60-second replay timing intact.",
                   "3. Export as MP4, then upload to your preferred video host with view-only access.",
                   "4. Check the link in a signed-out browser before adding it to the paper.",
                   "5. The paper's demo-link exemption remains in place unless you choose to add a link."])
    (OUT/"Narration_Script.txt").write_text("\n".join(script)+"\n")
    audit={"duration_seconds":DURATION,"resolution":[W,H],"fps":FPS,"audio":"none; author will record narration", "example_reproduced_exactly":True,
           "example_seed":7,"example_scenario":"combined","aggregate_paired_trials":5000,
           "inputs":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source,ROOT/"results/motion_generalization/summary.json"]},
           "captions":[{"start":a,"end":b,"text":text} for a,b,text in CAPTIONS]}
    (OUT/"demo_manifest.json").write_text(json.dumps(audit,indent=2)+"\n")
    if args.preview_only:
        print("Preview frames and narration files ready.",flush=True); return
    command=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-vcodec","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(OUT/"Rover_Odometry_Demo.mp4")]
    proc=subprocess.Popen(command,stdin=subprocess.PIPE)
    try:
        for n in range(DURATION*FPS):
            proc.stdin.write(render(n/FPS).tobytes())
            if n%(FPS*10)==0: print(f"Rendered {n//FPS}/{DURATION} seconds",flush=True)
        proc.stdin.close()
        if proc.wait()!=0: raise RuntimeError("Video encoder failed")
    except BaseException:
        proc.kill(); proc.wait(); raise
    print(OUT/"Rover_Odometry_Demo.mp4",flush=True)

if __name__=="__main__": main()
