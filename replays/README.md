# Private session files

This directory is reserved for local sessions. Keep all session folders out of source control,
build images, public deployments and release archives. Do not use tester recordings for a demo.
For a keyless demonstration select **Play example** on the [stage](http://localhost:7860/stage).
The loan guide also has synthetic explanations in three languages.

Recording defaults to off. Audio can contain identifying details even if a phone field is masked.
A saved session may include mixed audio, a transcript of both sides, timing, loan facts and
a decision. Keep it private. Do not place recordings or transcripts in the web root.

Browser playback requires a direct local connection and a separately configured demo directory
outside this tree. Leave that directory empty unless testing with synthetic data. Turning off new
recordings alone does not disable local playback. See the [privacy notes](../docs/SECURITY.md).
