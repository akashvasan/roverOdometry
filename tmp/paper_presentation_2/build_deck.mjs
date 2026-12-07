import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const workspaceDir = "/Users/akashvasan/Desktop/roverOdometry";
const SKILL_DIR = "/Users/akashvasan/.codex/plugins/cache/openai-primary-runtime/presentations/26.909.22227/skills/presentations";
const RUNTIME_PYTHON = "/Users/akashvasan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3";
const TMP_DIR = path.join(workspaceDir, "tmp/paper_presentation_2/build");
const FINAL_PPTX = path.join(workspaceDir, "output/presentations/Paper_Presentation_2_final.pptx");
const assetDir = path.join(workspaceDir, "tmp/paper_presentation_2/extracted");
const sourceDeck = "/Users/akashvasan/Downloads/Paper Presentation #1 (1).pdf";

await fs.mkdir(TMP_DIR, { recursive: true });
await fs.mkdir(path.dirname(FINAL_PPTX), { recursive: true });

const W = 1280;
const H = 720;
const FONT = "Arial";
const BLACK = "#111111";
const BLUE = "#1687B8";
const GRAY = "#6B6B6B";
const LIGHT = "#E6E6E6";
const RED = "#D94949";
const GREEN = "#2A8A58";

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
    ...(opts.underline ? { underline: "single" } : {}),
    ...(opts.italic ? { italic: true } : {}),
  };
  return box;
}

function addTitle(slide, title) {
  return addText(slide, title, 74, 48, 1132, 62, {
    fontSize: 38,
    bold: false,
  });
}

function addFooter(slide, text) {
  addText(slide, text, 76, 685, 1128, 18, {
    fontSize: 11,
    color: GRAY,
    autoFit: "shrinkText",
  });
}

function addBulletList(slide, items, left, top, width, options = {}) {
  const fontSize = options.fontSize ?? 23;
  const gap = options.gap ?? 64;
  const lineHeight = options.lineHeight ?? 54;
  items.forEach((item, i) => {
    addText(slide, `-  ${item}`, left, top + i * gap, width, lineHeight, {
      fontSize,
      color: options.color ?? BLACK,
      autoFit: "shrinkText",
    });
  });
}

async function addImage(slide, file, position, alt, fit = "contain") {
  const blob = await fs.readFile(file);
  const ext = path.extname(file).toLowerCase();
  const contentType = ext === ".jpg" || ext === ".jpeg" ? "image/jpeg" : "image/png";
  return slide.images.add({ blob, contentType, alt, fit, position });
}

function note(slide, text) {
  slide.speakerNotes.textFrame.setText(text);
}

function styleTable(table, rows, cols, headerFill = "#F2F2F2") {
  table.borders.assign({ style: "solid", fill: "#BDBDBD", width: 1 });
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const cell = table.getCell(r, c);
      cell.text.style = {
        typeface: FONT,
        fontSize: r === 0 ? 17 : 16,
        bold: r === 0,
        color: BLACK,
        alignment: c === 0 ? "left" : "center",
        verticalAlignment: "middle",
        autoFit: "shrinkText",
      };
      cell.fill = r === 0 ? headerFill : "#FFFFFF";
    }
  }
}

// Slide 1: Cover
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addText(slide, "Paper Presentation #2", 150, 264, 980, 74, {
    fontSize: 44,
    align: "center",
  });
  addText(slide, "Akash Vasan", 300, 353, 680, 44, {
    fontSize: 27,
    color: "#444444",
    align: "center",
  });
  note(slide, "Opening: These two papers examine the same reliability problem from complementary directions: online covariance adaptation and explicit wheel/visual error compensation.");
}

