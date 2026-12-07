import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const workspaceDir = "/Users/akashvasan/Desktop/roverOdometry";
const SKILL_DIR = "/Users/akashvasan/.codex/plugins/cache/openai-primary-runtime/presentations/26.909.22227/skills/presentations";
const RUNTIME_PYTHON = "/Users/akashvasan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3";
const TMP_DIR = path.join(workspaceDir, "tmp/update2_deck_build");
const FINAL_PPTX = path.join(workspaceDir, "output/presentations/Project_Update_2_final.pptx");
const referenceDeck = "/Users/akashvasan/Downloads/Project Update #1.pdf";

const { applyPresentationChartFont, makeNativeBulletParagraphs, finalizePresentation } = await import(
  pathToFileURL(path.join(SKILL_DIR, "container_tools/artifact_tool_utils.mjs")).href,
);

await fs.mkdir(TMP_DIR, { recursive: true });
await fs.mkdir(path.dirname(FINAL_PPTX), { recursive: true });

const W = 1280;
const H = 720;
const FONT = "Arial";
const BLACK = "#111111";
const BLUE = "#1687B8";
const GREEN = "#2A8A58";
const LIGHT_GREEN = "#EAF5EE";
const LIGHT_BLUE = "#EAF4FA";
const GRAY = "#6B6B6B";
const LIGHT_GRAY = "#F2F2F2";
const MID_GRAY = "#BDBDBD";
const RED = "#D94949";
const PURPLE = "#7C3AED";
const AMBER = "#D97706";

const summary = JSON.parse(
  await fs.readFile(path.join(workspaceDir, "results/monte_carlo/summary.json"), "utf8"),
);

const presentation = Presentation.create({ slideSize: { width: W, height: H } });

function addText(slide, text, left, top, width, height, opts = {}) {
  const box = slide.shapes.add({
    geometry: "textbox",
    position: { left, top, width, height },
    fill: "none",
    line: { fill: "none", width: 0 },
  });
  box.text = text;
  box.text.style = {
    typeface: FONT,
    fontSize: opts.fontSize ?? 25,
    bold: opts.bold ?? false,
    color: opts.color ?? BLACK,
    alignment: opts.align ?? "left",
    verticalAlignment: opts.valign ?? "top",
    autoFit: opts.autoFit ?? "shrinkText",
    ...(opts.italic ? { italic: true } : {}),
  };
  return box;
}

function addTitle(slide, title) {
  return addText(slide, title, 64, 38, 1152, 64, { fontSize: 42 });
}

function addFooter(slide, text) {
  addText(slide, text, 64, 684, 1152, 18, {
    fontSize: 10,
    color: GRAY,
    autoFit: "shrinkText",
  });
}

function addBullets(slide, items, left, top, width, height, opts = {}) {
  const box = slide.shapes.add({
    geometry: "textbox",
    position: { left, top, width, height },
    fill: "none",
    line: { fill: "none", width: 0 },
  });
  box.text = makeNativeBulletParagraphs(items, {
    marginLeftPoints: opts.marginLeftPoints ?? 18,
    hangingPoints: opts.hangingPoints ?? 9,
    spaceAfterPoints: opts.spaceAfterPoints ?? 14,
  });
  box.text.style = {
    typeface: FONT,
    fontSize: opts.fontSize ?? 25,
    color: opts.color ?? BLACK,
    autoFit: opts.autoFit ?? "shrinkText",
  };
  return box;
}

function addBox(slide, left, top, width, height, fill, line = MID_GRAY) {
  return slide.shapes.add({
    geometry: "rect",
    position: { left, top, width, height },
    fill,
    line: { fill: line, width: 1 },
  });
}

function addConnector(slide, left, top, width) {
  slide.shapes.add({
    geometry: "rect",
    position: { left, top, width, height: 4 },
    fill: "#9A9A9A",
    line: { fill: "none", width: 0 },
  });
  slide.shapes.add({
    geometry: "chevron",
    position: { left: left + width - 7, top: top - 6, width: 16, height: 16 },
    fill: "#9A9A9A",
    line: { fill: "none", width: 0 },
  });
}

