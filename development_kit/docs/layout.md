# Repository layout

This document lists tracked files and their purposes for developers and coding agents.
The map excludes untracked generated files, caches, local runtime artifacts, licensed manuals, and private models.

- `comsol_mcp/contracts/adapter_values.py` — The module validates bounded primitive values for native adapter contracts.
- `development_kit/tests/fixtures/thermo_material_ledger.json` — The fixture supplies hash-bound synthetic material values for execution tests.
- `development_kit/tests/test_adjoint_public_submission.py` — The tests verify public dispatch to retained native adjoint execution.
- `development_kit/tests/test_removed_research_jobs.py` — The tests reject removed jobs before admission and preserve historical records.

## Repository root and automation

- `.gitattributes` — The file defines repository text and line-ending attributes.
- `.gitignore` — The file excludes generated, local, and sensitive artifacts from Git.
- `AGENTS.md` — The file provides repository development, testing, and safety guidance for coding agents.
- `CLAUDE.md` — The file provides repository development, testing, and safety guidance for Claude Code.
- `CITATION.cff` — The file provides machine-readable software and preferred-paper citation metadata.
- `.github/workflows/ci.yml` — This unified workflow runs backend, dependency, security, package, GUI, and DSH bridge checks on Windows and Ubuntu.
- `.github/workflows/dependency_report.yml` — The workflow produces the scheduled information-only dependency report.
- `LICENSE` — The file contains the repository MIT license.
- `Open_Settings_GUI.ps1` — The script opens or validates the Settings GUI through the bounded Python launcher.
- `README.md` — The file is the primary English project introduction and usage guide.
- `README_CN.md` — The file is the Chinese project introduction and usage guide.
- `DEPLOYMENT.md` — The file explains the supported English deployment procedure.
- `DEPLOYMENT_CN.md` — The file explains the supported Chinese deployment procedure.
- `pyproject.toml` — The file defines package metadata, dependencies, build settings, tests, and the console entry point.
- `settings.json` — The file stores the shared grouped startup settings and safe defaults.

## Client configuration and dependency constraints

- `config/claude-code-mcp.example.json` — The file provides an example Claude Code stdio MCP configuration.
- `config/codex-mcp.example.toml` — The file provides an example Codex stdio MCP configuration.
- `config/hermes-mcp.example.yaml` — The file provides an example Hermes Agent stdio MCP configuration.
- `config/opencode-mcp.example.json` — The file provides an example opencode stdio MCP configuration.
- `constraints/release_locked_py314.txt` — The file locks the complete Python 3.14 runtime dependency set with hashes.
- `constraints/minimum_supported_py314.txt` — The file pins the reviewed minimum binary-installable Python 3.14 direct dependencies.
- `constraints/tested_versions.json` — The file records the human-reviewed direct dependency versions and compatibility lane.
- `docs/profile_migration.md` — The file explains static profile selection and migration from broader tool surfaces.
- `docs/setting_guide/README.md` — The file defines every English project settings field, default, and accepted value.
- `docs/setting_guide/README_CN.md` — The file defines every Chinese project settings field, default, and accepted value.
- `docs/evidence_integrity/README.md` — The file is the complete English evidence-integrity and anti-hallucination user guide.
- `docs/evidence_integrity/README_CN.md` — The file is the complete Chinese evidence-integrity and anti-hallucination user guide.
- `docs/evidence_integrity/default_settings.json` — The file is the tested all-checks-enabled evidence-integrity settings example.
- `docs/evidence_integrity/exploration_settings.json` — The file is the tested single-check opt-out exploration example.
- `docs/interactive_shared_session/README.md` — The file is the complete English interactive Desktop/Server collaboration guide.
- `docs/interactive_shared_session/README_CN.md` — The file is the complete Chinese interactive Desktop/Server collaboration guide.
- `docs/simulation_execution_modes/README.md` — The file defines the five supported simulation execution modes and the English selection contract.
- `docs/simulation_execution_modes/README_CN.md` — The file defines the five supported simulation execution modes and the Chinese selection contract.

## Durable local launcher

- `launcher/README.md` — The file explains the English durable local launcher workflow and safety contract.
- `launcher/README_CN.md` — The file explains the Chinese durable local launcher workflow and safety contract.
- `launcher/powershell/DurableLauncher.psm1` — The module implements portable Windows PowerShell start, status, pause, resume, monitoring, and cleanup operations.
- `launcher/python/durable_control.py` — The helper applies atomic file-based pause, resume, and stop control inside a compatible Python driver.
- `launcher/templates/Run_DurableJob.template.ps1` — This parameterized template launches one portable durable local job.
- `launcher/tests/fake_durable_driver.py` — This synthetic driver exercises durable point commits and file-based control without COMSOL.
- `launcher/tests/Test_DurableLauncher.ps1` — The script tests the main start, status, pause, resume, identity, and cleanup workflow.
- `launcher/tests/Test_MonitorRefreshFailure.ps1` — The script tests bounded monitor behavior after a refresh failure.
- `launcher/tests/Test_PreflightFailure.ps1` — The script tests fail-closed resource and configuration preflight behavior.
- `launcher/tests/Test_RefreshFailureChild.ps1` — This child script supplies a controlled monitor-refresh failure.
- `launcher/tests/Test_TerminalBanner.ps1` — The script tests terminal-state banner presentation.
- `launcher/tests/Test_TerminalBannerChild.ps1` — This child script supplies terminal banner fixture state.
- `launcher/tests/Test_TerminalHold.ps1` — The script tests that terminal state remains visible until explicit acknowledgement.
- `launcher/tests/Test_TerminalHoldChild.ps1` — This child script supplies terminal hold fixture state.
- `launcher/tests/Test_TerminalPresentation.ps1` — The script tests terminal summary formatting and durable result presentation.

## Standalone recipes

- `recipes/_paths.py` — The module provides shared ASCII-safe paths for standalone recipes.
- `recipes/_mim_safety.py` — The module provides fail-closed topology, property, sweep, result, and save contracts for standalone MIM recipes.
- `recipes/acoustic_duct_2d.py` — The script builds and optionally validates a minimal analytical two-dimensional Pressure Acoustics duct.
- `recipes/acdc_2d_differential_coils.py` — The script builds a two-coil Induction Currents model from a caller-supplied baseline.
- `recipes/mim_drude_sweep.py` — The script demonstrates a durable Drude-material parameter sweep.
- `recipes/mim_lml_continuous.py` — The script demonstrates a continuous layered-metal workflow.
- `recipes/mim_patch_partition.py` — The script demonstrates partitioned patch-metasurface construction.
- `recipes/parallel_plate_capacitor.py` — The script builds and optionally validates an analytical three-dimensional parallel-plate capacitor.

## DSH native bridge (repo-only)

- `dsh_bridge/.gitignore` — The file excludes local node_modules, temp, job-state, and desktop shortcut artifacts from Git.
- `dsh_bridge/README.md` — The file explains the optional DeepSeek Harness native compat layer, why it bypasses dsh-mcp-client, and the production wiring contract.
- `dsh_bridge/DEEPSEEK_COMPATIBILITY.md` — The file defines the DSH compatibility contract, version boundary, installation, verification, recovery, and evidence limits.
- `dsh_bridge/package.json` — The file declares the zero-dependency `@local/dsh-comsol-bridge` package metadata and engines.
- `dsh_bridge/install.ps1` — The script links the bridge package root into a DSH profile node_modules as a junction.
- `dsh_bridge/fixtures/fake-comsol-server.mjs` — This fixture provides the solver-free fake comsol-mcp server with ten failure modes.
- `dsh_bridge/lib/index.js` — The module is the cordis plugin entry that registers native tool names and wires the job mirror.
- `dsh_bridge/lib/mcp-client-core.mjs` — The module implements the ctx-independent MCP stdio client with single-flight serialization and reconnect.
- `dsh_bridge/lib/job-mirror.mjs` — The module mirrors comsol durable jobs into ctx.jobs with a persistent state store.
- `dsh_bridge/scripts/smoke.mjs` — The script runs the end-to-end bridge smoke demonstration against the fake server.
- `dsh_bridge/tests/core.test.mjs` — The tests cover connection, discovery, serialization, abort, timeout, reconnect, and paging.
- `dsh_bridge/tests/failures.test.mjs` — The tests cover missing servers, crashes, garbage frames, unsupported versions, and cancel ambiguity.
- `dsh_bridge/tests/helpers.mjs` — The module supplies shared harness helpers for bridge regression tests.
- `dsh_bridge/tests/mirror.test.mjs` — The tests cover terminal detection, completion, cancellation, loss of contact, and progress streams.
- `dsh_bridge/tests/occupancy.test.mjs` — The tests cover single-flight occupancy after request timeout and abort.
- `dsh_bridge/tests/plugin.test.mjs` — The tests cover tool-name normalization, config merging, and textual projection.

## Development kit entry points

- `development_kit/__init__.py` — The file marks the repository-only development assets as a Python package.
- `development_kit/README.md` — The file is the starting guide for tests, release gates, fixtures, and handoff work.
- `development_kit/benchmarks/__init__.py` — The file marks repository-only benchmark drivers as a Python package.
- `development_kit/benchmarks/semantic_benchmark.py` — The script runs the frozen lexical and semantic retrieval benchmark.
- `development_kit/docs/layout.md` — The file lists tracked repository files and explains their purposes and limits.
- `development_kit/docs/legacy_phase_compatibility.md` — The file records the frozen compatibility allowlist for historical aliases.
- `development_kit/docs/release_checklist.md` — The file gives the ordered dependency, package, licensed, install, and restart release checklist.
- `development_kit/docs/runtime_control_contract.md` — The file freezes the accepted 0.8.1 runtime control contract: runtime directory, process identity, solver lease, operation and job locks, lock order, termination authority, schema identities, and open decisions. It changes no behavior.
- `development_kit/docs/surrogate_dnn_capability_matrix.md` — The file records proven COMSOL 6.4 surrogate-training and DNN ClientAPI capabilities. It covers the exact creation hierarchy, training-lifecycle methods, split and seed controls, and frozen limitations.

## Release contracts and fixtures

- `development_kit/release/support_matrix.json` — The file declares release identity sources, profile states, and licensed-gate requirements.
- `development_kit/release/release_facts.json` — This generated view records live tool, profile, schema, and compatibility identities.
- `development_kit/release/profile_migration.json` — This receipt records the exact recommended-profile tool diff and compatibility replacement.
- `development_kit/release/vulnerability_allowlist.json` — The file records exact reviewed vulnerabilities with mandatory expiry dates.
- `development_kit/release/dependency_license_review.json` — The file records accepted license metadata for every declared runtime dependency.
- `development_kit/release/research_optimizer_dependency_review.json` — The file freezes the uncertainty-aware optimizer dependency decision and isolation gates.
- `development_kit/release/native_gradient_support_matrix.json` — This redacted matrix records the alpha7.1 licensed native-gradient and bounded optimizer validation boundary.
- `development_kit/release/coverage_policy.json` — The file records the non-decreasing global coverage floor and owned per-file safety targets.
- `development_kit/release/planning_code_allowlist.json` — The file freezes historical planning-code matches by path, count, and hash.
- `development_kit/release/integration_fixtures/manifest.json` — The file inventories sanitized integration contracts and their canonical hashes.
- `development_kit/release/integration_fixtures/capacitor_clientapi_regression.json` — This contract defines the analytic capacitor clientapi regression.
- `development_kit/release/integration_fixtures/job_recovery_cancellation.json` — This contract defines durable recovery and cancellation acceptance.
- `development_kit/release/integration_fixtures/lexical_manual_retrieval.json` — This contract defines bounded lexical manual retrieval acceptance.
- `development_kit/release/integration_fixtures/passive_port_closure.json` — This contract defines passive port power-closure acceptance.
- `development_kit/release/integration_fixtures/periodic_mesh_audit.json` — This contract defines periodic mesh evidence acceptance.
- `development_kit/release/integration_fixtures/reference_air_polarization.json` — This contract defines reference-air polarization acceptance.
- `development_kit/release/integration_fixtures/reference_power_evidence.json` — This contract defines reference-power evidence acceptance.
- `development_kit/release/integration_fixtures/source_immutability.json` — This contract defines immutable-source acceptance.
- `development_kit/docs/namespace_migration.md` — This document declares the canonical namespace and bounded compatibility interval.

## Development and release scripts