// Slide 2: Paper 1 summary
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Papers");
  addText(slide, "ToF-Wheel Odometry: Navigating Degeneration of Localization With Limited Sensing Capabilities", 76, 120, 1128, 52, {
    fontSize: 23,
    color: BLUE,
    underline: true,
  });
  addBulletList(slide, [
    "Combines wheel odometry with Time-of-Flight geometry in a tightly coupled EKF.",
    "Uses geometric observability to decide where and when to increase process uncertainty.",
    "Reduced average ATE RMSE from 0.255 m with fixed covariance to 0.046 m across four stress sequences.",
    "Main takeaway: adaptive confidence works best when it changes by direction and rejects unsupported corrections.",
  ], 76, 207, 720, { fontSize: 22, gap: 73, lineHeight: 62 });
  await addImage(slide, path.join(assetDir, "yang_fig1_scenarios.png"),
    { left: 830, top: 222, width: 360, height: 244 },
    "Wheel violation and corridor degeneracy examples from Yang et al.");
  addText(slide, "Wheel violation and weak corridor geometry", 845, 477, 330, 28, {
    fontSize: 15, color: GRAY, align: "center",
  });
  addFooter(slide, "Yang et al., IEEE Robotics and Automation Letters 11(10), 2026, Fig. 1 and Table II");
  note(slide, "Source: Xu Yang et al., ToF-Wheel Odometry, IEEE Robotics and Automation Letters, 2026. Accepted manuscript: https://arxiv.org/html/2610.14590. Explain that the paper addresses wheel-model violations that occur at the same time as weak geometric observations.");
}

// Slide 3: Paper 2 summary
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Papers");
  addText(slide, "Visual-Inertial-Wheel Odometry with Slip Compensation and Dynamic Feature Elimination", 76, 120, 1128, 52, {
    fontSize: 23,
    color: BLUE,
    underline: true,
  });
  addBulletList(slide, [
    "Fuses camera, IMU, and wheel encoder measurements through a multi-state constraint Kalman filter.",
    "Uses learned wheel-slip compensation and removes visual features that disagree with inertial motion.",
    "Reduced KAIST MATE from 11.45 m to 5.45 m and MRTE from 2.526 degrees to 1.079 degrees.",
    "Main takeaway: wheel and visual failures need separate reliability checks before fusion.",
  ], 76, 205, 708, { fontSize: 22, gap: 75, lineHeight: 64 });
  await addImage(slide, path.join(assetDir, "reginald_g008.jpg"),
    { left: 826, top: 205, width: 358, height: 340 },
    "Jackal UGV and OptiTrack experimental setup from Reginald et al.");
  addFooter(slide, "Reginald et al., Sensors 25(5), 1537, 2025, Fig. 8 and Table 3");
  note(slide, "Source: Niraj Reginald et al., Visual-Inertial-Wheel Odometry with Slip Compensation and Dynamic Feature Elimination, Sensors 25(5), 1537, 2025. DOI: https://doi.org/10.3390/s25051537. The image is Figure 8 from the open-access article.");
}

// Slide 4: Motivation
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Why Fixed Sensor Confidence Fails");
  addBulletList(slide, [
    "Wheel encoder error changes suddenly during slip, wheel float, and terrain transitions.",
    "Visual or depth constraints weaken when texture or scene geometry becomes uninformative.",
    "A fixed covariance assumes the same measurement reliability throughout the drive.",
    "Research question: can the estimator respond to disagreement and observability before drift accumulates?",
  ], 106, 186, 1050, { fontSize: 25, gap: 90, lineHeight: 65 });
  note(slide, "Transition: both papers reject the assumption that every sensor has a constant error distribution. One adapts covariance inside the filter; the other repairs wheel and visual measurements before the filter update.");
}

// Slide 5: Yang method
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Paper 1: Directional Covariance Shaping");
  addBulletList(slide, [
    "Wheel propagation supplies the motion prior, while the ToF update supplies a geometric correction.",
    "The correction is split into wheel-consistent and off-model directions; observability gates decide which uncertainty to increase.",
  ], 76, 130, 1125, { fontSize: 21, gap: 58, lineHeight: 50 });
  await addImage(slide, path.join(assetDir, "yang_fig2_pipeline.png"),
    { left: 72, top: 270, width: 1136, height: 308 },
    "Overview of the TWO pipeline from Yang et al.");
  addText(slide, "The same-frame feedback loop updates covariance before the next disturbance can propagate.", 140, 593, 1000, 44, {
    fontSize: 20, bold: true, align: "center",
  });
  addFooter(slide, "Yang et al. (2026), Fig. 2");
  note(slide, "Source: Yang et al., 2026, Figure 2. Describe the red loop as the key contribution: it repairs the current frame's process covariance rather than waiting one frame. Avoid explaining every symbol.");
}

