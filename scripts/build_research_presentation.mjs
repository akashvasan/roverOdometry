// Build the chronological research talk and complete graph appendix.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const runtime = process.env.ROVER_RUNTIME_ROOT ?? '/Users/akashvasan/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const skill = process.env.ROVER_PRESENTATION_SKILL ?? '/Users/akashvasan/.codex/plugins/cache/openai-primary-runtime/presentations/26.909.22227/skills/presentations';
process.env.RUNTIME_NODE_MODULES ??= path.join(runtime, 'node/node_modules');
const require = createRequire(path.join(runtime, 'node/package.json'));
const { Presentation, PresentationFile, FileBlob } = require('@oai/artifact-tool');
const { finalizePresentation, resolvePresentationFont } = await import(pathToFileURL(path.join(skill, 'container_tools/artifact_tool_utils.mjs')));
const font = resolvePresentationFont({fontFamily:'Arial'});
const build = path.join(root, '.cache/research-presentation');
await fs.mkdir(build, {recursive:true});
const imported = await PresentationFile.importPptx(await FileBlob.load(path.join(root, 'output/presentations/Trajectory_Families.pptx')));
const proto = imported.toProto();
// Relocate the trajectory legend and units away from the bottom corners.
proto.slides[0].elements = proto.slides[0].elements.filter(element => {
  const value=(element.paragraphs??[]).flatMap(p=>p.runs??[]).map(r=>r.text??'').join('');
  return !value.startsWith('Green: start') && !value.startsWith('Horizontal: x');
});
const p = Presentation.load(proto);
const gallery = p.slides.getItem(0);
const entries = [];
const used = new Map();
const cropRepairs = [];
const ink = '#111827', muted = '#475569', blue = '#2563EB';

function text(s, value, x, y, w, h, size=32, color=ink, bold=false) {
  const t=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  t.text=value;
  t.text.style={typeface:font,fontSize:size,color,bold,autoFit:'none'};
  return t;
}
function add(title, stage, seconds, narration, source) {
  const s=p.slides.add({width:1920,height:1080});
  s.background.fill='#FFFFFF';
  const number=entries.length+1;
  text(s,title,60,35,1800,90,56,ink,true);
  text(s,stage,60,139,1790,42,27,muted);
  const note=(seconds ? `Timing: ${seconds} seconds. Main talk.\n\n` : 'Appendix. Use for questions only.\n\n')+narration+'\n\nSource: '+source;
  s.speakerNotes.textFrame.setText(note);
  entries.push({number,title,stage,seconds:seconds??0,source,notes:note});
  return s;
}
async function graph(s, file, x=80,y=205,w=1760,h=785,crop) {
  const bytes=await fs.readFile(path.join(root,file));
  const iw=bytes.readUInt32BE(16), ih=bytes.readUInt32BE(20);
  const cw=iw*(1-(crop?.left??0)-(crop?.right??0));
  const ch=ih*(1-(crop?.top??0)-(crop?.bottom??0));
  const scale=Math.min(w/cw,h/ch), width=cw*scale,height=ch*scale;
  s.images.add({blob:new Uint8Array(bytes),contentType:'image/png',alt:file,
    fit:crop?'cover':'contain',...(crop?{crop}:{}),
    position:{left:x+(w-width)/2,top:y+(h-height)/2,width,height}});
  const n=entries.length;
  if(crop) cropRepairs.push({slide:n,crop});
  used.set(file,[...(used.get(file)??[]),n]);
}
text(gallery,'Green: start     Red: finish     Axes: x and y (m)     Individual panel limits',60,163,1800,28,22,muted);
let s=p.slides.add({width:1920,height:1080});
s.background.fill='#FFFFFF';
text(s,'Rover localization\nwhen sensors disagree',100,330,1720,230,82,ink,true);
text(s,'Akash Vasan',110,635,1700,75,42,muted);
const openingNotes='Timing: 10 seconds. Main talk.\n\nI am Akash Vasan. This project studies how a rover can estimate its motion when its sensors become unreliable.';
s.speakerNotes.textFrame.setText(openingNotes);
entries.push({number:1,title:'Rover localization when sensors disagree',stage:'Akash Vasan',seconds:10,source:'',notes:openingNotes});