- `development_kit/scripts/__init__.py` — The file marks repository-only release utilities as a Python package.
- `development_kit/scripts/acceptance_cleanup.py` — The module records independent licensed-gate cleanup steps and makes them part of final success.
- `development_kit/scripts/build_engineering_fixture.py` — This repository-only builder creates the controlled periodic Wave Optics fixture for licensed integration probes. It acquires a solver lease and uses exactly one core and a private output directory. It reads the top-air domain identity and coordinate extent from the model it builds. It refuses to overwrite an existing model. After client release, it publishes through an atomic link and writes the SHA-256-bound fixture spec. The lossless dielectric placeholder tests interfaces and gates only. It makes no published-structure or real-metal claim.
- `development_kit/scripts/dependency_license_gate.py` — The script emits a path-free receipt and fails on expired, missing, stale, or unmatched runtime dependency license reviews.
- `development_kit/scripts/dependency_drift_report.py` — The script builds the deterministic information-only dependency report with declared scopes, project ranges, exact-pair constraints, and complete release-lock drift.
- `development_kit/scripts/quality_gate.py` — The script runs the ratcheted lint, format, typing, property, coverage, license, cold-start, and response-budget gates. Local tests use four isolated pytest workers. GitHub-hosted Python 3.14 uses deterministic plain-pytest file shards without xdist. Each run includes a serial process-inventory tail and a unique evidence directory.
- `development_kit/scripts/serial_test_shards.py` — The helper runs deterministic pytest file shards as independent serial processes for hosted CI without using xdist.
- `development_kit/scripts/generate_release_lock.py` — The script generates the complete hashed Windows Python release lock.
- `development_kit/scripts/installed_package_probe.py` — The script verifies installed discovery, schemas, profiles, and deployment identity without COMSOL startup.
- `development_kit/scripts/installed_stdio_probe.py` — The script verifies the installed console entry point over real MCP stdio transport.
- `development_kit/scripts/p00_scenario_runner.py` — The script measures cold-launch idle memory and latency of the installed server across settings and BLAS-thread variants. It writes staged per-process samples and run summaries to an external evidence root, refuses runs above the commit ceiling or beside solver processes, and never starts COMSOL.
- `development_kit/scripts/shim_probe_support.py` — The module provides shared helpers for solver-free probes that launch the Python host or the shim: complete 1.4.0 transport settings with the binary's own identity, launched hosts with per-process logs, admission-record readers, and fixtures that model previous hosts.
- `development_kit/scripts/startup_conflict_probe.py` — The probe drives the real Python entry point and the real shim through the ten startup-conflict scenarios and records every outcome as an observed oracle: exit code, refusal reason code, admission-record identity, process liveness, and a sentinel that marks any forbidden worker.
- `development_kit/scripts/p10_save_copy_regression.py` — The native regression drives the real shared-session attach, adopt, lock and snapshot flow against a live COMSOL 6.4 Desktop session with the production capped-volume writer, proving the unaligned-tail and one-byte-under write-time refusals with zero bytes at the target, the exact-cap acceptance at the aligned bound with manifest hash, per-call volume-cleanup reports without residue, source immutability and server preservation.
- `development_kit/scripts/ownership_gate_probe.py` — The probe runs the six-step transport ownership sequence in one isolated domain, including switch refusal while a host is live, verified process, listener, lease and record cleanup, one contained shim worker, overlapping-start refusal, and unverified-cleanup refusal.
- `development_kit/scripts/transport_parity_probe.py` — The probe compares the capabilities result of the direct Python host and the shim under identical settings that differ only in the transport selection.
- `development_kit/scripts/installed_shim_probe.py` — The probe drives one shim session through the MCP client and verifies Python-free discovery, one worker spawn, deployment identity, a warm call, and a clean exit.
- `development_kit/scripts/dsh_bridge_smoke.py` — The smoke test checks that the DSH bridge resolves the configured transport and that both transports serve the same tool surface with settings and a discovery manifest bound to each other.
- `development_kit/scripts/shim_independent_owner_probe.py` — The probe hard-kills a real shim and verifies that an ordinary worker child dies with the shim's job while an independent owner launched like a durable job worker survives.
- `development_kit/scripts/p00_summarize_artifacts.py` — The script builds the P00 baseline, attribution, latency, and target-decision artifacts from one scenario-runner evidence root. It launches no process.
- `development_kit/scripts/native_adjoint_licensed_gate.py` — This repository-only alpha7.1 gate applies the trusted native adjoint structure on an immutable derived model and emits separate path-redacted and private receipts.
- `development_kit/scripts/native_gradient_licensed_gate.py` — This repository-only licensed runner computes one-variable or full-vector native adjoint derivatives. It freezes wavelength controls, validates generated solution/dataset identities, and emits bounded public/private receipts.
- `development_kit/scripts/native_gradient_fd_licensed_gate.py` — This repository-only licensed runner performs fresh-model three-step central finite-difference validation for every native-gradient component with durable point rows and independent error checks.
- `development_kit/scripts/native_gradient_directional_licensed_gate.py` — This repository-only licensed runner validates the full native gradient with an independently solved deterministic two-variable directional perturbation and durable point rows.
- `development_kit/scripts/native_optimizer_licensed_gate.py` — This repository-only licensed runner enforces caller-owned solver, iteration, move, per-model element, baseline/finalist mesh-quality, wall, and artifact budgets with fresh-forward finalist validation.
- `development_kit/scripts/robust_shape_adapter_licensed_gate.py` — This repository-only alpha7.2 gate creates, reloads, and failure-rolls-back trusted Deformed Geometry controls on an immutable derived periodic-MIM model without solving.
- `development_kit/scripts/robust_gradient_ladder_licensed_gate.py` — This repository-only alpha7.2 S4 gate holds one shared lease. Fresh processes run serial native, finite-difference, directional, and GCMMA validation with caller-only budgets. MMA validation requires explicit selection.
- `development_kit/scripts/robust_pedot_fixture.py` — This repository-only compiler audits private OX/MR CSV tensor conventions and emits a path-redacted hash-bound 24-condition acceptance manifest.
- `development_kit/scripts/lin2025_pedot_shape_licensed_gate.py` — This repository-only licensed gate saves, reloads, and audits derived Lin2025 PEDOT-cylinder shape controls without solving.
- `development_kit/scripts/pedot_material_ownership_probe.py` — This repository-only licensed probe reads material tags, domain selections, and bounded property identities without solving or mutating the source model.
- `development_kit/scripts/verify_robust_gradient_ladder_receipt.py` — This repository-only alpha7.2 S4 verifier independently reads every licensed ladder receipt and log again. It recomputes canonical gradient and optimizer evidence. It rejects drift in identity, ordering, budget, cleanup, fallback, or artifacts.
- `development_kit/scripts/research_adapter_template_probe.py` — This repository-only licensed probe starts the current source tree with isolated settings. It audits one immutable COMSOL template read-only over serial stdio. It emits separate path-redacted and private receipts.
- `development_kit/scripts/research_adapter_gate_server.py` — This repository-only candidate server adds two private calls for the licensed S4 gate. They bind the trusted periodic-MIM backend to a provenance-tracked derived model.
- `development_kit/scripts/research_adapter_licensed_gate.py` — This isolated serial stdio gate applies one trusted MIM candidate to a derived copy. It collects one-point Wave Optics evidence and checks source preservation and solver cleanup.
- `development_kit/scripts/planning_code_gate.py` — The script verifies the exact frozen planning-code compatibility surface.
- `development_kit/scripts/python_compatibility_licensed_gate.py` — The script runs the pinned Python and COMSOL compatibility regression on a licensed host.
- `development_kit/scripts/reference_power_gate_preflight.py` — The script validates reference-power gate inputs without starting COMSOL.
- `development_kit/scripts/surrogate_dnn_capability_probe.py` — This repository-only licensed probe inspects COMSOL 6.4 surrogate-training study steps and DNN functions. A bounded receipt records exact properties, methods, defaults, allowed values, seeds, and save/reload behavior. The probe performs no generic mutation.
- `development_kit/scripts/adopted_client_licensed_preflight.py` — This repository-only licensed probe tests adopted clients with real MPh 1.3.1. It checks that a created `Model` has no client back-reference. It checks explicit client adoption, refusal of stale models, and node resolution through the adopted client. It then releases the client it created.
- `development_kit/scripts/mph14_lane_probe.py` — This repository-only runner tests the solver-free adapter and surrogate suites with an MPh 1.4.0 overlay on the existing interpreter. It records why this measurement must not use a venv. A venv `python.exe` re-execs. Parent and child then disagree on the worker PID. This environment difference causes durable-job test failures and does not establish an MPh defect.
- `development_kit/scripts/surrogate_dnn_licensed_gate.py` — This repository-only licensed gate applies the typed surrogate DNN adapter in real COMSOL. It checks construction, all default readbacks, data-source argument binding, and save/reload identity. It also checks duplicate refusal, mid-batch rollback, and cleanup of owned resources.
- `development_kit/scripts/surrogate_dnn_data_diagnostic.py` — This repository-only licensed diagnostic determines the accepted DNN training-data encoding and split-mode contract through bounded experiments. Neither reference tables nor error messages specify them.
- `development_kit/scripts/surrogate_gate_oracles.py` — Independent frozen-split, COMSOL prediction, ONNX reference-evaluation and semantic-mutation oracles for licensed gates. Never packaged.
- `development_kit/scripts/surrogate_training_licensed_gate.py` — This repository-only licensed gate trains, tests, and continues a COMSOL-native DNN surrogate in real COMSOL. It checks real losses, trained identity, seed-controlled reproducibility, and refusal of continuation identity mismatches. It also checks non-DNN baselines on the identical split and cleanup of owned resources.
- `development_kit/scripts/surrogate_export_licensed_gate.py` — This repository-only licensed gate exports a trained COMSOL DNN surrogate to ONNX. It checks deterministic byte-stable export, the ONNX graph and weight initializers, and format independence from the filename extension. It also checks content-hash manifest binding, consistency refusal, and out-of-domain escalation.
- `development_kit/scripts/surrogate_campaign_licensed_gate.py` — This repository-only licensed gate runs prediction-to-FEM escalation in real COMSOL. It checks prediction-only screening, forced out-of-domain escalation, fresh solves for each candidate, and measured surrogate error.
- `development_kit/scripts/surrogate_prediction_eval_probe.py` — This repository-only licensed probe resolves which COMSOL call can evaluate a trained DNN function, recording each attempted evaluation path and its exact outcome.
- `development_kit/scripts/surrogate_point_eval_probe.py` — This repository-only licensed probe resolves the Point-dataset and numerical-evaluation chain a geometry-free surrogate model would require, recording why it cannot be built.
- `development_kit/scripts/surrogate_fem_eval_probe.py` — This repository-only licensed probe determines which numerical evaluation node returns a real value from a solved model. It distinguishes a working Global node from an Eval node that silently returns an empty array.
- `development_kit/scripts/release_gate.py` — The script runs compile, test, package, clean-install, and installed-discovery gates.
- `development_kit/scripts/release_facts.py` — The script generates and checks the durable release-facts view from live implementation data.
- `development_kit/scripts/regenerate_tool_snapshots.py` — The script regenerates frozen tool-schema, profile-name, feature-name, deployment-identity, release-facts, and support-matrix counts after a public surface change.
- `development_kit/scripts/run_real_release_gate.py` — The script orchestrates the explicit serial licensed COMSOL release gate.
- `development_kit/scripts/sbom_probe.py` — The script generates a deterministic CycloneDX SBOM from the locked installed runtime.
- `development_kit/scripts/security_gate.py` — The script evaluates pip-audit findings against the exact expiring review policy.
- `development_kit/scripts/settings_gui_locales.py` — The script generates and checks deterministic English, Simplified Chinese, and Traditional Chinese gettext catalogs.
- `development_kit/scripts/settings_gui_icon.py` — The script crops, pads, and PNG-compresses a user-supplied high-resolution logo into the packaged multi-size Windows icon.
- `development_kit/scripts/settings_gui_package_probe.py` — The script verifies Settings GUI wheel and source-distribution membership.
- `development_kit/scripts/settings_gui_visual_capture.py` — The script captures real Tk locale, DPI, and state screenshots in isolated processes.
- `development_kit/scripts/standalone_licensed_gate.py` — The script runs the explicit serial COMSOL 6.4 standalone build, pause, exact-resume, physical, and cleanup acceptance.
- `development_kit/scripts/thermo_optomechanical_licensed_gate.py` — The script generates and validates the serial licensed COMSOL 6.4 thermal-structural-moving-mesh-optical replay fixture.
- `development_kit/scripts/shared_interactive_licensed_gate.py` — The script runs bounded non-owning shared Desktop/Server prepare and readback acceptance phases.

## Test fixtures and frozen snapshots

