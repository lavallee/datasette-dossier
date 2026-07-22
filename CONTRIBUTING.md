# Contributing

Set up the project with `uv sync`, make a focused change, and run
`scripts/doctor.sh`. New behavior should include tests using generic fixture
entities; domain-specific examples belong under `examples/`.

Please open an issue before proposing a breaking configuration change. The
configuration contract should remain small, declarative, and useful outside any
single deployment.