s=p.slides.add({width:1920,height:1080});
s.background.fill='#FFFFFF';
text(s,'How should a rover change its trust\nwhen sensor quality changes?',100,345,1720,250,76,ink,true);
const questionNotes='Timing: 20 seconds. Main talk.\n\nImagine the wheels spinning while the rover barely moves. The wheel sensor reports motion, but another sensor may disagree. Which measurement should the rover trust, and how should that trust change during the drive? That is the main question behind this project.';
s.speakerNotes.textFrame.setText(questionNotes);
entries.push({number:2,title:'How should a rover change its trust when sensor quality changes?',stage:'Research question',seconds:20,source:'README.md; src/rover_odometry/sensors.py',notes:questionNotes});

s=add('Why rover position estimates drift',
  'Odometry estimates position and heading by accumulating motion measurements',40,
  'The practical problem is keeping track of where the rover is and which way it faces. Odometry builds that estimate from small measurements of movement. Wheel slip can make the wheels report more travel than the rover actually makes. Visual measurements can become noisy or disappear, and gyro bias can distort the estimate of a turn. Those errors accumulate into a wrong path. Fixed confidence can keep giving a faulty sensor too much influence. We test whether changing wheel and visual confidence during a drive reduces that drift. The estimator receives no ground-truth corrections while driving.',
  'README.md, baseline and Update 2 descriptions; src/rover_odometry/sensors.py; src/rover_odometry/estimators.py. The displayed failure modes describe the simulated sensor model.');
text(s,'Wheel slip',90,295,470,70,43,ink,true);
text(s,'Wheel rotation can overstate actual travel.',620,300,1210,90,37,muted);
text(s,'Visual degradation',90,455,500,70,43,ink,true);
text(s,'Motion estimates become noisy or unavailable.',620,460,1210,90,37,muted);
text(s,'Gyro bias',90,615,470,70,43,ink,true);
text(s,'Small errors in turning accumulate over time.',620,620,1210,90,37,muted);
text(s,'Fixed confidence can keep trusting a bad measurement.',90,810,1740,90,46,blue,true);
text(s,'Our test: can adapting wheel and visual confidence reduce position drift?',90,935,1740,80,33,ink);

s=add('How we generate the reference path','Update 1: define the motion, then calculate the true position',35,
  'We generate the reference path from a motion recipe. Forward speed varies around 0.46 meters per second, while a changing turn rate and deliberate steering intervals produce left and right turns. Every 0.05 seconds, we update the heading and move the rover forward using the heading halfway through the step. Over 60 seconds, that produces 1,201 known positions and headings. Later, we expand this recipe to ten motion families and vary their parameters with reproducible random seeds.',
  'src/rover_odometry/simulation.py, generate_ground_truth and _motion_profile; src/rover_odometry/config.py, SimulationConfig. Seeded family variations scale speed and turn rate by 0.85–1.15, vary phase by ±0.3 rad and timing shift by ±0.025 of duration where the profile uses those parameters. The original unseeded reference path is deterministic.');
text(s,'1. Define the motion',90,285,570,70,43,ink,true);
text(s,'Vary forward speed around 0.46 m/s.\nUse left and right steering intervals.',710,290,1120,135,37,muted);
text(s,'2. Integrate each step',90,485,570,70,43,ink,true);
text(s,'Update heading from turn rate.\nMove forward using the heading halfway through the step.',710,490,1120,150,35,muted);
text(s,'3. Keep the reference',90,715,570,70,43,ink,true);
text(s,'Record x, y and heading for 60 seconds.\nSampling every 0.05 s gives 1,201 points.',710,720,1120,140,37,muted);
text(s,'Later: ten motion families with seeded variations in speed and steering',90,940,1740,70,32,blue,true);

s=add('How we create imperfect sensor measurements','Update 1: add configured synthetic errors to the true motion',35,
  'Once we know the true motion, we synthesize what each sensor would report. Wheel readings receive a small scale error and Gaussian noise. The gyro receives Gaussian noise plus a constant bias sampled once per run. Noise changes at each sample, whereas that bias shifts the gyro readings throughout the run. A fixed random seed makes the experiment repeatable. Both estimators receive the same generated measurements. We use the true path to measure error, without giving the estimator truth corrections during the drive.',
  'results/update1/sensor_measurements.png; src/rover_odometry/sensors.py, simulate_sensors; src/rover_odometry/config.py, SensorConfig; README.md. Nominal wheel speed noise standard deviation 0.018 m/s, wheel speed scale error 0.008, gyro noise standard deviation 0.008 rad/s, gyro bias sampled from N(0.012, 0.003²) rad/s. Ground truth initializes and evaluates the estimators.');