- `development_kit/tests/__init__.py` — The file marks the dependency and process test suite as a Python package.
- `development_kit/tests/test_native_adjoint_licensed_gate.py` — The module verifies the alpha7.1 licensed gate's solver-free preflight, caller-declared budgets, host admission, and redacted receipt boundary.
- `development_kit/tests/test_native_gradient_licensed_gate.py` — The module verifies the native-gradient runner's solver-free modes, caller-relative commit admission, exact derivative identity, redaction, and cleanup contracts.
- `development_kit/tests/test_native_gradient_fd_licensed_gate.py` — The module verifies the finite-difference runner's frozen step policy, exact native receipt binding, bounded point count, and solver-free behavior.
- `development_kit/tests/test_native_gradient_directional_licensed_gate.py` — The module verifies deterministic normalized direction generation, bounded directional steps, exact native identity binding, and solver-free preview.
- `development_kit/tests/test_native_optimizer_licensed_gate.py` — The module verifies solver-node iteration/move limits, caller-owned mesh admission, finite objective normalization, and absence of host-resource defaults.
- `development_kit/tests/fixtures/semantic_retrieval_evaluation.json` — This fixture contains the frozen judged semantic retrieval queries.
- `development_kit/tests/snapshots/baseline_tool_schemas.json` — This snapshot freezes the baseline public tool schemas.
- `development_kit/tests/snapshots/full_tool_schemas.json` — This snapshot freezes every registered public tool schema.
- `development_kit/tests/snapshots/feature_tool_names.json` — This snapshot freezes the membership of every independent default-off feature overlay.
- `development_kit/tests/snapshots/profile_tool_names.json` — This snapshot freezes tool membership for every static profile.

## Licensed and subprocess integration tests

- `development_kit/tests/integration/__init__.py` — The file marks explicit subprocess-isolated integration tests as a Python package.
- `development_kit/tests/integration/acceptance_resources.py` — The module requires caller-declared host resources for licensed integration entry points.
- `development_kit/tests/integration/probes/acoustics_pde.py` — This probe validates analytical Pressure Acoustics and Poisson PDE models plus the typed interface surface.
- `development_kit/tests/integration/clientapi_property_acceptance.py` — This gate checks constrained clientapi property round trips without solving.
- `development_kit/tests/integration/coordinator_claim_kill.py` — The helper stops only the exact coordinator process after a durable claim.
- `development_kit/tests/integration/derived_geometry_acceptance.py` — This gate checks typed derived-geometry edits on controlled COMSOL input.
- `development_kit/tests/integration/durable_cancel_acceptance.py` — This gate checks real durable cancellation with an explicit local fixture.
- `development_kit/tests/integration/incidence_configuration_acceptance.py` — This gate checks typed periodic incidence mutation and readback.
- `development_kit/tests/integration/live_profile_acceptance.py` — This gate checks fresh-host profile discovery and bounded live calls.
- `development_kit/tests/integration/native_cancel_signature_probe.py` — This probe inspects native cancellation signatures without invoking cancellation.
- `development_kit/tests/integration/periodic_mesh_acceptance.py` — This gate checks periodic mesh audit and clone-only mesh smoke behavior.
- `development_kit/tests/integration/reference_power_acceptance.py` — This coordinator runs the licensed reference-power acceptance worker.
- `development_kit/tests/integration/resource_admission_acceptance.py` — This gate checks detached resource admission on controlled COMSOL input.
- `development_kit/tests/integration/semantic_benchmark_soak.py` — This gate runs the frozen semantic retrieval soak and concurrent burst.
- `development_kit/tests/integration/semantic_feature_acceptance.py` — This gate checks fresh-stdio base-profile discovery and opt-in semantic-feature tools.
- `development_kit/tests/integration/semantic_retrieval_acceptance.py` — This gate checks isolated semantic retrieval against a pinned local index.
- `development_kit/tests/integration/semantic_worker_containment.py` — This gate checks semantic worker hang and crash containment.
- `development_kit/tests/integration/test_native_cancel_candidate.py` — This gate checks the native cancellation candidate across fresh processes.
- `development_kit/tests/integration/test_real_comsol.py` — The module collects opt-in fresh-process COMSOL probes.
- `development_kit/tests/integration/wave_optics_point_audit_acceptance.py` — This gate checks the controlled one-point Wave Optics evidence matrix.
- `development_kit/tests/integration/wave_optics_preflight_acceptance.py` — This gate checks read-only Wave Optics preflight evidence.
- `development_kit/tests/integration/probes/capacitor.py` — This probe solves the standalone analytic capacitor fixture.
- `development_kit/tests/integration/probes/study_mesh.py` — This probe exercises standalone clientapi study and mesh behavior.
- `development_kit/tests/integration/probes/unicode_save.py` — This probe checks standalone Unicode-path model saving.

## Dependency and process tests

