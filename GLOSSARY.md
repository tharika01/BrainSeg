# BrainSeg

The words BrainSeg uses for brain scans, tumor types and the evidence behind each result.

## Language

### Tumor

**Type**:
The kind of tumor: glioblastoma, astrocytoma or oligodendroglioma, defined by the IDH and 1p/19q gene tests.
_Avoid_: Class, diagnosis, subtype

**Whole tumor**:
Everything the tumor affects on the scan: dead core, active tumor and swelling together.
_Avoid_: Lesion, mask

**Region**:
One of the three parts of the whole tumor: dead core, active tumor or swelling.
_Avoid_: Label, sub-region

**Outline**:
The set of points on a scan marked as tumor, drawn by a model or by a hospital.
_Avoid_: Mask, segmentation

### Cases

**Case**:
One patient's four scans from a single visit, with everything BrainSeg found in them. A later visit is a new case.
_Avoid_: Patient, study, record

**Scan**:
One of a case's four MRI images: T1, T1 with contrast, T2 or FLAIR. It is managed separately from the case, and only while the case is a draft.
_Avoid_: Image, file, sequence

**Draft**:
A case whose scans can still be changed. Starting an analysis ends this, and Change scans brings it back.
_Avoid_: Pending, open

**Blank case**:
A draft that has never been given a scan or a new name. Each person has at most one.
_Avoid_: Empty case (a draft whose scans were removed is also empty)

**Prepared scan**:
A scan with the skull removed, lined up with the patient's other scans and resized to the grid our models learned from.
_Avoid_: Processed scan, normalized scan

**Sample patient**:
The one real, de-identified patient anyone can try BrainSeg with. Our models learned from this patient.
_Avoid_: Demo data, test patient

**Analysis**:
One pass of a case through the steps, from checking the scans to explaining the result. A case can have several.
_Avoid_: Run (that is training), job

**Step**:
One of an analysis's four parts: Check scans, Find tumor, Identify type and Explain.
_Avoid_: Stage, phase

**Worker**:
A program that runs the models, apart from the website and its API. One finds the tumor and another identifies the type.
_Avoid_: Service (only on screen, as "the analysis service"), process

**Job**:
One piece of work waiting for a worker, belonging to one analysis.
_Avoid_: Task, analysis (that is the whole pass)

**Loan**:
A worker's hold on a job, for a minute at a time. If the worker stops renewing it, another worker may take the job.
_Avoid_: Lease, lock

### Results

**Uncertain**:
The result given when the evidence does not support naming one type: the models disagree, they aren't sure enough, or the tumor is smaller than any they learned from.
_Avoid_: Unknown, other

**No tumor region detected**:
The result given when the outline is empty. It does not mean the patient is healthy.
_Avoid_: Healthy, clear, normal

### Evidence

**Type label**:
The type we accept as true for a patient, decided by our rules rather than copied from the hospital.
_Avoid_: Ground truth, diagnosis

**Unlabelled patient**:
A patient whose gene tests do not settle one type.
_Avoid_: Uncertain (that is a result), excluded

**Flagged label**:
A type label we use while recording a known weakness in its evidence.

**Final test set**:
The patients locked away while models are developed, and used once for each release.
_Avoid_: Validation set, holdout

**Development set**:
Every labelled patient outside the final test set, used to train and compare models.
_Avoid_: Training set (that is only part of it)

**Held-back answer**:
A model's answer for a development patient it never trained on.
_Avoid_: Validation prediction

### Versions

**Experiment**:
One numbered question we tested, written up whether it worked or not.
_Avoid_: Trial, attempt

**Run**:
One training of one model with one set of settings. An experiment can have many.
_Avoid_: Experiment (that is the question the runs answer), analysis (that is a case going through the app)

**Release**:
One numbered set of all the models and settings behind a result, tested together.
_Avoid_: Model version, build

**In use**:
The mark on the one release the app takes its results from.
_Avoid_: Production, live, champion