async function addImage(slide, file, position, alt, fit = "contain") {
  const blob = await fs.readFile(file);
  return slide.images.add({ blob, contentType: "image/png", alt, fit, position });
}

function addNotes(slide, text) {
  slide.speakerNotes.textFrame.setText(text);
}

function styleTable(table, rows, columns) {
  table.borders.assign({ style: "solid", fill: MID_GRAY, width: 1 });
  for (let row = 0; row < rows; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const cell = table.getCell(row, column);
      cell.fill = row === 0 ? LIGHT_GRAY : "#FFFFFF";
      cell.text.style = {
        typeface: FONT,
        fontSize: row === 0 ? 17 : 16,
        bold: row === 0,
        color: BLACK,
        alignment: column === 0 ? "left" : "center",
        verticalAlignment: "middle",
        autoFit: "shrinkText",
      };
    }
  }
}

// Slide 1: cover
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addText(slide, "Project Update #2", 150, 245, 980, 92, {
    fontSize: 70,
    align: "center",
  });
  addText(slide, "Adaptive Multi-Sensor Odometry", 240, 348, 800, 45, {
    fontSize: 29,
    color: GREEN,
    align: "center",
  });
  addText(slide, "Akash Vasan", 300, 416, 680, 44, {
    fontSize: 31,
    color: "#555555",
    align: "center",
  });
  addNotes(slide, "This update covers the completed visual-odometry simulation, adaptive covariance logic, and the first 100 paired Monte Carlo trials for each test condition.");
}

// Slide 2: research question and current status
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Research Question");
  addText(
    slide,
    "Can dynamically changing the confidence assigned to wheel odometry and visual odometry reduce rover localization drift compared with conventional fixed-confidence sensor fusion during wheel slip or poor visual conditions?",
    64,
    150,
    1152,
    250,
    { fontSize: 35, valign: "middle" },
  );
  addBox(slide, 64, 470, 1152, 105, LIGHT_GREEN, "#B8DCC5");
  addText(
    slide,
    "Current status: four estimators evaluated across five sensing conditions with 100 paired trials per condition",
    95,
    496,
    1090,
    54,
    { fontSize: 27, bold: true, color: GREEN, align: "center", valign: "middle" },
  );
  addFooter(slide, "Research question carried forward from Project Update #1");
  addNotes(slide, "The research question remains unchanged from Project Update #1. The difference now is that the complete synthetic comparison and initial Monte Carlo evaluation are implemented.");
}

// Slide 3: implemented system
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Implemented System");
  const boxes = [
    { x: 72, w: 245, fill: LIGHT_BLUE, title: "Synthetic truth", body: "60 s planar trajectory\nRecorded degradation schedule" },
    { x: 355, w: 245, fill: "#F8F8F8", title: "Sensor measurements", body: "Wheel velocity and yaw\nIMU gyro\nVisual velocity, yaw, quality" },
    { x: 638, w: 255, fill: LIGHT_GREEN, title: "Four estimators", body: "Wheel-only\nWheel + IMU EKF\nFixed three-sensor EKF\nAdaptive three-sensor EKF" },
    { x: 931, w: 277, fill: "#FFF6E8", title: "Evaluation", body: "ATE and yaw error\nRecovery and failure rate\nPaired Monte Carlo trials" },
  ];
  for (const item of boxes) {
    addBox(slide, item.x, 180, item.w, 330, item.fill);
    addText(slide, item.title, item.x + 18, 205, item.w - 36, 45, {
      fontSize: 24,
      bold: true,
      color: item.title === "Four estimators" ? GREEN : BLACK,
      align: "center",
    });
    addText(slide, item.body, item.x + 22, 280, item.w - 44, 180, {
      fontSize: 21,
      align: "center",
      valign: "middle",
    });
  }
  addConnector(slide, 318, 340, 36);
  addConnector(slide, 601, 340, 36);
  addConnector(slide, 894, 340, 36);
  addText(slide, "Ground truth supports evaluation only. No estimator receives the true state or degradation masks.", 115, 560, 1050, 50, {
    fontSize: 23,
    bold: true,
    align: "center",
  });
  addFooter(slide, "Implementation: src/rover_odometry and scripts/run_update2.py");
  addNotes(slide, "Walk left to right. The simulator generates truth and independent measurements. Every estimator receives the same paired realization. Ground truth and imposed failure masks remain outside the estimator and support evaluation only.");
}

