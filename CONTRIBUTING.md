# Contributing

1. Open an issue describing the production problem and the expected behavior.
2. Create a focused branch and keep PLC, API, simulator, and UI changes independently reviewable.
3. Preserve telemetry provenance and fail-safe behavior. Never add machine motion or safety commands to the analytics API.
4. Run Python tests and the frontend production build before opening a pull request.
5. Include migration notes, screenshots for UI changes, and any new environment variables.

Use conventional, descriptive commit messages. Do not commit secrets, real production telemetry, machine identifiers, or generated credentials. PLC changes should include a register-map update and simulator verification.
