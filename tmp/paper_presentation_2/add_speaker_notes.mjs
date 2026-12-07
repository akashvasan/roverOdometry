import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { FileBlob, PresentationFile } from "@oai/artifact-tool";

const workspaceDir = "/Users/akashvasan/Desktop/roverOdometry";
const skillDir = "/Users/akashvasan/.codex/plugins/cache/openai-primary-runtime/presentations/26.909.22227/skills/presentations";
const runtimePython = "/Users/akashvasan/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3";
const sourcePath = path.join(workspaceDir, "output/presentations/Paper_Presentation_2_final.pptx");
const finalPath = path.join(workspaceDir, "output/presentations/Paper_Presentation_2_with_notes_v2.pptx");
const sourceDeck = "/Users/akashvasan/Downloads/Paper Presentation #1 (1).pdf";

const notes = [
  `Suggested time: 0:10

Hi everyone. These two recent papers study robust rover and ground-robot odometry. Both address my project's central issue: sensor reliability changes during a drive, especially under wheel slip or weak visual geometry.

Transition: I will start with the paper that changes uncertainty inside the estimator.`,

  `Suggested time: 0:30

Yang et al.'s 2026 TWO system tightly couples wheel odometry with a ToF camera in an EKF. Its key idea is to replace one fixed process covariance with directional, geometry-aware adaptation: the filter asks which motion directions are observable before changing uncertainty. Across four stress tests, average ATE RMSE fell from 0.255 meters with fixed covariance to 0.046 meters. The figure shows wheel failure and corridor degeneracy.

Transition: The second paper handles a broader sensor set.

Source: Xu Yang et al., “ToF-Wheel Odometry: Navigating Degeneration of Localization With Limited Sensing Capabilities,” IEEE Robotics and Automation Letters 11(10), 2026. Accepted manuscript: https://arxiv.org/html/2610.14590. Figure 1 and Table II.`,

  `Suggested time: 0:30

Reginald et al. uses the sensor combination closest to my plan: camera, IMU, and wheel encoders. It learns a correction for wheel slip and removes visual features that conflict with inertial motion before the MSCKF update. On KAIST, MATE falls from 11.45 to 5.45 meters and rotation error from 2.526 to 1.079 degrees. They also validate on a Jackal with OptiTrack ground truth.

Transition: Together, these papers show why fixed confidence becomes a problem.

Source: Niraj Reginald et al., “Visual-Inertial-Wheel Odometry with Slip Compensation and Dynamic Feature Elimination,” Sensors 25(5), 1537, 2025. https://doi.org/10.3390/s25051537. Figure 8 and Table 3.`,

  `Suggested time: 0:30

Sensor error is not constant. Wheels may be trustworthy on firm ground and biased during slip or wheel float; visual or depth constraints weaken in poorly textured or repetitive scenes. A conventional filter uses fixed covariance, effectively assuming constant reliability. My question is whether cross-sensor disagreement can detect these changes soon enough to reduce drift.

Transition: The first paper answers this by adapting uncertainty inside the filter.`,

  `Suggested time: 0:40

Here, wheel measurements provide a high-rate prior and the ToF camera supplies the EKF correction. TWO separates the correction into motion the wheel model can explain and motion outside that model. Scene observability then determines which directions deserve higher uncertainty. The red same-frame feedback loop updates covariance immediately, helping the estimator respond to short disturbances before their error propagates.

Transition: The results show why both the size and direction of the uncertainty matter.

Source: Xu Yang et al., “ToF-Wheel Odometry,” 2026 accepted manuscript. https://arxiv.org/html/2610.14590. Figure 2.`,

  `Suggested time: 0:40

These trajectories show the fixed and comparison methods drifting when geometry weakens. The table isolates covariance strategy: wheel-only averages 0.628 meters of ATE RMSE, fixed covariance 0.255, and scalar adaptation 0.295. Scalar adaptation can over-inflate every direction. Directional TWO reaches 0.046 meters, about an 82 percent reduction from fixed covariance, showing that where uncertainty increases matters as much as how much.

Transition: The second paper improves reliability earlier in the pipeline, before fusion.

Source: Xu Yang et al., “ToF-Wheel Odometry,” 2026 accepted manuscript. https://arxiv.org/html/2610.14590. Figure 3 and Table II. Table entries are four-sequence mean ATE RMSE values in meters.`,

  `Suggested time: 0:40

This system corrects two failure modes before fusion. On the right, a Gaussian-process model estimates wheel-slip error and outputs a corrected two-dimensional pose. On the left, features inconsistent with predicted inertial motion are removed. Both corrections feed the MSCKF. The Jackal and OptiTrack setup below provides physical ground truth. This is directly relevant because it handles unreliable wheels and vision together.

Transition: Its experiments quantify the benefit of combining both corrections.

Source: Niraj Reginald et al., “Visual-Inertial-Wheel Odometry with Slip Compensation and Dynamic Feature Elimination,” Sensors 25(5), 1537, 2025. https://doi.org/10.3390/s25051537. Figures 1 and 8.`,

  `Suggested time: 0:40

Dynamic point elimination alone lowers MATE from 11.45 to 9.13 meters. Adding the recurrent-kernel slip model lowers it to 5.45 meters, while rotation error falls from 2.526 to 1.079 degrees. That is roughly 52 percent less trajectory error and 57 percent less rotation error. The full method also follows the ground-truth trajectory most closely and improves performance on gravel and sand.

Transition: These two approaches lead directly to my planned estimator.

Source: Niraj Reginald et al., Sensors 25(5), 1537, 2025. https://doi.org/10.3390/s25051537. Figure 6 and Table 3.`,

  `Suggested time: 0:35

Together, the papers define my next step. Yang provides the fixed-versus-adaptive evaluation design; Reginald uses my planned camera, IMU, and wheel sensors, but relies on learned corrections. My current implementation already generates synthetic ground truth and compares wheel-only against a wheel-IMU EKF. Next I will add visual odometry and use three-sensor disagreement to adjust wheel or visual covariance, testing whether a simpler adaptive filter can improve robustness without learned slip models.

Closing: The main takeaway is that better fusion depends on recognizing when each measurement stops being trustworthy.

Sources: Xu Yang et al., 2026, https://arxiv.org/html/2610.14590; Niraj Reginald et al., 2025, https://doi.org/10.3390/s25051537. Project figure generated from the current synthetic rover-odometry implementation.`,
];