// Slide 4: baseline and test design
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Baselines and Test Conditions");
  const values = [
    ["Estimator", "Inputs", "Confidence", "Purpose"],
    ["Wheel-only", "Wheel", "No filter", "Dead-reckoning reference"],
    ["Wheel + IMU EKF", "Wheel + IMU", "Fixed", "Two-sensor baseline"],
    ["Fixed three-sensor EKF", "Wheel + IMU + VO", "Fixed", "Primary baseline"],
    ["Adaptive three-sensor EKF", "Wheel + IMU + VO", "Adaptive wheel and VO", "Proposed method"],
  ];
  const table = slide.tables.add({
    rows: 5,
    columns: 4,
    left: 70,
    top: 132,
    width: 1140,
    height: 300,
    values,
    columnWidths: [270, 250, 250, 370],
  });
  styleTable(table, 5, 4);
  for (let column = 0; column < 4; column += 1) {
    table.getCell(3, column).fill = LIGHT_BLUE;
    table.getCell(3, column).text.style = {
      typeface: FONT,
      fontSize: 16,
      bold: true,
      color: BLUE,
      alignment: column === 0 ? "left" : "center",
      verticalAlignment: "middle",
      autoFit: "shrinkText",
    };
    table.getCell(4, column).fill = LIGHT_GREEN;
    table.getCell(4, column).text.style = {
      typeface: FONT,
      fontSize: 16,
      bold: true,
      color: GREEN,
      alignment: column === 0 ? "left" : "center",
      verticalAlignment: "middle",
      autoFit: "shrinkText",
    };
  }
  addText(slide, "Reported reductions compare the adaptive three-sensor EKF against the fixed three-sensor EKF.", 85, 458, 1110, 44, {
    fontSize: 24,
    bold: true,
    color: BLUE,
    align: "center",
  });
  addText(slide, "Conditions: nominal, wheel slip, visual degradation, IMU degradation, and combined degradation", 86, 528, 1108, 44, {
    fontSize: 23,
    align: "center",
  });
  addFooter(slide, "Each condition uses identical trajectories and sensor realizations across estimators");
  addNotes(slide, "Clarify the baseline. The reported percentage reduction does not compare against no filtering. The primary baseline uses the same sensors, state, process model, and EKF as the adaptive estimator. Only covariance adaptation changes. Wheel-only is the unfiltered dead-reckoning reference.");
}

// Slide 5: one combined-degradation example
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Combined Degradation Example");
  await addImage(
    slide,
    path.join(workspaceDir, "results/update2/trajectory_comparison.png"),
    { left: 55, top: 118, width: 575, height: 455 },
    "Combined-degradation trajectory comparison for all four estimators",
  );
  await addImage(
    slide,
    path.join(workspaceDir, "results/update2/adaptive_diagnostics.png"),
    { left: 655, top: 118, width: 575, height: 455 },
    "Adaptive wheel and visual degradation scores and covariance multipliers",
  );
  addText(slide, "Trajectory response", 135, 585, 410, 32, { fontSize: 20, color: GRAY, align: "center" });
  addText(slide, "Online confidence response", 735, 585, 410, 32, { fontSize: 20, color: GRAY, align: "center" });
  addText(slide, "Seed 7: fixed ATE 2.609 m; adaptive ATE 0.643 m", 240, 631, 800, 34, {
    fontSize: 24,
    bold: true,
    color: GREEN,
    align: "center",
  });
  addFooter(slide, "Project figures: results/update2/trajectory_comparison.png and adaptive_diagnostics.png");
  addNotes(slide, "The left plot shows one combined-failure realization. The fixed three-sensor EKF follows the corrupted visual measurements, while adaptive fusion increases wheel covariance during slip and visual covariance during poor visual sensing. For this seed, ATE falls from 2.609 to 0.643 meters.");
}