text(s,'Wheel readings',75,295,550,60,40,ink,true);
text(s,'True motion + scale error\n+ Gaussian noise',75,375,550,115,33,muted);
text(s,'Gyro readings',75,565,550,60,40,ink,true);
text(s,'True turn rate + fixed bias\n+ Gaussian noise',75,645,550,115,33,muted);
text(s,'Noise varies each sample.\nBias persists across the run.',75,825,550,115,31,blue,true);
await graph(s,'results/update1/sensor_measurements.png',650,195,1205,800);

s=add('Wheel–IMU fusion improved the first baseline','Update 1: wheel odometry compared with a Kalman filter',40,
  'The first implementation compared wheel-only odometry with a filter that fused wheel and inertial measurements. The trajectory plot shows the estimate staying closer to the known path, and the error plot shows how the difference accumulates over time. Position root-mean-square error dropped from about 0.628 meters to 0.217 meters in this development run, a reduction of roughly 65 percent. This was a single seeded run used while developing the baseline. It established that fusion could help, but it did not yet establish robustness to changing sensor reliability.',
  'results/update1/metrics.json; trajectory_comparison.png; position_error.png. ATE means position RMSE against ground truth.');
await graph(s,'results/update1/trajectory_comparison.png',65,205,900,640);
await graph(s,'results/update1/position_error.png',980,205,875,640);
text(s,'0.628 m wheel only',90,890,800,65,43,muted);
text(s,'0.217 m wheel + IMU',1010,890,800,65,43,blue,true);

s=add('How we simulate sensor failures','Update 2: inject timed disturbances into the measurements',45,
  'Next we added simulated visual odometry, then imposed failures during selected parts of the drive. From 15 to 27 seconds, wheel slip scales the wheel readings upward. Visual degradation adds noise and bias, randomly drops measurements, and lowers the simulated quality signal. Inertial degradation adds noise and a growing bias during its interval. We test each failure separately and in combination, alongside nominal operation. The simulator knows these intervals, but the estimator does not. It must respond to measurement disagreement and the available visual quality signal. These are synthetic measurements, not processed camera images.',
  'results/update2/sensor_degradation.png; src/rover_odometry/sensors.py; src/rover_odometry/config.py, scenario_config. At severity 1: wheel slip coefficients 0.32 velocity and 0.22 yaw rate with a shaped profile; visual noise standard deviations ×6, dropout probability 0.45, biases +0.055 m/s and −0.030 rad/s; IMU noise standard deviation ×5 and bias ramp up to 0.018 rad/s within the interval. Interval fractions: wheel 0.25–0.45, visual 0.42–0.72, IMU 0.55–0.85. Visual quality is synthetic.');
text(s,'Wheel slip: 15–27 s',75,280,600,65,38,ink,true);
text(s,'Scale the wheel readings.',75,355,600,70,32,muted);
text(s,'Vision: 25.2–43.2 s',75,485,600,65,38,ink,true);
text(s,'Add noise and bias.\nRandomly drop measurements.',75,560,600,120,32,muted);
text(s,'IMU: 33–51 s',75,735,600,65,38,ink,true);
text(s,'Add noise and a growing bias.',75,810,600,85,32,muted);
text(s,'Failure schedule hidden\nfrom the estimator',75,935,600,90,30,blue,true);
await graph(s,'results/update2/sensor_degradation.png',680,195,1175,800);

s=add('Adaptive confidence kept the estimate closer','Update 2: one combined-degradation run',55,
  'Here are the four estimators on the same simulated drive: wheel only, wheel with inertial fusion, fixed wheel–inertial–visual fusion, and the adaptive version. The important comparison is between the last two because they receive the same sensors. Adding a measurement does not automatically help if the filter trusts it too much during a failure. In this example, the fixed three-sensor filter drifts substantially away from the true path. The adaptive filter stays much closer. Position RMSE falls from 2.609 meters to 0.643 meters. That is a useful illustration of the mechanism, but it is still one seeded example. The next step was to test whether the advantage survives repeated trials.',
  'results/update2/metrics.json; results/update2/trajectory_comparison.png. Seed 7, combined scenario.');
