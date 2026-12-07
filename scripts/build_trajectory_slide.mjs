// Run with the bundled Node runtime and NODE_PATH-compatible local module link.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const runtime = process.env.ROVER_RUNTIME_ROOT ?? '/Users/akashvasan/.cache/codex-runtimes/codex-primary-runtime/dependencies';
process.env.RUNTIME_NODE_MODULES ??= path.join(runtime,'node/node_modules');
const skill = process.env.ROVER_PRESENTATION_SKILL ?? '/Users/akashvasan/.codex/plugins/cache/openai-primary-runtime/presentations/26.909.22227/skills/presentations';
const require = createRequire(path.join(runtime, 'node', 'package.json'));
const { Presentation, PresentationFile } = require('@oai/artifact-tool');
const { finalizePresentation, applyPresentationChartFont, resolvePresentationFont } = await import(
  pathToFileURL(path.join(skill, 'container_tools/artifact_tool_utils.mjs')));
const font = resolvePresentationFont({fontFamily: 'Arial'});
const data = JSON.parse(await fs.readFile(path.join(root, 'results/trajectory_gallery/trajectories.json'), 'utf8'));
const build = path.join(root, '.cache/trajectory-slide');
await fs.mkdir(build, {recursive: true});
const p = Presentation.create({slideSize: {width: 1920, height: 1080}});
const slide = p.slides.add();
slide.background.fill = '#FFFFFF';
function text(value, x, y, w, h, size, color='#172554', bold=false) {
  const s = slide.shapes.add({geometry: 'textbox', position: {left:x,top:y,width:w,height:h},
    fill:'none',line:{fill:'none',width:0}});
  s.text=value;
  s.text.style={typeface:font,fontSize:size,color,bold,autoFit:'none'};
}
text('Ten motion families expanded the test', 60, 35, 1800, 78, 58, '#111827', true);
text('Generated ground truth from the final study. Each path lasts 60 seconds.',60,120,1770,45,29,'#475569');
for (const [i,t] of data.trajectories.entries()) {
  const left = 50 + (i%5)*375;
  const top = i<5 ? 195 : 590;
  const title=t.family.replaceAll('_',' ').replace(/^./, c=>c.toUpperCase());
  text(title,left+8,top,350,42,28,'#111827',true);
  // Chart workbooks retain six decimal places; source JSON retains full precision.
  const xs=t.x_m.map(v=>Number(v.toFixed(6))), ys=t.y_m.map(v=>Number(v.toFixed(6)));
  const xmin=Math.min(...xs), xmax=Math.max(...xs), ymin=Math.min(...ys), ymax=Math.max(...ys);
  const rawSpan=Math.max(xmax-xmin,ymax-ymin)*1.22;
  const step=rawSpan>22 ? 10 : rawSpan>12 ? 5 : rawSpan>6 ? 2 : 1;
  const span=(Math.ceil(rawSpan/step)+1)*step;
  const cx=(xmin+xmax)/2, cy=(ymin+ymax)/2;
  const xlow=Math.floor((cx-span/2)/step)*step, ylow=Math.floor((cy-span/2)/step)*step;
  const indices=Array.from({length:Math.floor((xs.length-1)/4)+1},(_,k)=>k*4);
  const chart=slide.charts.add('scatter', {
    position:{left,top:top+46,width:350,height:330},
    hasLegend:false, scatterOptions:{style:'lineWithMarkers'},
    series:[
      {name:'Ground truth',xValues:indices.map(k=>xs[k]),values:indices.map(k=>ys[k]),
       line:{fill:'#2563EB',width:3},marker:{symbol:'none'}},
      {name:'Start',xValues:[xs[0]],values:[ys[0]],line:{fill:'none',width:0},
       fill:'#15803D',marker:{symbol:'circle',size:10}},
      {name:'Finish',xValues:[xs.at(-1)],values:[ys.at(-1)],line:{fill:'none',width:0},
       fill:'#DC2626',marker:{symbol:'circle',size:10}},
    ],
    xAxis:{visible:true,min:xlow,max:xlow+span,majorUnit:step,numberFormatCode:'0',
      textStyle:{typeface:font,fontSize:18,fill:'#64748B'},
      majorGridlines:{fill:'#E5E7EB',width:0.6},line:{fill:'#CBD5E1',width:0.8}},
    yAxis:{visible:true,min:ylow,max:ylow+span,majorUnit:step,numberFormatCode:'0',
      textStyle:{typeface:font,fontSize:18,fill:'#64748B'},
      majorGridlines:{fill:'#E5E7EB',width:0.6},line:{fill:'#CBD5E1',width:0.8}},
    chartFill:'#FFFFFF',chartLine:{fill:'none',width:0},plotAreaFill:'#FFFFFF',
    plotAreaLine:{fill:'none',width:0},
  });
  applyPresentationChartFont(chart,{fontFamily:font});
}
text('Green: start     Red: finish',60,1008,790,38,25,'#475569');
text('Horizontal: x (m)     Vertical: y (m)     Individual panel limits',900,1008,970,38,25,'#475569');
slide.speakerNotes.textFrame.setText(
  'Suggested placement: slide 8, after the original 500-trial study. Suggested speaking time: 45 seconds. '+
  'We initially repeated the same path with different sensor errors. We then expanded the test to these ten motion families. '+
  'They include near-straight travel, opposing turns, stopping and starting, speed changes, and a figure-eight-like path. '+
  'Each panel shows the recorded nominal trial 0 from the final experiment, selected without regard to estimator performance. '+
  'The full study varies trajectory parameters across trials. Each path lasts 60 seconds at 20 Hz. '+
  'Only every fourth position is displayed, including both endpoints, for 301 plotted points, rounded to six decimal places for the editable chart workbooks. The source JSON retains all 1201 positions at full precision. '+
  'Stop/go timing is a velocity property that an unmarked spatial path does not show directly. '+
  'Sources: results/motion_generalization/trial_metrics.csv; run_manifest.json; src/rover_odometry/simulation.py. '+
  data.trajectories.map(t=>`${t.family}: trajectory seed ${t.trajectory_seed}`).join('; '));
const candidate=path.join(build,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(candidate);
const preview=await p.export({slide,format:'png',scale:1});
await fs.writeFile(path.join(build,'preview.png'),new Uint8Array(await preview.arrayBuffer()));
const final=process.env.ROVER_SLIDE_OUTPUT ?? path.join(root,'output/presentations/Trajectory_Families.pptx');
await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,
  explicitTotalSlideCount:1,requiredNativeChartOwnerSlides:[1],materializeLiteralChartWorkbooks:true,
  pythonExecutable:path.join(runtime,'python/bin/python3'),
  integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','18288000,10287000','--validate-heading-fit'],
  fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
  receiptPath:path.join(build,'validation.json')});
console.log(final);