// Slide 6: Monte Carlo results
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Monte Carlo Results");
  addText(slide, "Adaptive fusion reduces ATE when wheel or visual sensing degrades", 110, 98, 1060, 38, {
    fontSize: 24,
    bold: true,
    color: GREEN,
    align: "center",
  });
  const conditions = ["Nominal", "Wheel slip", "Visual degradation", "IMU degradation", "Combined"];
  const conditionKeys = ["nominal", "wheel_slip", "visual_degradation", "imu_degradation", "combined"];
  const fixedValues = conditionKeys.map((key) => Number(summary.conditions[key].estimators.fixed_vo_ekf.ate_rmse_m.mean.toFixed(3)));
  const adaptiveValues = conditionKeys.map((key) => Number(summary.conditions[key].estimators.adaptive_vo_ekf.ate_rmse_m.mean.toFixed(3)));
  const chart = slide.charts.add("bar", {
    position: { left: 68, top: 138, width: 1140, height: 397 },
    categories: conditions,
    series: [
      { name: "Fixed three-sensor EKF", values: fixedValues, fill: "#2E66E5", valuesFormatCode: "0.00" },
      { name: "Adaptive three-sensor EKF", values: adaptiveValues, fill: AMBER, valuesFormatCode: "0.00" },
    ],
    barOptions: { direction: "column", grouping: "clustered", gapWidth: 65 },
    hasLegend: true,
    legend: { position: "bottom", overlay: false, textStyle: { typeface: FONT, fontSize: 15, fill: BLACK } },
    xAxis: { textStyle: { typeface: FONT, fontSize: 14, fill: BLACK }, line: { style: "solid", fill: MID_GRAY, width: 1 } },
    yAxis: {
      title: { text: "Mean ATE RMSE (m)", textStyle: { typeface: FONT, fontSize: 15, fill: BLACK } },
      min: 0,
      max: 2.4,
      majorUnit: 0.5,
      numberFormatCode: "0.0",
      textStyle: { typeface: FONT, fontSize: 14, fill: BLACK },
      majorGridlines: { style: "solid", fill: "#DDDDDD", width: 1 },
    },
    dataLabels: {
      showValue: true,
      position: "outEnd",
      textStyle: { typeface: FONT, fontSize: 13, fill: BLACK, bold: true },
    },
    chartFill: "#FFFFFF",
    chartLine: { fill: "none", width: 0 },
    plotAreaFill: "#FFFFFF",
    plotAreaLine: { fill: "none", width: 0 },
  });
  applyPresentationChartFont(chart, { fontFamily: FONT });
  const improvements = ["0.1%", "61.9%", "84.8%", "0.4%", "69.4%"];
  const startX = 105;
  for (let i = 0; i < improvements.length; i += 1) {
    addText(slide, improvements[i], startX + i * 230, 572, 150, 35, {
      fontSize: 22,
      bold: true,
      color: i === 0 || i === 3 ? GRAY : GREEN,
      align: "center",
    });
  }
  addText(slide, "Adaptive ATE reduction relative to the fixed three-sensor EKF", 285, 612, 710, 28, {
    fontSize: 18,
    color: GRAY,
    align: "center",
  });
  addFooter(slide, "100 paired trials per condition; results/monte_carlo/summary.json");
  addNotes(slide, "The chart uses mean ATE RMSE across 100 paired trials per condition. Adaptive fusion stays nearly identical under nominal sensing, improves wheel-slip ATE by 61.9 percent, visual-degradation ATE by 84.8 percent, and combined-degradation ATE by 69.4 percent. It changes little during isolated IMU degradation because the current rule adapts wheel and VO confidence only.");
}