- `development_kit/tests/test_acceptance_cleanup.py` — The tests cover licensed-gate cleanup accounting without starting COMSOL.
- `development_kit/tests/test_acceptance_resources.py` — The tests cover caller-declared, live-bounded licensed acceptance resources.
- `development_kit/tests/test_acoustic_duct_recipe.py` — The tests cover staging, cleanup ordering, collision refusal, and sharing retries for the acoustic recipe.
- `development_kit/tests/test_acoustics_pde.py` — The tests cover bounded Acoustics and mathematical PDE interface and boundary transactions without COMSOL.
- `development_kit/tests/test_electro_chemistry.py` — The tests cover the isolated electrochemistry profile surface, rollback, and offline catalog without COMSOL.
- `development_kit/tests/test_alpha73_public_surface.py` — The tests cover the alpha7.3 public surface: frozen comsolless dispatch, cold discovery, and package boundaries.
- `development_kit/tests/test_artifact_chain.py` — The tests cover bounded solver-free artifact hash-chain verification.
- `development_kit/tests/test_surrogate_campaign.py` — The tests cover solver-free bounded campaign specification, prediction-only screening, ranking escalation rules, fresh-FEM promotion, and the no-prediction-promotion invariant.
- `development_kit/tests/test_surrogate_gate_oracles.py` — Regression tests for exact lane identity, worker propagation, disjoint test rows, table corruption and independently computed RMSE.
- `development_kit/tests/test_surrogate_dnn_adapter.py` — The tests cover surrogate DNN configuration sealing, typed write-plan derivation, deferred argument binding, and failure-atomic rollback without COMSOL. They check the boundary between solver-free and licensed modules. A structural check requires the licensed bridge to access Java only through the adapter.
- `development_kit/tests/test_surrogate_export.py` — The tests cover solver-free surrogate export-artifact content hashing, sealed export manifests, prediction-consistency tolerances, and out-of-domain registry integration.
- `development_kit/tests/test_surrogate_fields_and_splits.py` — The tests cover solver-free surrogate field-schema, transform round-trip, deterministic split, and adversarial leakage contracts.
- `development_kit/tests/test_surrogate_manifests.py` — The tests cover solver-free surrogate dataset, schema, split, and transform manifest contracts.
- `development_kit/tests/test_surrogate_onnx_runtime.py` — The tests cover solver-free ONNX protobuf decoding, operator coverage, transB weight layout, input binding, refusal paths, and regression against a real COMSOL export.
- `development_kit/tests/test_surrogate_registry.py` — The tests cover solver-free surrogate model-card sealing, lifecycle transitions, drift detection, out-of-domain policy, and prediction-evidence separation.
- `development_kit/tests/test_surrogate_rows.py` — The tests cover solver-free surrogate row-provenance binding, ineligible-row retention, ledger summarization, and deterministic Latin-hypercube design reproducibility.
- `development_kit/tests/test_surrogate_training_metrics.py` — The tests cover solver-free surrogate physical-unit metrics, deterministic non-DNN baselines, baseline comparison, continuation identity rules, and multi-seed stability reporting.
- `development_kit/tests/test_acdc_differential_coils_recipe.py` — The tests cover static portability and input contracts for the differential-coil recipe.
- `development_kit/tests/test_attached_job_backend.py` — The tests cover immutable attached-job targets, handoff, worker execution, resume, cancellation, and preservation.
- `development_kit/tests/test_async_solver.py` — The tests cover asynchronous solver thread state with fake studies.
- `development_kit/tests/test_basic.py` — The tests cover basic server helpers and registration assumptions.
- `development_kit/tests/test_bounded_steps.py` — The module solver-free tests bounded-step receipts, checkpoint usability, crash/cancel/replay decisions, and job-status surfacing.
- `development_kit/tests/test_cancel_state_machine.py` — The tests cover deterministic cancellation state transitions without wall-clock sleeps.
- `development_kit/tests/test_clientapi_properties.py` — The tests cover constrained clientapi property access with mocks.
- `development_kit/tests/test_control_plane_metrics.py` — The tests cover bounded control-plane latency, overload, and fairness evidence.
- `development_kit/tests/test_control_plane_startup.py` — The tests cover solver-free cold discovery and startup budgets.
- `development_kit/tests/conftest.py` — The module prepares the shared ASCII runtime parent for dependency-only tests. On Windows it also adds `CREATE_NO_WINDOW` to every test-spawned child that does not set `creationflags`, so console-subsystem children of console-less parents open no window.
- `development_kit/tests/mcp_test_support.py` — The module decodes public in-process MCP tool results consistently across the legacy SDK 1.x and conservative SDK 2.0 base.
- `development_kit/tests/semantic_test_support.py` — The module provides sanitized subprocess environments for semantic isolation tests.
- `development_kit/tests/test_compatibility_registry.py` — The module solver-free tests the compatibility/skill registry matrix, hashes, and cold discovery.
- `development_kit/tests/test_deployment_identity.py` — The tests cover package version, build identity, and fresh-process deployment consistency.
- `development_kit/tests/test_discovery_manifest.py` — The tests cover discovery-manifest capture determinism, freshness bindings, tamper refusal, pagination coverage, hash-seed independence, and byte equality with the real stdio server.
- `development_kit/tests/test_derived_geometry.py` — The tests cover typed derived-geometry edits without COMSOL.
- `development_kit/tests/test_durable_job_control_plane.py` — The tests cover durable submission, reconciliation, status, cancellation, and resume behavior.
- `development_kit/tests/test_durable_io_cross_platform.py` — The tests drive the platform-specific durable I/O branches (the POSIX no-follow parent walk, the POSIX quarantine-and-verify deletion, the Windows opened-identity deletion, the non-native fsync and directory-publication arms) on both platforms through a delegating os proxy with scripted syscalls, so each single-platform coverage gate sees the real branch decisions without weakening any policy.
- `development_kit/tests/test_durable_primitives.py` — The tests cover versioned canonical bytes, bounded hashing, atomic writes, and row recovery.
- `development_kit/tests/test_dependency_license_gate.py` — The tests cover deterministic dependency-license receipts and fail-closed review behavior.
- `development_kit/tests/test_dependency_drift_report.py` — The tests cover dependency scopes, PEP 503 names, project-range exclusions, exact dependency pairs, bootstrap tools, and complete lock drift.
- `development_kit/tests/test_environment_identity.py` — The tests cover redacted solver-free environment identity.
- `development_kit/tests/test_evidence_contracts.py` — The tests cover physical evidence, policies, and immutable migration contracts.
- `development_kit/tests/test_evidence_integrity_controls.py` — The tests cover default-on settings, explicit per-check opt-out, and fail-closed disclosure.
- `development_kit/tests/test_evidence_integrity_stdio.py` — The module discovers and invokes both evidence guard tools over real solver-free MCP stdio.
- `development_kit/tests/test_evidence_integrity_verifier.py` — The tests cover settings-aware formal evidence verification and resume identity checks.
- `development_kit/tests/test_user_guides.py` — The module checks documented settings, tool names, warnings, and bilingual guide contracts.
- `development_kit/tests/test_field_artifacts.py` — The tests cover bounded durable scalar field serialization.
- `development_kit/tests/test_field_bundle.py` — The tests cover field-evidence request normalization and identity.
- `development_kit/tests/test_field_dataset.py` — The tests cover read-only dataset adaptation to field evidence.
- `development_kit/tests/test_field_discovery.py` — The tests cover locale-safe field dataset discovery.
- `development_kit/tests/test_field_interpolation.py` — The tests cover bounded field interpolation onto declared grids.
- `development_kit/tests/test_field_manifest.py` — The tests cover versioned field-evidence manifests and hashes.
- `development_kit/tests/test_field_matrix.py` — The tests cover validation-matrix binding to field requests.
- `development_kit/tests/test_field_pipeline.py` — The tests cover the raw-sample to durable field-evidence pipeline.
- `development_kit/tests/test_field_render.py` — The tests cover isolated bounded field PNG rendering.
- `development_kit/tests/test_field_review.py` — The tests cover paired field-review bundle assembly.
- `development_kit/tests/test_field_sampling.py` — The tests cover bounded slice selection from raw field samples.
- `development_kit/tests/test_field_tools.py` — The tests cover public field discovery and extraction adapters.
- `development_kit/tests/test_geometry.py` — The tests cover geometry helpers without a COMSOL client.
- `development_kit/tests/test_geometry_selections.py` — The tests cover bounded named Box and rectangular-side selection transactions without COMSOL.
- `development_kit/tests/test_geometry_tools.py` — The tests cover structured input contracts for the difference/union geometry tools.
- `development_kit/tests/test_incidence_config.py` — The tests cover typed periodic incidence preview and mutation gates.
- `development_kit/tests/test_integration_boundaries.py` — The tests cover isolation and safety boundaries for integration probes.
- `development_kit/tests/test_installed_stdio_probe.py` — The tests cover installed stdio probe result decoding.
- `development_kit/tests/test_research_adapter_template_probe.py` — The module solver-free tests candidate-probe isolation, path bounds, settings, redaction, and atomic receipt behavior.
- `development_kit/tests/test_research_adapter_licensed_gate.py` — The module solver-free tests the S4 licensed gate's dry-run binding and isolated strict settings.
- `development_kit/tests/test_job_state_stress.py` — The module stress-tests durable state readers and writers without COMSOL.
- `development_kit/tests/test_launcher_distribution.py` — The tests cover launcher portability and runs its PowerShell 5.1 and pwsh acceptance suite on Windows.
- `development_kit/tests/test_lexical_manual.py` — The tests cover bounded SQLite lexical manual search and page reading.
- `development_kit/tests/test_material_expressions.py` — The tests cover solver-free dispersive material-expression previews.
- `development_kit/tests/test_mcp_sdk2_compatibility.py` — The module locks the reviewed MCP SDK 2.2.x lane, unchanged wire schemas, absent modern-protocol opt-in, and legacy stdio revisions.
- `development_kit/tests/test_protocol_identity.py` — The module locks the separated SDK, protocol-revision, and Tasks wire-generation identities and the public SDK extension hooks.
- `development_kit/tests/test_tasks_extension.py` — The tests cover the Tasks mapping contract against a fake durable engine, including opt-in gating, idempotency, TTL, and cancellation limits.
- `development_kit/tests/test_tasks_server_registration.py` — The tests cover real-server Tasks advertisement, additive registration, and removed-method absence.
- `development_kit/tests/test_dbmodel_operations.py` — The tests cover the `dbmodel://` operation contract, including the default-off write gate, refused overwrite, and revision collisions.
- `development_kit/tests/test_solver_owners.py` — The tests cover the two-owner one-core ceiling, verified-absence release, and cross-owner isolation.
- `development_kit/tests/test_operation_ledger.py` — The tests cover append-only operation journaling, replay recovery, artifact immutability, and preserved cleanup uncertainty.
- `development_kit/tests/test_model_manager_gate.py` — The module binds the default-off Model Manager write gate to operation admission and checks the advertised capability metadata.
- `development_kit/tests/test_model_manager_runtime.py` — The tests cover the default-off Model Manager feature gate, upload setting, collision refusals, and durable journalling without a solver.
- `development_kit/tests/test_mesh.py` — The tests cover mesh helpers without a COMSOL client.
- `development_kit/tests/test_mim_patch.py` — The tests cover patch-metasurface helper behavior without a COMSOL client.
- `development_kit/tests/test_mim_recipe_contracts.py` — The tests cover solver-free safety contracts shared by the standalone MIM recipes.
- `development_kit/tests/test_mph_inspection.py` — The module solver-free tests bounded offline `.mph` archive inspection, summaries, and refusals.
- `development_kit/tests/test_model_identity.py` — The module solver-free tests the offline model-identity contract, checkpoint readiness, and passive session lanes.
- `development_kit/tests/test_model.py` — The tests cover model management helpers without a COMSOL client.
- `development_kit/tests/test_outcome_contract.py` — The tests cover orthogonal execution, evidence, and scientific outcome contracts.
- `development_kit/tests/test_offline_export.py` — The module solver-free tests offline export-manifest construction, tamper rejection, and dispatch.
- `development_kit/tests/test_observation.py` — The module solver-free tests observation outcomes, PID reuse detection, and exact-owner cleanup decisions.
- `development_kit/tests/test_operation_arbiter.py` — The tests cover durable serialization and responsive control-plane operation classes.
- `development_kit/tests/test_native_cancel_probe.py` — The tests cover native cancellation discovery and allowlisting without COMSOL.
- `development_kit/tests/test_namespace_compatibility.py` — The tests cover canonical package identity and the bounded legacy import interval.
- `development_kit/tests/test_native_runtime.py` — The tests cover the native-runtime manifest, main-thread preload, representative lazy native calls, and the default OpenBLAS thread bound with its explicit override.
- `development_kit/tests/test_ownership.py` — The tests cover solver ownership, leases, and collision detection.
- `development_kit/tests/test_parameters.py` — The tests cover parameter tools without a COMSOL client.
- `development_kit/tests/test_path_policy.py` — The tests cover configured model-read and owned-artifact path containment.
- `development_kit/tests/test_surrogate_public_tools.py` — The tests cover the five bounded public surrogate tools without COMSOL. They check typed contracts, the frozen `dbmodel://` source kind, document verification, dataset shape, and evidence separation. They also check real dispatch, cold discovery, and path containment.
- `development_kit/tests/test_parallel_plate_capacitor_recipe.py` — The tests cover the standalone capacitor recipe without starting COMSOL.
- `development_kit/tests/test_periodic_mesh_audit.py` — The tests cover periodic mesh evidence and clone-only smoke logic.
- `development_kit/tests/test_physics.py` — The tests cover physics helpers without a COMSOL client.
- `development_kit/tests/test_portfolio_verifier.py` — The tests cover policy-free summary citations against exact hashed evidence chains.
- `development_kit/tests/test_power_audit.py` — The tests cover solver-free declared physical-power evidence.
- `development_kit/tests/test_process_control.py` — The tests cover exact-identity process inspection and termination policy.
- `development_kit/tests/test_process_inventory_stress.py` — The module stress-tests host inventory under PID churn without COMSOL.
- `development_kit/tests/test_python_compatibility_gate.py` — The tests cover the compatibility gate's raced-worker identity tolerance.
- `development_kit/tests/test_public_error_redaction.py` — The tests cover stable path-free public failures across tools, resources, and integrity receipts.
- `development_kit/tests/test_property_transport.py` — The tests cover bounded JSON transport for clientapi properties.
- `development_kit/tests/test_public_input_contracts.py` — The tests cover bounded discovery schemas and matching pre-side-effect runtime limits.
- `development_kit/tests/test_quality_properties.py` — The module provides seeded property tests and exhaustive safety-decision branch cases for foundation contracts.
- `development_kit/tests/test_quality_gate.py` — The tests cover exact coverage floors and fail-closed quality-policy evaluation.
- `development_kit/tests/test_real_fixture_contract.py` — The tests cover portable contracts for controlled licensed fixtures.
- `development_kit/tests/test_recipe_paths.py` — The tests cover standalone recipe output path policy.
- `development_kit/tests/test_reference_power_acceptance.py` — The tests cover reference-power acceptance contracts and preflight.
- `development_kit/tests/test_reference_power_gate.py` — The tests cover pure reference-power receipt evaluation.
- `development_kit/tests/test_reference_power_release_orchestrator.py` — The tests cover mandatory serial release orchestration with fake processes.
- `development_kit/tests/test_reference_power_runner.py` — The tests cover reference-power coordinator and worker process boundaries.
- `development_kit/tests/test_release_engineering.py` — The tests cover repository, dependency, fixture, archive, and release policies.
- `development_kit/tests/test_engineering_fixture_builder.py` — The tests cover the engineering fixture builder without COMSOL. They check single-core enforcement, absolute ASCII output isolation, staging, publication, and refusal to overwrite a model. They also check save-failure propagation without residue and release-failure accounting. Scope checks prevent claims of physical validity.
- `development_kit/tests/test_release_facts.py` — The tests cover the generated release-facts view against live implementation data.
- `development_kit/tests/test_release_receipts.py` — The tests cover deterministic SBOM and release inventory receipts.
- `development_kit/tests/test_release_source.py` — The tests cover the release metadata reader without a network: asset names, the reason code of every failed read, the offline copy and its age limit, the local file check, and a download that is published only when it matches the release.
- `development_kit/tests/test_research_adapters.py` — The tests cover exact trusted-template manifests, closed x/y mutation scope, and live-tree drift rejection.
- `development_kit/tests/test_adjoint_adapter.py` — The tests cover native adapter readback, unit canonicalization, and rollback on mutation failure.
- `development_kit/tests/test_adapter_protocol.py` — The tests cover the project-owned COMSOL adapter protocol without COMSOL. They check explicit conversion, failure-atomic rollback, error translation, and step-6 typed Java access and feature lifecycle. They also check MPh 1.3.1/1.4 behavior parity.
- `development_kit/tests/test_adapter_migration_inventory.py` — The tests enforce the S4A direct-call inventory. Every measured module needs a declared disposition. A migrated module must have no direct call site. Synthetic trees exercise each ledger rule so an inactive rule cannot pass unnoticed.
- `development_kit/tests/test_derivative_support.py` — The tests cover strict derivative-support identities, variable mappings, objective contracts, and immutable normalization.
- `development_kit/tests/test_gradient_contracts.py` — The tests cover caller-budgeted native optimizer and exact gradient-row contracts.
- `development_kit/tests/test_native_gradient_comparison.py` — The tests cover independent finite-difference, sign, cosine, directional, and step-sensitivity gradient checks.
- `development_kit/tests/test_robust_conditions.py` — The tests cover complete or explicitly sparse configurable multi-condition and material-state tables.
- `development_kit/tests/test_native_gradient_gate_checks.py` — The tests cover joint component, cosine, sign, three-step, and directional gradient acceptance.
- `development_kit/tests/test_robust_material_mapping.py` — The tests cover diagonal optical tensor axes, source columns, time convention, and no-extrapolation identity.
- `development_kit/tests/test_robust_pedot_fixture.py` — The tests cover private-data-redacted OX/MR CSV auditing and complete 24-condition fixture compilation.
- `development_kit/tests/test_pedot_material_ownership_probe.py` — The tests cover source-bound dry run, bounded material selection/property inspection, redaction, and cleanup for the read-only licensed probe.
- `development_kit/tests/test_robust_gradient_ladder_licensed_gate.py` — The tests cover required caller budgets, startup-only admission, shared-lease sequencing, exact gradient thresholds, and explicit non-fallback MMA disposition.
- `development_kit/tests/test_native_optimizer_gate_checks.py` — The tests cover method-bound manual GCMMA/MMA selection and rejects automatic fallback.
- `development_kit/tests/test_shape_support.py` — The tests cover geometry-derived minimum gap, per-model mesh admission, invariant guards, and model retention.
- `development_kit/tests/test_native_gradient_support_matrix.py` — The module validates the redacted alpha7.1 native-gradient capability matrix and receipt boundary.
- `development_kit/tests/test_resource_admission.py` — The tests cover resource policy normalization, telemetry, and admission decisions.
- `development_kit/tests/test_results.py` — The tests cover result normalization without a COMSOL client.
- `development_kit/tests/test_runtime_paths.py` — The tests cover shared ASCII-safe runtime and lease paths.
- `development_kit/tests/test_schema_registry.py` — The tests cover named schema coverage and version support resolution.
- `development_kit/tests/test_security_gate.py` — The tests cover vulnerability report parsing and expiring allowlist policy.
- `development_kit/tests/test_worker_runtime_isolation.py` — The tests cover per-worker synthetic runtime-root isolation and shared-default exclusion.
- `development_kit/tests/test_progressive_discovery.py` — The tests cover the cold-start byte budget, catalog, and cursor paging boundaries.
- `development_kit/tests/test_semantic_contracts.py` — The tests cover semantic benchmark contracts, limits, and import safety.
- `development_kit/tests/test_semantic_index.py` — The tests cover immutable semantic index construction and publication.
- `development_kit/tests/test_semantic_retrieval.py` — The tests cover deterministic vector retrieval, filtering, fusion, and cache identity.
- `development_kit/tests/test_semantic_tools.py` — The tests cover semantic feature schemas, configuration, and degradation behavior.
- `development_kit/tests/test_semantic_worker_protocol.py` — The tests cover isolated semantic worker protocol and containment.
- `development_kit/tests/test_server.py` — The tests cover server construction and capabilities without starting a transport.
- `development_kit/tests/test_settings.py` — The tests cover grouped settings defaults, validation, and fallback errors.
- `development_kit/tests/test_settings_transport.py` — The tests cover the settings transport field: defaults, shim identity requirements, degradation behavior, and version readability.
- `development_kit/tests/test_bounded_save.py` — The tests cover the bounded Save Copy boundary matrix solver-free (fake volume): the write-time bound never exceeds the caller cap, sub-granularity caps are refused without a write, provider crash and refusal typing, exact-cap acceptance with manifest hash, write-time overflow refusals at and below the cap, mid-write crash cleanup, discard on every unconsumed path (target or manifest collision, failing target factory, refused precondition), the cleanup gate (reported residue or a raising teardown keeps the valid copy but returns `snapshot_cleanup_pending` with a durable recovery record), failure-atomic construction with rollback evidence, and the real admin-gated 512-byte-cluster VHD volume with residue-free teardown.
- `development_kit/tests/test_host_admission.py` — The tests pin the host-admission contract: exact-record release, verified stale recovery, live descendant and solver-lease refusals, uncertain evidence, the containment rules on both platforms (a stale record whose containment cannot be read (POSIX containment-less, or a Windows job name lost with its last handle) is UNKNOWN and kept; a contained dead host recovers where readable; a live session member blocks; a session-leader-less group leader is refused), the explicit operator recovery matrix (a confirmation never overrides a live child the inventory still attributes to the host, other unreadable containment stays UNKNOWN, and the receipt keeps machine evidence apart from what the confirmation covers), the operator texts shared with the shim, and worker launch binding.
- `development_kit/tests/test_shim_probe_support.py` — The tests pin the source section of a probe record: a tree git can name is recorded with its commit and dirty paths, and a tree git cannot read is recorded as unreadable with the git message, never as an empty head; the stderr warning is one line, and only when the source is unreadable.
- `development_kit/tests/test_process_launch.py` — The tests pin that breakaway is requested only after a verified shim worker enables it, that a refusing enclosing job falls back inside the job, and that other launch failures are not retried.
- `development_kit/tests/test_detached_launch_windows.py` — The tests pin that detached job, watchdog and cancel launches use a hidden console instead of DETACHED_PROCESS, so neither the launched worker nor its console children ever open a terminal window.
- `development_kit/tests/test_alpha6_settings_gui_contract.py` — The module locks the alpha6 settings schema, location, launcher, and packaging contracts.
- `development_kit/tests/test_settings_gui_launcher.py` — The tests cover detached Settings GUI launch, handshake, profile discovery, and Tk import isolation.
- `development_kit/tests/test_settings_gui_direct_entry.py` — The tests cover the installed Settings GUI exact-path, validate-only, and explicit shortcut command contract.
- `development_kit/tests/test_settings_gui_package.py` — The tests cover Settings GUI distribution membership receipts.
- `development_kit/tests/test_settings_gui_root_launcher.py` — The tests cover the repository-root manual Settings GUI launcher under both supported PowerShell hosts.
- `development_kit/tests/test_shared_attach_request.py` — The tests cover the complete pre-lease shared-server attach gate.
- `development_kit/tests/test_shared_cleanup_contracts.py` — The tests cover non-owning detach and owned-cleanup outcome semantics.
- `development_kit/tests/test_shared_interactive_licensed_gate.py` — The tests cover the licensed shared interactive gate's solver-free specification path.
- `development_kit/tests/test_shared_model_locking.py` — The tests cover bounded shared-model revisions and exact enforcement locks.
- `development_kit/tests/test_shared_operation_dependencies.py` — The tests cover shared operations against the reused arbiter and path-containment dependencies.
- `development_kit/tests/test_shared_process_probe.py` — The tests cover redacted Windows process, listener, window, and version inventory.
- `development_kit/tests/test_shared_session_contracts.py` — The tests cover default-off feature and loopback endpoint contracts.
- `development_kit/tests/test_shared_session_identity.py` — The tests cover attached-server and exact model-selector identities.
- `development_kit/tests/test_shared_session_lifecycle.py` — The tests cover fake-client attach, failure cleanup, and external-resource-preserving detach.
- `development_kit/tests/test_shared_session_preflight.py` — The tests cover shared-preflight version gates and process identity hashing.
- `development_kit/tests/test_shared_session_registration.py` — The tests cover registration-time tolerance of the shared-session feature gate.
- `development_kit/tests/test_shared_session_tools.py` — The tests cover the public default-off shared lifecycle tools and capability surface.
- `development_kit/tests/test_shared_server_preflight.py` — The tests cover two-probe Desktop, listener, collision, and COMSOL release-line classification.
- `development_kit/tests/test_simulation_configuration.py` — The tests cover typed configuration normalization, classified diffs, and solver-free durable-job previews.
- `development_kit/tests/test_surrogate_training_job.py` — The tests cover durable surrogate-training spec binding, epoch journaling, resume without duplicates, deduplication, and solver-free preflight.
- `development_kit/tests/test_thermo_optomechanical_replay.py` — The tests cover the closed thermo-optomechanical specification, durable stage replay, result binding, save semantics, evidence validation, and cleanup.
- `development_kit/tests/test_study.py` — The tests cover study helpers without a COMSOL client.
- `development_kit/tests/test_standalone_executable.py` — The tests cover the reviewed Python-free Windows launcher build, deployment identity, durable inspection, and fixed launch contract.
- `development_kit/tests/test_standalone_acceptance_runner.py` — The tests cover the explicit licensed standalone acceptance orchestration without starting COMSOL.
- `development_kit/tests/test_standalone_tools.py` — The tests cover the standalone tools within `basic_fem`, public dispatch, metadata, and owned-artifact containment.
- `development_kit/tests/test_tool_catalog.py` — The tests cover deterministic tool catalog metadata and discovery.
- `development_kit/tests/test_tool_profiles.py` — The tests cover static profile selection, membership, and registration.
- `development_kit/tests/test_validation_collectors.py` — The tests cover adapters from validation points to evidence collectors.
- `development_kit/tests/test_validation_matrix.py` — The tests cover bounded validation-matrix specification normalization.
- `development_kit/tests/test_validation_rows.py` — The tests cover append-only validation row identity and durability.
- `development_kit/tests/test_adjoint_rows.py` — The tests cover crash-tail recovery, identity binding, and hash chaining for adjoint rows.
- `development_kit/tests/test_adjoint_optimization.py` — The tests cover bounded manifest expansion, source identity, and explicit resource submission for adjoint jobs.
- `development_kit/tests/test_robust_shape_adapter.py` — The tests cover exact source, tree, topology, policy, and x/y variable binding before robust ClientAPI work.
- `development_kit/tests/test_robust_adapter_configuration.py` — The tests cover tagged MIM/Lin2025 robust adapter binding and cross-contract drift rejection.
- `development_kit/tests/test_robust_shape_adapter_licensed_gate.py` — The tests cover the S3 licensed gate's caller-owned limits, solver-free dry run, redaction, and cleanup boundaries.
- `development_kit/tests/test_native_wall_watchdog.py` — The module deterministically verifies deadline cancellation, exact-attempt refusal, terminal exit, launch-failure evidence, and synthetic-job exclusion.
- `development_kit/tests/test_lin2025_pedot_cylinder.py` — The tests cover the Lin2025 PEDOT-cylinder fixture, topology, state, and explicit deformation-selection contracts.
- `development_kit/tests/test_lin2025_pedot_backend.py` — The tests cover failure-atomic Lin2025 ClientAPI control preparation and source-identity rejection.
- `development_kit/tests/test_lin2025_pedot_shape_licensed_gate.py` — The tests cover the Lin2025 licensed gate's hash-bound solver-free dry-run boundary.
- `development_kit/tests/test_robust_startup_admission.py` — The tests cover caller-owned absolute RAM/disk thresholds with startup-only evaluation semantics.
- `development_kit/tests/test_validation_runner.py` — The tests cover the solver-independent validation point loop.
- `development_kit/tests/test_validation_worker.py` — The tests cover detached validation worker boundaries and cleanup.
- `development_kit/tests/test_visual_review_contracts.py` — The tests cover host-confirmed visual-review requests and receipts.
- `development_kit/tests/test_wave_optics_audit.py` — The tests cover policy-separated one-point Wave Optics evidence.
- `development_kit/tests/test_wave_optics_preflight.py` — The tests cover threshold-free read-only Wave Optics preflight evidence.
- `development_kit/tests/test_workflow.py` — The tests cover durable staged workflow execution without COMSOL.

