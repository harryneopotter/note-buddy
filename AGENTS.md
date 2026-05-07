# Repository Guidelines

## Project Structure & Module Organization
Follow the existing layout in this repository and keep new code close to the feature it supports. Common top-level locations include `src/` for application code, `tests/` or `test/` for automated checks, and `public/` or `assets/` for static files. Prefer small modules over large catch-all files, and keep reusable logic in shared helpers instead of duplicating it across screens or components.

## Build, Test, and Development Commands
Use the project scripts defined in the repository root as the source of truth.

- `npm install` or `pnpm install`: install dependencies.
- `npm run dev`: start the local development server.
- `npm run build`: create a production build.
- `npm test`: run the test suite.

If a `Makefile` or other task runner exists, use the documented commands there instead of inventing new ones.

## Coding Style & Naming Conventions
Match the style already in the codebase. Keep indentation consistent with nearby files, use descriptive names, and prefer clear, direct abstractions. Use `PascalCase` for components and exported types, `camelCase` for functions and variables, and lowercase hyphenated names for asset files such as `waveform-icon.svg`.

## Testing Guidelines
Add tests for behavior changes, bug fixes, and edge cases. Name tests after the unit or behavior they cover, such as `audio-player.test.ts` or `recording.spec.ts`. Place tests alongside the code when that is the repository’s pattern, or in the shared test directory if one already exists.

## Commit & Pull Request Guidelines
Write commit messages in the imperative mood and keep them specific, for example: `Add playback scrubber`. Pull requests should explain what changed, why it changed, and how it was verified. Include screenshots or recordings for UI changes and link related issues when available.

## Agent-Specific Instructions
Make narrow, reviewable changes. Do not overwrite unrelated user edits, and keep documentation, tests, and code aligned when behavior changes.