text(s,'Fixed confidence',75,345,455,55,33,muted);
text(s,'2.609 m',75,410,455,110,76,ink,true);
text(s,'Adaptive confidence',75,615,455,55,33,muted);
text(s,'0.643 m',75,680,455,110,76,blue,true);
text(s,'Position RMSE',75,835,455,45,28,muted);
await graph(s,'results/update2/trajectory_comparison.png',555,195,1300,800);

s=add('The filter reduced trust in suspicious measurements','Update 2: residuals and visual quality control confidence',45,
  'These diagnostics explain what the adaptive filter is doing. It checks how measurements disagree with its prediction, and it also uses the simulated visual quality signal. When those signals suggest a measurement is unreliable, the filter raises the corresponding measurement covariance. In plain language, higher covariance means less trust. Smoothing keeps the response from changing abruptly at every sample. This implementation adapts wheel and visual confidence. It does not directly adapt the inertial measurement, which will matter when we interpret the results.',
  'results/update2/adaptive_diagnostics.png; src/rover_odometry/estimators.py.');
await graph(s,'results/update2/adaptive_diagnostics.png',60,195,1800,760);
text(s,'Higher measurement covariance means less trust',240,956,1450,50,34,blue,true);

s=add('The benefit persisted across 500 trials','Repeated trials: 100 runs for each of five sensor conditions',45,
  'We then ran a Monte Carlo study: 100 trials for each of the five conditions. Within a trial, the competing estimators receive the same measurements, so the comparison is paired. The adaptive method again improves performance when wheel or visual measurements degrade. It changes little in nominal operation and under inertial degradation alone, consistent with what the code actually adapts. This made the result more convincing than the single demonstration. But these trials still used the original motion profile. We needed to ask whether the benefit depended on that particular path.',
  'results/monte_carlo/summary.json; ate_summary.png; trial_metrics.csv.');
await graph(s,'results/monte_carlo/ate_summary.png');

// The original native scatter charts retain their workbook data and formatting.
gallery.moveTo(10);
const galleryNotes='Timing: 45 seconds. Main talk.\n\nWe expanded the simulator to ten motion families, shown here as generated ground-truth paths. They include straighter motion, sustained and alternating turns, stopping and starting, and changes in speed. Each path lasts 60 seconds. The final study uses 100 trials for every combination of ten families and five sensor conditions, giving 5,000 paired trials. We kept the adaptive parameters fixed throughout this evaluation. These examples are nominal trial zero, selected without looking at estimator performance. The stopping behavior is temporal, so its timing is not visible from the spatial curve alone.\n\nSource: results/trajectory_gallery/trajectories.json; results/motion_generalization/run_manifest.json. The native charts display every fourth sample, including both endpoints, with six decimal places. Full-precision source positions remain in the JSON.';
gallery.speakerNotes.textFrame.setText(galleryNotes);
entries.push({number:11,title:'Ten motion families expanded the test',stage:'Expanded study: 5,000 paired trials',seconds:45,source:'results/trajectory_gallery/trajectories.json',notes:galleryNotes});

s=add('Adaptive fusion reduced error in the expanded study','Final study: 10 motion families × 5 conditions × 100 trials',55,
  'This is the expanded result, pooled across all ten motion families. The clearest benefits remain in the conditions that affect wheel and visual measurements. Mean paired percentage improvement over fixed three-sensor fusion is about 46 percent for wheel slip, 85 percent for visual degradation, and 69 percent for the combined condition. Nominal and inertial-only differences remain small. These percentages average the improvement within each matched trial. They are a different calculation from dividing the overall average errors. The bars show the average errors for all four methods. The pattern agrees with the mechanism, while the next plot checks whether pooling hides weak motion families.',
  'results/motion_generalization/summary.json; ate_summary.png. Mean paired relative ATE improvements: 45.7433%, 85.2748%, 69.2605%.');
await graph(s,'results/motion_generalization/ate_summary.png',60,200,1800,740);
text(s,'Mean paired improvement: 46% wheel slip     85% visual     69% combined',100,950,1740,55,33,blue,true);