// Slide 6: Yang results
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Paper 1 Results");
  await addImage(slide, path.join(assetDir, "yang_fig3_trajectories.png"),
    { left: 66, top: 126, width: 610, height: 322 },
    "Trajectory comparisons for lobby, office, and corridor sequences from Yang et al.");
  const values = [
    ["Method", "ATE RMSE", "ATE P95", "RPE", "Worst 3 s"],
    ["Wheel only", "0.628", "1.170", "0.118", "1.179"],
    ["Fixed Q", "0.255", "0.453", "0.085", "0.459"],
    ["Scalar Q", "0.295", "0.464", "0.087", "0.474"],
    ["TWO", "0.046", "0.084", "0.029", "0.084"],
  ];
  const table = slide.tables.add({ rows: 5, columns: 5, left: 700, top: 155, width: 506, height: 250, values,
    columnWidths: [132, 94, 92, 80, 108] });
  styleTable(table, 5, 5);
  for (let c = 0; c < 5; c++) {
    table.getCell(4, c).fill = "#EAF5EE";
    table.getCell(4, c).text.style = { typeface: FONT, fontSize: 16, bold: true, color: GREEN, alignment: c === 0 ? "left" : "center", verticalAlignment: "middle", autoFit: "shrinkText" };
  }
  addText(slide, "Accuracy entries are four-sequence means in meters.", 734, 416, 440, 28, {
    fontSize: 13, color: GRAY, align: "center",
  });
  addBulletList(slide, [
    "TWO reduced ATE RMSE by about 82% relative to the fixed-covariance ToF-wheel baseline.",
    "Scalar adaptation performed worse than fixed covariance, so changing only the magnitude was insufficient.",
  ], 92, 500, 1090, { fontSize: 22, gap: 68, lineHeight: 55 });
  addFooter(slide, "Yang et al. (2026), Fig. 3 and Table II");
  note(slide, "Source: Yang et al., 2026, Figure 3 and Table II. The table values are reproduced as editable text. The percentage reduction is (0.255 - 0.046) / 0.255 = 81.96 percent.");
}

// Slide 7: Reginald method
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Paper 2: Slip Compensation and Feature Filtering");
  addBulletList(slide, [
    "GPR with recurrent or convolutional kernels predicts wheel-slip correction.",
    "IMU consistency helps remove dynamic visual features before the MSCKF update.",
    "The filter receives corrected wheel motion and a cleaner visual measurement set.",
  ], 70, 130, 520, { fontSize: 21, gap: 73, lineHeight: 58 });
  await addImage(slide, path.join(assetDir, "reginald_g008.jpg"),
    { left: 78, top: 390, width: 455, height: 252 },
    "Jackal UGV with OptiTrack experimental setup from Reginald et al.");
  await addImage(slide, path.join(assetDir, "reginald_g001.jpg"),
    { left: 640, top: 124, width: 515, height: 540 },
    "Overall VIWO architecture from Reginald et al.");
  addFooter(slide, "Reginald et al. (2025), Figs. 1 and 8");
  note(slide, "Source: Reginald et al., 2025, Figures 1 and 8. Explain only the two branches: wheel-slip compensation on the right and dynamic visual-feature elimination on the left. Both feed one MSCKF update.");
}