// Slide 7: interpretation and next milestones
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Current Conclusions and Next Milestones");
  addText(slide, "What the results support", 70, 130, 510, 40, { fontSize: 25, bold: true, color: GREEN });
  addBullets(slide, [
    "Adaptive confidence preserves nominal performance.",
    "Wheel and visual failures benefit from separate reliability scores.",
    "The fixed three-sensor EKF remains the primary comparison baseline.",
    "Isolated IMU degradation exposes a current limitation.",
  ], 70, 185, 520, 300, { fontSize: 23, spaceAfterPoints: 15 });
  addText(slide, "Remaining work", 700, 130, 490, 40, { fontSize: 25, bold: true, color: BLUE });
  addBullets(slide, [
    "Run severity sweeps and analyze recovery behavior.",
    "Decide whether IMU confidence should also adapt.",
    "Complete final figures and failure-case analysis.",
    "Use BASEPROD only after the synthetic study is stable.",
  ], 700, 185, 500, 300, { fontSize: 23, spaceAfterPoints: 15 });

  const milestones = [
    { x: 90, date: "Nov. 16", text: "Analysis and ablations" },
    { x: 430, date: "Nov. 23", text: "Experiment and code freeze" },
    { x: 770, date: "Dec. 7", text: "Final paper and presentation" },
  ];
  for (const item of milestones) {
    addBox(slide, item.x, 535, 300, 95, LIGHT_GRAY, "#D5D5D5");
    addText(slide, item.date, item.x + 18, 550, 264, 28, { fontSize: 22, bold: true, align: "center" });
    addText(slide, item.text, item.x + 18, 585, 264, 28, { fontSize: 18, color: GRAY, align: "center" });
  }
  addConnector(slide, 392, 582, 36);
  addConnector(slide, 732, 582, 36);
  addFooter(slide, "Current checkpoint: complete synthetic pipeline and first Monte Carlo campaign");
  addNotes(slide, "The main claim is limited and clear: adaptive wheel and visual confidence improves robustness when those sensors degrade. The next analysis should sweep severity, inspect recovery and failure cases, and decide whether adding an IMU reliability rule is within scope. BASEPROD remains secondary.");
}

const requirements = {
  explicitTotalSlideCount: 7,
  requiredNativeTableOwnerSlides: [4],
  requiredNativeChartOwnerSlides: [6],
  materializeLiteralChartWorkbooks: true,
};
const fontPolicy = {
  basis: "reference",
  families: ["Arial"],
  referencePath: referenceDeck,
  referenceSha256: "5439d841e426601c6e1180efaf2704d24738ef4eb1d692da7e7199f7f7693479",
};
const expectedSlideSizeEmu = "12192000,6858000";
const stagingDir = path.join(workspaceDir, ".codex-finalizer");
await fs.mkdir(stagingDir, { recursive: true });
const candidatePath = path.join(stagingDir, "project-update-2-candidate.pptx");
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);

await finalizePresentation({
  ...requirements,
  workspaceDir,
  candidatePath,
  finalPath: FINAL_PPTX,
  pythonExecutable: RUNTIME_PYTHON,
  integrityValidatorPath: path.join(SKILL_DIR, "container_tools/inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(SKILL_DIR, "container_tools/inspect_presentation_layout_geometry.py"),
  layoutArgs: [
    "--expected-slide-size-emu", expectedSlideSizeEmu,
    "--validate-bullet-geometry",
    "--validate-heading-fit",
    "--require-native-table-slide", "4",
  ],
  requiredNativeTableOwnerSlides: [4],
  fontPolicy,
  verifyArtifactToolImport: true,
  receiptPath: path.join(stagingDir, "Project_Update_2_final.pptx.validation.json"),
});

console.log(FINAL_PPTX);