s=add('The benefit held across all ten motion families','Final study: fixed versus adaptive fusion in each family and condition',65,
  'Each row here is a motion family and each column is a sensor condition. The cells report the average paired percentage improvement in position error over the fixed three-sensor filter. Positive values favor adaptation. For wheel slip, visual degradation, and the combined condition, every tested family improves. The paired absolute-error confidence intervals also stay on the improvement side for all thirty of those family-condition combinations. Nominal and inertial-only cells sit near zero, and one inertial-only cell is slightly negative. That is consistent with the limited scope of the adaptation. The conclusion is that the benefit spans the tested motion families. This study does not establish performance on unseen motion distributions or on a real rover.',
  'results/motion_generalization/generalization_heatmap.png; summary.json. Confidence intervals use 2,000 paired bootstrap resamples within each family-condition cell, unadjusted for multiple comparisons.');
await graph(s,'results/motion_generalization/generalization_heatmap.png',60,190,1190,815);
text(s,'Consistent gains',1300,330,550,70,44,blue,true);
text(s,'Wheel slip\nVisual degradation\nCombined failures',1300,425,550,190,37,ink);
text(s,'Little change',1300,700,550,65,41,muted,true);
text(s,'Nominal operation\nInertial degradation alone',1300,785,550,120,33,muted);

s=add('What the study establishes','Adaptive confidence helped when wheel and visual sensors became unreliable',40,
  'Across all 5,000 paired trials, pooled mean position error falls from 0.952 meters with fixed confidence to 0.337 meters with adaptation. That is about a 65 percent reduction in the pooled means. The benefit spans the ten tested motion families. The limits are also clear: we used simulated sensors, one degradation severity, and no direct adaptation of the inertial sensor. The next experiments should vary severity and use real recorded measurements. The central result is that changing sensor confidence during a drive can materially improve localization in this controlled setting.',
  'results/motion_generalization/summary.json and run_manifest.json. Pooled fixed mean ATE 0.9520261 m, adaptive 0.3374279 m, ratio-of-means reduction 64.5569%.');
text(s,'0.952 m',100,290,760,130,96,ink,true);
text(s,'Fixed confidence',110,445,760,65,37,muted);
text(s,'0.337 m',1030,290,760,130,96,blue,true);
text(s,'Adaptive confidence',1040,445,760,65,37,muted);
text(s,'65% lower pooled mean position error',105,625,1700,90,57,blue,true);
text(s,'Scope: simulated sensors, ten motion families, one degradation severity',105,800,1710,70,32,muted);
text(s,'Next: vary severity and evaluate real sensor recordings',105,905,1710,60,32,ink);

s=p.slides.add({width:1920,height:1080});
s.background.fill='#FFFFFF';
text(s,'Thank you',100,390,1700,150,108,ink,true);
text(s,'Questions?',110,590,1700,75,44,muted);
const closingNotes='Timing: 10 seconds. Closing.\n\nThank you. I would be happy to take questions.';
s.speakerNotes.textFrame.setText(closingNotes);
entries.push({number:15,title:'Thank you',stage:'Closing',seconds:10,source:'',notes:closingNotes});

// Each original graph appears once, except tall multi-panel figures, whose
// condition panels occupy separate slides while retaining the original PNG.
const labels={ate_summary:'Error by sensor condition',ate_by_family:'Error by motion family',
  generalization_heatmap:'Paired improvement by family and condition',
  yaw_error:'Heading error over time',error_comparison:'Position and heading error over time'};