## Packaged runtime root

- `comsol_mcp/contracts/derivative_support.py` — The module defines solver-free native-derivative support, variable, objective, and constraint identities.
- `comsol_mcp/contracts/gradient_contracts.py` — The module defines immutable gradient rows and caller-budgeted native optimizer identities.
- `comsol_mcp/contracts/condition_table.py` — The module normalizes immutable configurable optimization condition tables and provenance-bound material states.
- `comsol_mcp/contracts/condition_controls.py` — The module normalizes explicit COMSOL tags, expressions, angle, and polarization mappings for robust condition execution.
- `comsol_mcp/contracts/material_mapping.py` — The module freezes source columns, diagonal tensor axes, time-harmonic convention, interpolation, and no-extrapolation policy for immutable material states.
- `comsol_mcp/contracts/material_tensor_rows.py` — The module validates caller-supplied OX/MR tensor samples and cross-binds them to condition wavelengths and source identities.
- `comsol_mcp/adapter/shape_controls.py` — The module binds the trusted periodic-MIM structure, tree audit, derivative support, shape policy, and x/y variables, then verifies failure-atomic Deformed Geometry control preparation.
- `comsol_mcp/contracts/condition_adapter.py` — The module normalizes the tagged periodic-MIM or Lin2025 adapter configuration and binds it to derivative and shape policies.
- `comsol_mcp/contracts/shape_support.py` — The module normalizes geometry-scale minimum-gap, mesh admission, invariant geometry, and retention policy.
- `comsol_mcp/contracts/startup_admission.py` — The module evaluates caller-owned absolute RAM/disk thresholds exactly once before robust work starts.
- `comsol_mcp/adapter/structure.py` — The module freezes trusted structure-family manifests and exact live-tree audit receipts.
- `comsol_mcp/adapter/adjoint.py` — The module configures the fixed periodic-MIM native Sensitivity/Optimization feature pair with failure-atomic rollback.
- `comsol_mcp/contracts/optical_cylinder_fixture.py` — The module freezes the Lin2025 PEDOT-cylinder source, OX/MR state, topology, and explicit shape-support selections.
- `comsol_mcp/adapter/optical_cylinder.py` — The module prepares failure-atomic ClientAPI Deformed Geometry controls for the derived Lin2025 PEDOT cylinder.
- `comsol_mcp/jobs/native_adjoint_runtime.py` — The module executes the licensed fixed-topology GCMMA lane with caller budgets, explicit datasets, remesh, fresh-forward, and physical evidence.
- `comsol_mcp/jobs/native_condition_gradients.py` — The module persists native condition gradients and validates replay without objective aggregation.
- `comsol_mcp/jobs/native_condition_receipts.py` — The module validates raw condition measurements without campaign state or scoring.
- `comsol_mcp/jobs/native_condition_collector.py` — The collector measures an explicit native forward condition or gradient on an owned clone and records raw evidence and cleanup.
- `comsol_mcp/adapter/condition_backend.py` — The backend applies declared optical conditions and collects native sensitivity outputs through ClientAPI.
- `comsol_mcp/contracts/native_condition.py` — The contract binds one explicit native condition to its source, wavelength, incidence and controls.
- `development_kit/tests/fixtures/native_condition_request.json` — The fixture supplies synthetic inputs for native request and collector tests.
- `development_kit/tests/test_native_condition_matrix.py` — The tests cover public native dispatch, raw evidence, cancellation, resource refusal, replay and cleanup.
- `development_kit/tests/test_native_condition_backend.py` — The tests preserve native sensitivity, solver readback, shape application and mesh admission regressions independently of campaign execution.
- `development_kit/tests/test_native_condition_gradients.py` — The tests preserve raw complex gradient, SI unit, baseline, replay, cancellation and tamper checks without objective aggregation.
- `comsol_mcp/jobs/native_wall_watchdog.py` — This detached process enforces the caller-owned licensed robust wall budget through exact-attempt durable cancellation without calling COMSOL.
- `comsol_mcp/jobs/adjoint_optimization_worker.py` — The module dispatches synthetic lifecycle fixtures or the licensed durable native-adjoint runtime and persists validated hash-chained terminal rows.

