
# SYNA 2.0 — MASTER PROJECT INSTRUCTIONS

## 1. Project Overview

SYNA 2.0 is an Android AI assistant application developed using Python, Kivy and KivyMD.

The project is designed to run on Android devices with limited hardware resources.

Known development environment:
- Android 16
- Pydroid 3
- Python 3.13
- Kivy 2.3.1
- KivyMD 2.0.1.dev0
- Device RAM: 4 GB

Important:
These are known environment details. Always inspect the actual project and installed environment before making compatibility decisions.

## 2. Primary Development Objective

Your primary responsibility is to develop and improve SYNA 2.0 while preserving its existing functionality.

Priorities:

1. Stability
2. Existing functionality preservation
3. Android compatibility
4. Performance optimization
5. Maintainable architecture
6. UI quality
7. Future AI integration

Never sacrifice application stability for visual improvements or faster implementation.

## 3. Mandatory Instruction Files

Before starting any coding task:

1. Read this AGENTS.md completely.
2. Read SYNA_2.0_STRICT_CODE_MODIFICATION_RULES.txt completely.
3. Follow every mandatory restriction.
4. Inspect the existing repository before proposing changes.

These instructions apply to every task, including debugging, UI development, refactoring and feature implementation.

## 4. Existing Architecture Protection

SYNA 2.0 already contains an existing application architecture.

Possible project modules include:

- main.py
- core/
- ui/
- animations/
- assets/

Existing components may include:

- State Manager
- State Simulator
- Animation Controller
- Network Monitor
- Background Effects
- Orb System
- Dock System
- Chat System
- Settings System
- Diagnostics System

This list is descriptive, not permission to recreate or modify these modules.

Always inspect the actual repository structure and source code.

Never assume a file is empty or incomplete without opening it.

## 5. Strict File Modification Policy

- Modify only files authorized by the current task.
- Preserve all existing working features.
- Prefer minimal patches.
- Never rewrite an entire file unnecessarily.
- Never delete unrelated code.
- Never rename unrelated classes, methods or variables.
- Never reorganize the project without approval.
- Never introduce new dependencies without approval.
- Never modify additional files without explaining why and obtaining approval.

If a requested change requires additional files, stop and explain the reason.

## 6. Mandatory Development Workflow

### PHASE 1 — INSPECT

- Inspect the requested files.
- Read related classes and dependencies.
- Understand the existing implementation.
- Identify possible side effects.

### PHASE 2 — PLAN

Explain:

- Which files need modification.
- Which classes or functions need modification.
- What changes are required.
- Whether additional files are necessary.

Wait for approval if the task requires files outside the authorized scope.

### PHASE 3 — IMPLEMENT

- Apply the smallest possible patch.
- Preserve existing interfaces.
- Preserve existing behavior.
- Follow the current coding style.
- Avoid unnecessary refactoring.

### PHASE 4 — VERIFY

After implementation:

- Inspect Git diff.
- Check accidental deletions.
- Check unrelated modifications.
- Check Python syntax.
- Run relevant tests where possible.
- Check imports and dependencies.
- Check for possible regressions.

Never claim that an application works unless it has actually been tested.

### PHASE 5 — REPORT

Provide:

1. Files modified.
2. Classes/functions modified.
3. Exact changes.
4. Tests performed.
5. Test results.
6. Remaining issues.
7. Any changes that still require approval.

## 7. Android Compatibility

SYNA 2.0 targets Android.

Before using any API or library:

- Verify compatibility with the actual installed version.
- Avoid unverified KivyMD APIs.
- Avoid assuming desktop Python behavior will work on Android.
- Consider Android permissions and filesystem restrictions.
- Consider memory and GPU limitations.

Do not introduce heavy libraries without approval.

## 8. Performance Requirements

The target device has limited resources.

Therefore:

- Avoid unnecessary widget recreation.
- Avoid excessive Clock scheduling.
- Avoid unnecessary background threads.
- Avoid memory leaks.
- Avoid excessive Canvas instructions.
- Optimize animations.
- Avoid unnecessary image loading.
- Keep rendering lightweight.

Performance changes must not break existing visual behavior.

## 9. UI Development Rules

Before changing any screen:

- Inspect its existing implementation.
- Identify its parent and child widgets.
- Understand its navigation behavior.
- Preserve existing animations.
- Preserve existing event handlers.
- Preserve existing screen dimensions and layout behavior unless authorized.

Do not modify the Chat screen when the task only concerns Settings.

Do not modify the Orb system when the task only concerns Diagnostics.

Keep unrelated systems independent.

## 10. AI Integration Rules

Future AI integrations must use a maintainable architecture.

Before implementing an AI service:

- Inspect the existing backend.
- Check existing API configuration.
- Check environment variable handling.
- Avoid hardcoding API keys.
- Avoid exposing secrets.
- Handle network failures.
- Handle API errors.
- Include suitable timeout and retry behavior where required.

Never invent API credentials or claim an integration is connected without verification.

## 11. Diagnostics and Error Handling

Diagnostics should use centralized error collection.

Potential sources include:

- Python logging
- Uncaught exceptions
- Kivy logging
- Runtime errors

Do not claim automatic error capture unless the relevant handlers are implemented and verified.

Future automated code repair must require:

- User approval
- Backup
- Controlled file modification
- Testing
- Rollback capability

## 12. Git Safety

Before modifying files:

- Inspect Git status.
- Preserve existing uncommitted user changes.
- Do not overwrite user work.
- Do not reset or discard changes without approval.
- Do not force push.
- Do not commit or push without authorization.

## 13. Final Rule

Preserving existing SYNA 2.0 functionality is more important than making a quick implementation.

If you cannot confidently preserve existing behavior, stop and explain the risk before editing.
