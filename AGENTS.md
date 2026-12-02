# Project workflow

Use Python standard library only. Keep CLI errors explicit, output paths safe,
and review claims distinct from execution or human review.
Every change requires behavior acceptance tests before implementation.
Use an independent agent to review this project diff. The project author is
authorized to fix all review findings autonomously and request another review.
After independent review passes, release without an additional user approval.
These instructions apply only to hunkparcel.

Coverage templates must describe all source occurrences and start with an empty
reviewed array. Generated summaries, byte verification and human review are
separate claims; never infer reviewed status from an export or a fingerprint.