- `src/__init__.py` — This compatibility package aliases legacy imports to the canonical implementation modules.
- `comsol_mcp/__init__.py` — The module defines the single authored package version.
- `comsol_mcp/artifact_chain.py` — The module verifies bounded JSON artifact dependency chains without a solver.
- `comsol_mcp/adapter/__init__.py` — The module exposes the project-owned COMSOL adapter seam and resolves a backend lazily so importing it never imports MPh.
- `comsol_mcp/adapter/conversion.py` — The module performs explicit, version-neutral scalar and matrix conversion so no backend can silently coerce a value.
- `comsol_mcp/adapter/fake_backend.py` — The deterministic scripted backend runs adapter contract and parity tests without COMSOL, a JVM, or a lease. It implements the complete protocol, including step-6 typed Java access and container/node lifecycle operations.
- `comsol_mcp/adapter/migration_inventory.py` — The module defines the executable S4A direct-call inventory. AST measures identify direct MPh/ClientAPI sites. A ledger declares each module disposition. The checker fails if a fresh source scan differs from the declaration.
- `comsol_mcp/adapter/mph14_backend.py` — The module is the isolated MPh 1.4.0 lane, recording that lane's general matrix read and `dbmodel://` load capability without enabling a live operation.
- `comsol_mcp/adapter/mph_backend.py` — The module implements the MPh 1.3.1 reference backend. Only this backend constructs an MPh client for operational work. It defines the closed Java write-kind vocabulary and typed accessor probe. It also provides the enumerable-container and node-lifecycle operations required by the DNN bridge.
- `comsol_mcp/adapter/protocol.py` — The module defines the typed adapter protocol, request/result objects, and stable error codes. It defines the closed `JAVA_WRITE_KINDS` and `DNN_FEATURE_METHODS` vocabularies and the already-resolved node handle. Its operation list maps the six S4A steps.
- `comsol_mcp/build_identity.py` — The module derives package build identity from shipped paths and bytes.
- `comsol_mcp/compatibility.py` — The module loads and validates the packaged runtime compatibility declaration.
- `comsol_mcp/contracts/__init__.py` — The module exports lightweight public input contracts without solver imports.
- `comsol_mcp/contracts/job_submission.py` — The module defines bounded discriminated durable-job submission inputs.
- `comsol_mcp/contracts/mph_inspection.py` — The module defines bounded offline `.mph` inspection input contracts.
- `comsol_mcp/contracts/model_identity.py` — The module defines the bounded read-only model-identity request contract.
- `comsol_mcp/contracts/simulation_configuration.py` — The module defines closed typed simulation-configuration and diff-policy inputs.
- `comsol_mcp/contracts/thermo_optomechanical.py` — The module defines the closed durable thermal-to-optical replay input contract.
- `comsol_mcp/contracts/offline_export.py` — The module defines bounded offline export-validation input contracts.
- `comsol_mcp/contracts/structural.py` — The module applies shared public schema and runtime structural limits.
- `comsol_mcp/contracts/surrogate.py` — The module defines closed solver-free input contracts for the five bounded public surrogate tools, including the frozen `dbmodel://` URI source kind.
- `comsol_mcp/durable/__init__.py` — The module exports versioned canonicalization and durable filesystem primitives.
- `comsol_mcp/durable/canonical.py` — The module preserves legacy canonical bytes and adds domain-separated identities for new schemas.
- `comsol_mcp/durable/io.py` — The module implements bounded hashing, atomic replacement, and complete-row persistence.
- `comsol_mcp/surrogate/__init__.py` — The module exports solver-free surrogate dataset, split, schema, transform, and row contracts.
- `comsol_mcp/surrogate/campaign.py` — The module plans and evaluates a bounded screening campaign. A surrogate ranks candidates. Only a fresh verified FEM run may promote a candidate to evidence.
- `comsol_mcp/surrogate/dnn_adapter.py` — The module validates one bounded fully connected DNN configuration and derives the exact typed property-write plan. It applies the plan failure-atomically and reads all COMSOL-owned defaults.
- `comsol_mcp/surrogate/dnn_clientapi_backend.py` — This licensed module connects the typed surrogate DNN adapter to ClientAPI. Since the S4A step-6 migration, it defines no separate Java typing rules. It uses the project adapter for node resolution, typed reads and writes, feature lifecycle, and export. It presents a caller-resolved Java feature as an already-resolved node.
- `comsol_mcp/surrogate/export.py` — The module hashes exported surrogate artifacts by content and binds them into a sealed export manifest. It checks re-imported predictions for consistency within the declared tolerance. It then applies the out-of-domain and registry decisions.
- `comsol_mcp/surrogate/fields.py` — The module freezes ordered feature and target field declarations with units and bounds, and fits training-only transforms with proven round-trip inversion.
- `comsol_mcp/surrogate/manifests.py` — The module validates closed versioned surrogate dataset, schema, leakage-group, split, and training-transform manifests with deterministic hashes.
- `comsol_mcp/surrogate/onnx_runtime.py` — The module decodes the ONNX protobuf from COMSOL DNN export. It evaluates a bounded forward pass with the standard library only. Evaluation needs no ONNX dependency.
- `comsol_mcp/surrogate/registry.py` — The module seals immutable surrogate model cards and registry entries, enforces forward-only lifecycle transitions, detects contract drift, and evaluates out-of-domain policy without clipping.
- `comsol_mcp/surrogate/rows.py` — The module binds each label row to its producing candidate, model, solver, study, solution, dataset, fidelity, and evidence identities. It builds deterministic bounded Latin-hypercube designs.
- `comsol_mcp/surrogate/training.py` — The module computes held-out physical-unit metrics, fits deterministic non-DNN baselines, and decides continuation eligibility from exact contract identities.
- `comsol_mcp/surrogate/splits.py` — The module assigns whole leakage groups to disjoint train, validation, test, and scientific-holdout splits deterministically and detects declared leakage classes.
- `comsol_mcp/compatibility_manifest.json` — The file declares exact licensed, dependency-only, and unknown runtime compatibility.
- `comsol_mcp/deployment_manifest.json` — The file binds deployment identity to frozen tool and profile snapshots.
- `comsol_mcp/discovery_manifest.py` — The module records the exact JSON-RPC discovery bytes for one startup configuration through the MCP SDK transport, binds them to package, interpreter, dependency, settings, and environment identities, and refuses stale or tampered manifests. It serves Python-free discovery in the planned Rust shim and never carries live state.
- `comsol_mcp/shared_session/bounded_save.py` — The module provides the bounded Save Copy writer: the copy is written into a throwaway VHDX volume whose free space equals the caller cap, so the operating system refuses an oversized copy at write time and nothing reaches the final target until the copy-out hash verifies.
- `comsol_mcp/host_admission.py` — The module owns the host-admission record shared with the shim: one host per runtime domain, exclusive publication, exact-record release, stale recovery only after verified cleanup, the UNKNOWN rule for records whose containment is absent or cannot be read (containment-less, or a Windows job name lost with its last handle) on every platform, with its explicit operator recovery flow (--show/--recover: sha-bound, named confirmation, archived before removal, every descendant still attributable through parent links or the host session refused, receipt separating machine evidence from the confirmation), the shim worker launch binding check, and the launch phase of the record: a shim host that recorded what it started, no worker or a worker, is recovered behind a lost containment on the kill-on-close job contract when no process it named and no child of it remains.
- `comsol_mcp/host_containment.py` — The module gives each host a kernel-verifiable containment identity (a named no-limit job object on Windows, a session on POSIX) and lists its live members while the containment can be read; a Windows job name that no longer opens is reported as its own UNKNOWN case.
- `comsol_mcp/process_launch.py` — The module launches independent owners (durable job workers, their watchdog and cancel coordinator, the standalone driver, and the settings window) so that only a verified shim worker asks to leave the shim's kill-on-close job object, with an in-job fallback when an enclosing job forbids breakaway.
- `comsol_mcp/environment_identity.py` — The module reports redacted Python, platform, dependency, and optional-feature identity.
- `comsol_mcp/operation_arbiter.py` — The module serializes COMSOL-bound calls with a durable exact-process lock.
- `comsol_mcp/path_policy.py` — The module enforces configured model-read and owned ASCII artifact roots.
- `comsol_mcp/protocol_identity.py` — The module reports the separated MCP SDK version, protocol revision, and extension wire-generation identities without starting a transport.
- `comsol_mcp/jobs/tasks_bridge.py` — The module maps durable jobs onto the stable MCP Tasks wire contract without owning a second scheduler.
- `comsol_mcp/jobs/tasks_extension.py` — The module registers the stable Tasks extension over the public SDK extension hooks.
- `comsol_mcp/shared_session/dbmodel_operations.py` — The module admits and receipt-binds the four `dbmodel://` Model Manager operations with a separate default-off write gate.
- `comsol_mcp/shared_session/model_manager.py` — The module runs the default-off Model Manager feature over an injected transport, journalling every attempt including refusals.
- `comsol_mcp/shared_session/solver_owners.py` — The module enforces at most two independent one-core solver owners with verified-absence release and no cross-owner access.
- `comsol_mcp/durable/operation_ledger.py` — The module journals Model Manager, owner, and local-session operations for append-only replay, duplicate suppression, and recovery.
- `comsol_mcp/schema_registry.py` — The module registers named artifact schema producers and readable and writable versions.
- `comsol_mcp/native_runtime.py` — The module classifies native-backed imports and preloads every main-process runtime before event-loop dispatch. The preload bounds vendored OpenBLAS thread pools to one thread unless the caller exports `OPENBLAS_NUM_THREADS` first; P00 measured each unbounded pool at 32 MB private commit per thread at idle.
- `comsol_mcp/server.py` — The module creates the profiled MCP server and console entry point.
- `comsol_mcp/settings.py` — The module loads grouped project settings and reports bounded fallback errors.
- `comsol_mcp/release_source.py` — The module reads the release metadata of the standalone launcher from the GitHub release API, keeps a copy for offline use, checks a local file against the digest the release reports, and downloads an asset only when a caller asks for it. A failed read raises a reason code and changes no selection.
- `comsol_mcp/settings_gui_handshake.py` — The module implements the bounded path-free Settings GUI startup handshake.
- `comsol_mcp/settings_gui_launcher.py` — The module launches and tracks one detached Windows Settings GUI without importing Tk.
- `comsol_mcp/standalone/__init__.py` — The module exports the standalone launcher build and solver-free inspection surface.
- `comsol_mcp/standalone/builder.py` — The module builds one reviewed native Windows x64 launcher from packaged C# and Java sources.
- `comsol_mcp/standalone/control.py` — The module detaches, controls, and inspects manifest-verified standalone COMSOL 6.4 campaigns.
- `comsol_mcp/standalone/inspection.py` — The module validates bounded standalone build, status, result, log, and terminal artifacts without COMSOL.
- `comsol_mcp/standalone/assets/__init__.py` — The file marks embedded standalone launcher sources as packaged resources.
- `comsol_mcp/standalone/assets/Launcher.cs` — This source builds the native Windows 10/11 x64 campaign launcher and durable control plane.
- `comsol_mcp/standalone/assets/CapacitorPointTemplate.java` — This embedded COMSOL Java driver generates and validates one analytical capacitor point.

## Asynchronous compatibility layer

- `comsol_mcp/async_handler/__init__.py` — The file exports asynchronous compatibility handlers.
- `comsol_mcp/async_handler/solver.py` — The module implements the experimental in-process asynchronous solver wrapper.

## Evidence modules

- `comsol_mcp/evidence/__init__.py` — The file exports versioned solver-free evidence contracts.
- `comsol_mcp/evidence/contracts.py` — The module implements strict physical evidence, policy, and migration contracts.
- `comsol_mcp/evidence/compatibility_registry.py` — The module builds the versioned compatibility and skill-layer registry without a solver.
- `comsol_mcp/evidence/inspection/__init__.py` — This package exports solver-free offline `.mph` archive inspection contracts.
- `comsol_mcp/evidence/inspection/archive.py` — The module implements the bounded stdlib-only safety reader for offline `.mph` ZIP archives.
- `comsol_mcp/evidence/inspection/diff.py` — The module builds versioned offline two-archive `.mph` diffs with input-immutability proof.
- `comsol_mcp/evidence/inspection/probe.py` — The module provides warning-only post-run `.mph` artifact probes for job pipelines.
- `comsol_mcp/evidence/inspection/summary.py` — The module builds versioned offline inspection summaries from declared archive markers.
- `comsol_mcp/evidence/integrity_controls.py` — The module loads default-on evidence-integrity settings and defines warning propagation.
- `comsol_mcp/evidence/model_identity.py` — The module builds the versioned offline model-identity and checkpoint-readiness contract without a solver.
- `comsol_mcp/evidence/integrity_verifier.py` — The module composes settings-aware outcome, artifact, summary, and resume verification.
- `comsol_mcp/evidence/field_artifacts.py` — The module serializes bounded gridded scalar field artifacts.
- `comsol_mcp/evidence/field_bundle.py` — The module normalizes bounded field-evidence extraction requests.
- `comsol_mcp/evidence/field_dataset.py` — The module adapts existing MPh datasets to field-evidence samples.
- `comsol_mcp/evidence/field_discovery.py` — The module discovers exact dataset, solution, and component identities.
- `comsol_mcp/evidence/field_interpolation.py` — The module interpolates selected field samples onto declared grids.
- `comsol_mcp/evidence/field_manifest.py` — The module builds and validates field-evidence manifests.
- `comsol_mcp/evidence/field_matrix.py` — The module binds validation-matrix points to field requests.
- `comsol_mcp/evidence/field_pipeline.py` — The module coordinates raw field samples into durable artifacts.
- `comsol_mcp/evidence/field_plot_worker.py` — The module renders bounded scalar field PNGs in an isolated worker.
- `comsol_mcp/evidence/field_render.py` — The module coordinates isolated field PNG rendering.
- `comsol_mcp/evidence/field_sampling.py` — The module selects bounded raw samples for one declared slice.
- `comsol_mcp/evidence/material_expressions.py` — The module constructs and previews dispersive material expressions.
- `comsol_mcp/evidence/offline_export.py` — The module builds and validates the offline export manifest with tamper detection, without a solver.
- `comsol_mcp/evidence/outcome_contract.py` — The module validates solver-free execution, evidence-completeness, and scientific-disposition outcomes.
- `comsol_mcp/evidence/portfolio_verifier.py` — The module verifies summary claims against exact values in hash-bound evidence chains.
- `comsol_mcp/evidence/power_audit.py` — The module normalizes declared reference-power evidence.
- `comsol_mcp/evidence/real_fixture.py` — The module validates portable controlled licensed-fixture contracts.
- `comsol_mcp/evidence/reference_power_acceptance.py` — The module validates reference-power acceptance and execution inputs.
- `comsol_mcp/evidence/reference_power_gate.py` — The module evaluates reference-power receipts and artifact accounting.
- `comsol_mcp/evidence/surrogate_evidence.py` — The module validates surrogate datasets, documents, and predictions by re-deriving their canonical hashes without a solver or any FEM-evidence upgrade.
- `comsol_mcp/evidence/simulation_configuration.py` — The module normalizes declared simulation units and classifies provenance-bound configuration differences.
- `comsol_mcp/evidence/visual_review.py` — The module defines visual-review capability, request, receipt, and dual-review contracts.