// Slide 8: Reginald results
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Paper 2 Results");
  await addImage(slide, path.join(assetDir, "reginald_g006.jpg"),
    { left: 70, top: 135, width: 585, height: 444 },
    "KAIST trajectory comparison from Reginald et al.");
  const values = [
    ["Method", "MATE [m]", "MRTE [deg]"],
    ["VIWO uncorrected", "11.45", "2.526"],
    ["VIWO + DPE", "9.13", "1.912"],
    ["DPE + CNN GPR", "6.04", "1.279"],
    ["DPE + RNN GPR", "5.45", "1.079"],
  ];
  const table = slide.tables.add({ rows: 5, columns: 3, left: 690, top: 160, width: 500, height: 250, values,
    columnWidths: [260, 120, 120] });
  styleTable(table, 5, 3);
  for (let c = 0; c < 3; c++) {
    table.getCell(4, c).fill = "#EAF5EE";
    table.getCell(4, c).text.style = { typeface: FONT, fontSize: 16, bold: true, color: GREEN, alignment: c === 0 ? "left" : "center", verticalAlignment: "middle", autoFit: "shrinkText" };
  }
  addText(slide, "Best reported KAIST result", 760, 425, 360, 28, {
    fontSize: 15, color: GRAY, align: "center",
  });
  addBulletList(slide, [
    "The full system cut trajectory error by roughly 52% and rotation error by roughly 57%.",
    "Controlled Jackal tests also showed smaller error on gravel and sand.",
  ], 690, 485, 500, { fontSize: 21, gap: 67, lineHeight: 55 });
  addFooter(slide, "Reginald et al. (2025), Fig. 6 and Table 3");
  note(slide, "Source: Reginald et al., 2025, Figure 6 and Table 3. The table is reproduced as editable text. MATE reduction: (11.45 - 5.45) / 11.45 = 52.4 percent. MRTE reduction: (2.526 - 1.079) / 2.526 = 57.3 percent.");
}

// Slide 9: Project connection
{
  const slide = presentation.slides.add();
  slide.background.fill = "#FFFFFF";
  addTitle(slide, "Connection to Project");
  addBulletList(slide, [
    "Yang et al. supports our fixed-versus-adaptive covariance comparison and combined-failure tests.",
    "Reginald et al. matches our intended camera, IMU, and wheel sensor combination.",
    "Current baseline: synthetic ground truth with wheel-only and wheel-IMU EKF estimates.",
    "Next step: add visual odometry and adjust wheel or visual covariance from sensor disagreement.",
    "Our goal is a simpler adaptive estimator without a learned slip model or detailed wheel-soil dynamics.",
  ], 66, 126, 650, { fontSize: 20, gap: 65, lineHeight: 56 });
  await addImage(slide, path.join(workspaceDir, "results/update1/trajectory_comparison.png"),
    { left: 750, top: 132, width: 455, height: 455 },
    "Current synthetic ground-truth, wheel-only, and wheel-IMU EKF trajectory comparison");
  addText(slide, "Current baseline result", 820, 594, 315, 28, {
    fontSize: 16, color: GRAY, align: "center",
  });
  addFooter(slide, "Project figure: results/update1/trajectory_comparison.png; paper connections summarized from Yang et al. (2026) and Reginald et al. (2025)");
  note(slide, "Close by distinguishing completed work from planned work. The plot shows the current wheel plus IMU checkpoint. Visual odometry and adaptive covariance remain the next implementation step.");
}

const requirements = {
  explicitTotalSlideCount: 9,
  requiredNativeTableOwnerSlides: [6, 8],
  requiredNativeChartOwnerSlides: [],
  materializeLiteralChartWorkbooks: false,
};
const fontPolicy = {
  basis: "reference",
  families: ["Arial"],
  referencePath: sourceDeck,
  referenceSha256: "ed8a30b38934b224f376c4cbec70be0c1678e3e8101bf475b8175fd0d4ab10b7",
};
const expectedSlideSizeEmu = "12192000,6858000";

const { finalizePresentation } = await import(pathToFileURL(
  path.join(SKILL_DIR, "container_tools/artifact_tool_utils.mjs"),
).href);
const stagingDir = path.join(workspaceDir, ".codex-finalizer");
await fs.mkdir(stagingDir, { recursive: true });
const candidatePath = path.join(stagingDir, "paper-presentation-2-candidate.pptx");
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
    "--require-native-table-slide", "6",
    "--require-native-table-slide", "8",
  ],
  requiredNativeTableOwnerSlides: [6, 8],
  fontPolicy,
  verifyArtifactToolImport: true,
  receiptPath: path.join(stagingDir, "Paper_Presentation_2_final.pptx.validation.json"),
});

console.log(FINAL_PPTX);