const presentation = await PresentationFile.importPptx(await FileBlob.load(sourcePath));
if (presentation.slides.items.length !== notes.length) {
  throw new Error(`Expected ${notes.length} slides, found ${presentation.slides.items.length}`);
}

for (let i = 0; i < notes.length; i += 1) {
  presentation.slides.items[i].speakerNotes.textFrame.setText(notes[i]);
}

const stagingDir = path.join(workspaceDir, ".codex-finalizer");
await fs.mkdir(stagingDir, { recursive: true });
await fs.mkdir(path.dirname(finalPath), { recursive: true });
const candidatePath = path.join(stagingDir, "paper-presentation-2-with-notes-candidate.pptx");
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);

const { finalizePresentation } = await import(pathToFileURL(
  path.join(skillDir, "container_tools/artifact_tool_utils.mjs"),
).href);

await finalizePresentation({
  explicitTotalSlideCount: 9,
  workspaceDir,
  candidatePath,
  finalPath,
  pythonExecutable: runtimePython,
  integrityValidatorPath: path.join(skillDir, "container_tools/inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(skillDir, "container_tools/inspect_presentation_layout_geometry.py"),
  layoutArgs: [
    "--expected-slide-size-emu", "12192000,6858000",
    "--validate-bullet-geometry",
    "--validate-heading-fit",
    "--require-native-table-slide", "6",
    "--require-native-table-slide", "8",
  ],
  requiredNativeTableOwnerSlides: [6, 8],
  requiredNativeChartOwnerSlides: [],
  fontPolicy: {
    basis: "reference",
    families: ["Arial"],
    referencePath: sourceDeck,
    referenceSha256: "ed8a30b38934b224f376c4cbec70be0c1678e3e8101bf475b8175fd0d4ab10b7",
  },
  verifyArtifactToolImport: true,
  receiptPath: path.join(stagingDir, "Paper_Presentation_2_with_notes_v2.pptx.validation.json"),
});

console.log(finalPath);