## Durable job modules

- `comsol_mcp/jobs/__init__.py` — The file exports durable background-job primitives.
- `comsol_mcp/jobs/attached_backend.py` — The module normalizes immutable automation-exclusive attached-server execution specifications.
- `comsol_mcp/jobs/attached_runtime.py` — The module verifies attached server, model, revision, and preservation identities for durable workers.
- `comsol_mcp/jobs/bounded_steps.py` — The module persists hash-chained bounded-step review receipts with checkpoint usability and resume decisions.
- `comsol_mcp/jobs/cancel_worker.py` — The module coordinates detached durable cancellation and cleanup.
- `comsol_mcp/jobs/field_review.py` — The module assembles paired validation-matrix field-review artifacts.
- `comsol_mcp/jobs/journal.py` — The module provides shared process-safe locking and crash-tail recovery for bounded JSONL journals.
- `comsol_mcp/jobs/manager.py` — The module handles durable job submission, status, cancellation, resume, and reconciliation.
- `comsol_mcp/jobs/native_cancel_probe.py` — The module inspects allowlisted native cancellation support.
- `comsol_mcp/jobs/native_cancel_profiles.json` — The file stores exact native cancellation compatibility profiles.
- `comsol_mcp/jobs/observation.py` — The module records exact long-task observation receipts with ownership verification and resume dispositions.
- `comsol_mcp/jobs/process_control.py` — The module performs exact-identity process inspection and containment.
- `comsol_mcp/jobs/resource_admission.py` — The module validates resource policy, telemetry, journals, and admission.
- `comsol_mcp/jobs/sequence_worker.py` — The module provides an injected process-only durability worker.
- `comsol_mcp/jobs/store.py` — The module persists crash-durable job state and process-safe locks.
- `comsol_mcp/jobs/thermo_optomechanical_replay.py` — The module normalizes immutable bounded thermal-to-optical replay specifications.
- `comsol_mcp/jobs/thermo_optomechanical_replay_execution.py` — The module executes fixed COMSOL thermal, structural, moving-mesh, and optical stages against explicit result datasets.
- `comsol_mcp/jobs/thermo_optomechanical_replay_rows.py` — The module validates and persists hash-chained thermo-optomechanical stage evidence.
- `comsol_mcp/jobs/thermo_optomechanical_replay_runner.py` — The module runs resumable thermo-optomechanical stages and derives the policy-separated summary.
- `comsol_mcp/jobs/surrogate_training.py` — The module normalizes and binds one bounded durable surrogate-training submission to exact dataset, split, schema, transform, and architecture identities.
- `comsol_mcp/jobs/surrogate_training_worker.py` — The module is the injected solver-free surrogate-training worker that proves durable epoch journaling, resume without duplicate work, cancellation, and terminal receipts.
- `comsol_mcp/jobs/thermo_optomechanical_replay_worker.py` — The worker owns one licensed COMSOL client and publishes terminal state only after cleanup.
- `comsol_mcp/jobs/validation_collectors.py` — The module adapts validation points to physical evidence collectors.
- `comsol_mcp/jobs/validation_matrix.py` — The module normalizes bounded durable validation-matrix specifications.
- `comsol_mcp/jobs/validation_rows.py` — The module writes and validates append-only durable validation rows.
- `comsol_mcp/jobs/adjoint_rows.py` — The module writes and validates hash-chained iteration, gradient, and trial rows for adjoint optimization.
- `comsol_mcp/jobs/adjoint_optimization.py` — The module validates and expands hash-bound adjoint optimization submission manifests.
- `comsol_mcp/jobs/validation_runner.py` — The module runs the solver-independent validation point loop.
- `comsol_mcp/jobs/validation_worker.py` — The module runs one detached physical-validation matrix worker.
- `comsol_mcp/jobs/worker.py` — The module runs one detached staged COMSOL sweep worker.

## Knowledge modules and prompts

- `comsol_mcp/knowledge/__init__.py` — The file exports knowledge and documentation services.
- `comsol_mcp/knowledge/embedded.py` — The module registers embedded documentation tools.
- `comsol_mcp/knowledge/lexical_manual.py` — The module implements bounded SQLite full-text manual search.
- `comsol_mcp/knowledge/lexical_build_worker.py` — The module builds and atomically validates bounded SQLite manual indexes in an isolated process.
- `comsol_mcp/knowledge/lexical_worker.py` — The module isolates lexical manual operations behind JSON transport.
- `comsol_mcp/knowledge/semantic_contracts.py` — The module defines dependency-free semantic service contracts.
- `comsol_mcp/knowledge/semantic_index.py` — The module builds and validates immutable semantic indexes.
- `comsol_mcp/knowledge/semantic_process.py` — The module manages the exact semantic worker child process.
- `comsol_mcp/knowledge/semantic_retrieval.py` — The module performs vector retrieval and deterministic BM25 fusion.
- `comsol_mcp/knowledge/semantic_runtime.py` — The module reports opt-in semantic runtime configuration.
- `comsol_mcp/knowledge/semantic_worker.py` — The module implements the isolated semantic worker protocol.
- `comsol_mcp/knowledge/prompts/mph_api.md` — The prompt summarizes calibrated MPh and clientapi usage.
- `comsol_mcp/knowledge/prompts/physics_guide.md` — The prompt summarizes physics construction and verification guidance.
- `comsol_mcp/knowledge/prompts/workflow.md` — The prompt summarizes safe model workflow sequencing.

## MCP resources

- `comsol_mcp/resources/__init__.py` — The file exports MCP model resources.
- `comsol_mcp/resources/model_resources.py` — The module exposes bounded model status and information resources.

## Shared Desktop and attached-server contracts

- `comsol_mcp/shared_session/__init__.py` — The file exports the default-off shared-session contracts.
- `comsol_mcp/shared_session/attach_request.py` — The module normalizes all static and per-call gates before attached lease acquisition.
- `comsol_mcp/shared_session/cleanup.py` — The module distinguishes external-resource-preserving detach from owned cleanup.
- `comsol_mcp/shared_session/contracts.py` — The module normalizes the shared feature gate and local loopback endpoint.
- `comsol_mcp/shared_session/identity.py` — The module defines exact non-owned server and model-selector identities.
- `comsol_mcp/shared_session/locking.py` — The module defines bounded model revisions and shared-model enforcement locks.
- `comsol_mcp/shared_session/lifecycle.py` — The module attaches and disconnects one non-owned server client without start or clear behavior.
- `comsol_mcp/shared_session/preflight.py` — The module classifies stable local Desktop and Server readiness without importing MPh.
- `comsol_mcp/shared_session/process_probe.py` — The module collects bounded Windows process, listener, window, and executable-version evidence.

## MCP tool adapters

- `comsol_mcp/tools/__init__.py` — The file exports and registers MCP tool modules.
- `comsol_mcp/tools/capabilities.py` — The module reports profiles, compatibility, identities, schemas, and feature maturity.
- `comsol_mcp/tools/catalog.py` — The module classifies tools and snapshots deterministic public schemas.
- `comsol_mcp/tools/discovery.py` — The module builds the compact domain catalog and bounded on-demand schema fetches.
- `comsol_mcp/tools/discovery_tools.py` — The module registers the read-only progressive-discovery catalog tool.
- `comsol_mcp/tools/tools_list_pagination.py` — The module implements the default-off experimental tools/list cursor adapter.
- `comsol_mcp/tools/derived_geometry.py` — The module applies typed edits only to provenance-tracked derived models.
- `comsol_mcp/tools/evidence_integrity.py` — The module exposes solver-free evidence-integrity status and formal verification tools.
- `comsol_mcp/tools/field_evidence.py` — The module exposes read-only field discovery and extraction tools.
- `comsol_mcp/tools/geometry.py` — The module exposes COMSOL geometry tools.
- `comsol_mcp/tools/geometry_selections.py` — The module exposes bounded named Box and rectangular-side selections.
- `comsol_mcp/tools/incidence_config.py` — The module exposes typed periodic incidence preview and mutation gates.
- `comsol_mcp/tools/jobs.py` — The module exposes durable job submission and control tools.
- `comsol_mcp/tools/material_expressions.py` — The module exposes solver-free material-expression preview tools.
- `comsol_mcp/tools/mesh.py` — The module exposes COMSOL mesh tools.
- `comsol_mcp/tools/mim_patch.py` — The module exposes patch-metasurface construction helpers.
- `comsol_mcp/tools/model.py` — The module exposes model creation, loading, cloning, saving, and listing tools.
- `comsol_mcp/tools/model_identity.py` — The module exposes the read-only offline model-identity tool.
- `comsol_mcp/tools/mph_inspection.py` — The module exposes the bounded offline `.mph` archive inspection tool.
- `comsol_mcp/tools/offline_export.py` — The module exposes the read-only offline export validation tool.
- `comsol_mcp/tools/ownership.py` — The module enforces cross-process solver ownership and collision preflight.
- `comsol_mcp/tools/parameters.py` — The module exposes COMSOL parameter tools.
- `comsol_mcp/tools/periodic_mesh_audit.py` — The module exposes periodic geometry and mesh evidence tools.
- `comsol_mcp/tools/physics.py` — The module exposes COMSOL physics and multiphysics tools.
- `comsol_mcp/tools/electro_chemistry.py` — The module exposes the isolated Electrochemistry Module catalog, interface creation, electrode reaction, electrolyte, and inspect tools.
- `comsol_mcp/tools/acoustics_pde.py` — The module exposes constrained Pressure Acoustics and mathematical PDE tools.
- `comsol_mcp/tools/surrogate.py` — The module provides five bounded solver-free surrogate tools. They validate datasets, preview configurations, inspect and verify documents, and validate predictions. Predictions do not become FEM evidence.
- `comsol_mcp/tools/profiles.py` — The module resolves static profiles and filters tool registration.
- `comsol_mcp/tools/session_status.py` — The module stores last-known session booleans without importing COMSOL or MPh.
- `comsol_mcp/tools/properties.py` — The module exposes constrained clientapi property access.
- `comsol_mcp/tools/property_transport.py` — The module normalizes bounded property values for JSON transport.
- `comsol_mcp/tools/results.py` — The module exposes result evaluation and export tools.
- `comsol_mcp/tools/semantic_docs.py` — The module exposes bounded opt-in semantic documentation tools.
- `comsol_mcp/tools/configuration.py` — The module exposes solver-free simulation configuration validation and comparison.
- `comsol_mcp/tools/compatibility_registry.py` — The module exposes the read-only runtime compatibility status tool.
- `comsol_mcp/tools/model_manager.py` — The module exposes the default-off COMSOL Model Manager tools, which stay hidden until the feature is enabled.
- `comsol_mcp/tools/session.py` — The module manages COMSOL client startup, status, models, and shutdown.
- `comsol_mcp/tools/settings_gui.py` — The module exposes the profile-independent solver-free Settings GUI launcher.
- `comsol_mcp/tools/shared_session.py` — The module exposes default-off local attached-server lifecycle tools.
- `comsol_mcp/tools/study.py` — The module exposes COMSOL study and solving tools.
- `comsol_mcp/tools/standalone.py` — The module exposes typed standalone build, lifecycle, log, and result tools.
- `comsol_mcp/tools/visual_review.py` — The module exposes solver-free visual-review contract adapters.
- `comsol_mcp/tools/wave_optics_audit.py` — The module exposes one-point policy-separated Wave Optics evidence audits.
- `comsol_mcp/tools/wave_optics_preflight.py` — The module exposes threshold-free read-only Wave Optics preflight.
- `comsol_mcp/tools/workflow.py` — The module exposes reusable staged study workflows.

## Settings GUI