async function appendix(file,stage,title) {
  const slide=add(title,stage,null,
    'Supplementary graph from this development stage. Read the units and legend on the original figure. These results belong to the indicated run and should not be mixed with the final 100-trial-per-cell study.',file);
  await graph(slide,file);
}
await appendix('results/update1/yaw_error.png','Update 1: single development run',labels.yaw_error);
await appendix('results/update2/error_comparison.png','Update 2: single combined-degradation run',labels.error_comparison);
const conditions=['Nominal','Wheel slip','Visual degradation','Inertial degradation','Combined'];
async function panelSlides(dir,stage,count=5) {
  const file=`results/${dir}/ate_by_family_condition.png`;
  // Boundaries lie in the blank space between source panels. The first and last
  // panels retain the original outer margins. The complete source stays embedded.
  const bounds=count===5 ? [0,0.219,0.414,0.607,0.802,1] : [0,0.513,1];
  for(let i=0;i<count;i++) {
    const label=count===5?conditions[i]:['Nominal','Combined'][i];
    const slide=add(`Fixed and adaptive error: ${label.toLowerCase()}`,stage,null,
      `This is the ${label.toLowerCase()} panel of the original family-by-condition figure. Error bars show ±1.96 standard errors, as labeled in the original. These are separate-estimator mean intervals, not the paired bootstrap confidence intervals for their difference.`,file);
    await graph(slide,file,65,250,1790,620,{left:0,right:0,top:bounds[i],bottom:1-bounds[i+1]});
    text(slide,'Mean position error by motion family. Error bars: ±1.96 SE.',100,925,1700,50,31,muted);
  }
}
for(const [dir,stage,count] of [
  ['motion_generalization','Final study: 100 trials per family and condition',5],
  ['motion_generalization_validation50','Validation run: 50 trials per family and condition',5],
  ['motion_generalization_pilot','Pilot: 2 trials per cell, 2 motion families, 2 conditions',2]]) {
  for(const name of ['ate_summary','ate_by_family','generalization_heatmap']) {
    const file=`results/${dir}/${name}.png`;
    if(!used.has(file)) await appendix(file,stage,labels[name]);
  }
  await panelSlides(dir,stage,count);
  const repDir=path.join(root,'results',dir,'representatives');
  for(const name of (await fs.readdir(repDir)).filter(x=>x.endsWith('.png')).sort()) {
    const title=name.replace('.png','').replaceAll('_',' ').replace(/^./,x=>x.toUpperCase());
    await appendix(`results/${dir}/representatives/${name}`,stage,`Representative drive: ${title.toLowerCase()}`);
  }
}

// Account for identical regression-check plots by content, rather than repeating
// them in the talk. The coverage manifest maps every source PNG to its slide(s).
const hashes=new Map();
for(const [file,slides] of used) {
  const hash=crypto.createHash('sha256').update(await fs.readFile(path.join(root,file))).digest('hex');
  hashes.set(hash,{file,slides});
}
const coverage=[];
async function inventory(dir) {
  for(const ent of await fs.readdir(path.join(root,dir),{withFileTypes:true})) {
    const file=`${dir}/${ent.name}`;
    if(ent.isDirectory()) { if(file!=='results/trajectory_gallery') await inventory(file); }
    else if(file.endsWith('.png')) {
      const hash=crypto.createHash('sha256').update(await fs.readFile(path.join(root,file))).digest('hex');
      const match=hashes.get(hash);
      if(!match) throw new Error(`Uncovered scientific graph: ${file}`);
      coverage.push({file,sha256:hash,slides:match.slides,embeddedSource:match.file});
    }
  }
}
await inventory('results');
const duration=entries.slice(0,15).reduce((sum,x)=>sum+x.seconds,0);
if(duration!==585 || entries.length!==52) throw new Error(`Unexpected talk structure: ${entries.length} slides, ${duration} seconds`);
const candidate=path.join(build,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(candidate);
const cropsPath=path.join(build,'crops.json');
await fs.writeFile(cropsPath,JSON.stringify(cropRepairs));
execFileSync(path.join(runtime,'python/bin/python3'),[
  path.join(root,'scripts/preserve_trajectory_chart_parts.py'),
  path.join(root,'output/presentations/Trajectory_Families.pptx'),candidate,cropsPath],{stdio:'inherit'});
const final=process.env.ROVER_DECK_OUTPUT ?? path.join(root,'output/presentations/Rover_Odometry_Research_Final_v4.pptx');
await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,
  explicitTotalSlideCount:entries.length,requiredNativeChartOwnerSlides:[11],
  pythonExecutable:path.join(runtime,'python/bin/python3'),
  integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','18288000,10287000','--validate-heading-fit'],
  fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
  receiptPath:path.join(build,`${path.basename(final)}.validation.json`)});
await fs.writeFile(path.join(root,'output/presentations/Rover_Odometry_Research_manifest.json'),JSON.stringify({
  mainSlides:15,researchSlides:14,closingSlides:1,appendixSlides:entries.length-15,mainTalkSeconds:duration,
  uniqueScientificGraphs:hashes.size,sourceGraphFiles:coverage.length,slides:entries,graphCoverage:coverage},null,2)+'\n');
console.log(final);