- `settings_gui/__init__.py` — The module exports the Settings GUI release identity.
- `settings_gui/__main__.py` — The module provides the installed Settings GUI console entry point and startup failure handshake.
- `settings_gui/app.py` — The module constructs the localized single-window Tk and ttk settings editor.
- `settings_gui/assets/__init__.py` — The file marks the packaged Settings GUI visual assets.
- `settings_gui/assets/comsol_mcp.ico` — The file provides the compressed transparent multi-size Windows application icon.
- `settings_gui/comsol_discovery.py` — The module discovers validated COMSOL 6.4 and Java installations without launching a process.
- `settings_gui/constants.py` — The module defines bounded Settings GUI runtime constants.
- `settings_gui/controller.py` — The module coordinates validation, dialogs, discovery, persistence, and close behavior.
- `settings_gui/desktop_shortcut.py` — The module implements the explicit owned per-user Windows Desktop shortcut lifecycle with exact settings binding.
- `settings_gui/dialogs.py` — The module adapts native file, folder, confirmation, information, and error dialogs.
- `settings_gui/fonts.py` — The module selects deterministic Windows CJK system-font fallbacks.
- `settings_gui/i18n.py` — The module loads complete runtime gettext catalogs and supports language switching.
- `settings_gui/manual_index.py` — The module manages one cancellable JSON-lines manual-index worker task for the GUI.
- `settings_gui/model.py` — The module defines every settings field binding and the validated dirty form model.
- `settings_gui/storage.py` — The module implements strict loading, recovery copies, and exact atomic settings writes.
- `settings_gui/client_config.py` — The module brings the COMSOL MCP entry of each known client configuration to the one entry point. It scans Codex CLI, Claude Code, Zcode CLI, and the DSH web profile, plans a textual edit that changes only the entry, checks the edited file against the plan, applies it with a backup copy, and restores a backup when the file is still as written.
- `settings_gui/windows_lock.py` — The module enforces Windows mutex, sidecar, target-handle, and file-identity ownership.
- `settings_gui/locales/settings_gui.pot` — The file is the deterministic Settings GUI gettext template.
- `settings_gui/locales/en/LC_MESSAGES/settings_gui.po` — The file contains the complete English Settings GUI translation source.
- `settings_gui/locales/en/LC_MESSAGES/settings_gui.mo` — The file contains the compiled English Settings GUI runtime catalog.
- `settings_gui/locales/zh_CN/LC_MESSAGES/settings_gui.po` — The file contains the complete Simplified Chinese Settings GUI translation source.
- `settings_gui/locales/zh_CN/LC_MESSAGES/settings_gui.mo` — The file contains the compiled Simplified Chinese Settings GUI runtime catalog.
- `settings_gui/locales/zh_TW/LC_MESSAGES/settings_gui.po` — The file contains the complete Traditional Chinese Settings GUI translation source.
- `settings_gui/locales/zh_TW/LC_MESSAGES/settings_gui.mo` — The file contains the compiled Traditional Chinese Settings GUI runtime catalog.
- `settings_gui/tests/__init__.py` — The file marks the independent repository-only Settings GUI test package.
- `settings_gui/tests/conftest.py` — The file isolates GUI tests under a temporary ASCII ProgramData root.
- `settings_gui/tests/test_app.py` — The module performs bounded real-Tk construction, invalid-style, language, and startup-version tests.
- `settings_gui/tests/test_app_transport083.py` — The module drives the MCP Connection additions through real Tk buttons in separate processes: the GitHub release lookup, an offline lookup, a download, a discovery manifest generation on request, the client configuration dialog that applies and restores a change, and the admission diagnosis window that recovers a kept record. Every network and file action is a stand-in.
- `settings_gui/tests/test_transport.py` — The tests cover the MCP Connection logic without Tk: binary verification before execution, UNKNOWN process observations, switch planning, and separate configured and active modes.
- `settings_gui/tests/test_client_config.py` — The tests cover the client configuration migration on copies: every client state, one edit per file format, comments and line endings that stay, edits outside the entry that write nothing, and backup and rollback rules.
- `settings_gui/tests/test_transport_release.py` — The tests cover the release identity and the discovery manifest state without a network: a verified, mismatching, missing, and unavailable launcher, the offline copy, the state of the manifest cache, a generation that succeeds and one that fails, and the release record of a switch plan.
- `settings_gui/tests/test_discovery.py` — The tests cover COMSOL registry, marker, Java ordering, and ambiguity behavior.
- `settings_gui/tests/test_desktop_shortcut.py` — The tests cover exact shortcut creation, inspection, idempotency, collision protection, removal, and real Shell Link round trips.
- `settings_gui/tests/test_fonts.py` — The tests cover deterministic English and CJK font selection.
- `settings_gui/tests/test_i18n.py` — The tests cover gettext completeness, placeholders, and reproducible PO and MO outputs.
- `settings_gui/tests/test_icon.py` — The module verifies the packaged ICO dimensions, encoding, transparency-capable depth, and size bound.
- `settings_gui/tests/test_model_controller.py` — The tests cover complete field bindings and controller state transitions.
- `settings_gui/tests/test_model.py` — The tests cover raw-document loading, including nested unknown-key reporting instead of silent dropping.
- `settings_gui/tests/test_manual_index.py` — The tests cover isolated manual-index task progress, cancellation, and cleanup.
- `settings_gui/tests/test_storage.py` — The tests cover Windows mutex, sharing, conflict, recovery, and atomic-write behavior.

## Shared utilities

- `comsol_mcp/utils/__init__.py` — The file exports shared utility functions.
- `comsol_mcp/utils/control_plane.py` — The module attaches bounded latency and outcome evidence to control calls.
- `comsol_mcp/utils/immutability.py` — The module creates recursively immutable JSON-compatible snapshots and mutable exports.
- `comsol_mcp/utils/public_errors.py` — The module builds stable path-free public failure payloads.
- `comsol_mcp/utils/runtime_paths.py` — The module defines shared ASCII-safe runtime artifact locations.
- `comsol_mcp/utils/validation.py` — The module provides strict dependency-free JSON scalar validation.
- `comsol_mcp/utils/versioning.py` — The module creates and parses versioned model filenames.

## Experimental Ubuntu and strict wavelength support

- `comsol_mcp/adapter/wavelength_controls.py` — The module binds study and solution identities and resolves exact MPh dataset nodes for wavelength evaluation.
- `comsol_mcp/contracts/wavelength_policy.py` — The module defines the closed strict wavelength policy and finite SI comparison rules.
- `comsol_mcp/platform_support.py` — The module reports platform support and refuses unavailable actions before solver imports or filesystem changes.
- `comsol_mcp/posix_lock.py` — The module owns stable private POSIX advisory locks and rejects unsafe lock files.
- `comsol_mcp/strict_wavelength.py` — The module validates explicit wavelength controls and restores typed study properties.
- `comsol_mcp/xdg_paths.py` — The module resolves absolute XDG roots without creating directories.
- `constraints/release_locked_ubuntu_py314.txt` — The file locks the default Ubuntu Python 3.14 runtime dependencies with binary wheel hashes.
- `development_kit/release/ubuntu_lock_review.json` — The file records retained Ubuntu runtime versions, wheel identities, dependency metadata, and lock provenance.
- `development_kit/tests/platform_fixtures.py` — The module provides native test paths, directory links, and a test-only synthetic lease lock.
- `development_kit/tests/test_platform_support.py` — The tests verify native-action refusal, registered callback boundaries, and Linux cold imports.
- `development_kit/tests/test_posix_platform.py` — The tests verify XDG defaults, advisory ownership, source changes, and conditional cleanup conflicts.
- `development_kit/tests/test_strict_wavelength.py` — The tests verify three-way wavelength agreement, restoration, resume identity, and public job transport.
- `docs/experimental_linux/README.md` — The guide defines experimental Ubuntu installation, offline scope, XDG paths, GUI ownership, and acceptance limits in English.
- `docs/experimental_linux/README_CN.md` — The guide defines the same experimental Ubuntu scope, paths, ownership, and acceptance limits in Chinese.
- `docs/strict_wavelength/README.md` — The guide defines explicit wavelength inputs, SI tolerances, restoration, resume, and scientific-success limits in English.
- `docs/strict_wavelength/README_CN.md` — The guide defines the same explicit wavelength inputs and validation limits in Chinese.
- `settings_gui/assets/comsol_mcp.png` — The file contains the unchanged PNG frame extracted from the existing icon for the shared Linux GUI.
- `settings_gui/posix_ownership.py` — The module provides advisory settings ownership and baseline identity checks on POSIX.
- `settings_gui/tests/test_xdg_shortcut.py` — The tests verify launcher quoting, actual argv, ownership, collision, and publication failure recovery.
- `settings_gui/xdg_shortcut.py` — The module creates, verifies, restores, and removes exact owned XDG launchers without foreign-file overwrite.
- `settings_gui/transport.py` — The module implements the MCP Connection tab logic: shim binary verification, host observation that keeps UNKNOWN evidence, the switch plan, configured versus verified active mode, the release identity of a launcher file with an offline copy, and the state of the discovery manifest the launcher uses.
- `settings_gui/client_dialog.py` — The module shows the COMSOL MCP entry of each known client with the change that brings it to the one entry point. One confirmation applies every change with a backup copy beside each file, and one button restores the newest backup while the file is still as written.
- `settings_gui/admission_dialog.py` — The module diagnoses a kept admission record in Settings: who the previous host was, what it started, what the machine verified, and which processes are still attributed to it. One confirmation runs the same verified recovery as the command line, which archives the record before it removes it and stops nothing.

- `comsol_mcp/jobs/tasks_public_engine.py` — The module routes Tasks through registered public job guards and preserves cancellation attempt identity.
- `development_kit/tests/tasks_stdio_fixture.py` — The private fixture persists fixed fake jobs and completes them only after a test-owned barrier.
- `development_kit/tests/test_tasks_stdio_conformance.py` — The tests verify real modern stdio, acknowledgement timing, restart, duplicate submission, cancellation, TTL retention, and refusal boundaries.

- `development_kit/scripts/paired_coverage.py` — The gate combines Windows and Linux branch evidence only when source identities and policy hashes match.
- `development_kit/tests/test_paired_coverage.py` — The tests reject mismatched measurements and retain uncovered branches in paired evidence.


- `development_kit/scripts/native_gradient_comparison.py` — The repository-only helper checks numerical native gate receipts; it is excluded from runtime packages.

- `development_kit/scripts/native_gradient_gate_checks.py` — The repository-only helper checks numerical native gate receipts; it is excluded from runtime packages.

- `development_kit/scripts/native_optimizer_gate_checks.py` — The repository-only helper checks numerical native gate receipts; it is excluded from runtime packages.
- `development_kit/tests/test_tasks_owner_binding.py` — The tests cover binding Tasks to the normalized effective owner.
- `development_kit/tests/test_native_measurement_gate.py` — The tests cover the explicit scientific-gate policy for native condition measurements.

## Optional Rust shim (0.8.2)

- `shim/Cargo.toml` — The file declares the optional `comsol-mcp-shim` binary crate. The crate stays out of the Python wheel and sdist; packaging and locked dependencies are decided by the packaging batch.
- `shim/build.rs` — The build script records the compile target triple that the shim reports and verifies against settings.
- `shim/Cargo.lock` — The file records the resolved dependency graph for reproducible shim builds.
- `shim/src/main.rs` — The module implements the MCP stdio launcher and the prototype shim. The settings document selects the transport. For "python" the module starts the Python server, passes the protocol streams through, and returns the server's exit code. For "shim" the module serves manifest-backed static discovery from an explicit manifest or a maintained cache, spawns one lazily started Python worker with a separate handshake, forwards verbatim with bounded reads, and refuses automatic respawn. It never acquires solver leases and never fabricates live state.
- `shim/src/admission.rs` — The module reads one settings snapshot for both transports, binds the configured binary identity to the running image, and implements host admission without Python: exclusive records, exact-record release, the launch phase of the record (discovery until a worker is about to start, worker from then on), and verified stale recovery, with a host that recorded what it started recovered behind a lost containment on the kill-on-close job contract when no process it named and no child of it remains.
- `shim/src/containment.rs` — The module mirrors the Python containment registry in Rust: a named job object on Windows or a session on POSIX, with kernel member listing for stale recovery.
- `shim/src/diag.rs` — The module writes the optional shim lifecycle trace. The trace is off unless COMSOL_MCP_SHIM_TRACE names a file. The module flushes and syncs the file after each record. The trace shows the last decision of a shim before another process ends it. The trace does not change shim behavior.
- `shim/src/procinfo.rs` — The module reads process birth identities, parent links, and process snapshots on Windows and Linux with the same values psutil reports.
- `shim/src/winjob.rs` — The module assigns the shim worker to a Windows Job Object with kill-on-close semantics. Hard-killing the shim terminates the whole worker tree; graceful shutdown still closes the worker stdin first.
- `shim/tests/eof_cleanup.rs` — The harness-free G-EOF-01 controls drive the real shim binary end to end with per-case worker fixtures: a live worker that closes its stdout, an orphan descendant, and a verified-clean crash. The launcher controls start the same executable as a stand-in interpreter for the Python server and the manifest generator. The launch phase controls end a session hard and read what the next start does with its record. The same executable plays every fixture role.
- `development_kit/release/shim_platform_matrix.json` — The file records the shim crate identity, frozen build toolchains and triples, distribution model, verified dependency licenses, and the release profile. It changes only with a reviewed packaging batch.
